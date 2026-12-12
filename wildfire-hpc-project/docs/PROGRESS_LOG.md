# Wildfire HPC Project – Development Progress Log

**Project:** HPC-Based Wildfire Early Warning and Decision Support System  
**Study Region:** Nainital District, Uttarakhand, India  
**Development Period:** December 2026  
**Technology Stack:** C++, Python, GDAL, OGR, NumPy, OpenMP, MPI, CUDA (subject to GPU availability)

---

## Session 01 – Geospatial Data Acquisition and Preparation

**Date:** 12 December 2026

### 1. Objective

Establish the geospatial foundation of the wildfire prediction project by acquiring administrative boundary data and land-cover data for the selected study region.

The objective was to prepare geographically consistent datasets that can later be used as environmental inputs for wildfire spread simulation.

### 2. Study Region Boundary Acquisition

**Source:** Survey of India administrative boundary dataset.

Original archive:

`data/raw/boundary/district_boundaries.zip`

Archive contents:
- `district_nwic.GeoJSON`

The archive was inspected using GDAL without extracting or modifying the original source archive.

Command:

```bash
ogrinfo -ro -so \
"/vsizip/$PWD/data/raw/boundary/district_boundaries.zip/district_nwic.GeoJSON" \
district_nwic
```

Results:
- Total district features: 733
- Geometry type: MultiPolygon
- Source CRS: EPSG:7755
- Coordinate reference system: WGS 84 / India NSF LCC

### 3. Nainital District Extraction

The Nainital district was selected using the following attributes:

- District: Nainital
- State: Uttarakhand

Filtering condition:

```sql
district = 'Nainital'
AND state_name = 'Uttarakhand'
```

The filtering operation returned exactly one feature.

Geometry validation was performed using:

```sql
ST_IsValid(geom)
```

Result: `1` (valid geometry).

The district area reported by the source projected geometry was approximately 3,869.87 km².

### 4. Boundary Output Generation

Two output formats were generated:

**GeoPackage:**

`data/processed/boundary/nainital_boundary.gpkg`

**GeoJSON:**

`data/processed/boundary/nainital_boundary.geojson`

The GeoJSON was transformed to EPSG:4326 for geographic interoperability.

Geographic extent:

- Longitude: 78.850893° E to 79.976824° E
- Latitude: 28.978435° N to 29.612035° N

Validation confirmed:
- Feature count: 1
- Geometry: MultiPolygon
- CRS: EPSG:4326 for GeoJSON

### 5. ESA WorldCover Acquisition

**Dataset:** ESA WorldCover 2021  
**Version:** V2.0.0  
**Resolution:** 10 metres (nominal)  
**Tile:** N27E078  
**Format:** GeoTIFF  
**CRS:** EPSG:4326  
**License:** CC BY 4.0

Source URL:

https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N27E078_Map.tif

Downloaded file:

`data/raw/landcover/ESA_WorldCover_2021_N27E078.tif`

Original file size: approximately 98.8 MB.

The dataset was inspected using `gdalinfo`.

Original raster dimensions:

36,000 × 36,000 pixels.

Geographic coverage:

- West: 78° E
- East: 81° E
- South: 27° N
- North: 30° N

The Nainital district boundary was confirmed to fall within the downloaded tile.

### 6. Raster Clipping

The original WorldCover raster was clipped using the Nainital district boundary.

Tool: GDAL `gdalwarp`

Important processing parameters:

- `-cutline`: District boundary GeoPackage.
- `-cl`: Selected boundary layer.
- `-crop_to_cutline`: Crop to boundary bounding extent.
- `-dstnodata 0`: Set pixels outside the polygon to NoData.
- `-r near`: Nearest-neighbour resampling.
- `COMPRESS=DEFLATE`: Raster compression.

Output:

`data/processed/landcover/nainital_landcover_2021.tif`

Result:
- Dimensions: 13,510 × 7,602
- CRS: EPSG:4326
- Data type: Byte
- NoData: 0
- Output size: approximately 2.4 MB

The output was visually inspected in QGIS by overlaying the district boundary and raster.

### 7. Python Land-Cover Analysis

A Python analysis script was developed:

`scripts/landcover_analysis.py`

