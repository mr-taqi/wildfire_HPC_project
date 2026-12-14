
#!/usr/bin/env python3
"""
Wildfire HPC Project
Fuel Classification using ESA WorldCover 2021.

Study Area: Nainital, Uttarakhand, India
Author: Taqiuddin Syed

Purpose:
Convert land-cover classes into simplified fuel categories
for the initial wildfire spread simulation.
"""

from osgeo import gdal
gdal.UseExceptions()

import numpy as np
import yaml
import csv

from pathlib import Path


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# INPUT_RASTER = (
#     PROJECT_ROOT /
#     "data/processed/landcover/nainital_landcover_2021.tif"
# )

INPUT_RASTER = (
    PROJECT_ROOT /
    "data/processed/landcover/utm/"
    "nainital_landcover_2021_utm44n.tif"
)

CONFIG_PATH = (
    PROJECT_ROOT /
    "configs/fuel_classes.yaml"
)

OUTPUT_DIR = (
    PROJECT_ROOT /
    "data/processed/fuel"
)

# OUTPUT_RASTER = (
#     OUTPUT_DIR /
#     "nainital_fuel_classes_2021.tif"
# )

OUTPUT_RASTER = (
    OUTPUT_DIR /
    "nainital_fuel_classes_2021_utm44n.tif"
)

RESULTS_DIR = PROJECT_ROOT / "results"

# OUTPUT_CSV = (
#     RESULTS_DIR /
#     "fuel_class_statistics.csv"
# )

OUTPUT_CSV = (
    RESULTS_DIR /
    "fuel_class_statistics_utm44n.csv"
)


# --------------------------------------------------
# 2. LOAD CONFIGURATION
# --------------------------------------------------

def load_configuration():

    print("\nLoading fuel classification configuration...")

    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    fuel_classes = config["fuel_classes"]

    mapping = {
        int(k): int(v)
        for k, v in config["worldcover_mapping"].items()
    }

    print("Configuration loaded successfully.")
    print(f"Fuel categories: {len(fuel_classes)}")
    print(f"WorldCover mappings: {len(mapping)}")

    return fuel_classes, mapping


# --------------------------------------------------
# 3. READ INPUT RASTER
# --------------------------------------------------

def read_raster():

    print("\nOpening WorldCover raster...")

    if not INPUT_RASTER.exists():
        raise FileNotFoundError(INPUT_RASTER)

    dataset = gdal.Open(
        str(INPUT_RASTER),
        gdal.GA_ReadOnly
    )

    if dataset is None:
        raise RuntimeError("Unable to open input raster.")

    band = dataset.GetRasterBand(1)

    raster = band.ReadAsArray()

    nodata = band.GetNoDataValue()

    print("Raster loaded successfully.")
    print(f"Dimensions: {raster.shape}")
    print(f"NoData: {nodata}")

    return dataset, raster, nodata


# --------------------------------------------------
# 4. CLASSIFY FUEL
# --------------------------------------------------

def classify_fuel(raster, nodata, mapping):

    print("\nClassifying land-cover pixels...")

    fuel_raster = np.zeros(
        raster.shape,
        dtype=np.uint8
    )

    if nodata is None:
        valid_mask = np.ones(
            raster.shape,
            dtype=bool
        )
    else:
        valid_mask = raster != nodata

    valid_values = np.unique(raster[valid_mask])

    unknown_values = [
        int(value)
        for value in valid_values
        if int(value) not in mapping
    ]

    if unknown_values:
        raise ValueError(
            f"Unmapped WorldCover classes: {unknown_values}"
        )

    for worldcover_code, fuel_code in mapping.items():

        mask = (
            valid_mask &
            (raster == worldcover_code)
        )

        fuel_raster[mask] = fuel_code

    print("Fuel classification completed.")

    return fuel_raster, valid_mask


# --------------------------------------------------
# 5. EXPORT FUEL RASTER
# --------------------------------------------------

