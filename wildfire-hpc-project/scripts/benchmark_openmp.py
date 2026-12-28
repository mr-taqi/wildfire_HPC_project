#!/usr/bin/env python3

"""Reproducible fixed-workload OpenMP benchmarking."""

from pathlib import Path
import csv
import hashlib
import json
import os
import platform
import random
import re
import statistics
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]

EXE = ROOT / (
    "build/exp009d-openmp/"
    "wildfire_environmental_sim"
)

BASE = ROOT / (
    "data/processed/simulation/"
    "experiment_009e"
)

REPETITIONS = 10
SEED = 904

CONFIGS = [
    ("sequential", "sequential", 1),
    ("openmp_t1", "openmp", 1),
    ("openmp_t2", "openmp", 2),
    ("openmp_t4", "openmp", 4),
    ("openmp_t8", "openmp", 8),
]

INPUTS = [
    "data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif",
    "data/processed/simulation/nainital_simulation_domain_mask.tif",
    "data/processed/elevation/nainital_dem_utm44n.tif",
    "data/processed/era5/cpp_input/nainital_weather_v1.bin",
    "data/processed/firms/nainital_initial_ignitions.csv",
]

ARGUMENTS = [
    *[str(ROOT / item) for item in INPUTS],
    "1714122000",
    "1800",
    "30",
]

