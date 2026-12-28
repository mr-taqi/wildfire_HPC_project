#!/usr/bin/env python3

"""Reconstruct validated geographical outputs from MPI binary arrays."""

import argparse
from pathlib import Path
import struct
import tempfile

import numpy as np
import rasterio


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def reconstruct(grid, prefix, reference, output, dt, duration):

    require(dt > 0 and duration > 0,
            "Invalid physical time")

    require(duration % dt == 0,
            "Duration must be divisible by timestep")

    require(not output.exists(),
            "Output directory already exists")

    steps = duration // dt

    with grid.open("rb") as stream:

        magic, rows, cols, dx, dy = struct.unpack(
            "<8sQQdd", stream.read(40)
        )

    require(magic == b"WFGRID01",
            "Invalid grid format")

    n = rows * cols
    shape = (rows, cols)

    require(grid.stat().st_size == 40 + 10 * n,
            "Incorrect grid file size")

    state_path = Path(str(prefix) + "_state.bin")

    arrival_path = Path(str(prefix) + "_arrival.bin")

    require(state_path.stat().st_size == n,
            "Incorrect state file size")

    require(arrival_path.stat().st_size == 4 * n,
            "Incorrect arrival file size")

    states = np.memmap(
        state_path,
        dtype="u1",
        mode="r",
        shape=shape,
    )

    arrivals = np.memmap(
        arrival_path,
        dtype="<i4",
        mode="r",
        shape=shape,
    )

    initial = np.memmap(
        grid,
        dtype="u1",
        mode="r",
        offset=40,
        shape=shape,
    )

    require(np.isin(states, [0, 1, 3, 4]).all(),
            "Invalid final state")

    require(np.all(states[initial == 4] == 4),
            "Excluded cells changed")

    require(np.all(states[initial == 3] == 3),
            "Non-burnable cells changed")

    require(np.all(states[initial == 1] == 1),
            "Initial ignition state changed")

    require(np.all(arrivals[states == 4] == -1),
            "Invalid excluded arrival")

    require(np.all(arrivals[states == 3] == -2),
            "Invalid non-burnable arrival")

    require(np.all(arrivals[states == 0] == -3),
            "Invalid unreached arrival")

    require(np.all(arrivals[states == 1] >= 0),
            "Invalid burning-cell arrival")

    require(np.all(arrivals <= steps),
            "Arrival exceeds completed updates")

    require(np.array_equal(arrivals == 0, initial == 1),
            "Initial ignition mismatch")

    arrival_seconds = arrivals.astype(np.float64)

    nonnegative = arrivals >= 0

    arrival_seconds[nonnegative] *= dt

    ignitions = (arrivals == 0).astype(np.uint8)

    with rasterio.open(reference) as src:

        require(src.shape == shape,
                "Reference raster dimensions differ")

        require(src.crs is not None,
                "Missing reference CRS")

        require(src.transform.a == dx,
                "Pixel width mismatch")

        require(abs(src.transform.e) == dy,
                "Pixel height mismatch")

        require(src.transform.b == 0 and src.transform.d == 0,
                "Unexpected reference rotation")

        profile = src.profile.copy()

    profile.update(
        driver="GTiff",
        count=1,
        nodata=None,
        compress="lzw",
        tiled=True,
        blockxsize=256,
        blockysize=256,
        interleave="band",
    )

    arrays = [

        (
            "fire_state.tif",
            states,
            "uint8",
            "0=Unburned,1=Burning,2=Burned,"
            "3=NonBurnable,4=Excluded",
            "COMPUTATIONAL_STEP",
        ),

        (
            "arrival_time.tif",
            arrivals,
            "int32",
            "-4=Unknown,-3=Unreached,"
            "-2=NonBurnable,-1=Excluded,"
            "0+=First arrival timestep",
            "COMPUTATIONAL_STEP",
        ),

        (
            "arrival_seconds.tif",
            arrival_seconds,
            "float64",
            "-4=Unknown,-3=Unreached,"
            "-2=NonBurnable,-1=Excluded,"
            "0+=Modelled elapsed arrival seconds",
            "SECONDS",
        ),

        (
            "initial_ignitions.tif",
            ignitions,
            "uint8",
            "0=Other cell,1=Initial ignition",
            "COMPUTATIONAL_STEP",
        ),
    ]

    with tempfile.TemporaryDirectory(
        prefix="mpi-geotiff-",
        dir=output.parent,
    ) as temporary:

        directory = Path(temporary)

        destination = directory / "geotiffs"

        destination.mkdir()

        for name, values, dtype, description, unit in arrays:

            target = destination / name

            settings = profile.copy()

            settings["dtype"] = dtype

            tags = {

                "AREA_OR_POINT": "Area",

                "SIMULATION_TIMESTEP": str(steps),

                "TIME_UNIT": unit,

                "PHYSICAL_TIMESTEP_SECONDS": f"{dt:.6f}",

                "MODEL_CALIBRATION": "EXPERIMENTAL",
            }

            with rasterio.open(target, "w", **settings) as dst:

                dst.write(values, 1)

                dst.update_tags(**tags)

                dst.set_band_description(1, description)

            with rasterio.open(target) as src:

                require(src.shape == shape,
                        "Read-back dimensions differ")

                require(src.crs == profile["crs"],
                        "Read-back CRS differs")

                require(src.transform == profile["transform"],
                        "Read-back transform differs")

                require(src.dtypes == (dtype,),
                        "Read-back datatype differs")

                require(src.nodata is None,
                        "Unexpected NoData")

                require(src.tags() == tags,
                        "Read-back metadata differs")

                require(src.descriptions == (description,),
                        "Read-back description differs")

                require(np.array_equal(src.read(1), values),
                        "GeoTIFF read-back values differ")

            print(f"[PASS] {name}: {n:,} pixels")

        require(not output.exists(),
                "Output directory appeared during reconstruction")

        destination.rename(output)

    print("MPI GEOTIFF RECONSTRUCTION PASSED")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--grid", required=True, type=Path)

    parser.add_argument("--prefix", required=True, type=Path)

    parser.add_argument("--reference", required=True, type=Path)

    parser.add_argument("--output", required=True, type=Path)

    parser.add_argument("--dt", required=True, type=int)

    parser.add_argument("--duration", required=True, type=int)

    args = parser.parse_args()

    reconstruct(
        args.grid,
        args.prefix,
        args.reference,
        args.output,
        args.dt,
        args.duration,
    )


if __name__ == "__main__":

    main()
