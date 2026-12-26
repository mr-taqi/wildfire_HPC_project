#include "GeoOutput.hpp"

#include <gdal_priv.h>
#include <ogr_spatialref.h>
#include <cpl_string.h>

#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace wildfire {

namespace {

namespace fs = std::filesystem;

void require(
    bool condition,
    const std::string& message
) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

struct DatasetCloser {

    void operator()(GDALDataset* dataset) const {

        if (dataset != nullptr) {
            GDALClose(dataset);
        }
    }
};

using DatasetPtr =
    std::unique_ptr<GDALDataset, DatasetCloser>;

template<typename Value>
void writeAndVerifyRaster(
    const fs::path& path,
    const RasterMetadata& reference,
    const std::vector<Value>& values,
    GDALDataType type,
    const std::string& description,
    std::size_t timestep,
    const std::string& time_unit =
        "UNCALIBRATED_SIMULATION_STEP",
    std::optional<double> physical_timestep_seconds =
        std::nullopt
) {

    require(
        reference.rows > 0 && reference.cols > 0,
        "Invalid output dimensions"
    );

    require(
        reference.rows <= static_cast<std::size_t>(
            std::numeric_limits<int>::max()
        ) &&
        reference.cols <= static_cast<std::size_t>(
            std::numeric_limits<int>::max()
        ),
        "Raster exceeds GDAL dimension range"
    );

    require(
        reference.rows <= values.max_size()
            / reference.cols,
        "Raster size overflow"
    );

    require(
        values.size() ==
            reference.rows * reference.cols,
        "Output raster storage mismatch"
    );

    const int rows =
        static_cast<int>(reference.rows);

    const int cols =
        static_cast<int>(reference.cols);

    GDALAllRegister();

    auto* driver =
        GetGDALDriverManager()->GetDriverByName(
            "GTiff"
        );

    require(
        driver != nullptr,
        "GTiff driver unavailable"
    );

    char** options = nullptr;

    options = CSLSetNameValue(
        options, "COMPRESS", "LZW"
    );

    options = CSLSetNameValue(
        options, "TILED", "YES"
    );

    DatasetPtr output(
        driver->Create(
            path.string().c_str(),
            cols,
            rows,
            1,
            type,
            options
        )
    );

    CSLDestroy(options);

    require(
        output != nullptr,
        "Cannot create raster: " + path.string()
    );

    auto transform = reference.geotransform;

    require(
        output->SetGeoTransform(
            transform.data()
        ) == CE_None,
        "Cannot assign output geotransform"
    );

    require(
        output->SetProjection(
            reference.projection_wkt.c_str()
        ) == CE_None,
        "Cannot assign output projection"
    );

    require(
        output->SetMetadataItem(
            "AREA_OR_POINT", "Area"
        ) == CE_None,
        "Cannot assign raster interpretation"
    );

    require(
        output->SetMetadataItem(
            "SIMULATION_TIMESTEP",
            std::to_string(timestep).c_str()
        ) == CE_None,
        "Cannot assign simulation timestep"
    );

    require(
        output->SetMetadataItem(
            "TIME_UNIT",
            time_unit.c_str()
        ) == CE_None,
        "Cannot assign simulation time unit"
    );

    if (physical_timestep_seconds.has_value()) {

        require(
            output->SetMetadataItem(
                "PHYSICAL_TIMESTEP_SECONDS",
                std::to_string(
                    physical_timestep_seconds.value()
                ).c_str()
            ) == CE_None,
            "Cannot assign physical timestep metadata"
        );

        require(
            output->SetMetadataItem(
                "MODEL_CALIBRATION",
                "EXPERIMENTAL"
            ) == CE_None,
            "Cannot assign calibration metadata"
        );
    }

    auto* band = output->GetRasterBand(1);

    require(
        band != nullptr,
        "Cannot access output raster band"
    );

    band->SetDescription(description.c_str());

    // GDAL RasterIO uses a non-const buffer parameter.
    // GF_Write reads the supplied values.
    auto* buffer = const_cast<Value*>(values.data());

    require(
        band->RasterIO(
            GF_Write,
            0, 0,
            cols, rows,
            buffer,
            cols, rows,
            type,
            0, 0
        ) == CE_None,
        "Raster write failed"
    );

    output.reset();

    // Reopen the actual file and verify its contents.

    DatasetPtr input(
        static_cast<GDALDataset*>(
            GDALOpen(
                path.string().c_str(),
                GA_ReadOnly
            )
        )
    );

    require(
        input != nullptr,
        "Cannot reopen exported raster"
    );

    require(
        input->GetRasterCount() == 1,
        "Incorrect output band count"
    );

    RasterMetadata actual;

    actual.rows = static_cast<std::size_t>(
        input->GetRasterYSize()
    );

    actual.cols = static_cast<std::size_t>(
        input->GetRasterXSize()
    );

    require(
        input->GetGeoTransform(
            actual.geotransform.data()
        ) == CE_None,
        "Missing exported geotransform"
    );

    const char* projection =
        input->GetProjectionRef();

    require(
        projection != nullptr &&
        projection[0] != '\0',
        "Missing exported CRS"
    );

    actual.projection_wkt = projection;

    validateRasterAlignment(
        reference,
        actual
    );

    auto* read_band = input->GetRasterBand(1);

    require(
        read_band != nullptr,
        "Missing exported raster band"
    );

    require(
        read_band->GetRasterDataType() == type,
        "Incorrect exported raster data type"
    );

    int has_nodata = 0;

    read_band->GetNoDataValue(&has_nodata);

    require(
        has_nodata == 0,
        "Unexpected output NoData value"
    );

    std::vector<Value> readback(values.size());

    require(
        read_band->RasterIO(
            GF_Read,
            0, 0,
            cols, rows,
            readback.data(),
            cols, rows,
            type,
            0, 0
        ) == CE_None,
        "Exported raster read-back failed"
    );

    std::size_t mismatches = 0;

    for (std::size_t i = 0;
         i < values.size(); ++i) {

        if (readback[i] != values[i]) {
            ++mismatches;
        }
    }

    std::cout
        << "Exported: " << path.string() << '\n'
        << "Pixel comparisons: "
        << values.size() << '\n'
        << "Pixel mismatches: "
        << mismatches << '\n';

    require(
        mismatches == 0,
        "Exported raster values differ"
    );

    std::cout
        << "Raster alignment and read-back: PASS\n";
}

} // namespace

