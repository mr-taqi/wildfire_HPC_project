#include "GeoRaster.hpp"
#include "GeoInitialization.hpp"

#include <gdal_priv.h>
#include <ogr_spatialref.h>
#include <cpl_conv.h>
#include <cpl_vsi.h>

#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>

using wildfire::ByteRaster;
using wildfire::readByteRaster;
using wildfire::validateRasterAlignment;

namespace {

const std::array<std::uint8_t, 12> expected_values = {
    1, 6, 3, 0,
    7, 8, 1, 2,
    4, 5, 10, 9
};

const std::array<double, 6> expected_transform = {
    300000.0,
    30.0,
    0.0,
    3300000.0,
    0.0,
    -30.0
};

class RasterFixture {
public:
    explicit RasterFixture(
        const std::string& name,
        bool assign_nodata = true,
        GDALDataType type = GDT_Byte,
        int bands = 1,
        bool assign_transform = true,
        bool assign_projection = true
    ) : path_("/vsimem/" + name + ".tif") {

        GDALAllRegister();

        GDALDriver* driver =
            GetGDALDriverManager()->GetDriverByName(
                "GTiff"
            );

        if (driver == nullptr) {
            throw std::runtime_error(
                "GTiff driver unavailable"
            );
        }

        const auto closer = [](GDALDataset* ds) {
            if (ds != nullptr) {
                GDALClose(ds);
            }
        };

        std::unique_ptr<GDALDataset, decltype(closer)>
            dataset(
                driver->Create(
                    path_.c_str(),
                    4, 3, bands,
                    type,
                    nullptr
                ),
                closer
            );

        if (!dataset) {
            throw std::runtime_error(
                "Cannot create test raster"
            );
        }

        if (assign_transform) {
            auto transform = expected_transform;

            if (dataset->SetGeoTransform(
                    transform.data()
                ) != CE_None) {

                throw std::runtime_error(
                    "Cannot set geotransform"
                );
            }
        }

        if (assign_projection) {
            OGRSpatialReference reference;

            if (reference.importFromEPSG(32644)
                != OGRERR_NONE) {

                throw std::runtime_error(
                    "Cannot initialize test CRS"
                );
            }

            char* wkt = nullptr;

            if (reference.exportToWkt(&wkt)
                != OGRERR_NONE) {

                CPLFree(wkt);

                throw std::runtime_error(
                    "Cannot export test CRS"
                );
            }

            const auto status =
                dataset->SetProjection(wkt);

            CPLFree(wkt);

            if (status != CE_None) {
                throw std::runtime_error(
                    "Cannot set projection"
                );
            }
        }

        GDALRasterBand* band =
            dataset->GetRasterBand(1);

        if (band == nullptr) {
            throw std::runtime_error(
                "Cannot access test band"
            );
        }

        if (assign_nodata) {
            if (band->SetNoDataValue(0)
                != CE_None) {

                throw std::runtime_error(
                    "Cannot set test NoData"
                );
            }
        }

        auto pixels = expected_values;

        const auto status = band->RasterIO(
            GF_Write,
            0, 0,
            4, 3,
            pixels.data(),
            4, 3,
            GDT_Byte,
            0, 0
        );

        if (status != CE_None) {
            throw std::runtime_error(
                "Cannot write test raster"
            );
        }
    }

    ~RasterFixture() {
        VSIUnlink(path_.c_str());
    }

    RasterFixture(const RasterFixture&) = delete;

    RasterFixture& operator=(
        const RasterFixture&
    ) = delete;

