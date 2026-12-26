#include "GeoOutput.hpp"
#include "FireState.hpp"

#include <gdal_priv.h>
#include <ogr_spatialref.h>
#include <cpl_conv.h>

#include <array>
#include <chrono>
#include <cmath>
#include <filesystem>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>

namespace {

namespace fs = std::filesystem;

using namespace wildfire;

void require(bool condition, const char* message) {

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

struct TemporaryDirectory {

    fs::path path;

    ~TemporaryDirectory() {

        std::error_code error;
        fs::remove_all(path, error);
    }
};

template<typename Function>
void expectFailure(Function function) {

    bool rejected = false;

    try {

        function();

    } catch (const std::runtime_error&) {

        rejected = true;
    }

    require(rejected, "Invalid output request accepted");
}

} // namespace

int main() {

    using namespace wildfire;

    GDALAllRegister();

    const auto unique =
        std::chrono::steady_clock::now()
            .time_since_epoch().count();

    TemporaryDirectory temp{
        fs::temp_directory_path() /
        ("wildfire_physical_output_" +
            std::to_string(unique))
    };

    require(
        fs::create_directory(temp.path),
        "Cannot create temporary test directory"
    );

    RasterMetadata reference;

    reference.rows = 2;
    reference.cols = 3;

    reference.geotransform = {
        300000.0, 30.0, 0.0,
        3300000.0, 0.0, -30.0
    };

    OGRSpatialReference crs;

    require(
        crs.importFromEPSG(32644) == OGRERR_NONE,
        "Cannot create test CRS"
    );

    char* wkt = nullptr;

    require(
        crs.exportToWkt(&wkt) == OGRERR_NONE &&
        wkt != nullptr,
        "Cannot export test CRS"
    );

    reference.projection_wkt = wkt;

    CPLFree(wkt);

    FireState fire(
        2,
        3,
        CellState::Unburned
    );

    fire.initializeCell(0, 0, CellState::Burning);

    fire.initializeCell(0, 2, CellState::NonBurnable);

    fire.initializeCell(1, 0, CellState::Excluded);

    for (std::ptrdiff_t r = 0; r < 2; ++r) {

        for (std::ptrdiff_t c = 0; c < 3; ++c) {

            fire.setNext(
                r, c,
                fire.current().at(r, c)
            );
        }
    }

    fire.setNext(0, 1, CellState::Burning);

    fire.advance();

    require(
        fire.arrivalAt(0, 0) == 0 &&
        fire.arrivalAt(0, 1) == 1,
        "Unexpected synthetic arrival state"
    );

    const auto destination = temp.path / "physical";

    writeSimulationOutputs(
        fire,
        reference,
        destination.string(),
        30.0
    );

    require(
        fs::exists(destination / "fire_state.tif") &&
        fs::exists(destination / "arrival_time.tif") &&
        fs::exists(destination / "initial_ignitions.tif") &&
        fs::exists(destination / "arrival_seconds.tif"),
        "Physical output files missing"
    );

    const auto path =
        destination / "arrival_seconds.tif";

    std::unique_ptr<GDALDataset, DatasetCloser> input(
        static_cast<GDALDataset*>(
            GDALOpen(
                path.string().c_str(),
                GA_ReadOnly
            )
        )
    );

    require(
        input != nullptr,
        "Cannot reopen physical output"
    );

    require(
        input->GetRasterXSize() == 3 &&
        input->GetRasterYSize() == 2 &&
        input->GetRasterCount() == 1,
        "Incorrect physical raster dimensions"
    );

    auto* band = input->GetRasterBand(1);

    require(
        band != nullptr &&
        band->GetRasterDataType() == GDT_Float64,
        "Incorrect physical raster data type"
    );

    std::array<double, 6> values{};

    require(
        band->RasterIO(
            GF_Read,
            0, 0, 3, 2,
            values.data(),
            3, 2,
            GDT_Float64,
            0, 0
        ) == CE_None,
        "Cannot read physical arrival values"
    );

    const std::array<double, 6> expected{
        0.0, 30.0, -2.0,
        -1.0, -3.0, -3.0
    };

    require(
        values == expected,
        "Physical arrival values differ"
    );

    std::cout
        << "[PASS] Physical arrival seconds and sentinels\n";

    const auto checkMetadata =
        [&](const char* key, const char* expected_value) {

            const char* actual =
                input->GetMetadataItem(key);

            require(
                actual != nullptr &&
                std::string(actual) == expected_value,
                "Incorrect physical metadata"
            );
        };

    checkMetadata("TIME_UNIT", "SECONDS");

    checkMetadata(
        "PHYSICAL_TIMESTEP_SECONDS",
        "30.000000"
    );

    checkMetadata(
        "SIMULATION_TIMESTEP",
        "1"
    );

    checkMetadata(
        "MODEL_CALIBRATION",
        "EXPERIMENTAL"
    );

    int has_nodata = 0;

    band->GetNoDataValue(&has_nodata);

    require(
        has_nodata == 0,
        "Unexpected physical raster NoData"
    );

    input.reset();

    std::cout
        << "[PASS] Physical time metadata\n";

    for (double dt : {
        0.0,
        -30.0,
        std::numeric_limits<double>::infinity(),
        std::numeric_limits<double>::quiet_NaN()
    }) {

        const auto invalid = temp.path / "invalid";

        expectFailure([&] {

            writeSimulationOutputs(
                fire,
                reference,
                invalid.string(),
                dt
            );
        });

        require(
            !fs::exists(invalid),
            "Invalid output directory was created"
        );
    }

    std::cout
        << "[PASS] Invalid physical timesteps rejected\n";

    expectFailure([&] {

        writeSimulationOutputs(
            fire,
            reference,
            destination.string(),
            30.0
        );
    });

    require(
        fs::exists(path),
        "Existing physical output was removed"
    );

    std::cout
        << "[PASS] Physical overwrite protection\n";

    const auto legacy = temp.path / "legacy";

    writeSimulationOutputs(
        fire,
        reference,
        legacy.string()
    );

    require(
        !fs::exists(legacy / "arrival_seconds.tif"),
        "Legacy output behaviour changed"
    );

    std::cout
        << "[PASS] Legacy output compatibility\n"
        << "\nALL PHYSICAL OUTPUT TESTS PASSED\n";

    return 0;
}
