#!/usr/bin/env python3

"""Build, test and demonstrate the validated Wildfire HPC backends."""

# Explicit CUDA modes bypass the CPU-only build and imports.
if __name__ == "__main__":
    import sys as _cuda_sys
    if _cuda_sys.argv[1:2] in (["cuda-evidence"], ["cuda-live"]):
        from run_cuda_workflow import main as _cuda_main
        _cuda_main(_cuda_sys.argv[1:])
        raise SystemExit(0)

import argparse
import csv
import math
import os
import re
import statistics
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BUILD = ROOT / "build/exp010-combined"

PROCESSED = ROOT / "data/processed"

GRID = (
    PROCESSED
    / "simulation/experiment_010a/nainital_grid_v1.bin"
)

WEATHER = (
    PROCESSED
    / "era5/cpp_input/nainital_weather_v1.bin"
)

FUEL = (
    PROCESSED
    / "fuel/nainital_fuel_classes_aligned_utm44n.tif"
)

DOMAIN = (
    PROCESSED
    / "simulation/nainital_simulation_domain_mask.tif"
)

ELEVATION = (
    PROCESSED
    / "elevation/nainital_dem_utm44n.tif"
)

IGNITIONS = (
    PROCESSED
    / "firms/nainital_initial_ignitions.csv"
)

START = "1714122000"
DURATION = "1800"
DT = "30"


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def run(command, env=None, log=None):

    command = [str(item) for item in command]

    options = {
        "cwd": ROOT,
        "env": env,
        "stdin": subprocess.DEVNULL,
        "check": True,
    }

    if log is None:

        subprocess.run(command, **options)

    else:

        with log.open("w", encoding="utf-8") as stream:

            try:

                subprocess.run(
                    command,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    **options
                )

            except subprocess.CalledProcessError:

                print("Failed execution log:", log)

                raise


def build_and_test():

    print("\n========== BUILD PROJECT ==========", flush=True)

    command = [
        "cmake",
        "-S", ROOT,
        "-B", BUILD,
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_TESTING=ON",
        "-DWILDFIRE_ENABLE_RUNNER_TESTS=ON",
        "-DWILDFIRE_ENABLE_OPENMP=ON",
        "-DWILDFIRE_ENABLE_MPI=ON",
        "-DWILDFIRE_ENABLE_GDAL=ON",
        "-DMPIEXEC_PREFLAGS=--oversubscribe",
    ]

    if not (BUILD / "CMakeCache.txt").is_file():

        llvm = subprocess.check_output(
            ["brew", "--prefix", "llvm"],
            text=True
        ).strip()

        libomp = subprocess.check_output(
            ["brew", "--prefix", "libomp"],
            text=True
        ).strip()

        command.extend([
            f"-DCMAKE_CXX_COMPILER={llvm}/bin/clang++",
            f"-DOpenMP_CXX_FLAGS=-fopenmp -I{libomp}/include",
            "-DOpenMP_CXX_LIB_NAMES=omp",
            f"-DOpenMP_omp_LIBRARY={libomp}/lib/libomp.dylib",
        ])

    run(command)

    run([
        "cmake", "--build", BUILD, "-j", "4"
    ])

    print("\n========== RUN REGRESSION TESTS ==========", flush=True)

    env = os.environ.copy()

    env["OMP_NUM_THREADS"] = "4"
    env["OMP_DYNAMIC"] = "FALSE"

    run([
        "ctest",
        "--test-dir", BUILD,
        "--output-on-failure",
        "--no-tests=error",
    ], env=env)


def mpi_command(ranks, executable, arguments):

    return [
        "mpirun",
        "--stdin", "none",
        "--oversubscribe",
        "-np", str(ranks),
        BUILD / executable,
        *arguments,
    ]


def cpu_command(arguments):

    return [
        BUILD / "wildfire_environmental_sim",
        FUEL,
        DOMAIN,
        ELEVATION,
        WEATHER,
        IGNITIONS,
        START,
        DURATION,
        DT,
        *arguments,
    ]


def propagation_time(log):

    text = log.read_text(encoding="utf-8")

    matches = re.findall(
        r"^Propagation seconds:\s*([0-9.eE+-]+)\s*$",
        text,
        re.MULTILINE
    )

    require(
        len(matches) == 1,
        f"Expected one propagation timing: {log}"
    )

    value = float(matches[0])

    require(
        math.isfinite(value) and value > 0,
        f"Invalid propagation time: {log}"
    )

    return value


def read_field(log, key):

    text = log.read_text(encoding="utf-8")

    matches = re.findall(
        rf"^{re.escape(key)}:\s*(.*?)\s*$",
        text,
        re.MULTILINE
    )

    require(
        len(matches) == 1,
        f"Expected one {key} field: {log}"
    )

    return matches[0]