void writeSimulationOutputs(
    const FireState& fire,
    const RasterMetadata& reference,
    const std::string& output_directory,
    std::optional<double> physical_timestep_seconds
) {

    const auto& grid = fire.current();

    require(
        grid.rows() == reference.rows &&
        grid.cols() == reference.cols,
        "Simulation and output dimensions differ"
    );

    // Validate dimensions, transform and CRS.
    validateRasterAlignment(reference, reference);

    require(
        !output_directory.empty(),
        "Empty output directory"
    );

    if (physical_timestep_seconds.has_value()) {

        const double dt =
            physical_timestep_seconds.value();

        require(
            std::isfinite(dt) && dt > 0.0,
            "Invalid physical output timestep"
        );

        require(
            std::isfinite(
                static_cast<double>(fire.timestep()) * dt
            ),
            "Physical output time overflow"
        );
    }

    const std::string step_time_unit =
        physical_timestep_seconds.has_value()
        ? "COMPUTATIONAL_STEP"
        : "UNCALIBRATED_SIMULATION_STEP";

    const fs::path destination(output_directory);

    require(
        !fs::exists(destination),
        "Output directory already exists: "
            + destination.string()
    );

    std::vector<std::uint8_t> states(grid.size());

    std::vector<ArrivalTime> arrivals(grid.size());

    std::vector<std::uint8_t> ignitions(grid.size());

    std::vector<double> arrival_seconds;

    if (physical_timestep_seconds.has_value()) {
        arrival_seconds.resize(grid.size());
    }

    std::size_t index = 0;

    for (std::size_t row = 0;
         row < grid.rows(); ++row) {

        for (std::size_t col = 0;
             col < grid.cols(); ++col, ++index) {

            const auto r =
                static_cast<std::ptrdiff_t>(row);

            const auto c =
                static_cast<std::ptrdiff_t>(col);

            const auto state = grid.at(r, c);

            const auto arrival =
                fire.arrivalAt(r, c);

            states[index] =
                static_cast<std::uint8_t>(state);

            arrivals[index] = arrival;

            if (physical_timestep_seconds.has_value()) {

                arrival_seconds[index] =
                    arrival < 0
                    ? static_cast<double>(arrival)
                    : static_cast<double>(arrival) *
                        physical_timestep_seconds.value();
            }

            ignitions[index] =
                arrival == 0 ? 1 : 0;
        }
    }

    // Require a new directory to avoid overwriting
    // previously validated simulation outputs.

    require(
        fs::create_directories(destination),
        "Cannot create output directory"
    );

    try {

        writeAndVerifyRaster(
            destination / "fire_state.tif",
            reference,
            states,
            GDT_Byte,
            "0=Unburned,1=Burning,2=Burned,"
            "3=NonBurnable,4=Excluded",
            fire.timestep(),
            step_time_unit,
            physical_timestep_seconds
        );

        writeAndVerifyRaster(
            destination / "arrival_time.tif",
            reference,
            arrivals,
            GDT_Int32,
            "-4=Unknown,-3=Unreached,"
            "-2=NonBurnable,-1=Excluded,"
            "0+=First arrival timestep",
            fire.timestep(),
            step_time_unit,
            physical_timestep_seconds
        );

        writeAndVerifyRaster(
            destination / "initial_ignitions.tif",
            reference,
            ignitions,
            GDT_Byte,
            "0=Other cell,1=Initial ignition",
            fire.timestep(),
            step_time_unit,
            physical_timestep_seconds
        );

        if (physical_timestep_seconds.has_value()) {

            writeAndVerifyRaster(
                destination / "arrival_seconds.tif",
                reference,
                arrival_seconds,
                GDT_Float64,
                "-4=Unknown,-3=Unreached,"
                "-2=NonBurnable,-1=Excluded,"
                "0+=Modelled elapsed arrival seconds",
                fire.timestep(),
                "SECONDS",
                physical_timestep_seconds
            );
        }

    } catch (...) {

        // Remove only the files created for this run.
        for (const auto* name : {
            "fire_state.tif",
            "arrival_time.tif",
            "initial_ignitions.tif",
            "arrival_seconds.tif"
        }) {

            std::error_code error;

            fs::remove(destination / name, error);
        }

        std::error_code error;

        fs::remove(destination, error);

        throw;
    }

    std::cout
        << "\nGEOGRAPHICAL OUTPUT VALIDATION PASSED\n";
}

} // namespace wildfire
