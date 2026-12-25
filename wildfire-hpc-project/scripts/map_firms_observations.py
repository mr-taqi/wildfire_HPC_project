"""Map historical FIRMS observations onto the simulation grid."""

import csv
import io
import math
import zipfile

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from osgeo import gdal, osr


gdal.UseExceptions()
osr.UseExceptions()

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data/raw/firms"

OUTPUT = (
    ROOT / "data/processed/firms"
    / "nainital_mapped_observations.csv"
)

MASK_PATH = (
    ROOT / "data/processed/simulation"
    / "nainital_simulation_domain_mask.tif"
)

FUEL_PATH = (
    ROOT / "data/processed/fuel"
    / "nainital_fuel_classes_aligned_utm44n.tif"
)

PRODUCTS = {
    "J1V-C2": "N20",
    "J2V-C2": "N21",
    "SV-C2": "SNPP",
}

START_DATE = "2024-04-20"
END_DATE = "2024-05-05"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def make_srs(epsg):
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(epsg)
    srs.SetAxisMappingStrategy(
        osr.OAMS_TRADITIONAL_GIS_ORDER
    )
    return srs


def map_pixel(inverse, x, y, width, height):
    col_float, row_float = gdal.ApplyGeoTransform(
        inverse, x, y
    )

    require(
        math.isfinite(col_float)
        and math.isfinite(row_float),
        "Non-finite pixel coordinates",
    )

    col = math.floor(col_float)
    row = math.floor(row_float)

    if not (0 <= col < width and 0 <= row < height):
        return None

    return row, col


