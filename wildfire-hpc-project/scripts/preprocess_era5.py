"""Validate and preprocess historical ERA5 weather data."""

import csv
import hashlib
import json

from pathlib import Path
from datetime import datetime, timezone

import numpy as np

from osgeo import gdal


gdal.UseExceptions()

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data/raw/era5"

OUTPUT = ROOT / "data/processed/era5"

VARIABLES = ("u10", "v10", "t2m", "d2m")

LATITUDE = np.array([
    30.0, 29.75, 29.5,
    29.25, 29.0, 28.75
])

LONGITUDE = np.array([
    78.5, 78.75, 79.0, 79.25,
    79.5, 79.75, 80.0, 80.25
])

APRIL_HASH = (
    "ce0d698f5ffe2714a247e8e7f60141ec3"
    "fde666daca076d811dd294d7e47d176"
)


def require(condition, message):

    if not condition:
        raise RuntimeError(message)

    print("PASS:", message)


def epoch(year, month, day, hour=0):

    return int(datetime(
        year, month, day, hour,
        tzinfo=timezone.utc
    ).timestamp())


def utc(value):

    return datetime.fromtimestamp(
        int(value),
        tz=timezone.utc
    ).isoformat()


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def expected_times(start, end):

    return np.arange(
        start, end, 3600,
        dtype=np.int64
    )


APRIL_TIMES = expected_times(
    epoch(2024, 4, 20),
    epoch(2024, 5, 1),
)

MAY_TIMES = expected_times(
    epoch(2024, 5, 1),
    epoch(2024, 5, 6),
)

ALL_TIMES = expected_times(
    epoch(2024, 4, 20),
    epoch(2024, 5, 6),
)


def read_weather_file(path):

    print("\n" + "=" * 65)
    print("FILE:", path.name)
    print("Size (bytes):", path.stat().st_size)

    digest = sha256(path)

    print("SHA256:", digest)

    dataset = gdal.OpenEx(
        str(path),
        gdal.OF_MULTIDIM_RASTER
        | gdal.OF_READONLY
    )

    require(
        dataset is not None,
        "Multidimensional dataset opened"
    )

    require(
        dataset.GetDriver().ShortName == "netCDF",
        "NetCDF driver confirmed"
    )

    group = dataset.GetRootGroup()

    names = set(group.GetMDArrayNames())

    required = {
        "valid_time",
        "latitude",
        "longitude",
        *VARIABLES,
    }

    require(
        required.issubset(names),
        "All required variables present"
    )

    print("Available variables:", sorted(names))

    if "expver" in names:

        print(
            "expver metadata preserved in raw file;"
            " string-array reading skipped"
        )

    time_array = group.OpenMDArray(
        "valid_time"
    )

    require(
        time_array.GetUnit()
        == "seconds since 1970-01-01",
        "Expected time coordinate units"
    )

    times = time_array.ReadAsArray()

    if np.array_equal(times, APRIL_TIMES):

        period = "April"

        require(
            digest == APRIL_HASH,
            "Previously recorded April checksum preserved"
        )

    elif np.array_equal(times, MAY_TIMES):

        period = "May"

    else:

        raise RuntimeError(
            "Unexpected or incomplete monthly timestamps"
        )

    require(
        np.all(np.diff(times) == 3600),
        f"{period}: uninterrupted hourly sequence"
    )

    print("Period:", period)
    print("First timestamp:", utc(times[0]))
    print("Last timestamp:", utc(times[-1]))
    print("Hourly timestamps:", len(times))

    lat = group.OpenMDArray(
        "latitude"
    ).ReadAsArray()

    lon = group.OpenMDArray(
        "longitude"
    ).ReadAsArray()

    require(
        np.array_equal(lat, LATITUDE),
        f"{period}: latitude coordinates correct"
    )

    require(
        np.array_equal(lon, LONGITUDE),
        f"{period}: longitude coordinates correct"
    )

    weather = {}

    variable_metadata = {}

    for name in VARIABLES:

        array = group.OpenMDArray(name)

        dimensions = [
            dim.GetName()
            for dim in array.GetDimensions()
        ]

        print("\nVariable:", name)

        require(
            dimensions == [
                "valid_time",
                "latitude",
                "longitude"
            ],
            f"{name}: dimension ordering correct"
        )

        unit = array.GetUnit().strip()

        accepted_units = (
            {"m s**-1", "m s-1", "m/s", "m s^-1"}
            if name in {"u10", "v10"}
            else {"K", "kelvin"}
        )

        require(
            unit in accepted_units,
            f"{name}: physical units correct"
        )

        raw = array.ReadAsArray()

        require(
            raw is not None,
            f"{name}: numerical array read"
        )

        require(
            raw.shape == (len(times), 6, 8),
            f"{name}: array shape correct"
        )

        nodata = array.GetNoDataValueAsDouble()

        scale = array.GetScale()

        offset = array.GetOffset()

        invalid = ~np.isfinite(raw)

        if nodata is not None:

            if np.isnan(nodata):

                invalid |= np.isnan(raw)

            else:

                invalid |= raw == nodata

        require(
            not np.any(invalid),
            f"{name}: no missing or invalid values"
        )

        values = raw.astype(np.float64)

        if scale is not None:

            values *= scale

        if offset is not None:

            values += offset

        require(
            np.all(np.isfinite(values)),
            f"{name}: decoded values finite"
        )

        weather[name] = values

        variable_metadata[name] = {
            "unit": unit,
            "dimensions": dimensions,
            "storage_dtype": str(raw.dtype),
            "scale": scale,
            "offset": offset,
        }

        print("Shape:", values.shape)
        print("Unit:", unit)
        print("Minimum:", float(values.min()))
        print("Maximum:", float(values.max()))
        print("Mean:", float(values.mean()))

    return {
        "period": period,
        "times": times,
        "weather": weather,
        "source": {
            "filename": path.name,
            "bytes": path.stat().st_size,
            "sha256": digest,
            "period": period,
            "hours": len(times),
            "start_utc": utc(times[0]),
            "end_utc": utc(times[-1]),
            "variable_metadata": variable_metadata,
        },
    }