    const std::string& path() const noexcept {
        return path_;
    }

private:
    std::string path_;
};

template <typename Function>
void expectRuntimeError(Function function) {
    bool caught = false;

    try {
        function();
    } catch (const std::runtime_error&) {
        caught = true;
    }

    assert(caught);
}

void test_dimensions() {
    RasterFixture fixture("dimensions");

    const auto raster =
        readByteRaster(fixture.path());

    assert(raster.metadata.rows == 3);
    assert(raster.metadata.cols == 4);
    assert(raster.values.size() == 12);

    std::cout
        << "[PASS] Raster dimensions and storage\n";
}

void test_pixel_values() {
    RasterFixture fixture("pixel_values");

    const auto raster =
        readByteRaster(fixture.path());

    assert(
        raster.values.size() ==
        expected_values.size()
    );

    for (std::size_t i = 0;
         i < expected_values.size(); ++i) {

        assert(
            raster.values[i] ==
            expected_values[i]
        );
    }

    std::cout
        << "[PASS] Complete raster pixel values\n";
}

void test_row_major_access() {
    RasterFixture fixture("row_major");

    const auto raster =
        readByteRaster(fixture.path());

    for (std::ptrdiff_t row = 0;
         row < 3; ++row) {

        for (std::ptrdiff_t col = 0;
             col < 4; ++col) {

            const auto index =
                static_cast<std::size_t>(
                    row * 4 + col
                );

            assert(
                raster.at(row, col) ==
                expected_values[index]
            );
        }
    }

    std::cout
        << "[PASS] Row-major coordinate access\n";
}

void test_metadata() {
    RasterFixture fixture("metadata");

    const auto raster =
        readByteRaster(fixture.path());

    assert(
        raster.metadata.geotransform ==
        expected_transform
    );

    OGRSpatialReference actual;
    OGRSpatialReference expected;

    const auto actual_status =
        actual.SetFromUserInput(
            raster.metadata.projection_wkt.c_str()
        );

    const auto expected_status =
        expected.importFromEPSG(32644);

    assert(actual_status == OGRERR_NONE);
    assert(expected_status == OGRERR_NONE);

    actual.SetAxisMappingStrategy(
        OAMS_TRADITIONAL_GIS_ORDER
    );

    expected.SetAxisMappingStrategy(
        OAMS_TRADITIONAL_GIS_ORDER
    );

    assert(actual.IsSame(&expected));

    std::cout
        << "[PASS] Geotransform and semantic CRS\n";
}

void test_nodata() {
    RasterFixture assigned("nodata_assigned");

    RasterFixture unassigned(
        "nodata_unassigned",
        false
    );

    const auto with_nodata =
        readByteRaster(assigned.path());

    const auto without_nodata =
        readByteRaster(unassigned.path());

    assert(with_nodata.metadata.nodata.has_value());
    assert(with_nodata.metadata.nodata.value() == 0);

    assert(
        !without_nodata.metadata.nodata.has_value()
    );

    assert(with_nodata.at(0, 3) == 0);
    assert(without_nodata.at(0, 3) == 0);

    std::cout
        << "[PASS] Assigned and unassigned NoData\n";
}

void test_invalid_coordinates() {
    RasterFixture fixture("invalid_coordinates");

    const auto raster =
        readByteRaster(fixture.path());

    const int coordinates[][2] = {
        {-1, 0},
        {0, -1},
        {3, 0},
        {0, 4}
    };

    for (const auto& position : coordinates) {
        bool caught = false;

        try {
            raster.at(position[0], position[1]);
        } catch (const std::out_of_range&) {
            caught = true;
        }

        assert(caught);
    }

    std::cout
        << "[PASS] Invalid coordinates rejected\n";
}

void test_missing_file() {
    expectRuntimeError([] {
        readByteRaster(
            "/vsimem/nonexistent_wildfire_test.tif"
        );
    });

    std::cout
        << "[PASS] Missing raster rejected\n";
}

void test_unsupported_type() {
    RasterFixture fixture(
        "unsupported_type",
        true,
        GDT_Float32
    );

    expectRuntimeError([&] {
        readByteRaster(fixture.path());
    });

    std::cout
        << "[PASS] Unsupported raster type rejected\n";
}

void test_multiple_bands() {
    RasterFixture fixture(
        "multiple_bands",
        false,
        GDT_Byte,
        2
    );

    expectRuntimeError([&] {
        readByteRaster(fixture.path());
    });

    std::cout
        << "[PASS] Multiband raster rejected\n";
}

void test_missing_transform() {
    RasterFixture fixture(
        "missing_transform",
        false,
        GDT_Byte,
        1,
        false
    );

    expectRuntimeError([&] {
        readByteRaster(fixture.path());
    });

    std::cout
        << "[PASS] Missing geotransform rejected\n";
}

void test_missing_projection() {
    RasterFixture fixture(
        "missing_projection",
        false,
        GDT_Byte,
        1,
        true,
        false
    );

    expectRuntimeError([&] {
        readByteRaster(fixture.path());
    });

    std::cout
        << "[PASS] Missing projection rejected\n";
}


void test_identical_alignment() {
    RasterFixture first("alignment_first");
    RasterFixture second("alignment_second");

    const auto a = readByteRaster(first.path());
    const auto b = readByteRaster(second.path());

    validateRasterAlignment(
        a.metadata,
        b.metadata
    );

    std::cout
        << "[PASS] Identical raster alignment\n";
}

void test_alignment_different_nodata() {
    RasterFixture first("alignment_nodata_a");
    RasterFixture second("alignment_nodata_b", false);

    const auto a = readByteRaster(first.path());
    const auto b = readByteRaster(second.path());

    validateRasterAlignment(
        a.metadata,
        b.metadata
    );

    std::cout
        << "[PASS] Different NoData allowed\n";
}

void test_alignment_dimensions() {
    RasterFixture fixture("alignment_dimensions");

    const auto raster =
        readByteRaster(fixture.path());

    auto candidate = raster.metadata;
    ++candidate.cols;

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    candidate = raster.metadata;
    ++candidate.rows;

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    std::cout
        << "[PASS] Different dimensions rejected\n";
}

void test_alignment_origin() {
    RasterFixture fixture("alignment_origin");

    const auto raster =
        readByteRaster(fixture.path());

    auto candidate = raster.metadata;

    candidate.geotransform[0] += 30.0;

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    std::cout
        << "[PASS] Shifted origin rejected\n";
}

void test_alignment_resolution() {
    RasterFixture fixture("alignment_resolution");

    const auto raster =
        readByteRaster(fixture.path());

    auto candidate = raster.metadata;

    candidate.geotransform[1] = 60.0;

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    std::cout
        << "[PASS] Different resolution rejected\n";
}

void test_alignment_rotation() {
    RasterFixture fixture("alignment_rotation");

    const auto raster =
        readByteRaster(fixture.path());

    auto candidate = raster.metadata;

    candidate.geotransform[2] = 1.0;

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    std::cout
        << "[PASS] Different rotation rejected\n";
}

void test_alignment_crs() {
    RasterFixture fixture("alignment_crs");

    const auto raster =
        readByteRaster(fixture.path());

    auto candidate = raster.metadata;

    candidate.projection_wkt = "EPSG:32643";

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    std::cout
        << "[PASS] Different CRS rejected\n";
}

void test_alignment_singular_transform() {
    RasterFixture fixture("alignment_singular");

    const auto raster =
        readByteRaster(fixture.path());

    auto candidate = raster.metadata;

    candidate.geotransform[1] = 0.0;
    candidate.geotransform[2] = 0.0;

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    std::cout
        << "[PASS] Singular geotransform rejected\n";
}

void test_alignment_nonfinite_transform() {
    RasterFixture fixture("alignment_nonfinite");

    const auto raster =
        readByteRaster(fixture.path());

    auto candidate = raster.metadata;

    candidate.geotransform[0] =
        std::numeric_limits<double>::quiet_NaN();

    expectRuntimeError([&] {
        validateRasterAlignment(
            raster.metadata,
            candidate
        );
    });

    std::cout
        << "[PASS] Non-finite coefficient rejected\n";
}


ByteRaster makeFuelRaster() {
    RasterFixture fixture("initialization_fuel");
    return readByteRaster(fixture.path());
}

ByteRaster makeDomainRaster(
    const ByteRaster& fuel
) {
    ByteRaster domain = fuel;

    domain.metadata.nodata.reset();

    domain.values = {
        1, 1, 1, 0,
        1, 1, 1, 0,
        1, 1, 1, 0
    };

    return domain;
}

void test_burnable_fuel_classification() {
    const std::uint8_t codes[] = {
        1, 2, 3, 4, 5, 8, 9, 10
    };

    for (const auto code : codes) {
        assert(
            wildfire::classifyGeographicalCell(
                code, 1
            ) == wildfire::CellState::Unburned
        );
    }

    std::cout
        << "[PASS] All burnable fuel classes\n";
}

void test_nonburnable_fuel_classification() {
    for (const auto code : {6, 7}) {
        assert(
            wildfire::classifyGeographicalCell(
                code, 1
            ) == wildfire::CellState::NonBurnable
        );
    }

    std::cout
        << "[PASS] Non-burnable fuel classes\n";
}

void test_domain_precedence() {
    for (int code = 0; code <= 255; ++code) {
        assert(
            wildfire::classifyGeographicalCell(
                static_cast<std::uint8_t>(code),
                0
            ) == wildfire::CellState::Excluded
        );
    }

    std::cout
        << "[PASS] Domain exclusion precedence\n";
}

void test_invalid_domain_values() {
    for (int value = 2; value <= 255; ++value) {
        expectRuntimeError([&] {
            wildfire::classifyGeographicalCell(
                1,
                static_cast<std::uint8_t>(value)
            );
        });
    }

    std::cout
        << "[PASS] Invalid domain values rejected\n";
}

void test_invalid_fuel_values() {
    expectRuntimeError([] {
        wildfire::classifyGeographicalCell(0, 1);
    });

    for (int code = 11; code <= 255; ++code) {
        expectRuntimeError([&] {
            wildfire::classifyGeographicalCell(
                static_cast<std::uint8_t>(code),
                1
            );
        });
    }

    std::cout
        << "[PASS] Invalid included fuel codes rejected\n";
}

void test_complete_geographical_initialization() {
    using wildfire::CellState;
    using wildfire::FireState;

    const auto fuel = makeFuelRaster();
    const auto domain = makeDomainRaster(fuel);

    const auto fire =
        wildfire::initializeGeographicalFireState(
            fuel,
            domain
        );

    const CellState expected[3][4] = {
        {
            CellState::Unburned,
            CellState::NonBurnable,
            CellState::Unburned,
            CellState::Excluded
        },
        {
            CellState::NonBurnable,
            CellState::Unburned,
            CellState::Unburned,
            CellState::Excluded
        },
        {
            CellState::Unburned,
            CellState::Unburned,
            CellState::Unburned,
            CellState::Excluded
        }
    };

    assert(fire.timestep() == 0);
    assert(fire.current().rows() == 3);
    assert(fire.current().cols() == 4);

    std::size_t unburned = 0;
    std::size_t nonburnable = 0;
    std::size_t excluded = 0;

    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 4; ++col) {

            const auto state = expected[row][col];

            assert(
                fire.current().at(row, col) == state
            );

            assert(
                fire.next().at(row, col) == state
            );

            if (state == CellState::Unburned) {
                ++unburned;

                assert(
                    fire.arrivalAt(row, col) ==
                    FireState::Unreached
                );

            } else if (
                state == CellState::NonBurnable
            ) {
                ++nonburnable;

                assert(
                    fire.arrivalAt(row, col) ==
                    FireState::NonBurnable
                );

            } else {
                ++excluded;

                assert(
                    fire.arrivalAt(row, col) ==
                    FireState::Excluded
                );
            }
        }
    }

    assert(unburned == 7);
    assert(nonburnable == 2);
    assert(excluded == 3);

    std::cout
        << "[PASS] Complete geographical FireState initialization\n";
}

