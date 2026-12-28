#!/usr/bin/env python3

"""Analyze Experiment 010 PARAM MPI benchmark evidence."""

import argparse
import csv
import math
import statistics as stats
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


CONFIGS = [(1, 1), (1, 2), (1, 4), (2, 2), (2, 4)]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load_groups(base, mode):

    if mode == "strong":
        folders = ["job_196498", "job_196499"]
        expected_rows = [18, 12]
    else:
        folders = ["weak_job_196503", "weak_job_196504"]
        expected_rows = [18, 12]

    groups = defaultdict(list)

    for folder, expected in zip(folders, expected_rows):

        path = base / "param" / "benchmarks" / folder / "measurements.csv"

        with path.open(newline="") as stream:
            rows = list(csv.DictReader(stream))

        require(len(rows) == expected, f"Incorrect rows: {path}")

        for row in rows:

            nodes = int(row["nodes"])
            ranks = int(row["ranks"])

            require((nodes, ranks) in CONFIGS, "Invalid configuration")

            runtime = float(row["propagation_seconds"])

            require(
                math.isfinite(runtime) and runtime > 0,
                "Invalid runtime",
            )

            maximum = int(row["max_rank_rss_kib"])
            total = int(row["sum_rank_peak_rss_kib"])

            require(
                0 < maximum <= total <= maximum * ranks,
                "Invalid memory measurement",
            )

            if mode == "strong":

                require(
                    int(row["final_reached"]) == 26880,
                    "Incorrect strong scaling result",
                )

            else:

                require(
                    int(row["cells_per_rank"]) == 524288
                    and int(row["global_cells"]) == 524288 * ranks
                    and int(row["reached_per_rank"]) == 252
                    and int(row["global_reached"]) == 252 * ranks,
                    "Incorrect weak scaling result",
                )

            groups[nodes, ranks].append(row)

    require(set(groups) == set(CONFIGS), "Missing configuration")

    measured = {}

    for key, rows in groups.items():

        require(len(rows) == 6, "Incorrect repetition count")

        require(
            sorted(int(r["repetition"]) for r in rows)
            == list(range(6)),
            "Missing or duplicate repetition",
        )

        for row in rows:

            require(
                int(row["warmup"])
                == int(int(row["repetition"]) == 0),
                "Incorrect warm-up classification",
            )

        measured[key] = [
            r for r in rows if int(r["warmup"]) == 0
        ]

    return measured


def summarize(groups, mode):

    baseline = stats.median(
        float(r["propagation_seconds"])
        for r in groups[1, 1]
    )

    results = []

    for nodes, ranks in CONFIGS:

        rows = groups[nodes, ranks]

        timings = [
            float(r["propagation_seconds"]) for r in rows
        ]

        median = stats.median(timings)

        mean = stats.mean(timings)

        deviation = stats.stdev(timings)

        ratio = baseline / median

        result = {
            "nodes": nodes,
            "ranks": ranks,
            "measured_runs": len(rows),
            "median_seconds": median,
            "mean_seconds": mean,
            "sample_stddev_seconds": deviation,
            "min_seconds": min(timings),
            "max_seconds": max(timings),
            "coefficient_of_variation_pct":
                100 * deviation / mean,
            "runtime_range_pct":
                100 * (max(timings) - min(timings)) / median,
            "max_rank_rss_mib": stats.median(
                int(r["max_rank_rss_kib"])
                for r in rows
            ) / 1024,
            "sum_rank_peak_rss_mib": stats.median(
                int(r["sum_rank_peak_rss_kib"])
                for r in rows
            ) / 1024,
        }

        if mode == "strong":

            result.update(
                speedup=ratio,
                parallel_efficiency_pct=100 * ratio / ranks,
                runtime_reduction_pct=100 * (1 - median / baseline),
                median_setup_seconds=stats.median(
                    float(r["setup_seconds"]) for r in rows
                ),
                median_loop_seconds=stats.median(
                    float(r["simulation_loop_seconds"]) for r in rows
                ),
            )

        else:

            result.update(
                cells_per_rank=524288,
                global_cells=524288 * ranks,
                weak_efficiency_pct=100 * ratio,
                runtime_growth_pct=100 * (median / baseline - 1),
            )

        results.append(result)

    return results


def save_csv(path, records):

    with path.open("w", newline="") as stream:

        writer = csv.DictWriter(
            stream,
            fieldnames=list(records[0]),
            lineterminator="\n",
        )

        writer.writeheader()
        writer.writerows(records)


def label(row):
    return f"N{row['nodes']}-P{row['ranks']}"


def finish(fig, folder, name):

    fig.tight_layout()

    fig.savefig(folder / f"{name}.png", dpi=300)

    svg_path = folder / f"{name}.svg"

    fig.savefig(svg_path)

    svg_content = svg_path.read_text(encoding="utf-8")

    svg_path.write_text(
        "\n".join(
            line.rstrip(" \t")
            for line in svg_content.splitlines()
        ) + "\n",
        encoding="utf-8",
    )

    plt.close(fig)