def derive_weather(u, v, temperature_k, dewpoint_k):

    temperature = temperature_k - 273.15

    dewpoint = dewpoint_k - 273.15

    speed = np.hypot(u, v)

    towards = (
        np.degrees(np.arctan2(u, v)) + 360
    ) % 360

    towards = np.where(
        speed > 0,
        towards,
        np.nan
    )

    wind_from = (towards + 180) % 360

    # Magnus approximation over liquid water.

    def saturation_pressure(temp):

        return 6.112 * np.exp(
            17.62 * temp /
            (243.12 + temp)
        )

    humidity = 100 * (
        saturation_pressure(dewpoint)
        / saturation_pressure(temperature)
    )

    return {
        "temperature_c": temperature,
        "dewpoint_c": dewpoint,
        "wind_speed_ms": speed,
        "wind_towards_deg": towards,
        "wind_from_deg": wind_from,
        "relative_humidity_pct": humidity,
    }


def self_test():

    print("\n========== CONTROLLED WEATHER TESTS ==========")

    u = np.array([1., 0., -1., 0., 3., 0.])

    v = np.array([0., 1., 0., -1., 4., 0.])

    t = np.full(6, 293.15)

    d = np.full(6, 283.15)

    derived = derive_weather(u, v, t, d)

    require(
        np.allclose(
            derived["wind_speed_ms"],
            [1, 1, 1, 1, 5, 0]
        ),
        "Wind speed calculation"
    )

    require(
        np.allclose(
            derived["wind_towards_deg"][:4],
            [90, 0, 270, 180]
        ),
        "Cardinal wind-towards directions"
    )

    require(
        np.allclose(
            derived["wind_from_deg"][:4],
            [270, 180, 90, 0]
        ),
        "Meteorological wind-from directions"
    )

    require(
        np.isnan(
            derived["wind_towards_deg"][-1]
        ),
        "Calm wind direction undefined"
    )

    require(
        np.allclose(
            derived["temperature_c"], 20
        ),
        "Kelvin-to-Celsius temperature conversion"
    )

    require(
        np.allclose(
            derived["dewpoint_c"], 10
        ),
        "Kelvin-to-Celsius dewpoint conversion"
    )

    require(
        np.all(
            (derived["relative_humidity_pct"] > 52)
            & (derived["relative_humidity_pct"] < 53)
        ),
        "Relative humidity reference calculation"
    )

    saturated = derive_weather(u, v, t, t)

    require(
        np.allclose(
            saturated["relative_humidity_pct"],
            100
        ),
        "Saturated air gives 100 percent RH"
    )

    print("ALL CONTROLLED WEATHER TESTS PASSED")


def summarize(name, values):

    finite = values[np.isfinite(values)]

    print("\n", name)

    if finite.size == 0:

        print("No finite values")
        return

    print("Minimum:", float(finite.min()))
    print("Maximum:", float(finite.max()))
    print("Mean:", float(finite.mean()))
    print("Standard deviation:", float(finite.std()))