TIMING_FIELDS = {
    "setup_seconds": "Setup seconds",
    "snapshot_seconds": "Weather snapshot seconds",
    "propagation_seconds": "Propagation seconds",
    "simulation_loop_seconds": "Simulation loop seconds",
    "audit_seconds": "Final audit seconds",
    "output_seconds": "Geographical output seconds",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def checksum(path):
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(
            lambda: stream.read(1024 * 1024),
            b""
        ):
            digest.update(block)

    return digest.hexdigest()


def field(text, name):

    matches = re.findall(
        rf"^{re.escape(name)}:\s*(.+)$",
        text,
        flags=re.MULTILINE
    )

    require(
        len(matches) == 1,
        f"Unexpected field count: {name}"
    )

    return matches[0].strip()


def run(config, repetition, warmup=False):

    name, mode, threads = config

    env = os.environ.copy()

    env.update({
        "WILDFIRE_EXECUTION_MODE": mode,
        "OMP_DYNAMIC": "FALSE",
        "OMP_NUM_THREADS": str(threads),
    })

    label = (
        "warmup"
        if warmup
        else f"repeat_{repetition:02d}"
    )

    logfile = BASE / "logs" / (
        f"{label}_{name}.log"
    )

    start = time.perf_counter()

    result = subprocess.run(
        [
            "/usr/bin/time",
            "-l",
            str(EXE),
            *ARGUMENTS,
        ],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )

    wall = time.perf_counter() - start

    logfile.write_text(result.stdout)

    require(
        result.returncode == 0,
        f"Simulation failed: {logfile}"
    )

    text = result.stdout

    require(
        "HISTORICAL ENVIRONMENTAL SIMULATION PASSED"
        in text,
        "Missing successful completion marker"
    )

    require(
        field(text, "Execution mode") == mode.upper(),
        "Execution mode mismatch"
    )

    require(
        int(field(text, "Configured team size"))
        == threads,
        "Thread count mismatch"
    )

    expected = {
        "Total cells": 9288592,
        "Initial burning cells": 157,
        "Newly ignited cells": 26723,
        "Final burning cells": 26880,
        "Final unburned cells": 4676246,
        "Completed updates": 60,
    }

    for key, value in expected.items():
        require(
            int(field(text, key)) == value,
            f"Unexpected simulation result: {key}"
        )

    require(
        float(field(text, "Elapsed physical seconds"))
        == 1800.0,
        "Physical duration mismatch"
    )

    require(
        field(text, "Geographical output enabled")
        == "NO",
        "Export must be disabled"
    )

    timings = {
        key: float(field(text, label))
        for key, label in TIMING_FIELDS.items()
    }

    require(
        timings["propagation_seconds"] > 0,
        "Invalid propagation time"
    )

    rss = re.findall(
        r"^\s*(\d+)\s+maximum resident set size",
        text,
        flags=re.MULTILINE
    )

    require(
        len(rss) == 1,
        "Missing memory measurement"
    )

    record = {
        "configuration": name,
        "mode": mode,
        "threads": threads,
        "repetition": repetition,
        **timings,
        "wall_seconds": wall,
        "maximum_rss_bytes": int(rss[0]),
        "final_reached": 26880,
    }

    print(
        f"{label:>12} | "
        f"{name:<12} | "
        f"propagation="
        f"{timings['propagation_seconds']:.6f}s | "
        f"wall={wall:.6f}s",
        flush=True,
    )

    return record


def write_csv(path, records):

    with path.open("x", newline="") as stream:

        writer = csv.DictWriter(
            stream,
            fieldnames=list(records[0])
        )

        writer.writeheader()
        writer.writerows(records)


def main():

    require(EXE.is_file(), "Executable missing")

    for item in INPUTS:
        require(
            (ROOT / item).is_file(),
            f"Missing input: {item}"
        )

    require(
        not BASE.exists(),
        "Benchmark output already exists"
    )

    (BASE / "logs").mkdir(parents=True)

    metadata = {
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "logical_cpus": os.cpu_count(),
        "python_version": platform.python_version(),
        "random_seed": SEED,
        "repetitions": REPETITIONS,
        "warmups_per_configuration": 1,
        "grid_cells": 9288592,
        "timestep_seconds": 30,
        "duration_seconds": 1800,
        "export_enabled": False,
        "schedule": "static",
        "executable_sha256": checksum(EXE),
        "input_sha256": {
            name: checksum(ROOT / name)
            for name in INPUTS
        },
        "git_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            text=True
        ).strip(),
        "git_diff": subprocess.check_output(
            ["git", "diff", "--", "."],
            cwd=ROOT,
            text=True
        ),
        "test_source_sha256": checksum(
            ROOT / "tests/test_environmental_openmp.cpp"
        ),
        "environment": {
            key: value
            for key, value in os.environ.items()
            if key.startswith(("OMP_", "KMP_"))
        },
    }

    (BASE / "environment.json").write_text(
        json.dumps(metadata, indent=2)
    )

    print("\n========== WARM-UP RUNS ==========")

    warmups = []

    for config in CONFIGS:
        warmups.append(
            run(config, 0, warmup=True)
        )

    write_csv(
        BASE / "warmups.csv",
        warmups
    )

    rng = random.Random(SEED)

    records = []

    print("\n========== MEASURED RUNS ==========")

    for repetition in range(1, REPETITIONS + 1):

        order = CONFIGS.copy()
        rng.shuffle(order)

        for config in order:
            records.append(
                run(config, repetition)
            )

    require(
        len(records) == 50,
        "Incorrect measurement count"
    )

    write_csv(
        BASE / "individual_measurements.csv",
        records
    )

    baseline = statistics.median([
        item["propagation_seconds"]
        for item in records
        if item["configuration"] == "sequential"
    ])

    omp_one = statistics.median([
        item["propagation_seconds"]
        for item in records
        if item["configuration"] == "openmp_t1"
    ])

    summaries = []

    print("\n========== BENCHMARK SUMMARY ==========")

    for name, mode, threads in CONFIGS:

        group = [
            item for item in records
            if item["configuration"] == name
        ]

        require(
            len(group) == REPETITIONS,
            "Incorrect repetition count"
        )

        values = [
            item["propagation_seconds"]
            for item in group
        ]

        mean = statistics.mean(values)
        median = statistics.median(values)
        stdev = statistics.stdev(values)

        speedup = baseline / median

        efficiency = 100 * speedup / threads

        summaries.append({
            "configuration": name,
            "threads": threads,
            "repetitions": len(values),
            "mean_seconds": mean,
            "median_seconds": median,
            "sample_stdev_seconds": stdev,
            "minimum_seconds": min(values),
            "maximum_seconds": max(values),
            "cv_percent": 100 * stdev / mean,
            "speedup_vs_sequential": speedup,
            "efficiency_vs_sequential_percent":
                efficiency,
            "speedup_vs_openmp_one":
                omp_one / median,
            "runtime_reduction_percent":
                100 * (1 - median / baseline),
            "median_wall_seconds":
                statistics.median([
                    item["wall_seconds"]
                    for item in group
                ]),
            "median_maximum_rss_bytes":
                statistics.median([
                    item["maximum_rss_bytes"]
                    for item in group
                ]),
        })

        print(
            f"{name:<12} | "
            f"median={median:.6f}s | "
            f"mean={mean:.6f}s | "
            f"sd={stdev:.6f}s | "
            f"speedup={speedup:.4f}x | "
            f"efficiency={efficiency:.2f}%"
        )

    write_csv(
        BASE / "benchmark_summary.csv",
        summaries
    )

    print("\nMeasured executions:", len(records))
    print("Excluded warm-ups:", len(warmups))
    print("Evidence directory:", BASE)
    print("ALL FORMAL OPENMP BENCHMARKS COMPLETED")


if __name__ == "__main__":
    main()
