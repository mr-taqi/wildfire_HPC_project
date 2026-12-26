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


const std::array<std::int16_t, 12> elevation_values = {
    210, 850, 1200, 2632,
    -15, 0, 256, 32767,
    -9999, -32768, 1800, 450
};

void requireInt16(bool condition, const char* message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

template <typename Function>
void expectInt16RuntimeError(Function function) {
    bool caught = false;

    try {
        function();
    } catch (const std::runtime_error&) {
        caught = true;
    }

    requireInt16(caught, "Expected runtime_error");
}

void writeElevationFixture(
    const std::string& path,
    bool assign_nodata
) {
    const auto closer = [](GDALDataset* ds) {
        if (ds != nullptr) {
            GDALClose(ds);
        }
    };

    std::unique_ptr<GDALDataset, decltype(closer)>
        dataset(
            static_cast<GDALDataset*>(
                GDALOpen(path.c_str(), GA_Update)
            ),
            closer
        );

    requireInt16(
        dataset != nullptr,
        "Cannot open elevation fixture"
    );

    auto* band = dataset->GetRasterBand(1);

    requireInt16(
        band != nullptr,
        "Cannot access elevation band"
    );

    if (assign_nodata) {
        requireInt16(
            band->SetNoDataValue(-9999.0) == CE_None,
            "Cannot assign elevation NoData"
        );
    }

    auto pixels = elevation_values;

    const auto status = band->RasterIO(
        GF_Write,
        0, 0,
        4, 3,
        pixels.data(),
        4, 3,
        GDT_Int16,
        0, 0
    );

    requireInt16(
        status == CE_None,
        "Cannot write elevation values"
    );
}

void test_int16_pixel_values() {
    RasterFixture fixture(
        "int16_pixels",
        false,
        GDT_Int16
    );

    writeElevationFixture(fixture.path(), true);

    const auto raster =
        wildfire::readInt16Raster(fixture.path());

    requireInt16(
        raster.metadata.rows == 3,
        "Incorrect elevation row count"
    );

    requireInt16(
        raster.metadata.cols == 4,
        "Incorrect elevation column count"
    );

    requireInt16(
        raster.values.size() == elevation_values.size(),
        "Incorrect elevation storage size"
    );

    for (std::size_t i = 0;
         i < elevation_values.size(); ++i) {
        requireInt16(
            raster.values[i] == elevation_values[i],
            "Elevation pixel mismatch"
        );
    }

    std::cout
        << "[PASS] Int16 signed values and storage limits\n";
}

void test_int16_coordinate_access() {
    RasterFixture fixture(
        "int16_coordinates",
        false,
        GDT_Int16
    );

    writeElevationFixture(fixture.path(), true);

    const auto raster =
        wildfire::readInt16Raster(fixture.path());

    for (std::ptrdiff_t row = 0; row < 3; ++row) {
        for (std::ptrdiff_t col = 0; col < 4; ++col) {
            const auto index =
                static_cast<std::size_t>(row * 4 + col);

            requireInt16(
                raster.at(row, col) == elevation_values[index],
                "Incorrect Int16 coordinate access"
            );
        }
    }

    const int invalid[][2] = {
        {-1, 0},
        {0, -1},
        {3, 0},
        {0, 4}
    };

    for (const auto& position : invalid) {
        bool caught = false;

        try {
            raster.at(position[0], position[1]);
        } catch (const std::out_of_range&) {
            caught = true;
        }

        requireInt16(
            caught,
            "Invalid elevation coordinate accepted"
        );
    }

    std::cout
        << "[PASS] Int16 coordinate access and bounds\n";
}

void test_int16_nodata() {
    RasterFixture assigned(
        "int16_nodata_assigned",
        false,
        GDT_Int16
    );

    RasterFixture unassigned(
        "int16_nodata_unassigned",
        false,
        GDT_Int16
    );

    writeElevationFixture(assigned.path(), true);
    writeElevationFixture(unassigned.path(), false);

    const auto a =
        wildfire::readInt16Raster(assigned.path());

    const auto b =
        wildfire::readInt16Raster(unassigned.path());

    requireInt16(
        a.metadata.nodata.has_value(),
        "Missing elevation NoData metadata"
    );

    requireInt16(
        a.metadata.nodata.value() == -9999.0,
        "Incorrect elevation NoData metadata"
    );

    requireInt16(
        !b.metadata.nodata.has_value(),
        "Unexpected elevation NoData metadata"
    );

    requireInt16(
        a.at(2, 0) == -9999 && b.at(2, 0) == -9999,
        "Elevation NoData pixel modified"
    );

    requireInt16(
        a.at(1, 1) == 0,
        "Valid zero elevation modified"
    );

    std::cout
        << "[PASS] Int16 NoData and valid zero preserved\n";
}

void test_int16_metadata_alignment() {
    RasterFixture elevation(
        "int16_metadata",
        false,
        GDT_Int16
    );

    RasterFixture fuel("int16_reference_fuel");

    writeElevationFixture(elevation.path(), true);

    const auto dem =
        wildfire::readInt16Raster(elevation.path());

    const auto reference =
        readByteRaster(fuel.path());

    requireInt16(
        dem.metadata.geotransform == expected_transform,
        "Incorrect elevation geotransform"
    );

    validateRasterAlignment(
        reference.metadata,
        dem.metadata
    );

    auto misaligned = dem.metadata;
    misaligned.geotransform[0] += 30.0;

    expectInt16RuntimeError([&] {
        validateRasterAlignment(
            reference.metadata,
            misaligned
        );
    });

    std::cout
        << "[PASS] Int16 metadata and cross-type alignment\n";
}

void test_int16_invalid_inputs() {
    RasterFixture byte_fixture(
        "int16_reject_byte"
    );

    RasterFixture float_fixture(
        "int16_reject_float",
        false,
        GDT_Float32
    );

    RasterFixture unsigned_fixture(
        "int16_reject_uint16",
        false,
        GDT_UInt16
    );

    RasterFixture multiband_fixture(
        "int16_reject_multiband",
        false,
        GDT_Int16,
        2
    );

    RasterFixture no_transform(
        "int16_reject_no_transform",
        false,
        GDT_Int16,
        1,
        false
    );

    RasterFixture no_projection(
        "int16_reject_no_projection",
        false,
        GDT_Int16,
        1,
        true,
        false
    );

    for (const auto* fixture : {
        &byte_fixture,
        &float_fixture,
        &unsigned_fixture,
        &multiband_fixture,
        &no_transform,
        &no_projection
    }) {
        expectInt16RuntimeError([&] {
            wildfire::readInt16Raster(fixture->path());
        });
    }

    expectInt16RuntimeError([] {
        wildfire::readInt16Raster(
            "/vsimem/nonexistent_elevation.tif"
        );
    });

    std::cout
        << "[PASS] Int16 invalid raster inputs rejected\n";
}

void test_byte_reader_rejects_int16() {
    RasterFixture elevation(
        "byte_reject_int16",
        false,
        GDT_Int16
    );

    expectInt16RuntimeError([&] {
        readByteRaster(elevation.path());
    });

    std::cout
        << "[PASS] Original Byte reader rejects Int16\n";
}


wildfire::Int16Raster makeElevationRaster(
    const ByteRaster& fuel
) {

    wildfire::Int16Raster elevation;

    elevation.metadata = fuel.metadata;

    elevation.metadata.nodata = -9999.0;

    elevation.values = {
        210, 850, 1200, -9999,
        -9999, 0, -15, -9999,
        2632, 450, 1800, -9999
    };

    return elevation;
}

void test_environmental_initialization_values() {

    using wildfire::CellState;

    const auto fuel = makeFuelRaster();

    const auto domain = makeDomainRaster(fuel);

    const auto elevation = makeElevationRaster(fuel);

    const auto result =
        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );

    requireInt16(
        result.environment.size() == 12,
        "Incorrect environmental cell count"
    );

    requireInt16(
        result.pixel_width == 30.0 &&
        result.pixel_height == 30.0,
        "Incorrect physical pixel dimensions"
    );

    requireInt16(
        result.fire.timestep() == 0,
        "Incorrect initial fire timestep"
    );

    const auto reference =
        wildfire::initializeGeographicalFireState(
            fuel,
            domain
        );

    std::size_t burnable = 0;
    std::size_t nonburnable = 0;
    std::size_t excluded = 0;

    for (std::size_t i = 0; i < 12; ++i) {

        const auto row =
            static_cast<std::ptrdiff_t>(i / 4);

        const auto col =
            static_cast<std::ptrdiff_t>(i % 4);

        const auto state =
            result.fire.current().at(row, col);

        requireInt16(
            state == reference.current().at(row, col),
            "Environmental fire state differs from reference"
        );

        requireInt16(
            result.fire.next().at(row, col) == state,
            "Incorrect next-buffer initialization"
        );

        requireInt16(
            result.fire.arrivalAt(row, col) ==
                reference.arrivalAt(row, col),
            "Incorrect initial arrival sentinel"
        );

        const auto& cell = result.environment[i];

        if (state == CellState::Excluded) {

            ++excluded;

            requireInt16(
                cell.elevation_m == 0.0 &&
                cell.fuel == 0,
                "Excluded environment is not neutral"
            );

            continue;
        }

        requireInt16(
            cell.fuel == fuel.values[i],
            "Incorrect environmental fuel assignment"
        );

        if (state == CellState::Unburned) {

            ++burnable;

            requireInt16(
                cell.elevation_m == elevation.values[i],
                "Incorrect burnable elevation assignment"
            );

        } else {

            ++nonburnable;

            const double expected =
                elevation.values[i] == -9999
                ? 0.0
                : elevation.values[i];

            requireInt16(
                cell.elevation_m == expected,
                "Incorrect nonburnable elevation assignment"
            );
        }
    }

    requireInt16(
        burnable == 7 &&
        nonburnable == 2 &&
        excluded == 3,
        "Incorrect environmental cell accounting"
    );

    std::cout
        << "[PASS] Environmental values and fire state equivalence\n";
}

