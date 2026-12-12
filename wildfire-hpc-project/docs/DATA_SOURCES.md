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


**Conclusion:** All five primary thematic data families have a credible public acquisition path. This confirms source availability, not successful local download or complete Nainital-specific coverage. The boundary file and actual clipped sample files are the next verification gates.
