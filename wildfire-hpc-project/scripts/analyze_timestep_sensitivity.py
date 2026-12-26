import csv
import hashlib
import json

from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import rasterio

from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch


ROOT = Path(__file__).resolve().parents[1]

BASE = ROOT / "data/processed/simulation"

OUTPUT = BASE / "experiment_008_sensitivity_analysis"

TIMESTEPS = (30, 15, 10)

DURATION = 1800

EXPECTED = {
    30: 26880,
    15: 28744,
    10: 29449,
}

PERFORMANCE = {
    30: (7.948324, 9.66, 0.686465,
         1031487488, 1282688536),

    15: (15.968093, 17.62, 0.764822,
         990183424, 1283360280),

    10: (24.098947, 25.35, 0.652384,
         811810816, 1282737688),
}

FILES = {
    "fire_state.tif": "uint8",
    "arrival_time.tif": "int32",
    "arrival_seconds.tif": "float64",
    "initial_ignitions.tif": "uint8",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):

    result = hashlib.sha256()

    with path.open("rb") as file:

        for chunk in iter(
            lambda: file.read(1024 * 1024), b""
        ):
            result.update(chunk)

    return result.hexdigest()


require(
    not OUTPUT.exists(),
    f"Output already exists: {OUTPUT}"
)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.titleweight": "bold",
    "figure.facecolor": "white",
})

with rasterio.open(
    BASE / "nainital_simulation_domain_mask.tif"
) as ds:

    domain = ds.read(1)
    shape = ds.shape
    transform = ds.transform
    crs = ds.crs
    bounds = ds.bounds

require(shape == (2456, 3782), "Invalid grid shape")
require(crs.to_epsg() == 32644, "Unexpected CRS")

require(
    np.isin(domain, [0, 1]).all(),
    "Invalid domain mask"
)

valid = domain == 1

pixel_area = abs(
    transform.a * transform.e
    - transform.b * transform.d
)

extent = (
    bounds.left,
    bounds.right,
    bounds.bottom,
    bounds.top,
)

arrivals = {}
masks = {}
growth = {}
records = []
checksums = {}

seed_reference = None
barrier_reference = None

times = np.arange(0, DURATION + 1, 30)


def read_raster(path, expected_dtype):

    with rasterio.open(path) as ds:

        require(ds.shape == shape, "Shape mismatch")
        require(ds.transform == transform, "Transform mismatch")
        require(ds.crs == crs, "CRS mismatch")
        require(ds.count == 1, "Invalid band count")

        require(
            ds.dtypes[0] == expected_dtype,
            f"Invalid data type: {path}"
        )

        require(
            ds.nodata is None,
            f"Unexpected NoData: {path}"
        )

        return ds.read(1), ds.tags()


# --------------------------------------------------
# Independently validate all three simulation outputs
# --------------------------------------------------