def test_mapping(gt, inverse, width, height):
    cases = [
        (0, 0),
        (0, width - 1),
        (height - 1, 0),
        (height - 1, width - 1),
        (height // 2, width // 2),
        (100, 200),
    ]

    count = 0

    for row, col in cases:
        x, y = gdal.ApplyGeoTransform(
            gt, col + 0.5, row + 0.5
        )

        actual = map_pixel(
            inverse, x, y, width, height
        )

        require(
            actual == (row, col),
            f"Cell-centre mapping failed: {row}, {col}",
        )
        count += 1

    outside_cases = [
        (-0.5, 0.5),
        (width + 0.5, 0.5),
        (0.5, -0.5),
        (0.5, height + 0.5),
    ]

    for col, row in outside_cases:
        x, y = gdal.ApplyGeoTransform(gt, col, row)

        require(
            map_pixel(
                inverse, x, y, width, height
            ) is None,
            "Out-of-grid point incorrectly accepted",
        )
        count += 1

    print("Raster mapping tests:", count, "PASS")


def main():

    print("========== LOAD REFERENCE RASTERS ==========")

    mask_ds = gdal.Open(str(MASK_PATH), gdal.GA_ReadOnly)
    fuel_ds = gdal.Open(str(FUEL_PATH), gdal.GA_ReadOnly)

    require(
        mask_ds is not None and fuel_ds is not None,
        "Required rasters could not be opened",
    )

    width = mask_ds.RasterXSize
    height = mask_ds.RasterYSize

    require(
        (width, height) == (3782, 2456),
        "Unexpected simulation grid dimensions",
    )

    require(
        (fuel_ds.RasterXSize, fuel_ds.RasterYSize)
        == (width, height),
        "Mask and fuel dimensions differ",
    )

    gt = mask_ds.GetGeoTransform()

    require(
        np.allclose(
            gt,
            fuel_ds.GetGeoTransform(),
            rtol=0,
            atol=1e-8,
        ),
        "Mask and fuel geotransforms differ",
    )

    wgs84 = make_srs(4326)
    utm = make_srs(32644)

    for name, ds in [
        ("mask", mask_ds),
        ("fuel", fuel_ds),
    ]:
        srs = ds.GetSpatialRef()

        require(
            srs is not None,
            f"{name} raster has no CRS",
        )

        srs.SetAxisMappingStrategy(
            osr.OAMS_TRADITIONAL_GIS_ORDER
        )

        require(
            bool(srs.IsSame(utm)),
            f"{name} raster is not EPSG:32644",
        )

    inverse = gdal.InvGeoTransform(gt)

    require(
        inverse is not None,
        "Raster geotransform cannot be inverted",
    )

    mask = mask_ds.GetRasterBand(1).ReadAsArray()
    fuel = fuel_ds.GetRasterBand(1).ReadAsArray()

    require(
        mask.shape == fuel.shape == (height, width),
        "Unexpected array dimensions",
    )

    require(
        set(np.unique(mask).tolist()) <= {0, 1},
        "Invalid simulation mask values",
    )

    require(
        set(np.unique(fuel[mask == 1]).tolist())
        <= set(range(1, 9)),
        "Invalid fuel class inside simulation domain",
    )

    print("Grid:", width, "x", height)
    print("Total cells:", width * height)
    print("Valid domain cells:", np.count_nonzero(mask))
    print("Raster alignment: PASS")
    print("CRS validation: PASS")

    test_mapping(gt, inverse, width, height)

    transform = osr.CoordinateTransformation(
        wgs84, utm
    )

    reverse = osr.CoordinateTransformation(
        utm, wgs84
    )

    print("\n========== COORDINATE ROUND-TRIP TEST ==========")

    test_lon = 79.97495
    test_lat = 29.54465

    east, north, _ = transform.TransformPoint(
        test_lon, test_lat
    )

    lon2, lat2, _ = reverse.TransformPoint(
        east, north
    )

    require(
        abs(lon2 - test_lon) < 1e-8
        and abs(lat2 - test_lat) < 1e-8,
        "Coordinate round-trip failed",
    )

    require(
        100000 < east < 900000
        and 3000000 < north < 3500000,
        "Unexpected UTM coordinates",
    )

    print("Longitude:", test_lon)
    print("Latitude:", test_lat)
    print("Easting:", east)
    print("Northing:", north)
    print("Round-trip: PASS")

    print("\n========== MAP FIRMS OBSERVATIONS ==========")

    records = []
    counts = Counter()
    types = Counter()
    confidence = Counter()
    fuel_counts = Counter()

    daily = defaultdict(Counter)
    hourly = defaultdict(Counter)

    seen_products = set()
    seen_keys = set()
    candidate_cells = set()

    archives = sorted(RAW.glob("*.zip"))

    require(
        len(archives) == 3,
        "Expected exactly three FIRMS archives",
    )

    for path in archives:

        matches = [
            sat for code, sat in PRODUCTS.items()
            if code in path.name
        ]

        require(
            len(matches) == 1,
            f"Unexpected archive name: {path.name}",
        )

        satellite = matches[0]

        require(
            satellite not in seen_products,
            f"Duplicate satellite archive: {satellite}",
        )

        seen_products.add(satellite)

        with zipfile.ZipFile(path) as archive:

            members = [
                name for name in archive.namelist()
                if name.lower().endswith(".csv")
            ]

            require(
                len(members) == 1,
                "Expected one CSV per archive",
            )

            with archive.open(members[0]) as raw:
                with io.TextIOWrapper(
                    raw,
                    encoding="utf-8-sig",
                    newline="",
                ) as text:

                    reader = csv.DictReader(text)

                    for line, obs in enumerate(reader, 2):

                        counts["raw"] += 1

                        lat = float(obs["latitude"])
                        lon = float(obs["longitude"])
                        frp = float(obs["frp"])

                        timestamp = datetime.strptime(
                            obs["acq_date"] + " "
                            + obs["acq_time"].zfill(4),
                            "%Y-%m-%d %H%M",
                        ).replace(tzinfo=timezone.utc)

                        require(
                            all(
                                math.isfinite(v)
                                for v in (lat, lon, frp)
                            ),
                            "Non-finite observation",
                        )

                        require(
                            28.90 <= lat <= 29.70
                            and 78.80 <= lon <= 80.05,
                            "Observation outside request",
                        )

                        require(frp >= 0, "Negative FRP")

                        require(
                            START_DATE
                            <= obs["acq_date"]
                            <= END_DATE,
                            "Observation outside date range",
                        )

                        require(
                            obs["satellite"] == satellite,
                            "Satellite identifier mismatch",
                        )

                        conf = obs["confidence"].lower()
                        fire_type = obs["type"]

                        require(
                            conf in {"l", "n", "h"},
                            "Unexpected confidence category",
                        )

                        require(
                            fire_type in {"0", "1", "2", "3"},
                            "Unexpected fire type",
                        )

                        key = (
                            satellite, timestamp, lat, lon
                        )

                        require(
                            key not in seen_keys,
                            "Repeated observation key",
                        )

                        seen_keys.add(key)

                        types[fire_type] += 1
                        confidence[conf] += 1

                        day = timestamp.strftime("%Y-%m-%d")
                        hour = timestamp.strftime(
                            "%Y-%m-%d %H:00"
                        )

                        daily[day]["raw"] += 1

                        x, y, _ = transform.TransformPoint(
                            lon, lat
                        )

                        cell = map_pixel(
                            inverse, x, y, width, height
                        )

                        row = col = domain = fuel_class = ""

                        if cell is not None:
                            row, col = cell
                            domain = int(mask[row, col])
                            fuel_class = int(fuel[row, col])

                        if conf == "l":
                            status = "low_confidence"

                        elif fire_type != "0":
                            status = "non_vegetation"

                        elif cell is None:
                            status = "outside_grid"

                        elif domain != 1:
                            status = "excluded_domain"

                        else:
                            status = "domain_candidate"

                            fuel_counts[fuel_class] += 1
                            daily[day]["candidate"] += 1
                            hourly[hour]["candidate"] += 1

                            candidate_cells.add((row, col))

                        counts[status] += 1

                        records.append({
                            "source_archive": path.name,
                            "source_csv_line": line,
                            "satellite": satellite,
                            "timestamp_utc": (
                                timestamp.isoformat()
                            ),
                            "latitude": lat,
                            "longitude": lon,
                            "easting": f"{x:.6f}",
                            "northing": f"{y:.6f}",
                            "row": row,
                            "col": col,
                            "confidence": conf,
                            "type": fire_type,
                            "frp_mw": frp,
                            "daynight": obs["daynight"],
                            "scan_km": obs["scan"],
                            "track_km": obs["track"],
                            "version": obs["version"],
                            "domain": domain,
                            "fuel_class": fuel_class,
                            "status": status,
                        })

    require(
        seen_products == set(PRODUCTS.values()),
        "Missing satellite product",
    )

    require(
        counts["raw"] == len(records) == 10803,
        "Observation count differs from inspection",
    )

    require(
        sum(
            value for key, value in counts.items()
            if key != "raw"
        ) == len(records),
        "Filtering accounting mismatch",
    )

    require(
        sum(d["raw"] for d in daily.values())
        == len(records),
        "Daily observation accounting mismatch",
    )

    print("\n========== FILTERING SUMMARY ==========")

    for key, value in sorted(counts.items()):
        print(f"{key:25s}: {value}")

    print("Confidence distribution:", confidence)
    print("Fire type distribution:", types)

    print(
        "Unique candidate cells across all dates:",
        len(candidate_cells),
    )

    print("\n========== CANDIDATES BY FUEL CLASS ==========")

    for fuel_class, count in sorted(fuel_counts.items()):
        print(f"Fuel {fuel_class}: {count}")

    print("\n========== DAILY DOMAIN CANDIDATES ==========")

    print(f"{'Date':14s}{'Raw':>10s}{'Candidate':>12s}")

    for date, values in sorted(daily.items()):
        print(
            f"{date:14s}"
            f"{values['raw']:10d}"
            f"{values['candidate']:12d}"
        )

    print("\n========== APRIL 25-28 CANDIDATE HOURS ==========")

    for hour, values in sorted(hourly.items()):
        if "2024-04-25" <= hour[:10] <= "2024-04-28":
            print(hour, values["candidate"])

    require(
        counts["domain_candidate"] > 0,
        "No eligible domain candidates found",
    )

    records.sort(
        key=lambda r: (
            r["timestamp_utc"],
            r["satellite"],
            r["latitude"],
            r["longitude"],
        )
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    temporary = OUTPUT.with_suffix(".csv.tmp")

    with temporary.open(
        "w", encoding="utf-8", newline=""
    ) as file:

        writer = csv.DictWriter(
            file, fieldnames=list(records[0])
        )

        writer.writeheader()
        writer.writerows(records)

    temporary.replace(OUTPUT)

    print("\n========== OUTPUT ==========")
    print("File:", OUTPUT.relative_to(ROOT))
    print("Records:", len(records))
    print("Accounting verification: PASS")
    print("FIRMS mapping completed successfully.")

    print(
        "NOTE: Domain candidates are not yet "
        "confirmed ignition cells."
    )


if __name__ == "__main__":
    main()
