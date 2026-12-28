#!/usr/bin/env python3

"""Archive Experiment 009 evidence and generate figures."""

from pathlib import Path
import csv
import hashlib
import json
import shutil
import statistics

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed/simulation"
OUT = ROOT / "docs/experiments/009_evidence"

CONFIGS = [
    "sequential",
    "openmp_t1",
    "openmp_t2",
    "openmp_t4",
    "openmp_t8",
]

LABELS = [
    "Sequential",
    "OMP 1",
    "OMP 2",
    "OMP 4",
    "OMP 8",
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def checksum(path):
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for block in iter(
            lambda: stream.read(1048576), b""
        ):
            digest.update(block)

    return digest.hexdigest()


require(
    not OUT.exists(),
    "Evidence archive already exists"
)

benchmark = DATA / "experiment_009e"

summary = read_csv(
    benchmark / "benchmark_summary.csv"
)

measurements = read_csv(
    benchmark / "individual_measurements.csv"
)

warmups = read_csv(
    benchmark / "warmups.csv"
)

require(len(measurements) == 50, "Expected 50 runs")
require(len(warmups) == 5, "Expected five warm-ups")

require(
    [row["configuration"] for row in summary]
    == CONFIGS,
    "Unexpected benchmark configurations"
)

# Recalculate primary benchmark statistics.

for row in summary:

    values = [
        float(item["propagation_seconds"])
        for item in measurements
        if item["configuration"]
        == row["configuration"]
    ]

    require(len(values) == 10, "Invalid repetitions")

    for key, calculated in (
        ("mean_seconds", statistics.mean(values)),
        ("median_seconds", statistics.median(values)),
        ("sample_stdev_seconds", statistics.stdev(values)),
    ):

        require(
            abs(float(row[key]) - calculated) < 1e-9,
            f"Benchmark statistic mismatch: {key}"
        )

print("[PASS] Benchmark statistics independently recalculated")

comparison_counts = {
    "009c": 185771840,
    "009d": 185771840,
    "009f": 297234944,
}

for phase, expected in comparison_counts.items():

    rows = read_csv(
        DATA / f"experiment_{phase}"
        / "geographical_equivalence.csv"
    )

    count = sum(
        int(row.get(
            "comparisons",
            row.get("cells_compared", 0)
        ))
        for row in rows
    )

    errors = sum(
        int(row["mismatches"])
        for row in rows
    )

    require(count == expected, "Comparison count mismatch")
    require(errors == 0, "Numerical mismatch found")

    print(
        f"[PASS] {phase}: {count:,} comparisons"
    )

# Create the evidence archive.

for folder in (
    "figures", "tables", "logs", "provenance"
):
    (OUT / folder).mkdir(parents=True)

for phase in ("009c", "009d", "009e", "009f"):

    source = DATA / f"experiment_{phase}"

    shutil.copytree(
        source / "logs",
        OUT / "logs" / phase
    )

    for table in source.glob("*.csv"):

        shutil.copy2(
            table,
            OUT / "tables" / f"{phase}_{table.name}"
        )

shutil.copy2(
    benchmark / "environment.json",
    OUT / "provenance" / "benchmark_environment.json"
)

# Record the source hashes at the final checkpoint.

source_files = [
    "CMakeLists.txt",
    "include/EnvironmentalRunner.hpp",
    "include/FireState.hpp",
    "src/EnvironmentalRunner.cpp",
    "src/FireState.cpp",
    "src/environmental_sim_main.cpp",
    "tests/test_environmental_openmp.cpp",
    "scripts/benchmark_openmp.py",
    "scripts/archive_openmp_evidence.py",
]

source_hashes = {
    name: checksum(ROOT / name)
    for name in source_files
}

(OUT / "provenance" / "source_checksums.json").write_text(
    json.dumps(source_hashes, indent=2) + "\n"
)

# Graph configuration.

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
    "svg.fonttype": "none",
})

positions = np.arange(len(CONFIGS))

colors = [
    "#64748b",
    "#94a3b8",
    "#60a5fa",
    "#2563eb",
    "#0f766e",
]

median = [
    float(row["median_seconds"])
    for row in summary
]

mean = [
    float(row["mean_seconds"])
    for row in summary
]

std = [
    float(row["sample_stdev_seconds"])
    for row in summary
]

speedup = [
    float(row["speedup_vs_sequential"])
    for row in summary
]

efficiency = [
    float(row["efficiency_vs_sequential_percent"])
    for row in summary
]

wall = [
    float(row["median_wall_seconds"])
    for row in summary
]

rss = [
    float(row["median_maximum_rss_bytes"])
    / 1048576
    for row in summary
]

threads = [1, 2, 4, 8]

subtitle = (
    "Nainital | 9,288,592 cells | "
    "60 updates | 10 repetitions"
)


def finish(fig, ax, title, filename):

    ax.set_title(title, loc="left", pad=24)

    ax.text(
        0, 1.015, subtitle,
        transform=ax.transAxes,
        fontsize=9,
        color="#475569",
    )

    ax.grid(
        axis="y",
        alpha=0.22,
        linestyle="--"
    )

    ax.set_axisbelow(True)

    fig.tight_layout()

    for extension in ("png", "svg"):

        fig.savefig(
            OUT / "figures"
            / f"{filename}.{extension}",
            dpi=300,
            bbox_inches="tight"
        )

    plt.close(fig)


