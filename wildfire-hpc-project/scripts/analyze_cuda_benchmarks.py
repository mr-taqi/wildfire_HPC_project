"""Analyze repeated sequential and CUDA historical benchmarks."""

import argparse
import csv
import math
import statistics as stats
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


BACKENDS = ("sequential", "cuda")

METRICS = (
    "setup_seconds",
    "snapshot_seconds",
    "propagation_seconds",
    "simulation_seconds",
    "audit_seconds",
    "output_seconds",
    "wall_seconds",
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("measurements", type=Path)
    parser.add_argument("output", type=Path)

    args = parser.parse_args()

    with args.measurements.open(newline="") as stream:
        records = list(csv.DictReader(stream))

    require(len(records) == 12, "Expected twelve executions")

    expected = {
        (backend, repetition)
        for backend in BACKENDS
        for repetition in range(6)
    }

    actual = {
        (row["backend"], int(row["repetition"]))
        for row in records
    }

    require(actual == expected, "Invalid repetition coverage")

    for row in records:

        repetition = int(row["repetition"])

        require(
            int(row["warmup"]) == int(repetition == 0),
            "Invalid warmup classification",
        )

        for metric in METRICS:

            value = float(row[metric])

            require(
                math.isfinite(value) and value >= 0,
                f"Invalid timing value: {metric}",
            )

        for metric in (
            "propagation_seconds",
            "simulation_seconds",
            "wall_seconds",
        ):

            require(
                float(row[metric]) > 0,
                f"Non-positive timing: {metric}",
            )

    measured = {
        backend: sorted(
            (
                row for row in records
                if row["backend"] == backend
                and int(row["warmup"]) == 0
            ),
            key=lambda row: int(row["repetition"]),
        )
        for backend in BACKENDS
    }

    for backend in BACKENDS:
        require(
            len(measured[backend]) == 5,
            "Expected five measured repetitions",
        )

    args.output.mkdir(parents=True, exist_ok=False)

    summary = []
    medians = {}

    for backend in BACKENDS:

        for metric in METRICS:

            values = [
                float(row[metric])
                for row in measured[backend]
            ]

            mean = stats.mean(values)
            median = stats.median(values)
            deviation = stats.stdev(values)

            medians[backend, metric] = median

            summary.append({
                "backend": backend,
                "metric": metric,
                "measured_runs": len(values),
                "mean_seconds": mean,
                "median_seconds": median,
                "minimum_seconds": min(values),
                "maximum_seconds": max(values),
                "sample_stddev_seconds": deviation,
                "cv_pct": 100 * deviation / mean if mean else 0,
            })

    with (
        args.output / "benchmark_statistics.csv"
    ).open("w", newline="") as stream:

        writer = csv.DictWriter(
            stream,
            fieldnames=list(summary[0]),
        )

        writer.writeheader()
        writer.writerows(summary)

    speedups = []

    for metric in (
        "propagation_seconds",
        "simulation_seconds",
        "wall_seconds",
    ):

        cpu = medians["sequential", metric]
        gpu = medians["cuda", metric]

        speedups.append({
            "metric": metric,
            "sequential_median_seconds": cpu,
            "cuda_median_seconds": gpu,
            "speedup": cpu / gpu,
            "runtime_reduction_pct": 100 * (1 - gpu / cpu),
        })

    with (
        args.output / "benchmark_speedups.csv"
    ).open("w", newline="") as stream:

        writer = csv.DictWriter(
            stream,
            fieldnames=list(speedups[0]),
        )

        writer.writeheader()
        writer.writerows(speedups)

    labels = [
        "Sequential\nIntel Xeon Gold 6240R",
        "CUDA\nNVIDIA A100 80GB",
    ]

    colors = ["#64748b", "#16834b"]

    for metric, title, filename in (
        (
            "propagation_seconds",
            "Median propagation runtime",
            "cuda_propagation_runtime.png",
        ),
        (
            "wall_seconds",
            "Median complete application runtime",
            "cuda_application_runtime.png",
        ),
    ):

        values = [
            medians[backend, metric]
            for backend in BACKENDS
        ]

        fig, ax = plt.subplots(figsize=(10, 6))

        bars = ax.bar(labels, values, color=colors, width=0.5)

        ax.set_ylabel("Runtime (seconds)")
        ax.set_title(
            title + f" | {values[0] / values[1]:.2f}x speedup",
            fontweight="bold",
        )

        ax.set_ylim(0, max(values) * 1.22)

        ax.bar_label(
            bars,
            labels=[f"{value:.6f} s" for value in values],
            padding=5,
        )

        ax.spines[["top", "right"]].set_visible(False)

        ax.grid(axis="y", alpha=0.2)
        ax.set_axisbelow(True)

        fig.text(
            0.5, 0.02,
            "PARAM rdgpu01 | 9,288,592 cells | 60 updates "
            "| 5 measured runs per backend",
            ha="center",
            fontsize=10,
        )

        fig.tight_layout(rect=(0, 0.05, 1, 1))
        fig.savefig(args.output / filename, dpi=250)
        plt.close(fig)

    for backend, color in zip(BACKENDS, colors):

        values = [
            float(row["propagation_seconds"])
            for row in measured[backend]
        ]

        fig, ax = plt.subplots(figsize=(10, 5))

        ax.plot(
            range(1, 6),
            values,
            marker="o",
            linewidth=2,
            color=color,
        )

        ax.axhline(
            stats.median(values),
            linestyle="--",
            color="#475569",
            label="Median",
        )

        ax.set_xticks(range(1, 6))
        ax.set_xlabel("Measured repetition")
        ax.set_ylabel("Propagation time (seconds)")
        ax.set_title(f"{backend.upper()} runtime consistency")
        ax.grid(alpha=0.2)
        ax.legend()

        fig.tight_layout()

        fig.savefig(
            args.output / f"{backend}_runtime_consistency.png",
            dpi=250,
        )

        plt.close(fig)

    for row in speedups:

        print(
            f'{row["metric"]}: '
            f'{row["speedup"]:.6f}x speedup, '
            f'{row["runtime_reduction_pct"]:.6f}% reduction'
        )

    print("Measured executions:", 10)
    print("Excluded warmups:", 2)
    print("Analysis output:", args.output)
    print("CUDA BENCHMARK ANALYSIS PASSED")


if __name__ == "__main__":
    main()
