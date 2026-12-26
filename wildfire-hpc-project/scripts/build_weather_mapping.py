"""Build and validate the Nainital ERA5 spatial mapping."""

import csv
import hashlib
import json

from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from osgeo import gdal, osr

from weather_interpolation import (
    spatial_mapping,
    bilinear,
    temporal_bracket,
    interpolate_time,
    rotate_wind,
)

from preprocess_era5 import derive_weather


gdal.UseExceptions()
osr.UseExceptions()

ROOT = Path(__file__).resolve().parents[1]

WEATHER = ROOT / "data/processed/era5"

NPZ = WEATHER / "nainital_era5_hourly.npz"

CSV = WEATHER / "nainital_era5_hourly.csv"

MANIFEST = WEATHER / "era5_preprocessing_manifest.json"

DOMAIN = (
    ROOT / "data/processed/simulation"
    / "nainital_simulation_domain_mask.tif"
)

IGNITIONS = (
    ROOT / "data/processed/firms"
    / "nainital_initial_ignitions.csv"
)

OUTPUT = WEATHER / "interpolation"

ROWS = 2456
COLS = 3782
VALID_CELLS = 4775972

BATCH_SIZE = 100000

VARIABLES = ("u10", "v10", "t2m", "d2m")


def require(condition, message):

    if not condition:
        raise RuntimeError(message)

    print("PASS:", message)


def sha256(path):

    digest = hashlib.sha256()

    with path.open("rb") as file:

        for block in iter(
            lambda: file.read(1048576), b""
        ):
            digest.update(block)

    return digest.hexdigest()


def utc(timestamp):

    return datetime.fromtimestamp(
        int(timestamp),
        tz=timezone.utc
    ).isoformat()


def transform(transformer, x, y):

    points = np.column_stack((x, y))

    result = np.asarray(
        transformer.TransformPoints(
            points.tolist()
        ),
        dtype=np.float64
    )

    if (
        result.ndim != 2
        or result.shape[0] != len(points)
        or result.shape[1] < 2
        or not np.all(
            np.isfinite(result[:, :2])
        )
    ):

        raise RuntimeError(
            "Coordinate transformation failed"
        )

    return result[:, 0], result[:, 1]


def wind_basis(forward, lon, lat):

    # Central finite difference of projected true north.
    # Delta is expressed in geographical degrees.

    delta = 0.0001

    x0, y0 = transform(
        forward, lon, lat - delta
    )

    x1, y1 = transform(
        forward, lon, lat + delta
    )

    dx = x1 - x0
    dy = y1 - y0

    length = np.hypot(dx, dy)

    if not np.all(
        np.isfinite(length) & (length > 0)
    ):

        raise RuntimeError(
            "Invalid geographical north vector"
        )

    sine = dx / length
    cosine = dy / length

    return cosine, sine


def reference_sample(field, latitude, longitude,
                     lat, lon):
    """Independent separable interpolation reference."""

    # Interpolate independently across every longitude
    # row, then interpolate along ascending latitude.

    along_lon = np.array([
        np.interp(lon, longitude, row)
        for row in field
    ])

    return np.interp(
        lat,
        latitude[::-1],
        along_lon[::-1]
    )


def print_stats(name, values):

    print(f"\n{name}")

    print("Minimum:", float(np.min(values)))
    print("Maximum:", float(np.max(values)))
    print("Mean:", float(np.mean(values)))