def export_raster(
    source_dataset,
    fuel_raster
):

    print("\nExporting fuel classification raster...")

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    driver = gdal.GetDriverByName("GTiff")

    output_dataset = driver.Create(
        str(OUTPUT_RASTER),
        source_dataset.RasterXSize,
        source_dataset.RasterYSize,
        1,
        gdal.GDT_Byte,
        options=[
            "TILED=YES",
            "COMPRESS=DEFLATE",
            "PREDICTOR=2"
        ]
    )

    if output_dataset is None:
        raise RuntimeError("Could not create output raster.")

    output_dataset.SetGeoTransform(
        source_dataset.GetGeoTransform()
    )

    output_dataset.SetProjection(
        source_dataset.GetProjection()
    )

    output_band = output_dataset.GetRasterBand(1)

    output_band.WriteArray(fuel_raster)

    output_band.SetNoDataValue(0)

    output_band.SetDescription(
        "Simplified wildfire fuel classification"
    )

    output_band.FlushCache()

    output_dataset.FlushCache()

    output_dataset = None

    print(f"Fuel raster saved: {OUTPUT_RASTER}")


# --------------------------------------------------
# 6. CALCULATE FUEL STATISTICS
# --------------------------------------------------

def calculate_statistics(
    fuel_raster,
    valid_mask,
    fuel_classes
):

    print("\nCalculating fuel statistics...")

    total_pixels = int(np.count_nonzero(valid_mask))

    statistics = []

    for fuel_code, details in fuel_classes.items():

        fuel_code = int(fuel_code)

        count = int(
            np.count_nonzero(
                valid_mask &
                (fuel_raster == fuel_code)
            )
        )

        percentage = (
            count / total_pixels
        ) * 100 if total_pixels else 0

        statistics.append({
            "fuel_code": fuel_code,
            "fuel_name": details["name"],
            "burnable": details["burnable"],
            "spread_factor": details["spread_factor"],
            "pixel_count": count,
            "percentage": round(percentage, 4)
        })

    return statistics, total_pixels


# --------------------------------------------------
# 7. EXPORT STATISTICS
# --------------------------------------------------

def export_statistics(statistics):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "fuel_code",
        "fuel_name",
        "burnable",
        "spread_factor",
        "pixel_count",
        "percentage"
    ]

    with open(
        OUTPUT_CSV,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(statistics)

    print(f"Statistics saved: {OUTPUT_CSV}")


# --------------------------------------------------
# 8. DISPLAY RESULTS
# --------------------------------------------------

def display_results(statistics, total_pixels):

    print("\n" + "=" * 85)
    print("NAINITAL FUEL CLASSIFICATION REPORT")
    print("=" * 85)

    print(f"Total valid pixels: {total_pixels:,}")

    print("-" * 85)

    print(
        f"{'FUEL CLASS':<20}"
        f"{'BURNABLE':<12}"
        f"{'SPREAD FACTOR':<17}"
        f"{'PIXELS':>15}"
        f"{'PERCENTAGE':>15}"
    )

    print("-" * 85)

    for row in statistics:

        print(
            f"{row['fuel_name']:<20}"
            f"{str(row['burnable']):<12}"
            f"{row['spread_factor']:<17}"
            f"{row['pixel_count']:>15,}"
            f"{row['percentage']:>14.2f}%"
        )

    print("-" * 85)

    print(
        f"{'TOTAL':<49}"
        f"{sum(r['pixel_count'] for r in statistics):>15,}"
        f"{sum(r['percentage'] for r in statistics):>14.2f}%"
    )

    print("=" * 85)


# --------------------------------------------------
# 9. MAIN FUNCTION
# --------------------------------------------------

def main():

    fuel_classes, mapping = load_configuration()

    dataset, raster, nodata = read_raster()

    fuel_raster, valid_mask = classify_fuel(
        raster,
        nodata,
        mapping
    )

    export_raster(
        dataset,
        fuel_raster
    )

    statistics, total_pixels = calculate_statistics(
        fuel_raster,
        valid_mask,
        fuel_classes
    )

    display_results(
        statistics,
        total_pixels
    )

    export_statistics(statistics)

    dataset = None

    print("\nFuel classification completed successfully.")


if __name__ == "__main__":
    main()
