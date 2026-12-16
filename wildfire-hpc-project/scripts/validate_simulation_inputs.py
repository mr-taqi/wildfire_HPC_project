"""
Validate aligned wildfire simulation input rasters.

Checks:
    - Raster dimensions
    - Coordinate reference systems
    - Affine transformations
    - NoData and finite values
    - Recognized fuel classes
    - Slope and aspect ranges
    - Cross-raster validity inconsistencies

Output:
    Binary simulation-domain mask.

Mask values:
    0 = excluded from simulation domain
    1 = valid simulation domain

Domain validity is independent of fuel burnability.
"""

from pathlib import Path

import numpy as np
import yaml
from osgeo import gdal, osr


gdal.UseExceptions()

ROOT = Path(__file__).resolve().parents[1]

INPUTS = {
    "fuel": ROOT / (
        "data/processed/fuel/"
        "nainital_fuel_classes_aligned_utm44n.tif"
    ),
    "dem": ROOT / (
        "data/processed/elevation/"
        "nainital_dem_utm44n.tif"
    ),
    "slope": ROOT / (
        "data/processed/elevation/"
        "nainital_slope.tif"
    ),
    "aspect": ROOT / (
        "data/processed/elevation/"
        "nainital_aspect.tif"
    ),
}

CONFIG = ROOT / "configs/fuel_classes.yaml"

OUTPUT = ROOT / (
    "data/processed/simulation/"
    "nainital_simulation_domain_mask.tif"
)


def load_raster(path):
    if not path.is_file():
        raise FileNotFoundError(path)

    dataset = gdal.Open(str(path), gdal.GA_ReadOnly)

    if dataset.RasterCount != 1:
        raise ValueError(f"Expected one band: {path}")

    band = dataset.GetRasterBand(1)
    array = band.ReadAsArray()
    nodata = band.GetNoDataValue()

    valid = np.isfinite(array)
    valid &= band.GetMaskBand().ReadAsArray() != 0

    if nodata is not None:
        valid &= array != nodata

    return dataset, array, valid, nodata


def verify_alignment(reference, candidate, name):
    ref_shape = (
        reference.RasterYSize,
        reference.RasterXSize,
    )

    candidate_shape = (
        candidate.RasterYSize,
        candidate.RasterXSize,
    )

    if ref_shape != candidate_shape:
        raise ValueError(f"{name}: dimensions mismatch")

    ref_crs = reference.GetSpatialRef()
    candidate_crs = candidate.GetSpatialRef()

    if ref_crs is None or candidate_crs is None:
        raise ValueError(f"{name}: missing CRS")

    if not ref_crs.IsSame(candidate_crs):
        raise ValueError(f"{name}: CRS mismatch")

    if (
        reference.GetGeoTransform()
        != candidate.GetGeoTransform()
    ):
        raise ValueError(
            f"{name}: affine transformation mismatch"
        )


def count(mask):
    return int(np.count_nonzero(mask))


