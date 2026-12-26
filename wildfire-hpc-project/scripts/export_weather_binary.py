"""Export validated ERA5 data for portable C++ loading."""

import csv
import hashlib
import json
import struct
import tempfile

from pathlib import Path

import numpy as np

from weather_interpolation import (
    bilinear,
    interpolate_time,
    rotate_wind,
)

from preprocess_era5 import derive_weather


ROOT = Path(__file__).resolve().parents[1]

BASE = ROOT / "data/processed/era5"

MAPPING = BASE / "interpolation"

OUTPUT = BASE / "cpp_input"

WEATHER_FILE = BASE / "nainital_era5_hourly.npz"

MAP_FILE = MAPPING / "nainital_weather_mapping.npz"

MAP_MANIFEST = MAPPING / "weather_mapping_manifest.json"

WEATHER_MANIFEST = BASE / "era5_preprocessing_manifest.json"

IGNITION_REFERENCE = MAPPING / "ignition_weather_reference.csv"

MAGIC = b"WFWTHR01"

VERSION = 1

VARIABLES = ("u10", "v10", "t2m", "d2m")

# Magic followed by seven unsigned 32-bit integers:
# version, simulation rows, simulation columns,
# weather rows, weather columns, hours, mapped cells.

HEADER = struct.Struct("<8s7I")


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


