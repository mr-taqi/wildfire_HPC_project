# Data Sources and Acquisition Register

**Area of interest:** Nainital district, Uttarakhand, India.  
**Status key:** Public access route identified; local download, clipping, licensing, and coverage checks still required. No dataset is marked locally downloaded until its file, metadata, and checksum are recorded.

| Theme | Candidate source | Intended use | Format / nominal resolution | Access and caveats |
|---|---|---|---|---|
| Historical active fires | NASA FIRMS VIIRS 375 m (NOAA-20/NOAA-21/S-NPP as coverage permits) | Historical thermal-anomaly observations and event selection | CSV, SHP or JSON | Archive downloads older than 7 days; Earthdata login required. Choose standard science-quality data where possible; check sensor temporal coverage and confidence fields. |
| Land cover | ESA WorldCover 2021 v200 | Forest/shrub/grass/built-up/water class and fuel proxy | 10 m COG GeoTIFF, EPSG:4326 | Public access through ESA/Terrascope/AWS/Zenodo. Select intersecting tiles; note 2021 vintage and classification uncertainty. |
| Elevation | NASA/USGS SRTM 1 arc-second | Elevation and derived slope/aspect | Approximately 30 m GeoTIFF | Free access through USGS EarthExplorer; registration may be required. Check voids and terrain artefacts. |
| Weather | ECMWF ERA5 single levels | Historical 10 m wind components/speed/direction and selected weather variables | Hourly NetCDF/GRIB; about 0.25° | Copernicus Climate Data Store account/API access. Coarse relative to 10–30 m terrain grids; do not imply local gust-scale wind accuracy. |
| Settlements / roads / facilities | OpenStreetMap via Geofabrik | Exposure layers and map context | PBF; derived GeoPackage/GeoJSON | Public India extract available; country file is large (~1.6 GB at time checked). Extract only Uttarakhand/Nainital features after download; follow OSM attribution and ODbL requirements. |
| Administrative boundary | Survey of India district-boundary dataset via National Water Data Portal; geoBoundaries ADM2 as a reproducible alternative | Define reproducible AOI and clip inputs | KML, GeoJSON, Shapefile / GeoJSON | Verify Nainital feature, administrative level, reference date, license, and geometry before use. This is an additional required boundary input, not yet downloaded. |

## Official access links

- NASA FIRMS archive: https://firms.modaps.eosdis.nasa.gov/download/
- NASA FIRMS active-fire products: https://firms.modaps.eosdis.nasa.gov/content/active_fire/
- ESA WorldCover data access: https://esa-worldcover.org/en/data-access
- USGS global elevation / SRTM access guidance: https://www.usgs.gov/faqs/where-can-i-get-global-elevation-data
- Copernicus Climate Data Store: https://cds.climate.copernicus.eu/
- ERA5 documentation: https://confluence.ecmwf.int/display/CKB/ERA5
- Geofabrik India extract: https://download.geofabrik.de/asia/india.html
- Survey of India / NWIC district boundaries: https://nwdp.nwic.gov.in/dataset/district-boundary
- geoBoundaries API and ADM-level downloads: https://www.geoboundaries.org/api

## Download verification checklist

For every acquired file, record: source URL, access date, product/version, date range, AOI, CRS, spatial/temporal resolution, units, nodata value, license/attribution, file size, checksum, and preprocessing steps. Keep original files in `data/raw/` and never overwrite them.

## Availability assessment as of 11 December 2026

- **FIRMS:** Historical archive download route is documented and available; Earthdata authentication and an AOI/time-window request are needed.
- **WorldCover 2021:** Global product and public access channels are documented; intersecting tile(s) must be identified and downloaded.
- **SRTM:** Global 1-arc-second product and free download route are documented; AOI tile(s) must be retrieved.
- **ERA5:** Historical hourly/single-level access is documented through CDS; account/API access and a bounded request are needed.
- **OSM:** Public India extract is available; the country extract is large, so obtain and filter only the needed region/features.
- **AOI boundary:** A Survey of India district-boundary dataset is listed by the National Water Data Portal with KML, GeoJSON, and SHP resources; geoBoundaries also documents ADM2 downloads. The Nainital polygon still needs to be downloaded and checked.


# Data Sources

## 1. Nainital District Boundary

- Source: Survey of India
- Provider: National Water Data Portal
- State: Uttarakhand
- District: Nainital
- District Code: 051
- Geometry: MultiPolygon
- Feature Count: 1
- Original CRS: EPSG:7755
- GeoJSON CRS: EPSG:4326
- Geometry Validity: Valid
- Calculated Area: 3869.8655 km²

### Geographic Extent

- West: 78.850893
- East: 79.976824
- South: 28.978435
- North: 29.612035

### Files

- data/raw/boundary/district_boundaries.zip
- data/processed/boundary/nainital_boundary.gpkg
- data/processed/boundary/nainital_boundary.geojson

### Processing

The Nainital district feature was extracted from the
national district boundary dataset using GDAL.

The original source archive was preserved.

The GeoPackage retains EPSG:7755.
The GeoJSON was transformed to EPSG:4326.

Geometry validity was checked using ST_IsValid.
Area was calculated using ST_Area.


<!-- **Conclusion:** All five primary thematic data families have a credible public acquisition path. This confirms source availability, not successful local download or complete Nainital-specific coverage. The boundary file and actual clipped sample files are the next verification gates. -->

## 6. Data Acquisition and Processing Status – 15 December 2026

This section supersedes earlier pending-status statements where the corresponding data has since been acquired and processed.

### 6.1 Nainital District Boundary

**Status: Acquired and processed**