def main():

    require(
        not OUTPUT.exists(),
        "New interpolation output directory available"
    )

    manifest = json.loads(
        MANIFEST.read_text()
    )

    print("\n========== VERIFY WEATHER INPUTS ==========")

    for path in (CSV, NPZ):

        require(
            sha256(path) ==
            manifest["generated_files_sha256"][
                path.name
            ],
            f"Input checksum: {path.name}"
        )

    with np.load(
        NPZ, allow_pickle=False
    ) as archive:

        times = archive["valid_time"]
        latitude = archive["latitude"]
        longitude = archive["longitude"]

        weather = {
            name: archive[name]
            for name in VARIABLES
        }

    require(
        times.shape == (384,)
        and np.all(np.diff(times) == 3600),
        "Complete hourly time axis"
    )

    require(
        np.array_equal(
            latitude,
            [30, 29.75, 29.5, 29.25, 29, 28.75]
        ),
        "Expected latitude coordinates"
    )

    require(
        np.array_equal(
            longitude,
            [78.5, 78.75, 79, 79.25,
             79.5, 79.75, 80, 80.25]
        ),
        "Expected longitude coordinates"
    )

    for name, values in weather.items():

        require(
            values.shape == (384, 6, 8)
            and np.all(np.isfinite(values)),
            f"Validated numerical weather array: {name}"
        )

    print("\n========== LOAD SIMULATION DOMAIN ==========")

    dataset = gdal.Open(
        str(DOMAIN),
        gdal.GA_ReadOnly
    )

    domain = dataset.GetRasterBand(1).ReadAsArray()

    require(
        domain.shape == (ROWS, COLS),
        "Simulation domain dimensions"
    )

    require(
        set(np.unique(domain).tolist()) == {0, 1},
        "Binary domain mask"
    )

    gt = dataset.GetGeoTransform()

    require(
        gt[2] == gt[4] == 0
        and gt[1] > 0 and gt[5] < 0,
        "North-up simulation raster"
    )

    projected = dataset.GetSpatialRef()

    projected.SetAxisMappingStrategy(
        osr.OAMS_TRADITIONAL_GIS_ORDER
    )

    expected_crs = osr.SpatialReference()

    expected_crs.ImportFromEPSG(32644)

    expected_crs.SetAxisMappingStrategy(
        osr.OAMS_TRADITIONAL_GIS_ORDER
    )

    require(
        bool(projected.IsSame(expected_crs)),
        "Simulation CRS EPSG:32644"
    )

    geographic = osr.SpatialReference()

    geographic.ImportFromEPSG(4326)

    geographic.SetAxisMappingStrategy(
        osr.OAMS_TRADITIONAL_GIS_ORDER
    )

    inverse = osr.CoordinateTransformation(
        projected, geographic
    )

    forward = osr.CoordinateTransformation(
        geographic, projected
    )

    # Row-major flattened cell indices.
    # Excluded cells are not assigned weather mappings.

    cells = np.flatnonzero(
        domain.reshape(-1) == 1
    ).astype(np.uint32)

    count = len(cells)

    require(
        count == VALID_CELLS,
        "Exact valid geographical cell population"
    )

    print("Total rectangular cells:", domain.size)
    print("Valid mapped cells:", count)
    print("Excluded cells:", domain.size - count)

    # Mapping arrays: 21 bytes per valid cell.

    nw_nodes = np.empty(count, dtype=np.uint8)

    fx = np.empty(count, dtype=np.float32)
    fy = np.empty(count, dtype=np.float32)

    cosine = np.empty(count, dtype=np.float32)
    sine = np.empty(count, dtype=np.float32)

    lat_min = np.inf
    lat_max = -np.inf

    lon_min = np.inf
    lon_max = -np.inf

    roundtrip_max = 0.
    weight_error_max = 0.

    print("\n========== BUILD SPATIAL MAPPING ==========")

    for start in range(0, count, BATCH_SIZE):

        end = min(start + BATCH_SIZE, count)

        indices = cells[start:end]

        row = indices // COLS
        col = indices % COLS

        x = gt[0] + (col + .5) * gt[1]
        y = gt[3] + (row + .5) * gt[5]

        lon, lat = transform(
            inverse, x, y
        )

        lat_min = min(lat_min, float(lat.min()))
        lat_max = max(lat_max, float(lat.max()))

        lon_min = min(lon_min, float(lon.min()))
        lon_max = max(lon_max, float(lon.max()))

        nw, wx, wy = spatial_mapping(
            latitude, longitude,
            lat, lon
        )

        co, si = wind_basis(
            forward, lon, lat
        )

        nw_nodes[start:end] = nw
        fx[start:end] = wx
        fy[start:end] = wy
        cosine[start:end] = co
        sine[start:end] = si

        # Validate the stored Float32 fractions.

        stored_x = fx[start:end].astype(np.float64)
        stored_y = fy[start:end].astype(np.float64)

        weight_sum = (
            (1-stored_x)*(1-stored_y)
            + stored_x*(1-stored_y)
            + (1-stored_x)*stored_y
            + stored_x*stored_y
        )

        weight_error_max = max(
            weight_error_max,
            float(np.max(
                np.abs(weight_sum - 1.)
            ))
        )

        # Full coordinate round-trip validation.

        rx, ry = transform(
            forward, lon, lat
        )

        error = np.hypot(rx - x, ry - y)

        roundtrip_max = max(
            roundtrip_max,
            float(np.max(error))
        )

        if (
            (start // BATCH_SIZE) % 5 == 0
            or end == count
        ):

            print(
                f"Mapped {end:,}/{count:,} cells "
                f"({100*end/count:.1f}%)",
                flush=True
            )

    print("\n========== FULL MAPPING VALIDATION ==========")

    require(
        np.all(np.diff(cells.astype(np.int64)) > 0),
        "Unique and ordered simulation indices"
    )

    require(
        np.array_equal(
            cells,
            np.flatnonzero(
                domain.reshape(-1) == 1
            )
        ),
        "Every valid domain cell mapped exactly once"
    )

    require(
        np.all(nw_nodes // 8 < 5)
        and np.all(nw_nodes % 8 < 7),
        "All four neighbouring ERA5 nodes in bounds"
    )

    require(
        np.all((fx >= 0) & (fx <= 1))
        and np.all((fy >= 0) & (fy <= 1)),
        "Stored interpolation fractions valid"
    )

    require(
        weight_error_max < 1e-12,
        "All spatial weights sum to one"
    )

    require(
        roundtrip_max < 0.01,
        "Coordinate round-trip error below one centimetre"
    )

    require(
        np.allclose(
            cosine.astype(np.float64)**2
            + sine.astype(np.float64)**2,
            1.,
            rtol=0,
            atol=2e-6
        ),
        "Every wind rotation basis normalized"
    )

    print("Latitude range:", lat_min, lat_max)
    print("Longitude range:", lon_min, lon_max)

    print(
        "Maximum coordinate round-trip error (m):",
        roundtrip_max
    )

    print(
        "Maximum spatial weight error:",
        weight_error_max
    )

    rotation = np.degrees(
        np.arctan2(sine, cosine)
    )

    print_stats(
        "True north rotation in grid basis (degrees)",
        rotation
    )

    del rotation

    print("\n========== REAL-DATA SPATIAL TESTS ==========")

    # Select a reproducible sample distributed across
    # the ordered valid-domain cell population.

    sample = np.unique(
        np.linspace(
            0, count - 1, 1000,
            dtype=np.int64
        )
    )

    selected_cells = cells[sample]

    sx = gt[0] + (
        selected_cells % COLS + .5
    ) * gt[1]

    sy = gt[3] + (
        selected_cells // COLS + .5
    ) * gt[5]

    slon, slat = transform(
        inverse, sx, sy
    )

    reference_index = int(
        manifest["reference_time_index"]
    )

    reference_time = int(
        times[reference_index]
    )

    require(
        utc(reference_time)
        == "2024-04-26T09:00:00+00:00",
        "Historical reference time preserved"
    )

    max_sample_error = {}

    for name in VARIABLES:

        field = weather[name][reference_index]

        actual = bilinear(
            field,
            nw_nodes[sample],
            fx[sample],
            fy[sample]
        )

        expected = np.array([
            reference_sample(
                field, latitude, longitude,
                la, lo
            )
            for la, lo in zip(slat, slon)
        ])

        error = float(np.max(
            np.abs(actual - expected)
        ))

        max_sample_error[name] = error

        require(
            error < 1e-5,
            f"{name}: 1000-cell independent spatial reference"
        )

        print("Maximum absolute error:", error)

    # Verify true east independently instead of only
    # checking that the rotation is normalized.

    delta = 0.0001

    ex0, ey0 = transform(
        forward, slon-delta, slat
    )

    ex1, ey1 = transform(
        forward, slon+delta, slat
    )

    dx = ex1 - ex0
    dy = ey1 - ey0

    norm = np.hypot(dx, dy)

    east_error = float(np.max(
        np.hypot(
            dx/norm - cosine[sample],
            dy/norm + sine[sample]
        )
    ))

    require(
        east_error < 2e-6,
        "True east independently agrees with rotation basis"
    )

    print("Maximum east-basis error:", east_error)

    print("\n========== REAL-DATA TEMPORAL TESTS ==========")

    midpoint = reference_time + 1800

    lo, hi, alpha = temporal_bracket(
        times, midpoint
    )

    require(
        lo == 153 and hi == 154
        and alpha == .5,
        "09:30 UTC uses 09:00 and 10:00 equally"
    )

    # Also verify the transition across both files.

    april_end = int(times[263])

    lo, hi, alpha = temporal_bracket(
        times, april_end + 1800
    )

    require(
        lo == 263 and hi == 264
        and alpha == .5,
        "Temporal interpolation across April-May boundary"
    )

    temporal_errors = {}

    for name in VARIABLES:

        exact = interpolate_time(
            weather[name], times, reference_time
        )

        require(
            np.array_equal(
                exact,
                weather[name][reference_index]
            ),
            f"{name}: exact hourly reproduction"
        )

        actual = interpolate_time(
            weather[name], times, midpoint
        )

        expected = (
            weather[name][153].astype(np.float64)
            + weather[name][154].astype(np.float64)
        ) / 2

        require(
            np.allclose(
                actual, expected,
                rtol=0,
                atol=1e-12
            ),
            f"{name}: actual midpoint interpolation"
        )

        # Compare time-first against space-first.

        first = bilinear(
            actual,
            nw_nodes[sample],
            fx[sample],
            fy[sample]
        )

        second = .5 * (
            bilinear(
                weather[name][153],
                nw_nodes[sample],
                fx[sample], fy[sample]
            )
            + bilinear(
                weather[name][154],
                nw_nodes[sample],
                fx[sample], fy[sample]
            )
        )

        error = float(
            np.max(np.abs(first-second))
        )

        temporal_errors[name] = error

        require(
            error < 1e-10,
            f"{name}: spatial-temporal order equivalence"
        )

    print("\n========== HISTORICAL IGNITION WEATHER ==========")

    with IGNITIONS.open(newline="") as file:

        ignition_records = list(
            csv.DictReader(file)
        )

    require(
        len(ignition_records) == 157,
        "157 historical ignition cells available"
    )

    ir = np.array([
        int(record["row"])
        for record in ignition_records
    ], dtype=np.int64)

    ic = np.array([
        int(record["col"])
        for record in ignition_records
    ], dtype=np.int64)

    require(
        np.all((ir >= 0) & (ir < ROWS))
        and np.all((ic >= 0) & (ic < COLS)),
        "All historical ignition indices valid"
    )

    ignition_ids = ir * COLS + ic

    require(
        len(np.unique(ignition_ids)) == 157,
        "Historical ignition indices unique"
    )

    positions = np.searchsorted(
        cells, ignition_ids
    )

    require(
        np.all(positions < count),
        "Historical ignition mapping positions valid"
    )

    require(
        np.array_equal(
            cells[positions],
            ignition_ids
        ),
        "Every ignition has a valid weather mapping"
    )

    ix = gt[0] + (ic + .5) * gt[1]
    iy = gt[3] + (ir + .5) * gt[5]

    ilon, ilat = transform(
        inverse, ix, iy
    )

    ignition_weather = {}

    for name in VARIABLES:

        field = weather[name][reference_index]

        actual = bilinear(
            field,
            nw_nodes[positions],
            fx[positions],
            fy[positions]
        )

        expected = np.array([
            reference_sample(
                field,
                latitude, longitude,
                la, lo
            )
            for la, lo in zip(ilat, ilon)
        ])

        require(
            np.max(np.abs(
                actual - expected
            )) < 1e-5,
            f"{name}: all 157 ignitions match reference"
        )

        ignition_weather[name] = actual

    u = ignition_weather["u10"]
    v = ignition_weather["v10"]

    east, north = rotate_wind(
        u, v,
        cosine[positions],
        sine[positions]
    )

    require(
        np.allclose(
            np.hypot(u, v),
            np.hypot(east, north),
            rtol=1e-6,
            atol=1e-7
        ),
        "Wind magnitude preserved at all ignitions"
    )

    derived = derive_weather(
        u, v,
        ignition_weather["t2m"],
        ignition_weather["d2m"]
    )

    print_stats(
        "Ignition wind speed (m/s)",
        derived["wind_speed_ms"]
    )

    print_stats(
        "Ignition temperature (C)",
        derived["temperature_c"]
    )

    print_stats(
        "Ignition relative humidity (%)",
        derived["relative_humidity_pct"]
    )

    print_stats(
        "Ignition projected eastward wind (m/s)",
        east
    )

    print_stats(
        "Ignition projected northward wind (m/s)",
        north
    )

    print("\n========== FULL DOMAIN WEATHER VALIDATION ==========")

    # Evaluate both an exact hour and an interpolated
    # half-hour across every valid domain cell.
    # No expanded weather rasters are retained.

    snapshot_statistics = {}

    for timestamp in (reference_time, midpoint):

        print("\nTimestamp:", utc(timestamp))

        fields = {
            name: interpolate_time(
                values, times, timestamp
            )
            for name, values in weather.items()
        }

        totals = {}
        minima = {}
        maxima = {}

        max_speed_error = 0.

        for start in range(0, count, BATCH_SIZE):

            end = min(start + BATCH_SIZE, count)

            sl = slice(start, end)

            local = {
                name: bilinear(
                    field,
                    nw_nodes[sl],
                    fx[sl], fy[sl]
                )
                for name, field in fields.items()
            }

            derived_local = derive_weather(
                local["u10"],
                local["v10"],
                local["t2m"],
                local["d2m"]
            )

            ge, gn = rotate_wind(
                local["u10"],
                local["v10"],
                cosine[sl], sine[sl]
            )

            speed = derived_local["wind_speed_ms"]

            speed_error = np.abs(
                np.hypot(ge, gn) - speed
            )

            max_speed_error = max(
                max_speed_error,
                float(speed_error.max())
            )

            humidity = derived_local[
                "relative_humidity_pct"
            ]

            if not np.all(
                (humidity >= 0)
                & (humidity <= 100)
            ):

                raise RuntimeError(
                    "Unexpected interpolated humidity"
                )

            quantities = {
                **local,
                "wind_east_grid_ms": ge,
                "wind_north_grid_ms": gn,
                "wind_speed_ms": speed,
                "temperature_c":
                    derived_local["temperature_c"],
                "relative_humidity_pct": humidity,
            }

            for name, values in quantities.items():

                if not np.all(np.isfinite(values)):

                    raise RuntimeError(
                        f"Invalid interpolated values: {name}"
                    )

                totals[name] = (
                    totals.get(name, 0.)
                    + float(values.sum())
                )

                minima[name] = min(
                    minima.get(name, np.inf),
                    float(values.min())
                )

                maxima[name] = max(
                    maxima.get(name, -np.inf),
                    float(values.max())
                )

        require(
            max_speed_error < 2e-6,
            "Full-domain wind speed preserved"
        )

        statistics = {
            name: {
                "min": minima[name],
                "max": maxima[name],
                "mean": totals[name] / count
            }
            for name in totals
        }

        snapshot_statistics[
            utc(timestamp)
        ] = statistics

        for name in statistics:

            print(
                name,
                "| Min:", statistics[name]["min"],
                "| Max:", statistics[name]["max"],
                "| Mean:", statistics[name]["mean"]
            )

        print(
            "Maximum wind magnitude error:",
            max_speed_error
        )

    print("\n========== SAVE COMPACT MAPPING ==========")

    OUTPUT.mkdir(
        parents=True,
        exist_ok=False
    )

    mapping_path = OUTPUT / "nainital_weather_mapping.npz"

    arrays = {
        "cell_index": cells,
        "nw_index": nw_nodes,
        "fx": fx,
        "fy": fy,
        "rotation_cos": cosine,
        "rotation_sin": sine,
    }

    np.savez_compressed(
        mapping_path,
        **arrays
    )

    with np.load(
        mapping_path,
        allow_pickle=False
    ) as archive:

        require(
            set(archive.files) == set(arrays),
            "Mapping archive contains six expected arrays"
        )

        for name, expected in arrays.items():

            require(
                archive[name].dtype == expected.dtype
                and np.array_equal(
                    archive[name], expected
                ),
                f"Mapping read-back: {name}"
            )

    ignition_path = OUTPUT / "ignition_weather_reference.csv"

    with ignition_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.writer(
            file, lineterminator="\n"
        )

        writer.writerow([
            "row", "col",
            "latitude_deg", "longitude_deg",
            "timestamp_utc",
            "u10_ms", "v10_ms",
            "wind_east_grid_ms",
            "wind_north_grid_ms",
            "wind_speed_ms",
            "temperature_c",
            "relative_humidity_pct"
        ])

        for i in range(len(ir)):

            writer.writerow([
                int(ir[i]),
                int(ic[i]),
                float(ilat[i]),
                float(ilon[i]),
                utc(reference_time),
                float(u[i]),
                float(v[i]),
                float(east[i]),
                float(north[i]),
                float(derived["wind_speed_ms"][i]),
                float(derived["temperature_c"][i]),
                float(derived["relative_humidity_pct"][i])
            ])

    raw_bytes = sum(
        array.nbytes for array in arrays.values()
    )

    result_manifest = {
        "simulation_crs": "EPSG:32644",
        "weather_crs": "EPSG:4326",
        "grid_rows": ROWS,
        "grid_cols": COLS,
        "weather_grid_shape": [6, 8],
        "valid_mapped_cells": count,
        "excluded_cells": int(domain.size-count),
        "geotransform": list(gt),
        "spatial_method": "bilinear",
        "temporal_method": "linear",
        "fraction_x_convention": "west to east",
        "fraction_y_convention": "north to south",
        "node_index_convention":
            "row-major northwestern ERA5 node",
        "wind_basis_convention":
            "true north projected as (sin,cos)",
        "outside_coverage_policy": "reject",
        "mapping_storage_bytes": raw_bytes,
        "mapping_compressed_bytes":
            mapping_path.stat().st_size,
        "reference_time_utc": utc(reference_time),
        "coordinate_roundtrip_max_error_m":
            roundtrip_max,
        "maximum_weight_error": weight_error_max,
        "independent_spatial_errors":
            max_sample_error,
        "independent_east_basis_error":
            east_error,
        "space_time_order_errors":
            temporal_errors,
        "snapshot_statistics":
            snapshot_statistics,
        "historical_ignition_samples": 157,
        "source_sha256": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in (
                NPZ, CSV, MANIFEST, DOMAIN, IGNITIONS
            )
        },
        "generated_sha256": {
            mapping_path.name: sha256(mapping_path),
            ignition_path.name: sha256(ignition_path)
        },
        "physical_timestep_minutes": None
    }

    result_path = OUTPUT / "weather_mapping_manifest.json"

    result_path.write_text(
        json.dumps(
            result_manifest,
            indent=2,
            allow_nan=False
        ) + "\n",
        encoding="utf-8"
    )

    print("\n========== FINAL MAPPING SUMMARY ==========")

    print("Valid simulation cells:", count)
    print("Weather grid nodes:", 48)
    print("Historical hourly fields:", len(times))

    print("Bytes per mapped cell:", raw_bytes/count)

    print(
        "Uncompressed mapping (MB):",
        raw_bytes/1e6
    )

    print(
        "Compressed mapping (MB):",
        mapping_path.stat().st_size/1e6
    )

    print("Historical ignition samples:", len(ir))

    for path in (
        mapping_path,
        ignition_path,
        result_path
    ):

        print("\nGenerated:", path.relative_to(ROOT))
        print("SHA256:", sha256(path))

    print("\nALL WEATHER MAPPING VALIDATIONS PASSED")


if __name__ == "__main__":
    main()