for dt in TIMESTEPS:

    directory = BASE / f"experiment_008_dt{dt}"

    data = {}
    metadata = {}

    for name, dtype in FILES.items():

        path = directory / name

        data[name], metadata[name] = read_raster(
            path, dtype
        )

        checksums[str(path.relative_to(ROOT))] = digest(path)

    arrival = data["arrival_seconds.tif"]
    steps = data["arrival_time.tif"]
    state = data["fire_state.tif"]
    seeds = data["initial_ignitions.tif"]

    tags = metadata["arrival_seconds.tif"]

    require(
        tags.get("TIME_UNIT") == "SECONDS",
        "Invalid physical time unit"
    )

    require(
        tags.get("MODEL_CALIBRATION") == "EXPERIMENTAL",
        "Missing calibration metadata"
    )

    require(
        float(tags["PHYSICAL_TIMESTEP_SECONDS"]) == dt,
        "Incorrect timestep metadata"
    )

    require(
        int(tags["SIMULATION_TIMESTEP"]) == DURATION // dt,
        "Incorrect completed timestep metadata"
    )

    reached = arrival >= 0

    require(
        np.isfinite(arrival).all(),
        "Nonfinite physical arrival"
    )

    require(
        np.all(
            (steps >= 0)
            | np.isin(steps, [-1, -2, -3])
        ),
        "Unexpected arrival sentinel"
    )

    require(
        np.array_equal(
            arrival,
            np.where(steps >= 0, steps * float(dt), steps)
        ),
        "Incorrect physical arrival conversion"
    )

    require(
        np.isin(state, [0, 1, 3, 4]).all(),
        "Unexpected final fire state"
    )

    require(
        np.array_equal(state == 1, reached),
        "Reached-state mismatch"
    )

    require(
        np.array_equal(state == 0, arrival == -3),
        "Unburned-state mismatch"
    )

    require(
        np.array_equal(state == 3, arrival == -2),
        "Non-burnable-state mismatch"
    )

    require(
        np.array_equal(state == 4, arrival == -1),
        "Excluded-state mismatch"
    )

    require(
        np.array_equal(state == 4, ~valid),
        "Domain mismatch"
    )

    require(
        np.isin(seeds, [0, 1]).all(),
        "Invalid ignition mask values"
    )

    require(
        np.array_equal(seeds == 1, arrival == 0),
        "Initial ignition mismatch"
    )

    require(
        int(seeds.sum()) == 157,
        "Incorrect seed population"
    )

    require(
        int((state == 3).sum()) == 72846,
        "Incorrect barrier population"
    )

    require(
        int((state == 4).sum()) == 4512620,
        "Incorrect excluded population"
    )

    require(
        int(reached.sum()) == EXPECTED[dt],
        "Unexpected final reached population"
    )

    require(
        arrival.max() <= DURATION,
        "Arrival exceeds physical duration"
    )

    if seed_reference is None:

        seed_reference = seeds.copy()
        barrier_reference = state == 3

    else:

        require(
            np.array_equal(seed_reference, seeds),
            "Ignition locations differ between runs"
        )

        require(
            np.array_equal(barrier_reference, state == 3),
            "Barrier locations differ between runs"
        )

    arrivals[dt] = arrival
    masks[dt] = reached

    sorted_times = np.sort(arrival[reached])

    growth[dt] = np.searchsorted(
        sorted_times, times, side="right"
    )

    require(
        np.all(np.diff(growth[dt]) >= 0),
        "Reached population decreased"
    )

    prop, wall, export, rss, footprint = PERFORMANCE[dt]

    records.append({
        "timestep_seconds": dt,
        "duration_seconds": DURATION,
        "updates": DURATION // dt,
        "initial_ignitions": 157,
        "reached_cells": int(reached.sum()),
        "newly_reached_cells": int(reached.sum()) - 157,
        "projected_area_km2": (
            reached.sum() * pixel_area / 1e6
        ),
        "propagation_seconds": prop,
        "wall_seconds": wall,
        "export_seconds": export,
        "seconds_per_update": prop / (DURATION // dt),
        "peak_rss_bytes": rss,
        "peak_footprint_bytes": footprint,
    })

    print(
        f"[PASS] dt={dt}s | "
        f"Reached cells: {reached.sum():,} | "
        f"Area: {reached.sum() * pixel_area / 1e6:.6f} km²"
    )

    del data, metadata, state, steps, seeds


require(
    growth[30][::10].tolist()
    == [157, 1702, 5277, 9893, 15055, 20636, 26880],
    "Baseline growth checkpoint mismatch"
)


# --------------------------------------------------
# Pairwise spatial and arrival-time comparison
# --------------------------------------------------

comparisons = []

print("\n========== PAIRWISE COMPARISON ==========")

for a, b in combinations(TIMESTEPS, 2):

    ma = masks[a]
    mb = masks[b]

    common = ma & mb
    union = ma | mb

    # Exclude the identical time-zero ignition cells
    # from arrival-time discrepancy calculations.

    common_propagated = common & (seed_reference == 0)

    require(
        common_propagated.any(),
        "No common propagated cells"
    )

    difference = (
        arrivals[a][common_propagated]
        - arrivals[b][common_propagated]
    )

    intersection_count = int(common.sum())
    union_count = int(union.sum())

    only_a = int((ma & ~mb).sum())
    only_b = int((mb & ~ma).sum())

    iou = intersection_count / union_count

    mae = float(np.mean(np.abs(difference)))

    rmse = float(
        np.sqrt(np.mean(difference ** 2))
    )

    max_error = float(
        np.max(np.abs(difference))
    )

    mean_signed = float(np.mean(difference))

    result = {
        "timestep_a_seconds": a,
        "timestep_b_seconds": b,
        "intersection_cells": intersection_count,
        "union_cells": union_count,
        "only_a_cells": only_a,
        "only_b_cells": only_b,
        "iou": iou,
        "common_propagated_cells": int(difference.size),
        "arrival_mae_seconds": mae,
        "arrival_rmse_seconds": rmse,
        "maximum_absolute_difference_seconds": max_error,
        "mean_signed_a_minus_b_seconds": mean_signed,
    }

    comparisons.append(result)

    print(f"\n{a}s versus {b}s")

    print("Common reached cells:", intersection_count)
    print("Cells reached only by first run:", only_a)
    print("Cells reached only by second run:", only_b)

    print(f"IoU: {iou:.9f}")
    print(f"Arrival MAE: {mae:.6f} s")
    print(f"Arrival RMSE: {rmse:.6f} s")
    print(f"Maximum arrival difference: {max_error:.6f} s")
    print(f"Mean signed difference A-B: {mean_signed:.6f} s")


# --------------------------------------------------
# Create machine-readable experimental records
# --------------------------------------------------

OUTPUT.mkdir()


def write_csv(name, rows):

    with (OUTPUT / name).open("w", newline="") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(rows[0])
        )

        writer.writeheader()
        writer.writerows(rows)


