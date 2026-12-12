
#!/usr/bin/env python3

"""
Wildfire HPC Project
Land-cover classification analysis using ESA WorldCover 2021.

Author: Taqiuddin Syed for CDAC HPC Project
Study Area: Nainital, Uttarakhand
"""

# from osgeo import gdal
from osgeo import gdal
gdal.UseExceptions()
import numpy as np
import csv
from pathlib import Path


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RASTER_PATH = (
    PROJECT_ROOT
    / "data/processed/landcover/nainital_landcover_2021.tif"
)

OUTPUT_DIR = PROJECT_ROOT / "results"

OUTPUT_CSV = OUTPUT_DIR / "landcover_statistics.csv"


# --------------------------------------------------
# 2. WORLDCOVER CLASS DEFINITIONS
# --------------------------------------------------

LANDCOVER_CLASSES = {
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen"
}


# --------------------------------------------------
# 3. READ RASTER
# --------------------------------------------------

def read_raster():

    print("\nOpening WorldCover raster...")

    if not RASTER_PATH.exists():
        raise FileNotFoundError(
            f"Raster not found: {RASTER_PATH}"
        )

    dataset = gdal.Open(str(RASTER_PATH), gdal.GA_ReadOnly)

    if dataset is None:
        raise RuntimeError("Unable to open raster.")

    band = dataset.GetRasterBand(1)

    raster = band.ReadAsArray()

    nodata = band.GetNoDataValue()

    print("Raster successfully loaded.")

    print(f"Dimensions: {dataset.RasterXSize} x "
          f"{dataset.RasterYSize}")

    print(f"NoData value: {nodata}")

    return dataset, raster, nodata


# --------------------------------------------------
# 4. CALCULATE LAND-COVER STATISTICS
# --------------------------------------------------

def calculate_statistics(raster, nodata):

    print("\nCalculating land-cover statistics...")

    if nodata is None:
        valid_pixels = raster.ravel()
    else:
        valid_pixels = raster[raster != nodata]

    total_pixels = valid_pixels.size

    if total_pixels == 0:
        raise ValueError("No valid raster pixels found.")

    unique_values, pixel_counts = np.unique(
        valid_pixels,
        return_counts=True
    )

    statistics = []

    for class_value, count in zip(
        unique_values, pixel_counts
    ):

        class_code = int(class_value)

        class_name = LANDCOVER_CLASSES.get(
            class_code,
            "Unknown class"
        )

        percentage = (
            count / total_pixels
        ) * 100

        statistics.append({
            "class_code": class_code,
            "class_name": class_name,
            "pixel_count": int(count),
            "percentage": percentage
        })

    return statistics, total_pixels


# --------------------------------------------------
# 5. EXPORT RESULTS TO CSV
# --------------------------------------------------

def export_csv(statistics):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    print("\nExporting statistics to CSV...")

    with open(
        OUTPUT_CSV,
        "w",
        newline="",
        encoding="utf-8"
    ) as csvfile:

        fieldnames = [
            "class_code",
            "class_name",
            "pixel_count",
            "percentage"
        ]

        writer = csv.DictWriter(
            csvfile,
            fieldnames=fieldnames
        )

        writer.writeheader()

        for row in statistics:

            writer.writerow({
                **row,
                "percentage": round(
                    row["percentage"], 4
                )
            })

    print(f"CSV saved: {OUTPUT_CSV}")


# --------------------------------------------------
# 6. DISPLAY RESULTS
# --------------------------------------------------

def display_results(statistics, total_pixels):

    print("\n" + "=" * 65)

    print("       NAINITAL LAND-COVER ANALYSIS")

    print("=" * 65)

    print(f"Total valid pixels: {total_pixels:,}")

    print("-" * 65)

    print(
        f"{'CLASS':<28}"
        f"{'PIXELS':>18}"
        f"{'PERCENTAGE':>15}"
    )

    print("-" * 65)

    for row in statistics:

        print(
            f"{row['class_name']:<28}"
            f"{row['pixel_count']:>18,}"
            f"{row['percentage']:>14.2f}%"
        )

    print("-" * 65)

    print(
        f"{'TOTAL':<28}"
        f"{total_pixels:>18,}"
        f"{sum(r['percentage'] for r in statistics):>14.2f}%"
    )

    print("=" * 65)


# --------------------------------------------------
# 7. MAIN FUNCTION
# --------------------------------------------------

def main():

    dataset, raster, nodata = read_raster()

    statistics, total_pixels = calculate_statistics(
        raster, nodata
    )

    display_results(statistics, total_pixels)

    export_csv(statistics)

    dataset = None

    print("\nAnalysis completed successfully.")


if __name__ == "__main__":

    main()