def historical_check(log):

    require(
        int(read_field(log, "Final burning cells")) == 26880,
        f"Unexpected historical result: {log}"
    )

    require(
        int(read_field(log, "Completed updates"))
        == int(DURATION) // int(DT),
        f"Incomplete historical simulation: {log}"
    )

    require(
        "MPI HISTORICAL ENVIRONMENTAL SIMULATION PASSED"
        in log.read_text(encoding="utf-8"),
        f"MPI historical correctness audit missing: {log}"
    )


def weak_check(log, ranks):

    require(
        int(read_field(log, "Cells per rank")) == 524288,
        f"Invalid weak scaling workload: {log}"
    )

    require(
        int(read_field(log, "Global reached cells")) == 252 * ranks,
        f"Invalid weak scaling result: {log}"
    )

    require(
        "MPI WEAK SCALING TEST PASSED" in log.read_text(),
        f"Weak scaling audit missing: {log}"
    )


def write_csv(path, records):

    with path.open("w", newline="") as stream:

        writer = csv.DictWriter(
            stream,
            fieldnames=list(records[0]),
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(records)


def cpu_environment(mode, threads):

    env = os.environ.copy()

    env["WILDFIRE_EXECUTION_MODE"] = mode
    env["OMP_NUM_THREADS"] = str(threads)
    env["OMP_DYNAMIC"] = "FALSE"

    return env


def prepare_inputs():

    for path in (
        FUEL, DOMAIN, ELEVATION, WEATHER, IGNITIONS
    ):

        require(
            path.is_file(),
            f"Prepared input missing: {path}"
        )

    if not GRID.exists():

        GRID.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        run([
            BUILD / "wildfire_export_portable_grid",
            FUEL,
            DOMAIN,
            ELEVATION,
            IGNITIONS,
            GRID,
        ])

    require(
        GRID.stat().st_size == 92885960,
        "Unexpected portable grid file size"
    )


def verify_geographical_outputs(output):

    import numpy as np
    import rasterio

    print("\n========== GEOGRAPHICAL VALIDATION ==========", flush=True)

    sequential = output / "sequential"

    openmp = output / "openmp_4"

    mpi = output / "mpi_4"

    # CPU geographical exporters create their own output
    # directories and reject existing directories.
    # MPI writes files using a prefix inside its directory.
    mpi.mkdir()

    run(
        cpu_command([sequential]),
        env=cpu_environment("sequential", 1),
        log=output / "sequential_validation.log",
    )

    run(
        cpu_command([openmp]),
        env=cpu_environment("openmp", 4),
        log=output / "openmp_validation.log",
    )

    prefix = mpi / "result"

    run(
        mpi_command(
            4,
            "wildfire_mpi_environmental_sim",
            [GRID, WEATHER, START, DURATION, DT, prefix],
        ),
        log=output / "mpi_validation.log",
    )

    reconstructed = mpi / "geotiffs"

    run([
        os.sys.executable,
        ROOT / "scripts/reconstruct_mpi_geotiffs.py",
        "--grid", GRID,
        "--prefix", prefix,
        "--reference", sequential / "fire_state.tif",
        "--output", reconstructed,
        "--dt", DT,
        "--duration", DURATION,
    ])

    records = []

    for name in (
        "fire_state.tif",
        "arrival_time.tif",
        "arrival_seconds.tif",
        "initial_ignitions.tif",
    ):

        with rasterio.open(sequential / name) as reference:

            expected = reference.read(1)

            for backend, directory in (
                ("openmp_4", openmp),
                ("mpi_4", reconstructed),
            ):

                with rasterio.open(directory / name) as candidate:

                    require(
                        candidate.shape == reference.shape
                        and candidate.crs == reference.crs
                        and candidate.transform == reference.transform
                        and candidate.dtypes == reference.dtypes,
                        f"Geographical metadata differs: {backend}/{name}"
                    )

                    observed = candidate.read(1)

                mismatches = int(
                    np.count_nonzero(expected != observed)
                )

                records.append({
                    "backend": backend,
                    "array": name,
                    "comparisons": expected.size,
                    "mismatches": mismatches,
                })

                require(
                    mismatches == 0,
                    f"Numerical mismatch: {backend}/{name}"
                )

                print("[PASS]", backend, name, flush=True)

    write_csv(output / "geographical_equivalence.csv", records)

    with rasterio.open(sequential / "fire_state.tif") as source:

        state = source.read(1)

    reached = int(np.count_nonzero(
        (state == 1) | (state == 2)
    ))

    require(
        reached == 26880,
        "Unexpected final reached-cell count"
    )

    print("[PASS] Historical reached cells:", reached)


def benchmark(output, repetitions):

    print("\n========== LOCAL BENCHMARKS ==========", flush=True)

    logs = output / "benchmark_logs"

    logs.mkdir()

    configurations = [
        ("sequential", 1),
        ("openmp", 1),
        ("openmp", 2),
        ("openmp", 4),
        ("mpi", 1),
        ("mpi", 2),
        ("mpi", 4),
        ("mpi_weak", 1),
        ("mpi_weak", 2),
        ("mpi_weak", 4),
    ]

    records = []

    for backend, workers in configurations:

        for repetition in range(repetitions + 1):

            name = f"{backend}_{workers}_r{repetition}"

            log = logs / f"{name}.log"

            print("Running:", name, flush=True)

            if backend in ("sequential", "openmp"):

                run(
                    cpu_command([]),
                    env=cpu_environment(backend, workers),
                    log=log,
                )

            elif backend == "mpi":

                run(
                    mpi_command(
                        workers,
                        "wildfire_mpi_environmental_sim",
                        [GRID, WEATHER, START, DURATION, DT],
                    ),
                    log=log,
                )

                historical_check(log)

            else:

                run(
                    mpi_command(
                        workers,
                        "wildfire_mpi_weak_scaling",
                        [],
                    ),
                    log=log,
                )

                weak_check(log, workers)

            seconds = propagation_time(log)

            records.append({
                "backend": backend,
                "workers": workers,
                "repetition": repetition,
                "warmup": int(repetition == 0),
                "propagation_seconds": seconds,
            })

            write_csv(
                output / "benchmark_measurements.csv",
                records
            )

            print(f"Propagation: {seconds:.6f} s", flush=True)

    medians = {}

    for backend, workers in configurations:

        timings = [
            row["propagation_seconds"]
            for row in records
            if row["backend"] == backend
            and row["workers"] == workers
            and row["warmup"] == 0
        ]

        medians[backend, workers] = statistics.median(timings)

    summary = []

    for backend, workers in configurations:

        median = medians[backend, workers]

        if backend in ("sequential", "openmp"):

            baseline = medians["sequential", 1]

        else:

            baseline = medians[backend, 1]

        ratio = baseline / median

        efficiency = (
            100 * ratio
            if backend == "mpi_weak"
            else 100 * ratio / workers
        )

        summary.append({
            "backend": backend,
            "workers": workers,
            "median_seconds": median,
            "relative_performance": ratio,
            "efficiency_pct": efficiency,
        })

    write_csv(output / "benchmark_summary.csv", summary)

    return summary


def generate_figure(output, summary):

    import matplotlib

    matplotlib.use("Agg")

    import matplotlib.pyplot as plt

    labels = [
        f"{r['backend']}\n{r['workers']}"
        for r in summary
    ]

    values = [
        r["median_seconds"]
        for r in summary
    ]

    fig, ax = plt.subplots(figsize=(11, 5))

    bars = ax.bar(labels, values)

    ax.bar_label(bars, fmt="%.2f", padding=3)

    ax.set_ylabel("Median propagation runtime (seconds)")

    ax.set_title(
        "Local Wildfire HPC demonstration\n"
        "Weak scaling uses a separate synthetic workload"
    )

    ax.set_ylim(0, max(values) * 1.2)

    ax.grid(axis="y", alpha=0.2)

    fig.tight_layout()

    fig.savefig(
        output / "benchmark_runtime.png",
        dpi=200
    )

    plt.close(fig)


def main():

    parser = argparse.ArgumentParser(
        description="Build, test and demonstrate Wildfire HPC"
    )

    parser.add_argument(
        "--build-only",
        action="store_true",
        help="Compile and execute regression tests only",
    )

    parser.add_argument(
        "--repeats",
        type=int,
        default=3,
        help="Measured repetitions per configuration",
    )

    args = parser.parse_args()

    require(
        args.repeats >= 1,
        "At least one measured repetition is required"
    )

    build_and_test()

    if args.build_only:

        print("\nBUILD AND REGRESSION PASSED")

        return

    prepare_inputs()

    directory = ROOT / "build/demo-runs"

    directory.mkdir(parents=True, exist_ok=True)

    output = Path(tempfile.mkdtemp(
        prefix="wildfire-",
        dir=directory
    ))

    print("Demonstration output:", output, flush=True)

    verify_geographical_outputs(output)

    summary = benchmark(output, args.repeats)

    generate_figure(output, summary)

    print("\n========== PERFORMANCE SUMMARY ==========")

    for row in summary:

        print(
            row["backend"],
            row["workers"],
            f"{row['median_seconds']:.6f}s",
            f"relative performance={row['relative_performance']:.3f}",
            f"efficiency={row['efficiency_pct']:.2f}%",
        )

    print("\nWILDFIRE HPC DEMONSTRATION COMPLETE")
    print("Results:", output)


if __name__ == "__main__":

    main()