write_csv("simulation_summary.csv", records)

write_csv("pairwise_comparison.csv", comparisons)

growth_records = []

for i, time in enumerate(times):

    growth_records.append({
        "elapsed_seconds": int(time),
        **{
            f"reached_cells_dt{dt}": int(growth[dt][i])
            for dt in TIMESTEPS
        }
    })

write_csv("growth_comparison.csv", growth_records)

with (OUTPUT / "output_checksums.json").open("w") as file:

    json.dump(checksums, file, indent=2)


# --------------------------------------------------
# Scientific visualizations
# --------------------------------------------------

colors = {
    30: "#355f93",
    15: "#df8732",
    10: "#b72f43",
}


def save(fig, name):

    fig.text(
        0.5, 0.015,
        "Experimental model | Numerical sensitivity, "
        "not historical predictive accuracy",
        ha="center",
        fontsize=9,
        color="#666666",
    )

    fig.savefig(
        OUTPUT / name,
        dpi=240,
        bbox_inches="tight",
        facecolor="white",
    )

    plt.close(fig)

    print("Generated:", name)


# Figure 1: Growth curves

fig, ax = plt.subplots(figsize=(11, 7))

for dt in TIMESTEPS:

    ax.plot(
        times / 60,
        growth[dt],
        label=f"{dt}-second timestep",
        color=colors[dt],
        linewidth=2.6,
    )

ax.set_title("Nainital | Timestep Sensitivity of Fire Growth")
ax.set_xlabel("Elapsed simulation time (minutes)")
ax.set_ylabel("Cumulative reached cells")

ax.legend()
ax.grid(alpha=0.2)

fig.tight_layout(rect=(0, 0.05, 1, 1))

save(fig, "01_growth_sensitivity.png")


# Figure 2: Computational cost

fig, axes = plt.subplots(1, 2, figsize=(14, 6))

labels = [f"{dt} s" for dt in TIMESTEPS]

axes[0].bar(
    labels,
    [PERFORMANCE[dt][0] for dt in TIMESTEPS],
    color=[colors[dt] for dt in TIMESTEPS],
)

axes[0].set_title("Total propagation runtime")
axes[0].set_ylabel("Wall-clock seconds")
axes[0].set_xlabel("Computational timestep")