void test_environmental_initialization_missing_elevation() {

    const auto fuel = makeFuelRaster();

    const auto domain = makeDomainRaster(fuel);

    auto elevation = makeElevationRaster(fuel);

    elevation.values[0] = -9999;

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    std::cout
        << "[PASS] Missing burnable elevation rejected\n";
}

void test_environmental_initialization_invalid_storage() {

    const auto fuel = makeFuelRaster();

    const auto domain = makeDomainRaster(fuel);

    auto elevation = makeElevationRaster(fuel);

    elevation.values.pop_back();

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    elevation = makeElevationRaster(fuel);

    elevation.values.push_back(100);

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    std::cout
        << "[PASS] Invalid environmental storage rejected\n";
}

void test_environmental_initialization_alignment() {

    const auto fuel = makeFuelRaster();

    const auto domain = makeDomainRaster(fuel);

    auto elevation = makeElevationRaster(fuel);

    elevation.metadata.geotransform[0] += 30.0;

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    std::cout
        << "[PASS] Misaligned elevation rejected\n";
}

void test_environmental_initialization_nodata_metadata() {

    const auto fuel = makeFuelRaster();

    const auto domain = makeDomainRaster(fuel);

    auto elevation = makeElevationRaster(fuel);

    const double invalid[] = {
        0.5,
        -40000.0,
        40000.0,
        std::numeric_limits<double>::quiet_NaN(),
        std::numeric_limits<double>::infinity()
    };

    for (const auto value : invalid) {

        elevation.metadata.nodata = value;

        expectInt16RuntimeError([&] {

            wildfire::initializeGeographicalEnvironment(
                fuel,
                domain,
                elevation
            );
        });
    }

    elevation = makeElevationRaster(fuel);

    elevation.metadata.nodata.reset();

    const auto result =
        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );

    requireInt16(
        result.environment[4].elevation_m == -9999.0,
        "Unassigned NoData sentinel incorrectly replaced"
    );

    std::cout
        << "[PASS] Environmental NoData metadata validation\n";
}