def main():

    self_test()

    files = sorted(RAW.glob("*.nc"))

    require(
        len(files) == 2,
        "Exactly two original NetCDF files available"
    )

    datasets = [
        read_weather_file(path)
        for path in files
    ]

    require(
        {item["period"] for item in datasets}
        == {"April", "May"},
        "Both required months present"
    )

    datasets.sort(
        key=lambda item: item["times"][0]
    )

    print("\n========== MERGE MONTHLY DATASETS ==========")

    times = np.concatenate([
        item["times"]
        for item in datasets
    ])

    require(
        np.array_equal(times, ALL_TIMES),
        "All 384 hourly timestamps present in order"
    )

    require(
        np.all(np.diff(times) == 3600),
        "No missing or duplicate hours across months"
    )

    weather = {
        name: np.concatenate([
            item["weather"][name]
            for item in datasets
        ], axis=0)
        for name in VARIABLES
    }

    for name, values in weather.items():

        require(
            values.shape == (384, 6, 8),
            f"{name}: merged array shape correct"
        )

    require(
        sum(a.size for a in weather.values())
        == 73728,
        "All 73,728 original weather values accounted for"
    )

    require(
        np.all(weather["t2m"] > 0)
        and np.all(weather["d2m"] > 0),
        "Temperature values positive in Kelvin"
    )

    derived = derive_weather(
        weather["u10"],
        weather["v10"],
        weather["t2m"],
        weather["d2m"],
    )

    humidity = derived["relative_humidity_pct"]

    require(
        np.all(np.isfinite(humidity)),
        "All relative humidity values finite"
    )

    print("\n========== WEATHER QUALITY DIAGNOSTICS ==========")

    supersaturated = int(np.count_nonzero(
        humidity > 100
    ))

    dewpoint_above_temperature = int(
        np.count_nonzero(
            weather["d2m"] > weather["t2m"]
        )
    )

    calm = int(np.count_nonzero(
        derived["wind_speed_ms"] == 0
    ))

    print(
        "Dewpoint above temperature:",
        dewpoint_above_temperature
    )

    print(
        "RH above 100 percent:",
        supersaturated
    )

    print("Exactly calm wind samples:", calm)

    require(
        np.all(humidity >= 0),
        "Relative humidity nonnegative"
    )

    # Preserve calculated humidity without
    # silently clipping supersaturated values.

    for name, values in derived.items():

        if name.endswith("_deg"):

            print(
                "\n", name,
                ": directional angles;"
                " arithmetic mean intentionally omitted"
            )

        else:

            summarize(name, values)

    print("\n========== HISTORICAL REFERENCE WEATHER ==========")

    reference = epoch(2024, 4, 26, 9)

    indices = np.flatnonzero(
        times == reference
    )

    require(
        len(indices) == 1,
        "Historical reference timestamp present exactly once"
    )

    index = int(indices[0])

    require(
        index == 153,
        "Historical reference time index equals 153"
    )

    print("Timestamp:", utc(times[index]))
    print("Time index:", index)

    for name, values in {
        **weather,
        **derived,
    }.items():

        print("\n", name)

        print(np.round(values[index], 3))

        if not name.endswith("_deg"):

            summarize(
                f"Reference snapshot: {name}",
                values[index]
            )

    print("\n========== PREPARE STANDARDIZED OUTPUTS ==========")

    csv_path = OUTPUT / "nainital_era5_hourly.csv"

    npz_path = OUTPUT / "nainital_era5_hourly.npz"

    manifest_path = OUTPUT / "era5_preprocessing_manifest.json"

    for path in (
        csv_path, npz_path, manifest_path
    ):

        if path.exists():

            raise RuntimeError(
                f"Output already exists: {path}"
            )

    OUTPUT.mkdir(
        parents=True,
        exist_ok=True
    )

    fields = [
        "time_index",
        "timestamp_utc",
        "epoch_seconds",
        "latitude_index",
        "longitude_index",
        "latitude_deg",
        "longitude_deg",
        "u10_ms",
        "v10_ms",
        "temperature_k",
        "dewpoint_k",
        "temperature_c",
        "dewpoint_c",
        "wind_speed_ms",
        "wind_towards_deg",
        "wind_from_deg",
        "relative_humidity_pct",
    ]

    temp_csv = csv_path.with_suffix(".csv.tmp")

    row_count = 0

    with temp_csv.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(
            file,
            lineterminator="\n"
        )

        writer.writerow(fields)

        for t, timestamp in enumerate(times):

            for r, lat in enumerate(LATITUDE):

                for c, lon in enumerate(LONGITUDE):

                    p = (t, r, c)

                    towards = derived[
                        "wind_towards_deg"
                    ][p]

                    wind_from = derived[
                        "wind_from_deg"
                    ][p]

                    writer.writerow([
                        t,
                        utc(timestamp),
                        int(timestamp),
                        r,
                        c,
                        float(lat),
                        float(lon),
                        float(weather["u10"][p]),
                        float(weather["v10"][p]),
                        float(weather["t2m"][p]),
                        float(weather["d2m"][p]),
                        float(derived["temperature_c"][p]),
                        float(derived["dewpoint_c"][p]),
                        float(derived["wind_speed_ms"][p]),
                        float(towards)
                        if np.isfinite(towards)
                        else "",
                        float(wind_from)
                        if np.isfinite(wind_from)
                        else "",
                        float(humidity[p]),
                    ])

                    row_count += 1

    require(
        row_count == 18432,
        "Exactly 18,432 weather sample rows written"
    )

    temp_csv.replace(csv_path)

    # Compact numerical archive for Python processing.

    arrays = {
        "valid_time": times,
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        **weather,
        **derived,
    }

    with npz_path.open("wb") as file:

        np.savez_compressed(
            file,
            **arrays
        )

    with np.load(
        npz_path,
        allow_pickle=False
    ) as archive:

        require(
            set(archive.files) == set(arrays),
            "Numerical archive contains all expected arrays"
        )

        for name, expected in arrays.items():

            require(
                np.array_equal(
                    archive[name],
                    expected,
                    equal_nan=True
                ),
                f"Archive read-back: {name}"
            )

    with csv_path.open(
        newline="",
        encoding="utf-8"
    ) as file:

        records = list(csv.DictReader(file))

    require(
        len(records) == row_count,
        "CSV read-back row count correct"
    )

    for i, record in enumerate(records):

        t, spatial = divmod(i, 48)

        r, c = divmod(spatial, 8)

        require_indices = (
            int(record["time_index"]) == t
            and int(record["latitude_index"]) == r
            and int(record["longitude_index"]) == c
            and int(record["epoch_seconds"])
                == int(times[t])
        )

        if not require_indices:

            raise RuntimeError(
                f"CSV indexing mismatch at row {i}"
            )

        for name, key in (
            ("u10", "u10_ms"),
            ("v10", "v10_ms"),
            ("t2m", "temperature_k"),
            ("d2m", "dewpoint_k"),
        ):

            if float(record[key]) != weather[name][t, r, c]:

                raise RuntimeError(
                    f"CSV value mismatch: {name}, row {i}"
                )

    require(
        True,
        "CSV indexing and original weather values verified"
    )

    manifest = {
        "dataset": "ERA5 hourly single levels",
        "provider": "ECMWF / Copernicus Climate Data Store",
        "start_utc": utc(times[0]),
        "end_utc": utc(times[-1]),
        "time_interval_seconds": 3600,
        "hours": len(times),
        "latitude": LATITUDE.tolist(),
        "longitude": LONGITUDE.tolist(),
        "weather_grid_shape": [6, 8],
        "weather_grid_points": 48,
        "original_variables": list(VARIABLES),
        "original_scalar_values": 73728,
        "weather_sample_rows": row_count,
        "reference_time_utc": utc(reference),
        "reference_time_index": index,
        "source_coordinate_system": "Geographic WGS84",
        "wind_component_convention":
            "u eastward, v northward",
        "wind_direction_convention":
            "clockwise degrees from geographic north",
        "relative_humidity_method":
            "Magnus approximation over liquid water",
        "relative_humidity_clipped": False,
        "rh_above_100_count": supersaturated,
        "dewpoint_above_temperature_count":
            dewpoint_above_temperature,
        "calm_wind_count": calm,
        "spatial_interpolation_applied": False,
        "physical_simulation_timestep_minutes": None,
        "source_files": [
            item["source"]
            for item in datasets
        ],
        "generated_files_sha256": {
            csv_path.name: sha256(csv_path),
            npz_path.name: sha256(npz_path),
        },
    }

    manifest_path.write_text(
        json.dumps(
            manifest,
            indent=2,
            allow_nan=False
        ) + "\n",
        encoding="utf-8"
    )

    print("\n========== PREPROCESSING SUMMARY ==========")

    print("Historical hours:", len(times))
    print("Weather grid points:", 48)
    print("Original weather variables:", 4)
    print("Original scalar values:", 73728)
    print("CSV weather samples:", row_count)

    for path in (
        csv_path,
        npz_path,
        manifest_path,
    ):

        print("\nGenerated:", path.relative_to(ROOT))

        print("Bytes:", path.stat().st_size)

        print("SHA256:", sha256(path))

    print("\nALL ERA5 PREPROCESSING VALIDATIONS PASSED")


if __name__ == "__main__":
    main()