axes[1].bar(
    labels,
    [
        PERFORMANCE[dt][0] / (DURATION // dt) * 1000
        for dt in TIMESTEPS
    ],
    color=[colors[dt] for dt in TIMESTEPS],
)

axes[1].set_title("Average computation per update")
axes[1].set_ylabel("Milliseconds per update")
axes[1].set_xlabel("Computational timestep")

for ax in axes:
    ax.grid(axis="y", alpha=0.2)

fig.suptitle(
    "Sequential C++ | Numerical Resolution and Cost",
    fontsize=17,
    fontweight="bold",
)

fig.tight_layout(rect=(0, 0.06, 1, 0.93))

save(fig, "02_computational_cost.png")


# Figure 3: Detailed pairwise spatial comparison

# Use the same geographical window as the
# original 30-second visualization.

r0, r1, c0, c1 = 640, 896, 1664, 1920

window = np.s_[r0:r1, c0:c1]

zoom_extent = (
    transform.c + c0 * transform.a,
    transform.c + c1 * transform.a,
    transform.f + r1 * transform.e,
    transform.f + r0 * transform.e,
)

palette = [
    "#eeeeee",  # Outside domain
    "#c4d2b8",  # Neither run
    "#3978ba",  # A only
    "#e9a23b",  # B only
    "#a42a45",  # Both
    "#737e85",  # Barrier
]

cmap = ListedColormap(palette)

norm = BoundaryNorm(
    np.arange(-0.5, 6.5, 1), 6
)

fig, axes = plt.subplots(1, 3, figsize=(17, 7))

for ax, pair in zip(axes, comparisons):

    a = pair["timestep_a_seconds"]
    b = pair["timestep_b_seconds"]

    ma = masks[a][window]
    mb = masks[b][window]

    layer = np.ones(ma.shape, dtype=np.uint8)

    layer[~valid[window]] = 0
    layer[barrier_reference[window]] = 5

    layer[ma & ~mb] = 2
    layer[mb & ~ma] = 3
    layer[ma & mb] = 4

    ax.imshow(
        layer,
        extent=zoom_extent,
        cmap=cmap,
        norm=norm,
        interpolation="nearest",
    )

    ax.set_title(
        f"{a}s vs {b}s\n"
        f"District-wide IoU: {pair['iou']:.4f}"
    )

    ax.set_xticks([])
    ax.set_yticks([])

fig.legend(
    handles=[
        Patch(color=palette[1], label="Neither run"),
        Patch(color=palette[2], label="First run only"),
        Patch(color=palette[3], label="Second run only"),
        Patch(color=palette[4], label="Both runs"),
        Patch(color=palette[5], label="Barrier"),
        Patch(color=palette[0], label="Excluded"),
    ],
    loc="lower center",
    bbox_to_anchor=(0.5, 0.06),
    ncol=3,
)

fig.suptitle(
    "Spatial Agreement | Identical Local Geographical Window",
    fontsize=18,
    fontweight="bold",
)

fig.subplots_adjust(
    top=0.85,
    bottom=0.17,
    wspace=0.1,
)

save(fig, "03_spatial_agreement.png")


# Figure 4: Arrival-time discrepancy distributions

fig, axes = plt.subplots(1, 3, figsize=(17, 6))

for ax, pair in zip(axes, comparisons):

    a = pair["timestep_a_seconds"]
    b = pair["timestep_b_seconds"]

    common = (
        masks[a] & masks[b] & (seed_reference == 0)
    )

    difference = arrivals[a][common] - arrivals[b][common]

    ax.hist(
        difference,
        bins=35,
        color="#527fa8",
        edgecolor="white",
    )

    ax.axvline(
        0,
        color="black",
        linestyle="--",
        linewidth=1.2,
    )

    ax.set_title(
        f"{a}s versus {b}s\n"
        f"MAE: {pair['arrival_mae_seconds']:.2f} s"
    )

    ax.set_xlabel("Arrival difference A − B (s)")
    ax.set_ylabel("Common propagated cells")

fig.suptitle(
    "Physical Arrival-Time Sensitivity",
    fontsize=18,
    fontweight="bold",
)

fig.tight_layout(rect=(0, 0.06, 1, 0.92))

save(fig, "04_arrival_distributions.png")


# --------------------------------------------------
# Confirm original simulation files were preserved
# --------------------------------------------------

for relative, expected in checksums.items():

    require(
        digest(ROOT / relative) == expected,
        f"Original raster changed: {relative}"
    )

print("\n========== FINAL SUMMARY ==========")

print("Simulation configurations validated: 3")
print("Original raster files verified: 12")
print("Pairwise comparisons completed: 3")
print("Growth records:", len(growth_records))
print("Comparison figures generated: 4")
print("Original raster integrity: PASS")
print("Output directory:", OUTPUT)

print("\nTIMESTEP SENSITIVITY ANALYSIS COMPLETE")