# 1. Median propagation runtime.

fig, ax = plt.subplots(figsize=(9, 5.5))

bars = ax.bar(
    positions, median, color=colors
)

ax.bar_label(
    bars,
    labels=[f"{x:.3f}s" for x in median],
    padding=4
)

ax.set_xticks(positions, LABELS)
ax.set_ylabel("Median propagation time (s)")
ax.set_ylim(0, max(median) * 1.18)

finish(
    fig, ax,
    "Environmental wildfire propagation runtime",
    "01_propagation_runtime"
)


# 2. Strong scaling.

fig, ax = plt.subplots(figsize=(9, 5.5))

ax.plot(
    threads, threads,
    "--", color="#94a3b8",
    label="Ideal linear scaling"
)

ax.plot(
    threads, speedup[1:],
    "o-", linewidth=2.8,
    color="#2563eb",
    label="Measured speedup"
)

for p, value in zip(threads, speedup[1:]):

    ax.annotate(
        f"{value:.2f}x",
        (p, value),
        xytext=(0, -20),
        textcoords="offset points",
        ha="center"
    )

ax.set_xticks(threads)
ax.set_xlabel("OpenMP threads")
ax.set_ylabel("Speedup relative to sequential")
ax.set_ylim(0, 9)
ax.legend(frameon=False)

finish(
    fig, ax,
    "OpenMP strong scaling",
    "02_strong_scaling"
)


# 3. Parallel efficiency.

fig, ax = plt.subplots(figsize=(9, 5.5))

bars = ax.bar(
    threads,
    efficiency[1:],
    width=0.65,
    color=colors[1:]
)

ax.axhline(
    100, linestyle="--",
    color="#94a3b8",
    label="100% reference"
)

ax.bar_label(
    bars,
    labels=[
        f"{value:.2f}%"
        for value in efficiency[1:]
    ],
    padding=4
)

ax.set_xticks(threads)
ax.set_xlabel("OpenMP threads")
ax.set_ylabel("Parallel efficiency (%)")
ax.set_ylim(0, 118)
ax.legend(frameon=False)

finish(
    fig, ax,
    "Parallel efficiency",
    "03_parallel_efficiency"
)


# 4. Runtime variability.

fig, ax = plt.subplots(figsize=(9, 5.5))

groups = [
    [
        float(row["propagation_seconds"])
        for row in measurements
        if row["configuration"] == config
    ]
    for config in CONFIGS
]

ax.boxplot(
    groups,
    positions=positions,
    widths=0.50,
    patch_artist=True,
    boxprops={
        "facecolor": "#dbeafe",
        "edgecolor": "#2563eb"
    },
    medianprops={
        "color": "#0f766e",
        "linewidth": 2
    },
    showfliers=False
)

for i, values in enumerate(groups):

    ax.scatter(
        np.full(len(values), i),
        values,
        color=colors[i],
        alpha=0.8,
        s=22,
        zorder=3
    )

ax.set_xticks(positions, LABELS)
ax.set_ylabel("Propagation runtime (s)")

finish(
    fig, ax,
    "Runtime distribution across repeated executions",
    "04_runtime_variability"
)


# 5. Memory usage.

fig, ax = plt.subplots(figsize=(9, 5.5))

bars = ax.bar(
    positions, rss, color=colors
)

ax.bar_label(
    bars,
    labels=[f"{value:.2f}" for value in rss],
    padding=4
)

ax.set_xticks(positions, LABELS)
ax.set_ylabel("Median maximum RSS (MiB)")
ax.set_ylim(0, max(rss) * 1.15)

finish(
    fig, ax,
    "Shared-memory footprint",
    "05_memory_usage"
)


# 6. End-to-end runtime.

fig, ax = plt.subplots(figsize=(9, 5.5))

bars = ax.bar(
    positions, wall, color=colors
)

ax.bar_label(
    bars,
    labels=[f"{value:.3f}s" for value in wall],
    padding=4
)

ax.set_xticks(positions, LABELS)
ax.set_ylabel("Median end-to-end runtime (s)")
ax.set_ylim(0, max(wall) * 1.18)

finish(
    fig, ax,
    "End-to-end execution without raster export",
    "06_end_to_end_runtime"
)


# Hash every archived evidence file.

manifest = {
    path.relative_to(OUT).as_posix(): checksum(path)
    for path in sorted(OUT.rglob("*"))
    if path.is_file()
}

manifest_path = (
    OUT / "provenance" / "evidence_checksums.json"
)

manifest_path.write_text(
    json.dumps(manifest, indent=2) + "\n"
)

for name, expected in manifest.items():

    require(
        checksum(OUT / name) == expected,
        f"Evidence checksum mismatch: {name}"
    )

print("\n========== EVIDENCE ARCHIVE COMPLETE ==========")
print("Figures: 6 PNG + 6 SVG")
print("Hashed evidence files:", len(manifest))
print("All evidence checksums verified")
print("Archive:", OUT)
