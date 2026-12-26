import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import rasterio

from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter
from matplotlib.colors import LightSource


ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    ROOT / "data/processed/simulation/experiment_008_dt30"
)

OUTPUT = SOURCE / "visualizations"

DEM = (
    ROOT /
    "data/processed/elevation/nainital_dem_utm44n.tif"
)

DOMAIN = (
    ROOT /
    "data/processed/simulation/nainital_simulation_domain_mask.tif"
)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.titleweight": "bold",
    "savefig.facecolor": "white",
})


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


require(
    not OUTPUT.exists(),
    f"Output already exists: {OUTPUT}"
)

with rasterio.open(SOURCE / "arrival_seconds.tif") as ds:

    arrival = ds.read(1)
    transform = ds.transform
    crs = ds.crs
    shape = ds.shape
    bounds = ds.bounds

    require(
        ds.tags().get("TIME_UNIT") == "SECONDS",
        "Unexpected arrival-time unit"
    )

    require(
        ds.tags().get("MODEL_CALIBRATION") == "EXPERIMENTAL",
        "Missing calibration metadata"
    )


def read_aligned(path):

    with rasterio.open(path) as ds:

        require(ds.shape == shape, f"Shape mismatch: {path}")

        require(ds.transform == transform,
                f"Transform mismatch: {path}")

        require(ds.crs == crs, f"CRS mismatch: {path}")

        return ds.read(1)


state = read_aligned(SOURCE / "fire_state.tif")

steps = read_aligned(SOURCE / "arrival_time.tif")

ignitions = read_aligned(SOURCE / "initial_ignitions.tif")

domain = read_aligned(DOMAIN)

elevation = read_aligned(DEM)

valid = domain == 1

reached = arrival >= 0

require(shape == (2456, 3782), "Unexpected grid shape")

require(crs.to_epsg() == 32644, "Unexpected CRS")

require(np.isfinite(arrival).all(), "Nonfinite arrival values")

require(
    np.isin(arrival, [-4, -3, -2, -1]).sum()
    + reached.sum() == arrival.size,
    "Unknown arrival values"
)

require(
    np.array_equal(reached, state == 1),
    "Fire-state and arrival mismatch"
)

require(
    np.array_equal(ignitions == 1, arrival == 0),
    "Initial ignition mismatch"
)

require(
    np.array_equal(
        arrival,
        np.where(steps >= 0, steps * 30.0, steps)
    ),
    "Physical arrival conversion mismatch"
)

require(
    np.array_equal(state == 4, ~valid),
    "Excluded domain mismatch"
)

require(
    np.array_equal(state == 3, arrival == -2),
    "Non-burnable mismatch"
)

require(
    np.array_equal(state == 0, arrival == -3),
    "Unburned state mismatch"
)

require(reached.sum() == 26880, "Incorrect reached count")

require(ignitions.sum() == 157, "Incorrect ignition count")

require(arrival.max() <= 1800, "Invalid arrival duration")

require(
    not np.any(valid & (elevation == -9999)),
    "Missing domain elevation"
)

pixel_area = abs(
    transform.a * transform.e
    - transform.b * transform.d
)

extent = (
    bounds.left,
    bounds.right,
    bounds.bottom,
    bounds.top
)

OUTPUT.mkdir()

print("Independent raster validation: PASS")

print("Pixel area:", pixel_area, "square metres")

print("Reached cells:", int(reached.sum()))

print(
    "Modelled reached area:",
    float(reached.sum() * pixel_area / 1e6),
    "square kilometres"
)


def save(fig, name):

    path = OUTPUT / name

    fig.savefig(
        path,
        dpi=240,
        bbox_inches="tight",
        pad_inches=0.18
    )

    plt.close(fig)

    print("Generated:", path.name)


def format_map(ax):

    ax.set_xlabel("UTM easting (km)")
    ax.set_ylabel("UTM northing (km)")

    formatter = FuncFormatter(
        lambda value, _: f"{value / 1000:.0f}"
    )

    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_formatter(formatter)

    ax.set_aspect("equal")


def disclaimer(fig):

    fig.text(
        0.5, 0.012,
        "Experimental model | Not an observed fire perimeter "
        "or operational prediction",
        ha="center",
        fontsize=9,
        color="#666666"
    )


def scale_bar(ax, length_km):

    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()

    x = xmin + 0.06 * (xmax - xmin)
    y = ymin + 0.07 * (ymax - ymin)

    length = length_km * 1000

    ax.plot(
        [x, x + length], [y, y],
        color="white",
        linewidth=6,
        solid_capstyle="butt",
        zorder=10
    )

    ax.plot(
        [x, x + length], [y, y],
        color="black",
        linewidth=3,
        solid_capstyle="butt",
        zorder=11
    )

    ax.text(
        x + length / 2,
        y + 0.018 * (ymax - ymin),
        f"{length_km:g} km",
        ha="center",
        fontsize=9,
        bbox=dict(
            facecolor="white",
            alpha=0.85,
            edgecolor="none"
        )
    )


