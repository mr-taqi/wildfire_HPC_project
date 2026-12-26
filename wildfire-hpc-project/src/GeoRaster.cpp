#include "GeoRaster.hpp"

#include <gdal_priv.h>
#include <ogr_spatialref.h>

#include <cmath>
#include <memory>
#include <stdexcept>

namespace wildfire {

std::uint8_t ByteRaster::at(
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {
    if (row < 0 || col < 0 ||
        static_cast<std::size_t>(row) >= metadata.rows ||
        static_cast<std::size_t>(col) >= metadata.cols) {

        throw std::out_of_range(
            "Raster coordinates outside grid"
        );
    }

    const auto index =
        static_cast<std::size_t>(row) * metadata.cols
        + static_cast<std::size_t>(col);

    return values.at(index);
}

ByteRaster readByteRaster(
    const std::string& path
) {
    GDALAllRegister();

    const auto closeDataset = [](GDALDataset* dataset) {
        if (dataset != nullptr) {
            GDALClose(dataset);
        }
    };

    std::unique_ptr<GDALDataset, decltype(closeDataset)>
        dataset(
            static_cast<GDALDataset*>(
                GDALOpen(path.c_str(), GA_ReadOnly)
            ),
            closeDataset
        );

    if (!dataset) {
        throw std::runtime_error(
            "Cannot open raster: " + path
        );
    }

    if (dataset->GetRasterCount() != 1) {
        throw std::runtime_error(
            "Expected single-band raster: " + path
        );
    }

    const int rows = dataset->GetRasterYSize();
    const int cols = dataset->GetRasterXSize();

    if (rows <= 0 || cols <= 0) {
        throw std::runtime_error(
            "Invalid raster dimensions: " + path
        );
    }

    GDALRasterBand* band = dataset->GetRasterBand(1);

    if (band == nullptr) {
        throw std::runtime_error(
            "Cannot access raster band: " + path
        );
    }

    if (band->GetRasterDataType() != GDT_Byte) {
        throw std::runtime_error(
            "Expected Byte raster type: " + path
        );
    }

    ByteRaster raster;

    raster.metadata.rows =
        static_cast<std::size_t>(rows);

    raster.metadata.cols =
        static_cast<std::size_t>(cols);

    if (dataset->GetGeoTransform(
            raster.metadata.geotransform.data()
        ) != CE_None) {

        throw std::runtime_error(
            "Missing geotransform: " + path
        );
    }

    for (const double coefficient :
         raster.metadata.geotransform) {

        if (!std::isfinite(coefficient)) {
            throw std::runtime_error(
                "Invalid geotransform: " + path
            );
        }
    }

    const char* projection =
        dataset->GetProjectionRef();

    if (projection == nullptr ||
        projection[0] == '\0') {

        throw std::runtime_error(
            "Missing projection: " + path
        );
    }

    raster.metadata.projection_wkt = projection;

    int hasNoData = 0;

    const double nodata =
        band->GetNoDataValue(&hasNoData);

    if (hasNoData) {
        raster.metadata.nodata = nodata;
    }

    if (raster.metadata.rows >
        raster.values.max_size() /
        raster.metadata.cols) {

        throw std::overflow_error(
            "Raster exceeds storage capacity: " + path
        );
    }

    const auto cell_count =
        raster.metadata.rows *
        raster.metadata.cols;

    raster.values.resize(cell_count);

    const auto status = band->RasterIO(
        GF_Read,
        0, 0,
        cols, rows,
        raster.values.data(),
        cols, rows,
        GDT_Byte,
        0, 0
    );

    if (status != CE_None) {
        throw std::runtime_error(
            "Raster reading failed: " + path
        );
    }

    return raster;
}


std::int16_t Int16Raster::at(
    std::ptrdiff_t row,
    std::ptrdiff_t col
) const {
    if (row < 0 || col < 0 ||
        static_cast<std::size_t>(row) >= metadata.rows ||
        static_cast<std::size_t>(col) >= metadata.cols) {

        throw std::out_of_range(
            "Raster coordinates outside grid"
        );
    }

    const auto index =
        static_cast<std::size_t>(row) * metadata.cols
        + static_cast<std::size_t>(col);

    return values.at(index);
}

Int16Raster readInt16Raster(
    const std::string& path
) {
    GDALAllRegister();

    const auto closeDataset = [](GDALDataset* dataset) {
        if (dataset != nullptr) {
            GDALClose(dataset);
        }
    };

    std::unique_ptr<GDALDataset, decltype(closeDataset)>
        dataset(
            static_cast<GDALDataset*>(
                GDALOpen(path.c_str(), GA_ReadOnly)
            ),
            closeDataset
        );

    if (!dataset) {
        throw std::runtime_error(
            "Cannot open raster: " + path
        );
    }

    if (dataset->GetRasterCount() != 1) {
        throw std::runtime_error(
            "Expected single-band raster: " + path
        );
    }

    const int rows = dataset->GetRasterYSize();
    const int cols = dataset->GetRasterXSize();

    if (rows <= 0 || cols <= 0) {
        throw std::runtime_error(
            "Invalid raster dimensions: " + path
        );
    }

    GDALRasterBand* band = dataset->GetRasterBand(1);

    if (band == nullptr) {
        throw std::runtime_error(
            "Cannot access raster band: " + path
        );
    }

    if (band->GetRasterDataType() != GDT_Int16) {
        throw std::runtime_error(
            "Expected Int16 raster type: " + path
        );
    }

    Int16Raster raster;

    raster.metadata.rows =
        static_cast<std::size_t>(rows);

    raster.metadata.cols =
        static_cast<std::size_t>(cols);

    if (dataset->GetGeoTransform(
            raster.metadata.geotransform.data()
        ) != CE_None) {

        throw std::runtime_error(
            "Missing geotransform: " + path
        );
    }

    for (const double coefficient :
         raster.metadata.geotransform) {

        if (!std::isfinite(coefficient)) {
            throw std::runtime_error(
                "Invalid geotransform: " + path
            );
        }
    }

    const char* projection =
        dataset->GetProjectionRef();

    if (projection == nullptr ||
        projection[0] == '\0') {

        throw std::runtime_error(
            "Missing projection: " + path
        );
    }

    raster.metadata.projection_wkt = projection;

    int hasNoData = 0;

    const double nodata =
        band->GetNoDataValue(&hasNoData);

    if (hasNoData) {
        raster.metadata.nodata = nodata;
    }

    if (raster.metadata.rows >
        raster.values.max_size() /
        raster.metadata.cols) {

        throw std::overflow_error(
            "Raster exceeds storage capacity: " + path
        );
    }

    const auto cell_count =
        raster.metadata.rows *
        raster.metadata.cols;

    raster.values.resize(cell_count);

    const auto status = band->RasterIO(
        GF_Read,
        0, 0,
        cols, rows,
        raster.values.data(),
        cols, rows,
        GDT_Int16,
        0, 0
    );

    if (status != CE_None) {
        throw std::runtime_error(
            "Raster reading failed: " + path
        );
    }

    return raster;
}


namespace {

void validateMetadata(const RasterMetadata& metadata) {
    if (metadata.rows == 0 || metadata.cols == 0) {
        throw std::runtime_error(
            "Invalid raster dimensions"
        );
    }

    for (const double coefficient :
         metadata.geotransform) {

        if (!std::isfinite(coefficient)) {
            throw std::runtime_error(
                "Non-finite geotransform coefficient"
            );
        }
    }

    const auto& gt = metadata.geotransform;

    const double determinant =
        gt[1] * gt[5] - gt[2] * gt[4];

    if (!std::isfinite(determinant) ||
        determinant == 0.0) {

        throw std::runtime_error(
            "Singular raster geotransform"
        );
    }

    if (metadata.projection_wkt.empty()) {
        throw std::runtime_error(
            "Missing raster projection"
        );
    }
}

} // namespace

void validateRasterAlignment(
    const RasterMetadata& reference,
    const RasterMetadata& candidate
) {
    validateMetadata(reference);
    validateMetadata(candidate);

    if (reference.rows != candidate.rows ||
        reference.cols != candidate.cols) {

        throw std::runtime_error(
            "Raster dimensions do not match"
        );
    }

    OGRSpatialReference reference_crs;
    OGRSpatialReference candidate_crs;

    if (reference_crs.SetFromUserInput(
            reference.projection_wkt.c_str()
        ) != OGRERR_NONE) {

        throw std::runtime_error(
            "Invalid reference CRS"
        );
    }

    if (candidate_crs.SetFromUserInput(
            candidate.projection_wkt.c_str()
        ) != OGRERR_NONE) {

        throw std::runtime_error(
            "Invalid candidate CRS"
        );
    }

    reference_crs.SetAxisMappingStrategy(
        OAMS_TRADITIONAL_GIS_ORDER
    );

    candidate_crs.SetAxisMappingStrategy(
        OAMS_TRADITIONAL_GIS_ORDER
    );

    if (!reference_crs.IsSame(&candidate_crs)) {
        throw std::runtime_error(
            "Raster coordinate systems do not match"
        );
    }

    for (std::size_t i = 0; i < 6; ++i) {
        if (reference.geotransform[i] !=
            candidate.geotransform[i]) {

            throw std::runtime_error(
                "Raster geotransform mismatch at "
                "coefficient " + std::to_string(i)
            );
        }
    }
}

} // namespace wildfire