def bar_plot(rows, key, title, ylabel, folder, name):

    fig, ax = plt.subplots(figsize=(9, 5.2))

    labels = [label(r) for r in rows]

    values = [r[key] for r in rows]

    bars = ax.bar(labels, values)

    ax.bar_label(bars, fmt="%.2f", padding=4)

    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xlabel("Execution configuration")
    ax.set_ylim(0, max(values) * 1.18)

    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

    finish(fig, folder, name)


def speedup_plot(rows, folder):

    fig, ax = plt.subplots(figsize=(8, 5.2))

    ax.plot([1, 2, 4], [1, 2, 4],
            "--", label="Ideal speedup")

    for nodes in (1, 2):

        group = [r for r in rows if r["nodes"] == nodes]

        ax.plot(
            [r["ranks"] for r in group],
            [r["speedup"] for r in group],
            marker="o",
            linewidth=2,
            label=f"{nodes} node(s)",
        )

    ax.set_title("MPI strong scaling speedup")
    ax.set_xlabel("MPI ranks")
    ax.set_ylabel("Speedup relative to one MPI rank")
    ax.set_xticks([1, 2, 4])
    ax.grid(alpha=0.2)
    ax.legend()

    finish(fig, folder, "strong_scaling_speedup")


def memory_plot(rows, folder, mode):

    fig, ax = plt.subplots(figsize=(9, 5.2))

    x = list(range(len(rows)))

    ax.bar(
        [i - 0.19 for i in x],
        [r["max_rank_rss_mib"] for r in rows],
        width=0.38,
        label="Maximum rank peak RSS",
    )

    ax.bar(
        [i + 0.19 for i in x],
        [r["sum_rank_peak_rss_mib"] for r in rows],
        width=0.38,
        label="Sum of rank peak RSS",
    )

    ax.set_xticks(x)
    ax.set_xticklabels([label(r) for r in rows])
    ax.set_ylabel("Peak RSS (MiB)")
    ax.set_title(f"MPI {mode} scaling memory")
    ax.grid(axis="y", alpha=0.2)
    ax.legend()

    finish(fig, folder, f"{mode}_scaling_memory")


def repetition_plot(groups, folder, mode):

    fig, ax = plt.subplots(figsize=(9, 5.2))

    timings = []

    labels = []

    for nodes, ranks in CONFIGS:

        rows = groups[nodes, ranks]

        timings.append([
            float(r["propagation_seconds"])
            for r in rows
        ])

        labels.append(f"N{nodes}-P{ranks}")

    ax.boxplot(timings)

    ax.set_xticks(range(1, len(labels) + 1))
    ax.set_xticklabels(labels)
    ax.set_title(f"MPI {mode} scaling runtime variability")
    ax.set_ylabel("Propagation runtime (seconds)")
    ax.grid(axis="y", alpha=0.2)

    finish(fig, folder, f"{mode}_scaling_variability")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--evidence",
        type=Path,
        default=Path("docs/experiments/010_evidence"),
    )

    args = parser.parse_args()

    base = args.evidence

    figures = base / "figures"

    analysis = base / "analysis"

    figures.mkdir(exist_ok=True)
    analysis.mkdir(exist_ok=True)

    for mode in ("strong", "weak"):

        groups = load_groups(base, mode)

        rows = summarize(groups, mode)

        save_csv(
            analysis / f"{mode}_scaling_summary.csv",
            rows,
        )

        print(f"\n========== {mode.upper()} SCALING ==========")

        for row in rows:

            print(
                label(row),
                f"median={row['median_seconds']:.6f}s",
                f"CV={row['coefficient_of_variation_pct']:.4f}%",
                f"max_rank_RSS={row['max_rank_rss_mib']:.2f}MiB",
            )

        bar_plot(
            rows,
            "median_seconds",
            f"MPI {mode} scaling propagation runtime",
            "Median runtime (seconds)",
            figures,
            f"{mode}_scaling_runtime",
        )

        if mode == "strong":

            speedup_plot(rows, figures)

            bar_plot(
                rows,
                "parallel_efficiency_pct",
                "MPI strong scaling parallel efficiency",
                "Parallel efficiency (%)",
                figures,
                "strong_scaling_efficiency",
            )

        else:

            bar_plot(
                rows,
                "weak_efficiency_pct",
                "MPI weak scaling efficiency",
                "Weak scaling efficiency (%)",
                figures,
                "weak_scaling_efficiency",
            )

        memory_plot(rows, figures, mode)

        repetition_plot(groups, figures, mode)

    print("\n[PASS] All 60 benchmark records validated")
    print("[PASS] 50 measured runs analyzed")
    print("[PASS] 10 warm-up runs excluded")
    print("MPI BENCHMARK ANALYSIS COMPLETE")


if __name__ == "__main__":
    main()