def main():

    require(
        not OUTPUT.exists(),
        "New C++ input directory available"
    )

    mapping_manifest = json.loads(
        MAP_MANIFEST.read_text()
    )

    weather_manifest = json.loads(
        WEATHER_MANIFEST.read_text()
    )

    print("\n========== VERIFY SOURCE PROVENANCE ==========")

    for name, expected in (
        mapping_manifest["source_sha256"].items()
    ):

        require(
            sha256(ROOT / name) == expected,
            f"Source checksum: {name}"
        )

    for name, expected in (
        mapping_manifest["generated_sha256"].items()
    ):

        require(
            sha256(MAPPING / name) == expected,
            f"Mapping checksum: {name}"
        )

    require(
        sha256(WEATHER_FILE) ==
        weather_manifest["generated_files_sha256"][
            WEATHER_FILE.name
        ],
        "Weather numerical archive checksum"
    )

    with np.load(
        WEATHER_FILE,
        allow_pickle=False
    ) as archive:

        times = archive["valid_time"]

        weather = {
            name: archive[name]
            for name in VARIABLES
        }

    with np.load(
        MAP_FILE,
        allow_pickle=False
    ) as archive:

        mapping = {
            name: archive[name]
            for name in (
                "cell_index",
                "nw_index",
                "fx",
                "fy",
                "rotation_cos",
                "rotation_sin"
            )
        }

    rows = int(mapping_manifest["grid_rows"])
    cols = int(mapping_manifest["grid_cols"])

    wr, wc = mapping_manifest["weather_grid_shape"]

    hours = len(times)

    count = len(mapping["cell_index"])

    require(
        (rows, cols, wr, wc, hours, count)
        == (2456, 3782, 6, 8, 384, 4775972),
        "Expected complete dataset dimensions"
    )

    require(
        np.all(np.diff(times) == 3600),
        "Continuous hourly timestamps"
    )

    require(
        np.all(np.diff(
            mapping["cell_index"].astype(np.int64)
        ) > 0),
        "Unique sorted cell indices"
    )

    require(
        np.all(mapping["cell_index"] < rows * cols),
        "All cell indices in bounds"
    )

    require(
        np.all(mapping["nw_index"] // wc < wr - 1)
        and np.all(
            mapping["nw_index"] % wc < wc - 1
        ),
        "All weather neighbours in bounds"
    )

    for name in ("fx", "fy"):

        require(
            np.all(
                (mapping[name] >= 0)
                & (mapping[name] <= 1)
            ),
            f"Valid interpolation fraction: {name}"
        )

    # Section order is part of the binary contract.
    # Weather arrays are time-major, row-major.

    sections = [
        ("valid_time", times, "<i8")
    ]

    for name in VARIABLES:

        require(
            weather[name].shape == (hours, wr, wc)
            and np.all(np.isfinite(weather[name])),
            f"Weather array valid: {name}"
        )

        sections.append(
            (name, weather[name], "<f8")
        )

    sections.extend([
        ("cell_index", mapping["cell_index"], "<u4"),
        ("nw_index", mapping["nw_index"], "u1"),
        ("fx", mapping["fx"], "<f4"),
        ("fy", mapping["fy"], "<f4"),
        ("rotation_cos", mapping["rotation_cos"], "<f4"),
        ("rotation_sin", mapping["rotation_sin"], "<f4"),
    ])

    header = HEADER.pack(
        MAGIC, VERSION,
        rows, cols, wr, wc,
        hours, count
    )

    layout = []

    offset = HEADER.size

    for name, values, dtype in sections:

        size = (
            values.size * np.dtype(dtype).itemsize
        )

        layout.append({
            "name": name,
            "dtype": dtype,
            "shape": list(values.shape),
            "offset_bytes": offset,
            "size_bytes": size,
        })

        offset += size

    expected_size = offset

    with tempfile.TemporaryDirectory(
        prefix="weather_export_",
        dir=BASE
    ) as temporary:

        work = Path(temporary)

        binary = work / "nainital_weather_v1.bin"

        print("\n========== WRITE PORTABLE WEATHER FILE ==========")

        with binary.open("wb") as file:

            file.write(header)

            for name, values, dtype in sections:

                encoded = np.ascontiguousarray(
                    values, dtype=dtype
                )

                encoded.tofile(file)

                print(
                    "Written:", name,
                    "| Bytes:", encoded.nbytes
                )

        require(
            binary.stat().st_size == expected_size,
            "Exact binary file size"
        )

        print("\n========== COMPLETE BINARY READ-BACK ==========")

        with binary.open("rb") as file:

            require(
                HEADER.unpack(
                    file.read(HEADER.size)
                ) == (
                    MAGIC, VERSION,
                    rows, cols, wr, wc,
                    hours, count
                ),
                "Binary header preserved"
            )

            for name, expected, dtype in sections:

                actual = np.fromfile(
                    file,
                    dtype=dtype,
                    count=expected.size
                )

                require(
                    actual.size == expected.size,
                    f"Complete section: {name}"
                )

                require(
                    np.array_equal(
                        actual.reshape(expected.shape),
                        expected
                    ),
                    f"Exact numerical read-back: {name}"
                )

            require(
                file.read(1) == b"",
                "No unexpected trailing bytes"
            )

        print("\n========== GENERATE C++ REFERENCE FIXTURE ==========")

        with IGNITION_REFERENCE.open(
            newline=""
        ) as file:

            original = list(csv.DictReader(file))

        require(
            len(original) == 157,
            "157 historical ignition records"
        )

        ids = np.array([
            int(record["row"]) * cols
            + int(record["col"])
            for record in original
        ], dtype=np.int64)

        positions = np.searchsorted(
            mapping["cell_index"], ids
        )

        require(
            np.all(positions < count),
            "Ignition mapping positions valid"
        )

        require(
            np.array_equal(
                mapping["cell_index"][positions],
                ids
            ),
            "All ignition cell indices match"
        )

        reference = int(times[153])

        require(
            reference == 1714122000,
            "Historical reference UTC timestamp"
        )

        timestamps = [
            int(times[0]),
            reference,
            reference + 900,
            reference + 1800,
            reference + 3600,
            int(times[263]) + 1800,
            int(times[-1])
        ]

        fixture = work / "weather_reference.csv"

        written = 0

        with fixture.open(
            "w", newline="", encoding="utf-8"
        ) as file:

            writer = csv.writer(
                file, lineterminator="\n"
            )

            writer.writerow([
                "cell_index",
                "epoch_seconds",
                "u10_ms",
                "v10_ms",
                "temperature_k",
                "dewpoint_k",
                "wind_east_grid_ms",
                "wind_north_grid_ms",
                "wind_speed_ms",
                "temperature_c",
                "relative_humidity_pct"
            ])

            for timestamp in timestamps:

                local = {}

                for name in VARIABLES:

                    field = interpolate_time(
                        weather[name],
                        times,
                        timestamp
                    )

                    local[name] = bilinear(
                        field,
                        mapping["nw_index"][positions],
                        mapping["fx"][positions],
                        mapping["fy"][positions]
                    )

                east, north = rotate_wind(
                    local["u10"],
                    local["v10"],
                    mapping["rotation_cos"][positions],
                    mapping["rotation_sin"][positions]
                )

                derived = derive_weather(
                    local["u10"],
                    local["v10"],
                    local["t2m"],
                    local["d2m"]
                )

                if timestamp == reference:

                    for name, expected in (
                        ("u10", "u10_ms"),
                        ("v10", "v10_ms")
                    ):

                        recorded = np.array([
                            float(record[expected])
                            for record in original
                        ])

                        require(
                            np.allclose(
                                local[name],
                                recorded,
                                rtol=0,
                                atol=1e-10
                            ),
                            f"Historical fixture agrees: {name}"
                        )

                for i, cell in enumerate(ids):

                    writer.writerow([
                        int(cell),
                        timestamp,
                        float(local["u10"][i]),
                        float(local["v10"][i]),
                        float(local["t2m"][i]),
                        float(local["d2m"][i]),
                        float(east[i]),
                        float(north[i]),
                        float(derived["wind_speed_ms"][i]),
                        float(derived["temperature_c"][i]),
                        float(
                            derived["relative_humidity_pct"][i]
                        ),
                    ])

                    written += 1

        require(
            written == 1099,
            "1099 C++ weather reference records"
        )

        manifest = {
            "format": "WFWTHR01",
            "version": VERSION,
            "endianness": "little",
            "header_bytes": HEADER.size,
            "grid_rows": rows,
            "grid_cols": cols,
            "weather_rows": wr,
            "weather_cols": wc,
            "hours": hours,
            "mapped_cells": count,
            "binary_size_bytes": expected_size,
            "weather_layout": "time,latitude,longitude",
            "array_layout": "structure of arrays",
            "sections": layout,
            "reference_records": written,
            "reference_timestamps": timestamps,
            "source_sha256": {
                str(path.relative_to(ROOT)): sha256(path)
                for path in (
                    WEATHER_FILE,
                    MAP_FILE,
                    WEATHER_MANIFEST,
                    MAP_MANIFEST,
                    IGNITION_REFERENCE
                )
            },
            "generated_sha256": {
                binary.name: sha256(binary),
                fixture.name: sha256(fixture)
            },
            "physical_timestep_minutes": None
        }

        manifest_path = (
            work / "weather_binary_manifest.json"
        )

        manifest_path.write_text(
            json.dumps(
                manifest,
                indent=2,
                allow_nan=False
            ) + "\n",
            encoding="utf-8"
        )

        # Publish only after successful validation.
        work.rename(OUTPUT)

    print("\n========== PORTABLE INPUT SUMMARY ==========")

    print("Header size:", HEADER.size)
    print("Binary size:", expected_size)
    print("Weather timestamps:", hours)
    print("Mapped cells:", count)
    print("Reference records:", written)

    for path in sorted(OUTPUT.iterdir()):

        print("\nGenerated:", path.relative_to(ROOT))
        print("Bytes:", path.stat().st_size)
        print("SHA256:", sha256(path))

    print("\nALL PORTABLE WEATHER EXPORT TESTS PASSED")


if __name__ == "__main__":
    main()