void test_initialization_invalid_metadata() {
    const auto fuel = makeFuelRaster();
    const auto domain = makeDomainRaster(fuel);

    auto bad_domain = domain;

    bad_domain.metadata.geotransform[0] += 30.0;

    expectRuntimeError([&] {
        wildfire::initializeGeographicalFireState(
            fuel,
            bad_domain
        );
    });

    bad_domain = domain;
    bad_domain.metadata.nodata = 0.0;

    expectRuntimeError([&] {
        wildfire::initializeGeographicalFireState(
            fuel,
            bad_domain
        );
    });

    auto bad_fuel = fuel;
    bad_fuel.metadata.nodata.reset();

    expectRuntimeError([&] {
        wildfire::initializeGeographicalFireState(
            bad_fuel,
            domain
        );
    });

    std::cout
        << "[PASS] Invalid initialization metadata rejected\n";
}

void test_initialization_invalid_storage() {
    const auto fuel = makeFuelRaster();
    const auto domain = makeDomainRaster(fuel);

    auto bad_fuel = fuel;
    bad_fuel.values.pop_back();

    expectRuntimeError([&] {
        wildfire::initializeGeographicalFireState(
            bad_fuel,
            domain
        );
    });

    auto bad_domain = domain;
    bad_domain.values.push_back(1);

    expectRuntimeError([&] {
        wildfire::initializeGeographicalFireState(
            fuel,
            bad_domain
        );
    });

    std::cout
        << "[PASS] Invalid raster storage rejected\n";
}

} // namespace

int main() {
    std::cout
        << "========== GEOGRAPHICAL RASTER TESTS ==========\n";

    test_dimensions();
    test_pixel_values();
    test_row_major_access();
    test_metadata();
    test_nodata();
    test_invalid_coordinates();
    test_missing_file();
    test_unsupported_type();
    test_multiple_bands();
    test_missing_transform();
    test_missing_projection();

    test_identical_alignment();
    test_alignment_different_nodata();
    test_alignment_dimensions();
    test_alignment_origin();
    test_alignment_resolution();
    test_alignment_rotation();
    test_alignment_crs();
    test_alignment_singular_transform();
    test_alignment_nonfinite_transform();

    test_burnable_fuel_classification();
    test_nonburnable_fuel_classification();
    test_domain_precedence();
    test_invalid_domain_values();
    test_invalid_fuel_values();
    test_complete_geographical_initialization();
    test_initialization_invalid_metadata();
    test_initialization_invalid_storage();

    std::cout
        << "\nALL GEOGRAPHICAL RASTER TESTS PASSED\n";

    return 0;
}