# -----------------------------------------------------
# Figure 1: Categorical final fire-state map
# -----------------------------------------------------

state_colors = [
    "#a9bd91",  # Unburned
    "#d62728",  # Burning
    "#634536",  # Burned
    "#688da5",  # Non-burnable
    "#f5f5f5",  # Excluded
]

fig, ax = plt.subplots(figsize=(14, 9))

ax.imshow(
    state,
    extent=extent,
    cmap=ListedColormap(state_colors),
    norm=BoundaryNorm(
        np.arange(-0.5, 5.5, 1), 5
    ),
    interpolation="nearest"
)

ax.set_title(
    "Nainital | Final Modelled Wildfire Extent\n"
    "26 April 2024 | 15:00 IST | 30-minute simulation",
    fontsize=17,
    pad=15
)

ax.legend(
    handles=[
        Patch(color=state_colors[0], label="Unburned"),
        Patch(color=state_colors[1], label="Reached / burning"),
        Patch(color=state_colors[3], label="Non-burnable"),
        Patch(color=state_colors[4], label="Outside domain"),
    ],
    loc="upper left",
    framealpha=0.95
)

format_map(ax)

scale_bar(ax, 10)

disclaimer(fig)

save(fig, "01_final_fire_state.png")


# -----------------------------------------------------
# Terrain background and arrival-time colour scale
# -----------------------------------------------------

terrain = np.ma.masked_where(
    ~valid,
    elevation.astype(np.float32)
)

arrival_minutes = np.ma.masked_where(
    ~reached,
    arrival / 60.0
)

terrain_cmap = plt.get_cmap("terrain").copy()
terrain_cmap.set_bad("#f5f5f5")

fire_cmap = plt.get_cmap("YlOrRd").copy()
fire_cmap.set_bad((0, 0, 0, 0))

ir, ic = np.where(ignitions == 1)

ix = transform.c + (ic + 0.5) * transform.a
iy = transform.f + (ir + 0.5) * transform.e


def draw_arrival(ax):

    ax.imshow(
        terrain,
        extent=extent,
        cmap=terrain_cmap,
        vmin=210,
        vmax=2632,
        alpha=0.65,
        interpolation="nearest"
    )

    overlay = ax.imshow(
        arrival_minutes,
        extent=extent,
        cmap=fire_cmap,
        vmin=0,
        vmax=30,
        interpolation="nearest"
    )

    ax.scatter(
        ix, iy,
        s=5,
        color="#542137",
        linewidths=0,
        label="Initial ignition",
        zorder=5
    )

    format_map(ax)

    return overlay


# -----------------------------------------------------
# Figure 2: District-level arrival-time map
# -----------------------------------------------------

fig, ax = plt.subplots(figsize=(14, 9))

overlay = draw_arrival(ax)

ax.set_title(
    "Nainital | Modelled Wildfire Arrival Time\n"
    "Historical ignition, terrain and ERA5-driven propagation",
    fontsize=17,
    pad=15
)

fig.colorbar(
    overlay,
    ax=ax,
    shrink=0.72,
    pad=0.02,
    label="Elapsed arrival time (minutes)"
)

ax.legend(loc="upper left")

scale_bar(ax, 10)

disclaimer(fig)

save(fig, "02_district_arrival_time.png")


# -----------------------------------------------------
# Select a dense fire region for a detailed zoom
# -----------------------------------------------------

tile = 256

rows, cols = shape

best_count = -1
best_window = None