Libraries used:
- GDAL
- NumPy
- Python CSV module
- pathlib

The script performs the following operations:

1. Opens the clipped GeoTIFF.
2. Reads raster pixels into a NumPy array.
3. Excludes NoData pixels.
4. Identifies unique land-cover classes.
5. Counts pixels belonging to each class.
6. Calculates percentage distribution.
7. Exports results into CSV.

Output:

`results/landcover_statistics.csv`

**Observed results:**

| Land-cover class | Pixels | Percentage |
|---|---:|---:|
| Tree cover | 44,104,772 | 82.65% |
| Shrubland | 426,272 | 0.80% |
| Grassland | 3,083,140 | 5.78% |
| Cropland | 4,542,915 | 8.51% |
| Built-up | 774,055 | 1.45% |
| Bare/sparse vegetation | 390,657 | 0.73% |
| Permanent water | 39,149 | 0.07% |
| Herbaceous wetland | 2,976 | 0.01% |
| **Total** | **53,363,936** | **100%** |

These values represent the distribution of valid raster pixels, not yet the final area-weighted district statistics.

### 8. Coordinate Reference System Transformation

The clipped raster was reprojected from EPSG:4326 to:

**EPSG:32644 – WGS 84 / UTM Zone 44N**

Reason:

Geographic coordinates are expressed in degrees. A projected coordinate system with metre-based units is more appropriate for distance calculations, spatial modelling and wildfire propagation.

Processing parameters:
- Target CRS: EPSG:32644
- Target resolution: 10 × 10 metres
- Resampling: Nearest neighbour
- NoData: 0
- Compression: DEFLATE

Output:

`data/processed/landcover/utm/nainital_landcover_2021_utm44n.tif`

Verified output:
- Dimensions: 10,909 × 7,085
- Pixel size: 10 × -10 metres
- CRS: EPSG:32644
- Data type: Byte
- NoData: 0

The reprojection command completed successfully.

### 9. Environment Verification

The following tools were verified:

| Tool | Verified version/status |
|---|---|
| GDAL | 3.13.3 |
| OGR | 82 available drivers |
| NumPy | 2.5.5 |
| Python | Interpreter version requires final environment consistency check |
| QGIS | Successfully used for visualization |

### 10. Challenges and Observations

1. GDAL was initially unavailable in the terminal PATH. The installation and environment were subsequently configured.
2. The repository contained a nested project directory, which caused initial Git path confusion.
3. The `.gitignore` configuration excluded processed datasets. Documentation changes were committed, but processed binary files were not force-added.
4. The original boundary data used EPSG:7755, while WorldCover used EPSG:4326. GDAL and QGIS handled coordinate transformation.
5. Python GDAL emitted a FutureWarning concerning exception handling. Explicit GDAL exception configuration will be added.
6. The initial land-cover statistics are pixel-count based. Accurate area calculations and projected-grid validation remain pending.

### 11. Current Outputs

**Raw datasets**
- `data/raw/boundary/district_boundaries.zip`
- `data/raw/landcover/ESA_WorldCover_2021_N27E078.tif`

**Processed datasets**
- `data/processed/boundary/nainital_boundary.gpkg`
- `data/processed/boundary/nainital_boundary.geojson`
- `data/processed/landcover/nainital_landcover_2021.tif`
- `data/processed/landcover/utm/nainital_landcover_2021_utm44n.tif`

**Scripts**
- `scripts/landcover_analysis.py`

**Results**
- `results/landcover_statistics.csv`

### 12. Pending Work

- Validate land-cover class distribution after reprojection.
- Calculate area-weighted land-cover statistics in km².
- Generate a land-cover visualization with a proper legend.
- Document fuel classification assumptions.
- Acquire elevation data (DEM).
- Derive terrain slope and aspect.
- Acquire relevant historical fire observations.
- Prepare environmental inputs for wildfire simulation.

### 13. Session Conclusion

The geospatial foundation for the selected Nainital study region has been established.

Administrative boundary extraction, land-cover acquisition, raster clipping, initial statistical analysis and projected raster generation have been completed.

The prepared datasets will form the initial environmental foundation for subsequent wildfire modelling and HPC implementation.

**Status:** Geospatial foundation established; further validation and environmental data acquisition pending.