- Source: Survey of India district-boundary dataset, accessed through the National Water Data Portal.
- District: Nainital, Uttarakhand.
- Processed files:
  - data/processed/boundary/nainital_boundary.gpkg
  - data/processed/boundary/nainital_boundary.geojson
- Original GeoPackage CRS: EPSG:7755.
- GeoJSON CRS: EPSG:4326.
- Geometry: MultiPolygon.
- Feature count: 1.

### 6.2 ESA WorldCover 2021

**Status: Acquired and processed**

- Product: ESA WorldCover 2021.
- Product version: V2.0.0.
- Source tile: N27E078.
- Native spatial resolution: 10 m.
- CRS: EPSG:4326.
- License: CC-BY 4.0.
- Used to derive simplified wildfire fuel classes.
- Fuel classification was also projected to EPSG:32644.

### 6.3 SRTM Elevation Data

**Status: Acquired, validated and processed**

- Product: SRTM 1 Arc-Second Global.
- Source: USGS EarthExplorer.
- Source tiles:
  - N28E078
  - N28E079
  - N29E078
  - N29E079
- Source CRS: EPSG:4326.
- Source resolution: 1 arc-second.
- Source data type: Int16.
- Source NoData: -32767.

**Processing:**

1. Created a virtual mosaic using GDAL.
2. Clipped the mosaic using the Nainital district boundary.
3. Reprojected the DEM to EPSG:32644.
4. Generated slope and aspect rasters using GDAL.

**Processed outputs:**

- data/processed/elevation/nainital_srtm_mosaic.vrt
- data/processed/elevation/nainital_dem_utm44n.tif
- data/processed/elevation/nainital_slope.tif
- data/processed/elevation/nainital_aspect.tif

**Output DEM characteristics:**

- Dimensions: 3782 × 2456.
- CRS: EPSG:32644.
- Pixel size: approximately 28.84 m.
- Data type: Int16.
- NoData: -9999.
- Elevation range: 210–2632 m.

### 6.4 Fuel Classification Grid Alignment

**Status: Completed**

The original projected fuel classification raster has a 10 m resolution. It was resampled to match the projected DEM grid.

- Input: data/processed/fuel/nainital_fuel_classes_2021_utm44n.tif
- Output: data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif
- Resampling method: nearest neighbour.
- Output data type: Byte.
- Valid fuel classes: 1–8.
- NoData: 0.

Nearest-neighbour resampling was selected because fuel classes are categorical values. Interpolating class numbers using bilinear resampling would create invalid intermediate categories.

### 6.5 Common Raster Grid

The following four rasters have matching grid dimensions, coordinate reference system, origin and pixel size:

- nainital_dem_utm44n.tif
- nainital_slope.tif
- nainital_aspect.tif
- nainital_fuel_classes_aligned_utm44n.tif

Common grid:

- Dimensions: 3782 × 2456.
- CRS: EPSG:32644.
- Pixel width: approximately 28.8415 m.
- Pixel height: approximately -28.8430 m.

This common grid will be used as the spatial foundation for the C++ wildfire simulation.

**Important limitation:** Resampling the original 10 m fuel raster to approximately 29 m reduces spatial detail. The aligned raster is suitable for the initial regional simulation, but fine-scale fuel patterns may not be preserved.

### 6.6 Remaining Data Requirements

The following datasets and processing tasks remain pending:

- Historical wildfire observations for model initialization and validation.
- Historical or representative weather inputs, including wind speed and direction.
- Additional environmental inputs such as humidity or fuel moisture, subject to availability.
- Settlements, roads and other relevant exposure layers.
- Final validation of raster NoData masks and simulation input values.

Data acquisition and processing status must be updated as each dataset is verified. A documented public source or download route alone does not count as a successfully acquired dataset.


**Conclusion:** The Nainital district boundary, ESA WorldCover-derived fuel classification and SRTM terrain datasets have been acquired and processed for the study region. The DEM, slope, aspect and aligned fuel rasters now share a common projected grid. Historical fire observations, weather inputs and exposure datasets remain pending. Further data validation and model calibration are required before simulation results can be interpreted.

## Historical NASA FIRMS acquisition - 24 December 2026

Status: Acquired, inspected, mapped and integrated.

- Source: https://firms.modaps.eosdis.nasa.gov/download/
- Products: VIIRS NOAA-20, NOAA-21 and S-NPP.
- Collection: 2.
- Date range: 20 April to 5 May 2024.
- Bounds: 78.80,28.90,80.05,29.70.
- Coordinate order: longitude, latitude.
- Nominal observation resolution: 375 m.
- Source coordinate reference system: EPSG:4326.
- Simulation coordinate reference system: EPSG:32644.
- Observations: 10803.
- Domain candidates: 4949.
- Burnable candidates: 4937.
- Experiment 003 initial burning cells: 157.

Raw archives remain preserved under data/raw/firms/.
Generated observation and ignition files remain under
data/processed/firms/.

Raw archive checksums are recorded below.

NASA FIRMS observations must be attributed to NASA
FIRMS and the associated VIIRS data providers.

- `DL_FIRE_J1V-C2_868162.zip`
  - Size: 65308 bytes
  - SHA256: `5e04c8585433896567957a3f2d99723d2f98406b72c4987a9fde29bef0ecce29`

- `DL_FIRE_J2V-C2_868163.zip`
  - Size: 61137 bytes
  - SHA256: `3d5ebf788cfed75b498f285f185441ae45be49d7ca491a04479d00e05865f42e`

- `DL_FIRE_SV-C2_868164.zip`
  - Size: 61587 bytes
  - SHA256: `ee091bcd881e91cccb29bda92b0bce849eb32a5a7a58797e4b6b52ebfc775336`