void test_environmental_initialization_geometry() {

    auto fuel = makeFuelRaster();

    auto domain = makeDomainRaster(fuel);

    auto elevation = makeElevationRaster(fuel);

    // Rotate all three rasters equally.
    // Alignment succeeds but physical geometry must fail.

    fuel.metadata.geotransform[2] = 1.0;
    domain.metadata.geotransform[2] = 1.0;
    elevation.metadata.geotransform[2] = 1.0;

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    fuel = makeFuelRaster();
    domain = makeDomainRaster(fuel);
    elevation = makeElevationRaster(fuel);

    fuel.metadata.geotransform[5] = 30.0;
    domain.metadata.geotransform[5] = 30.0;
    elevation.metadata.geotransform[5] = 30.0;

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    fuel = makeFuelRaster();
    domain = makeDomainRaster(fuel);
    elevation = makeElevationRaster(fuel);

    fuel.metadata.projection_wkt = "EPSG:4326";
    domain.metadata.projection_wkt = "EPSG:4326";
    elevation.metadata.projection_wkt = "EPSG:4326";

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    fuel.metadata.projection_wkt = "EPSG:2263";
    domain.metadata.projection_wkt = "EPSG:2263";
    elevation.metadata.projection_wkt = "EPSG:2263";

    expectInt16RuntimeError([&] {

        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );
    });

    std::cout
        << "[PASS] Invalid physical raster geometry rejected\n";
}

void test_environmental_initialization_runner_compatibility() {

    const auto fuel = makeFuelRaster();

    const auto domain = makeDomainRaster(fuel);

    const auto elevation = makeElevationRaster(fuel);

    const auto result =
        wildfire::initializeGeographicalEnvironment(
            fuel,
            domain,
            elevation
        );

    wildfire::EnvironmentalRunner runner(
        3,
        4,
        result.pixel_width,
        result.pixel_height,
        30.0,
        result.environment,
        wildfire::SpreadParameters{}
    );

    requireInt16(
        runner.timestepSeconds() == 30.0,
        "Incorrect physical runner timestep"
    );

    requireInt16(
        runner.elapsedSeconds() == 0.0,
        "Incorrect initial elapsed time"
    );

    for (std::size_t i = 0; i < 12; ++i) {

        for (std::size_t direction = 0;
             direction < 8; ++direction) {

            requireInt16(
                runner.progressAt(i, direction) == 0.0,
                "Incorrect initial edge progress"
            );
        }
    }

    std::cout
        << "[PASS] Geographical environment compatible with physical runner\n";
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

    test_int16_pixel_values();
    test_int16_coordinate_access();
    test_int16_nodata();
    test_int16_metadata_alignment();
    test_int16_invalid_inputs();
    test_byte_reader_rejects_int16();

    test_environmental_initialization_values();
    test_environmental_initialization_missing_elevation();
    test_environmental_initialization_invalid_storage();
    test_environmental_initialization_alignment();
    test_environmental_initialization_nodata_metadata();
    test_environmental_initialization_geometry();
    test_environmental_initialization_runner_compatibility();



    std::cout
        << "\nALL GEOGRAPHICAL RASTER TESTS PASSED\n";

    return 0;
}
