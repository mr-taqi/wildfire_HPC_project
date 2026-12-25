#include "GeoOutput.hpp"
#include "GeoRaster.hpp"
#include "SequentialRunner.hpp"

#include <gdal_priv.h>

#include <cassert>
#include <cstdint>
#include <filesystem>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

using namespace wildfire;

namespace {

namespace fs = std::filesystem;

template<class Function>
void expectFailure(
    Function function,
    const std::string& label
) {

    bool rejected = false;

    try {
        function();
    } catch (const std::exception&) {
        rejected = true;
    }

    assert(rejected);

    std::cout << "[PASS] " << label << '\n';
}

void verifyArrival(
    const fs::path& path,
    const RasterMetadata& reference,
    const std::vector<ArrivalTime>& expected
) {

    GDALAllRegister();

    const auto closer = [](GDALDataset* dataset) {

        if (dataset != nullptr) {
            GDALClose(dataset);
        }
    };

    std::unique_ptr<
        GDALDataset,
        decltype(closer)
    > dataset(
        static_cast<GDALDataset*>(
            GDALOpen(
                path.string().c_str(),
                GA_ReadOnly
            )
        ),
        closer
    );

    assert(dataset != nullptr);
    assert(dataset->GetRasterCount() == 1);

    assert(
        dataset->GetRasterYSize() ==
        static_cast<int>(reference.rows)
    );

    assert(
        dataset->GetRasterXSize() ==
        static_cast<int>(reference.cols)
    );

    auto* band = dataset->GetRasterBand(1);

    assert(band != nullptr);

    assert(
        band->GetRasterDataType() == GDT_Int32
    );

    int has_nodata = 0;

    band->GetNoDataValue(&has_nodata);

    assert(has_nodata == 0);

    std::vector<ArrivalTime> values(expected.size());

    const auto status = band->RasterIO(
        GF_Read,
        0, 0,
        static_cast<int>(reference.cols),
        static_cast<int>(reference.rows),
        values.data(),
        static_cast<int>(reference.cols),
        static_cast<int>(reference.rows),
        GDT_Int32,
        0, 0
    );

    assert(status == CE_None);
    assert(values == expected);
}

} // namespace

int main() {

    namespace fs = std::filesystem;

    const auto root =
        fs::current_path() /
        "geo_output_test_fixture";

    if (fs::exists(root)) {
        throw std::runtime_error(
            "Output fixture already exists"
        );
    }

    struct Cleanup {

        fs::path path;

        ~Cleanup() {

            std::error_code error;

            fs::remove_all(path, error);
        }

    } cleanup{root};

    RasterMetadata reference;

    reference.rows = 3;
    reference.cols = 4;

    reference.geotransform = {
        300000.0, 30.0, 0.0,
        3300000.0, 0.0, -30.0
    };

    reference.projection_wkt = "EPSG:32644";

    reference.nodata = 0.0;

    FireState fire(3, 4);

    fire.initializeCell(
        0, 0, CellState::Burning
    );

    fire.initializeCell(
        0, 3, CellState::Excluded
    );

    fire.initializeCell(
        1, 1, CellState::NonBurnable
    );

    fire.initializeCell(
        2, 3, CellState::Burned
    );

    writeSimulationOutputs(
        fire,
        reference,
        (root / "step0").string()
    );

    const auto states = readByteRaster(
        (root / "step0/fire_state.tif").string()
    );

    const auto ignitions = readByteRaster(
        (root / "step0/initial_ignitions.tif").string()
    );

    const std::vector<std::uint8_t>
        expected_states = {

            1, 0, 0, 4,
            0, 3, 0, 0,
            0, 0, 0, 2
        };

    const std::vector<std::uint8_t>
        expected_ignitions = {

            1, 0, 0, 0,
            0, 0, 0, 0,
            0, 0, 0, 0
        };

    const std::vector<ArrivalTime>
        expected_arrival = {

             0, -3, -3, -1,
            -3, -2, -3, -3,
            -3, -3, -3, -4
        };

    assert(states.values == expected_states);

    std::cout
        << "[PASS] All five state encodings\n";

    assert(
        ignitions.values == expected_ignitions
    );

    std::cout
        << "[PASS] Initial ignition mask\n";

    assert(!states.metadata.nodata.has_value());

    assert(!ignitions.metadata.nodata.has_value());

    std::cout
        << "[PASS] Legitimate zero values preserved\n";

    validateRasterAlignment(
        reference, states.metadata
    );

    validateRasterAlignment(
        reference, ignitions.metadata
    );

    std::cout
        << "[PASS] Geographical metadata preserved\n";

    verifyArrival(
        root / "step0/arrival_time.tif",
        reference,
        expected_arrival
    );

    std::cout
        << "[PASS] All negative arrival sentinels preserved\n";

    SequentialRunner runner;

    runner.run(fire, 1);

    writeSimulationOutputs(
        fire,
        reference,
        (root / "step1").string()
    );

    const std::vector<ArrivalTime>
        expected_after_step = {

             0,  1, -3, -1,
             1, -2, -3, -3,
            -3, -3, -3, -4
        };

    verifyArrival(
        root / "step1/arrival_time.tif",
        reference,
        expected_after_step
    );

    std::cout
        << "[PASS] Propagated arrival records preserved\n";

    const auto later_ignitions =
        readByteRaster(
            (root /
             "step1/initial_ignitions.tif").string()
        );

    assert(
        later_ignitions.values ==
        expected_ignitions
    );

    std::cout
        << "[PASS] Initial ignition mask remains unchanged\n";

    expectFailure(
        [&] {

            writeSimulationOutputs(
                fire,
                reference,
                (root / "step1").string()
            );
        },
        "Existing output directory protected"
    );

    auto wrong_dimensions = reference;

    ++wrong_dimensions.cols;

    expectFailure(
        [&] {

            writeSimulationOutputs(
                fire,
                wrong_dimensions,
                (root / "invalid_dimensions").string()
            );
        },
        "Mismatched dimensions rejected"
    );

    auto invalid_transform = reference;

    invalid_transform.geotransform[1] = 0.0;

    expectFailure(
        [&] {

            writeSimulationOutputs(
                fire,
                invalid_transform,
                (root / "invalid_transform").string()
            );
        },
        "Invalid affine transformation rejected"
    );

    auto invalid_crs = reference;

    invalid_crs.projection_wkt.clear();

    expectFailure(
        [&] {

            writeSimulationOutputs(
                fire,
                invalid_crs,
                (root / "invalid_crs").string()
            );
        },
        "Missing CRS rejected"
    );

    std::cout
        << "\nALL GEO OUTPUT TESTS PASSED\n";

    return 0;
}