def main():
    print("========== INPUT VALIDATION ==========")

    with CONFIG.open() as file:
        config = yaml.safe_load(file)

    fuel_classes = config["fuel_classes"]

    recognized_codes = [
        int(code) for code in fuel_classes
    ]

    burnable_codes = [
        int(code)
        for code, details in fuel_classes.items()
        if details["burnable"]
    ]

    if 0 in recognized_codes:
        raise ValueError("Fuel code 0 is reserved for NoData")

    rasters = {
        name: load_raster(path)
        for name, path in INPUTS.items()
    }

    reference = rasters["fuel"][0]

    rows = reference.RasterYSize
    cols = reference.RasterXSize
    total = rows * cols

    print(f"Rows: {rows}")
    print(f"Columns: {cols}")
    print(f"Total cells: {total:,}")

    expected_crs = osr.SpatialReference()
    expected_crs.ImportFromEPSG(32644)

    actual_crs = reference.GetSpatialRef()

    if actual_crs is None or not actual_crs.IsSame(
        expected_crs
    ):
        raise ValueError("Expected EPSG:32644")

    print("CRS: EPSG:32644")

    print("\n========== SPATIAL ALIGNMENT ==========")

    for name, raster in rasters.items():
        verify_alignment(reference, raster[0], name)
        print(f"{name}: PASS")

    print("\n========== ORIGINAL VALIDITY ==========")

    for name, (_, array, valid, nodata) in rasters.items():
        print(f"\n{name.upper()}")
        print(f"NoData: {nodata}")
        print(f"Valid cells: {count(valid):,}")
        print(f"Invalid cells: {total - count(valid):,}")

        if valid.any():
            print(f"Minimum: {array[valid].min()}")
            print(f"Maximum: {array[valid].max()}")

    _, fuel, fuel_valid, _ = rasters["fuel"]
    _, dem, dem_valid, _ = rasters["dem"]
    _, slope, slope_valid, _ = rasters["slope"]
    _, aspect, aspect_valid, _ = rasters["aspect"]

    print("\n========== VALUE VALIDATION ==========")

    unknown_fuel = (
        fuel_valid
        & ~np.isin(fuel, recognized_codes)
    )

    invalid_slope = (
        slope_valid
        & ((slope < 0) | (slope > 90))
    )

    invalid_aspect = (
        aspect_valid
        & ((aspect < 0) | (aspect > 360))
    )

    print(f"Unknown fuel cells: {count(unknown_fuel):,}")
    print(f"Invalid slope cells: {count(invalid_slope):,}")
    print(f"Invalid aspect cells: {count(invalid_aspect):,}")

    if (
        unknown_fuel.any()
        or invalid_slope.any()
        or invalid_aspect.any()
    ):
        raise ValueError(
            "Unexpected input values. Review before "
            "generating the simulation-domain mask."
        )

    print("\n========== MASK CONSISTENCY ==========")

    all_valid = (
        fuel_valid
        & dem_valid
        & slope_valid
        & aspect_valid
    )

    any_valid = (
        fuel_valid
        | dem_valid
        | slope_valid
        | aspect_valid
    )

    inconsistent = any_valid & ~all_valid

    print(f"All valid: {count(all_valid):,}")
    print(f"All invalid: {count(~any_valid):,}")
    print(f"Inconsistent: {count(inconsistent):,}")

    print("\n========== FLAT TERRAIN ==========")

    flat = slope_valid & (slope == 0)

    missing_flat_aspect = flat & ~aspect_valid

    missing_nonflat_aspect = (
        slope_valid
        & ~flat
        & ~aspect_valid
    )

    print(
        "Flat cells with missing aspect: "
        f"{count(missing_flat_aspect):,}"
    )

    print(
        "Non-flat cells with missing aspect: "
        f"{count(missing_nonflat_aspect):,}"
    )

    print("\n========== SIMULATION DOMAIN ==========")

    domain = (
        fuel_valid
        & dem_valid
        & slope_valid
        & (aspect_valid | flat)
    )

    domain_count = count(domain)

    if domain_count == 0:
        raise ValueError("Simulation domain is empty")

    preserved_flat = domain & ~aspect_valid

    burnable = domain & np.isin(
        fuel, burnable_codes
    )

    nonburnable = domain & ~burnable

    print(f"Valid domain: {domain_count:,}")
    print(f"Excluded cells: {total - domain_count:,}")
    print(f"Domain coverage: {100 * domain_count / total:.4f}%")

    print(
        "Flat cells preserved: "
        f"{count(preserved_flat):,}"
    )

    print(
        "Remaining inconsistent cells excluded: "
        f"{count(inconsistent & ~domain):,}"
    )

    print(f"Burnable cells: {count(burnable):,}")
    print(f"Non-burnable cells: {count(nonburnable):,}")

    print("\n========== FUEL DISTRIBUTION ==========")

    for code, details in sorted(
        fuel_classes.items(),
        key=lambda item: int(item[0]),
    ):
        cells = count(domain & (fuel == int(code)))
        print(f"{code}: {details['name']}: {cells:,}")

    print("\n========== GENERATE DOMAIN MASK ==========")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    driver = gdal.GetDriverByName("GTiff")

    output = driver.Create(
        str(OUTPUT),
        cols,
        rows,
        1,
        gdal.GDT_Byte,
        options=["COMPRESS=LZW", "TILED=YES"],
    )

    output.SetGeoTransform(reference.GetGeoTransform())
    output.SetProjection(reference.GetProjection())

    output.SetMetadataItem(
        "DOMAIN_RULE",
        "valid_fuel AND valid_dem AND valid_slope "
        "AND (valid_aspect OR zero_slope)",
    )

    band = output.GetRasterBand(1)

    band.SetDescription(
        "0=excluded, 1=valid simulation domain"
    )

    band.WriteArray(domain.astype(np.uint8))
    band.FlushCache()

    band = None
    output = None

    print("\n========== OUTPUT VERIFICATION ==========")

    saved = gdal.Open(str(OUTPUT), gdal.GA_ReadOnly)

    verify_alignment(reference, saved, "output mask")

    saved_mask = saved.GetRasterBand(1).ReadAsArray()

    if not np.array_equal(saved_mask, domain):
        raise ValueError("Saved mask differs from computed mask")

    print(f"Mask values: {np.unique(saved_mask)}")
    print(f"Verified valid cells: {count(saved_mask == 1):,}")
    print(f"Verified excluded cells: {count(saved_mask == 0):,}")

    print(f"\nOutput: {OUTPUT}")
    print("\nVALIDATION PASSED")


if __name__ == "__main__":
    main()