for r in range(0, rows, tile // 2):

    for c in range(0, cols, tile // 2):

        r1 = min(r + tile, rows)
        c1 = min(c + tile, cols)

        count = int(
            reached[r:r1, c:c1].sum()
        )

        if count > best_count:

            best_count = count

            best_window = (r, r1, c, c1)

r0, r1, c0, c1 = best_window

zoom = (
    transform.c + c0 * transform.a,
    transform.c + c1 * transform.a,
    transform.f + r1 * transform.e,
    transform.f + r0 * transform.e
)

print("Selected zoom window:", best_window)
print("Reached cells inside zoom:", best_count)


# -----------------------------------------------------
# Figure 3: Detailed local fire propagation
# -----------------------------------------------------

fig, ax = plt.subplots(figsize=(11, 9))

overlay = draw_arrival(ax)

ax.set_xlim(zoom[0], zoom[1])
ax.set_ylim(zoom[2], zoom[3])

ax.set_title(
    "Detailed Fire Cluster | Physical Arrival Time\n"
    "Automatically selected high-density reached-cell window",
    fontsize=15,
    pad=15
)

fig.colorbar(
    overlay,
    ax=ax,
    shrink=0.8,
    label="Elapsed arrival time (minutes)"
)

ax.legend(loc="upper left")

scale_bar(ax, 1)

disclaimer(fig)

save(fig, "03_detailed_fire_cluster.png")


# -----------------------------------------------------
# Figure 4: Six temporal progression maps
# -----------------------------------------------------

fig, axes = plt.subplots(
    2, 3,
    figsize=(16, 11)
)

for ax, minute in zip(
    axes.flat, [5, 10, 15, 20, 25, 30]
):

    active = (
        reached
        & (arrival <= minute * 60)
    )

    layer = np.ma.masked_where(
        ~active,
        np.ones(shape, dtype=np.uint8)
    )

    ax.imshow(
        terrain,
        extent=extent,
        cmap=terrain_cmap,
        vmin=210,
        vmax=2632,
        alpha=0.65,
        interpolation="nearest"
    )

    ax.imshow(
        layer,
        extent=extent,
        cmap=ListedColormap(["#d83a27"]),
        interpolation="nearest",
        vmin=0,
        vmax=1
    )

    ax.scatter(
        ix, iy,
        s=4,
        color="#542137",
        linewidths=0
    )

    ax.set_xlim(zoom[0], zoom[1])
    ax.set_ylim(zoom[2], zoom[3])

    count = int(
        active[r0:r1, c0:c1].sum()
    )

    ax.set_title(
        f"{minute:02d} minutes | {count:,} reached cells"
    )

    ax.set_xticks([])
    ax.set_yticks([])

fig.suptitle(
    "Historical Wildfire | Temporal Expansion\n"
    "Identical local geographical window at every timestamp",
    fontsize=19,
    fontweight="bold"
)

fig.subplots_adjust(
    top=0.87,
    bottom=0.06,
    wspace=0.07,
    hspace=0.16
)

disclaimer(fig)

save(fig, "04_temporal_progression.png")


# -----------------------------------------------------
# Figure 5: Actual fire growth and geographical area
# -----------------------------------------------------

times = np.arange(0, 1801, 30)

reached_times = np.sort(arrival[reached])

counts = np.searchsorted(
    reached_times,
    times,
    side="right"
)

areas = counts * pixel_area / 1e6

expected_counts = [
    157, 1702, 5277, 9893,
    15055, 20636, 26880
]

require(
    counts[::10].tolist() == expected_counts,
    "Arrival-derived growth differs from terminal results"
)

fig, axes = plt.subplots(
    1, 2,
    figsize=(15, 6)
)

for ax, values, label, color in [
    (
        axes[0], counts,
        "Cumulative reached cells",
        "#c0392b"
    ),
    (
        axes[1], areas,
        "Projected reached-cell area (km²)",
        "#d97732"
    )
]:

    ax.plot(
        times / 60,
        values,
        color=color,
        linewidth=2.8
    )

    ax.fill_between(
        times / 60,
        values,
        color=color,
        alpha=0.13
    )

    ax.scatter(
        times[::10] / 60,
        values[::10],
        color=color,
        s=28,
        zorder=3
    )

    ax.set_xlabel("Elapsed simulation time (minutes)")
    ax.set_ylabel(label)
    ax.grid(alpha=0.2)

    ax.set_xlim(0, 30)
    ax.set_ylim(bottom=0)

axes[0].annotate(
    f"{counts[-1]:,}",
    (30, counts[-1]),
    xytext=(-12, 8),
    textcoords="offset points",
    ha="right",
    fontweight="bold"
)

axes[1].annotate(
    f"{areas[-1]:.2f} km²",
    (30, areas[-1]),
    xytext=(-12, 8),
    textcoords="offset points",
    ha="right",
    fontweight="bold"
)

fig.suptitle(
    "Nainital | Modelled Fire Growth Analysis",
    fontsize=18,
    fontweight="bold"
)

fig.tight_layout(rect=(0, 0.06, 1, 0.92))

disclaimer(fig)

save(fig, "05_fire_growth_analysis.png")


# -----------------------------------------------------
# Machine-readable numerical results
# -----------------------------------------------------

with (OUTPUT / "fire_growth.csv").open(
    "w", newline=""
) as file:

    writer = csv.writer(file)

    writer.writerow([
        "elapsed_seconds",
        "elapsed_minutes",
        "reached_cells",
        "projected_reached_area_km2",
        "newly_reached_cells"
    ])

    previous = 0

    for t, count, area in zip(times, counts, areas):

        writer.writerow([
            int(t),
            float(t / 60),
            int(count),
            f"{area:.9f}",
            int(count - previous)
        ])

        previous = count


print("\n========== FINAL VISUALIZATION SUMMARY ==========")

print("Generated figures: 5")

print("CSV records:", len(times))

print("Initial reached cells:", counts[0])

print("Final reached cells:", counts[-1])

print("Final projected area km2:", areas[-1])

print("Growth checkpoint validation: PASS")

print("Original GeoTIFF files unchanged")

print("Output:", OUTPUT)

print("\nENVIRONMENTAL VISUALIZATION COMPLETE")
