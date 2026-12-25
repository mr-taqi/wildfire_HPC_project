"""Generate verified geographical wildfire simulation figures."""

import csv
import hashlib
import json

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from matplotlib.colors import (
    ListedColormap,
    BoundaryNorm,
    LightSource,
)

from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

from osgeo import gdal, osr


gdal.UseExceptions()
osr.UseExceptions()

ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    ROOT / "results/geospatial/experiment_004"
)

OUTPUT = (
    ROOT / "results/figures/experiment_004"
)

DOMAIN = (
    ROOT / "data/processed/simulation"
    / "nainital_simulation_domain_mask.tif"
)

DEM = (
    ROOT / "data/processed/elevation"
    / "nainital_dem_utm44n.tif"
)

STEPS = 10

EXPECTED_IGNITIONS = 157
EXPECTED_REACHED = 26200

NAVY = "#172B4D"
GREEN = "#52796F"
RED = "#C62828"
ORANGE = "#EA580C"
GRAY = "#64748B"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelcolor": NAVY,
    "text.color": NAVY,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
})


def require(condition, message):

    if not condition:
        raise RuntimeError(message)


def read(path):

    ds = gdal.Open(
        str(path), gdal.GA_ReadOnly
    )

    require(
        ds.RasterCount == 1,
        f"Expected single-band raster: {path}"
    )

    return ds, ds.GetRasterBand(1).ReadAsArray()


def check_alignment(reference, candidate):

    require(
        reference.RasterXSize == candidate.RasterXSize
        and
        reference.RasterYSize == candidate.RasterYSize,
        "Raster dimensions differ"
    )

    require(
        reference.GetGeoTransform()
        == candidate.GetGeoTransform(),
        "Raster geotransforms differ"
    )

    first = reference.GetSpatialRef()
    second = candidate.GetSpatialRef()

    first.SetAxisMappingStrategy(
        osr.OAMS_TRADITIONAL_GIS_ORDER
    )

    second.SetAxisMappingStrategy(
        osr.OAMS_TRADITIONAL_GIS_ORDER
    )

    require(
        bool(first.IsSame(second)),
        "Raster coordinate systems differ"
    )


def save(fig, filename):

    path = OUTPUT / filename

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.18,
    )

    plt.close(fig)

    require(
        path.is_file() and path.stat().st_size > 0,
        f"Figure generation failed: {filename}"
    )

    print(
        "Created:",
        path.relative_to(ROOT)
    )


def km_formatter(value, position):

    return f"{value / 1000:.0f}"


def format_map(ax, show_labels=True):

    ax.set_aspect("equal")

    span = abs(
        ax.get_xlim()[1] - ax.get_xlim()[0]
    )

    decimals = 2 if span < 5000 else 0

    formatter = FuncFormatter(
        lambda value, position:
            f"{value / 1000:.{decimals}f}"
    )

    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_formatter(formatter)

    if show_labels:

        ax.set_xlabel("UTM Easting (km)")
        ax.set_ylabel("UTM Northing (km)")

    ax.tick_params(
        labelsize=8,
        colors=GRAY,
    )

    for spine in ax.spines.values():
        spine.set_color("#CBD5E1")


def north_arrow(ax):

    ax.annotate(
        "N",
        xy=(0.96, 0.96),
        xytext=(0.96, 0.85),
        xycoords="axes fraction",
        ha="center",
        va="center",
        fontsize=11,
        fontweight="bold",
        arrowprops={
            "arrowstyle": "-|>",
            "color": NAVY,
            "lw": 1.5,
        }
    )


def scale_bar(ax, length=10000):

    xmin, xmax = ax.get_xlim()
    ymin, ymax = ax.get_ylim()

    if xmax - xmin < length * 2:

        length = 100

    x = xmin + 0.06 * (xmax - xmin)
    y = ymin + 0.06 * (ymax - ymin)

    ax.plot(
        [x, x + length],
        [y, y],
        color=NAVY,
        linewidth=3,
        solid_capstyle="butt",
        zorder=10,
    )

    label = (
        f"{length / 1000:g} km"
        if length >= 1000
        else f"{length} m"
    )

    ax.text(
        x + length / 2,
        y + 0.018 * (ymax - ymin),
        label,
        fontsize=9,
        fontweight="bold",
        ha="center",
        zorder=10,
    )


def footer(fig):

    fig.text(
        0.5,
        0.012,
        "NASA FIRMS VIIRS | ESA WorldCover | SRTM | "
        "Experiment 004\n"
        "Deterministic engineering baseline; "
        "physical time remains uncalibrated.",
        ha="center",
        fontsize=8,
        color=GRAY,
    )


def main():

    require(
        not OUTPUT.exists(),
        f"Figure directory already exists: {OUTPUT}"
    )

    print("========== LOAD GEOGRAPHICAL INPUTS ==========")

    arrival_ds, arrival = read(
        SOURCE / "arrival_time.tif"
    )

    state_ds, states = read(
        SOURCE / "fire_state.tif"
    )

    ignition_ds, ignitions = read(
        SOURCE / "initial_ignitions.tif"
    )

    domain_ds, domain = read(DOMAIN)

    dem_ds, elevation = read(DEM)

    for ds in (
        state_ds,
        ignition_ds,
        domain_ds,
        dem_ds,
    ):

        check_alignment(arrival_ds, ds)

    require(
        arrival.shape == (2456, 3782),
        "Unexpected simulation dimensions"
    )

    require(
        arrival_ds.GetMetadataItem(
            "SIMULATION_TIMESTEP"
        ) == str(STEPS),
        "Unexpected final simulation timestep"
    )

    require(
        arrival_ds.GetMetadataItem("TIME_UNIT")
        == "UNCALIBRATED_SIMULATION_STEP",
        "Unexpected physical time metadata"
    )

    require(
        np.count_nonzero(ignitions == 1)
        == EXPECTED_IGNITIONS,
        "Unexpected ignition count"
    )

    require(
        np.count_nonzero(arrival >= 0)
        == EXPECTED_REACHED,
        "Unexpected reached-cell count"
    )

    require(
        np.array_equal(
            ignitions == 1,
            arrival == 0
        ),
        "Initial ignition mismatch"
    )

    require(
        np.array_equal(
            states == 1,
            arrival >= 0
        ),
        "Fire state and arrival mismatch"
    )

    gt = arrival_ds.GetGeoTransform()

    require(
        gt[2] == 0 and gt[4] == 0
        and gt[1] > 0 and gt[5] < 0,
        "Visualization requires north-up raster"
    )

    rows, cols = arrival.shape

    xmin = gt[0]
    xmax = xmin + cols * gt[1]

    ymax = gt[3]
    ymin = ymax + rows * gt[5]

    extent = (xmin, xmax, ymin, ymax)

    cell_area = abs(gt[1] * gt[5])

    valid = domain == 1

    nodata = (
        dem_ds.GetRasterBand(1)
        .GetNoDataValue()
    )

    dem_valid = np.isfinite(elevation)

    if nodata is not None:

        dem_valid &= elevation != nodata

    require(
        np.all(dem_valid[valid]),
        "Invalid terrain inside simulation domain"
    )

    elevation = elevation.astype(np.float32)

    elevation[~dem_valid] = np.median(
        elevation[valid]
    )

    # Terrain background is visualization only.
    # It does not modify the simulation physics.

    light = LightSource(
        azdeg=315,
        altdeg=45,
    )

    terrain = light.hillshade(
        elevation,
        vert_exag=1,
        dx=gt[1],
        dy=abs(gt[5]),
    ).astype(np.float32)

    terrain[~valid] = np.nan

    terrain_cmap = plt.get_cmap("Greys_r").copy()
    terrain_cmap.set_bad("white")

    arrival_cmap = (
        plt.get_cmap("YlOrRd_r", STEPS + 1)
        .copy()
    )

    arrival_cmap.set_bad(
        (0, 0, 0, 0)
    )

    arrival_norm = BoundaryNorm(
        np.arange(-0.5, STEPS + 1.5),
        arrival_cmap.N,
    )

    masked_arrival = np.ma.masked_where(
        arrival < 0,
        arrival
    )

    ignition_rows, ignition_cols = np.where(
        ignitions == 1
    )

    ignition_x = (
        xmin + (ignition_cols + 0.5) * gt[1]
    )

    ignition_y = (
        ymax + (ignition_rows + 0.5) * gt[5]
    )

    new = np.array([
        np.count_nonzero(arrival == t)
        for t in range(STEPS + 1)
    ])

    cumulative = np.cumsum(new)

    require(
        cumulative[-1] == EXPECTED_REACHED,
        "Arrival histogram mismatch"
    )

    OUTPUT.mkdir(
        parents=True,
        exist_ok=False,
    )

    def terrain_background(ax):

        ax.imshow(
            terrain,
            cmap=terrain_cmap,
            vmin=0,
            vmax=1,
            extent=extent,
            origin="upper",
            interpolation="nearest",
            alpha=0.78,
        )

    print("Input validation: PASS")

    # --------------------------------------------------
    # Figure 01: historical ignition locations
    # --------------------------------------------------

    fig, ax = plt.subplots(
        figsize=(12, 8)
    )

    terrain_background(ax)

    ax.scatter(
        ignition_x,
        ignition_y,
        s=18,
        color=RED,
        edgecolor="white",
        linewidth=0.45,
        zorder=5,
    )

    ax.set_title(
        "Historical Satellite-Derived Ignition Locations",
        pad=15,
    )

    ax.legend(
        handles=[
            Line2D(
                [0], [0],
                marker="o",
                linestyle="none",
                color=RED,
                label="157 initial burning cells",
            )
        ],
        loc="lower right",
    )

    format_map(ax)
    north_arrow(ax)
    scale_bar(ax)

    footer(fig)

    fig.subplots_adjust(bottom=0.13)

    save(fig, "01_historical_ignitions.png")

    # --------------------------------------------------
    # Figure 02: categorical final fire state
    # --------------------------------------------------

    state_colors = [
        "#D4E7D4",
        "#C62828",
        "#78350F",
        "#64748B",
        "#FFFFFF",
    ]

    state_cmap = ListedColormap(
        state_colors
    )

    fig, ax = plt.subplots(
        figsize=(12, 8)
    )

    ax.imshow(
        states,
        cmap=state_cmap,
        vmin=-0.5,
        vmax=4.5,
        extent=extent,
        origin="upper",
        interpolation="nearest",
    )

    ax.set_title(
        "Geographical Fire State After 10 Timesteps",
        pad=15,
    )

    labels = [
        "Unburned",
        "Burning / reached",
        "Burned (0 cells)",
        "Non-burnable",
        "Excluded",
    ]

    ax.legend(
        handles=[
            Patch(
                facecolor=color,
                edgecolor="#CBD5E1",
                label=label,
            )
            for color, label in zip(
                state_colors, labels
            )
        ],
        loc="lower right",
        fontsize=9,
    )

    format_map(ax)
    north_arrow(ax)
    scale_bar(ax)

    footer(fig)

    fig.subplots_adjust(bottom=0.13)

    save(fig, "02_final_fire_state.png")

    # --------------------------------------------------
    # Figure 03: first arrival timestep
    # --------------------------------------------------

    fig, ax = plt.subplots(
        figsize=(12, 8)
    )

    terrain_background(ax)

    layer = ax.imshow(
        masked_arrival,
        cmap=arrival_cmap,
        norm=arrival_norm,
        extent=extent,
        origin="upper",
        interpolation="nearest",
    )

    ax.set_title(
        "Simulated First Fire Arrival Across Nainital",
        pad=15,
    )

    colorbar = fig.colorbar(
        layer,
        ax=ax,
        ticks=np.arange(STEPS + 1),
        shrink=0.74,
        pad=0.025,
    )

    colorbar.set_label(
        "First arrival timestep"
    )

    format_map(ax)
    north_arrow(ax)
    scale_bar(ax)

    footer(fig)

    fig.subplots_adjust(bottom=0.13)

    save(fig, "03_fire_arrival_time.png")

    # Select the initial source whose nearby window
    # contains the largest reached-cell population.

    radius = 35

    def local_count(r, c):

        return np.count_nonzero(
            arrival[
                max(0, r - radius):
                min(rows, r + radius + 1),
                max(0, c - radius):
                min(cols, c + radius + 1),
            ] >= 0
        )

    best = max(
        zip(ignition_rows, ignition_cols),
        key=lambda p: local_count(*p),
    )

    r, c = map(int, best)

    r0 = max(0, r - radius)
    r1 = min(rows, r + radius + 1)

    c0 = max(0, c - radius)
    c1 = min(cols, c + radius + 1)

    zoom_extent = (
        xmin + c0 * gt[1],
        xmin + c1 * gt[1],
        ymax + r1 * gt[5],
        ymax + r0 * gt[5],
    )


    # --------------------------------------------------
    # Figure 04: geographical progression panels
    # --------------------------------------------------

    fig, axes = plt.subplots(
        2, 3,
        figsize=(17, 9),
    )

    for ax, step in zip(
        axes.flat,
        [0, 2, 4, 6, 8, 10],
    ):

        local_terrain_panel = terrain[
            r0:r1, c0:c1
        ]

        local_arrival_panel = arrival[
            r0:r1, c0:c1
        ]

        ax.imshow(
            local_terrain_panel,
            cmap=terrain_cmap,
            extent=zoom_extent,
            origin="upper",
            interpolation="nearest",
            vmin=0,
            vmax=1,
        )

        reached = (
            (local_arrival_panel >= 0)
            & (local_arrival_panel <= step)
        )

        layer = np.ma.masked_where(
            ~reached,
            local_arrival_panel
        )

        image = ax.imshow(
            layer,
            cmap=arrival_cmap,
            norm=arrival_norm,
            extent=zoom_extent,
            origin="upper",
            interpolation="nearest",
        )

        ax.set_title(
            f"Step {step} | "
            f"{np.count_nonzero(reached):,} local cells",
            fontsize=12,
        )

        format_map(
            ax,
            show_labels=False,
        )

    fig.suptitle(
        "Simulated Wildfire Progression | Nainital Local Region",
        fontsize=20,
        fontweight="bold",
    )

    footer(fig)

    fig.subplots_adjust(
        top=0.88,
        bottom=0.09,
        wspace=0.22,
        hspace=0.23,
        right=0.88,
    )

    cax = fig.add_axes(
        [0.91, 0.23, 0.018, 0.54]
    )

    colorbar = fig.colorbar(
        image,
        cax=cax,
        ticks=np.arange(STEPS + 1),
    )

    colorbar.set_label(
        "First arrival timestep"
    )

    save(fig, "04_geographical_progression.png")

    # --------------------------------------------------
    # Figure 05: propagation growth curve
    # --------------------------------------------------

    fig, ax = plt.subplots(
        figsize=(12, 7)
    )

    steps = np.arange(STEPS + 1)

    theoretical = (
        EXPECTED_IGNITIONS
        * (1 + 2 * steps * (steps + 1))
    )

    ax.bar(
        steps,
        new,
        color=ORANGE,
        alpha=0.85,
        label="Newly reached cells",
    )

    ax.plot(
        steps,
        cumulative,
        color=RED,
        marker="o",
        linewidth=2.7,
        label="Simulated cumulative reached cells",
    )

    ax.plot(
        steps,
        theoretical,
        color=GRAY,
        linestyle="--",
        linewidth=1.8,
        label="Theoretical upper bound",
    )

    ax.annotate(
        f"{cumulative[-1]:,} cells",
        xy=(STEPS, cumulative[-1]),
        xytext=(7.1, cumulative[-1] + 2800),
        fontweight="bold",
        color=RED,
        arrowprops={
            "arrowstyle": "->",
            "color": RED,
        },
    )

    ax.set_title(
        "Multi-Source Wildfire Propagation Growth",
        pad=16,
    )

    ax.set_xlabel(
        "Simulation timestep (uncalibrated)"
    )

    ax.set_ylabel("Number of cells")

    ax.set_xticks(steps)

    ax.grid(
        axis="y",
        alpha=0.25,
    )

    ax.legend(loc="upper left")

    footer(fig)

    fig.subplots_adjust(bottom=0.17)

    save(fig, "05_propagation_growth.png")

    # --------------------------------------------------
    # Figure 06: local detailed propagation
    # --------------------------------------------------

    fig, axes = plt.subplots(
        1, 2,
        figsize=(13, 6),
    )

    local_arrival = arrival[
        r0:r1, c0:c1
    ]

    local_terrain = terrain[
        r0:r1, c0:c1
    ]

    for ax, step in zip(
        axes,
        [4, 10],
    ):

        ax.imshow(
            local_terrain,
            cmap=terrain_cmap,
            extent=zoom_extent,
            origin="upper",
            interpolation="nearest",
        )

        local_reached = (
            (local_arrival >= 0)
            & (local_arrival <= step)
        )

        layer = ax.imshow(
            np.ma.masked_where(
                ~local_reached,
                local_arrival
            ),
            cmap=arrival_cmap,
            norm=arrival_norm,
            extent=zoom_extent,
            origin="upper",
            interpolation="nearest",
        )

        ax.set_title(
            f"Local propagation | Step {step}"
        )

        format_map(ax)
        north_arrow(ax)
        scale_bar(ax, length=500)

    fig.suptitle(
        "Detailed Spatial Fire Propagation",
        fontsize=18,
        fontweight="bold",
    )

    cax = fig.add_axes(
        [0.91, 0.25, 0.018, 0.50]
    )

    colorbar = fig.colorbar(
        layer,
        cax=cax,
        ticks=np.arange(STEPS + 1),
    )

    colorbar.set_label(
        "First arrival timestep"
    )

    footer(fig)

    fig.subplots_adjust(
        top=0.85,
        bottom=0.16,
        right=0.87,
        wspace=0.28,
    )

    save(fig, "06_local_fire_propagation.png")

    # --------------------------------------------------
    # Numerical results and figure provenance
    # --------------------------------------------------

    csv_path = OUTPUT / "propagation_statistics.csv"

    with csv_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.writer(file, lineterminator="\n")

        writer.writerow([
            "timestep",
            "new_cells",
            "cumulative_cells",
            "modelled_reached_area_km2",
        ])

        for step in range(STEPS + 1):

            writer.writerow([
                step,
                int(new[step]),
                int(cumulative[step]),
                float(
                    cumulative[step]
                    * cell_area / 1e6
                ),
            ])

    manifest = {
        "experiment": "004",
        "crs": "EPSG:32644",
        "grid_rows": rows,
        "grid_cols": cols,
        "initial_ignitions": EXPECTED_IGNITIONS,
        "final_reached_cells": EXPECTED_REACHED,
        "simulation_timesteps": STEPS,
        "physical_timestep_minutes": None,
        "modelled_reached_area_km2": float(
            cumulative[-1] * cell_area / 1e6
        ),
        "local_zoom_center": {
            "row": r,
            "col": c,
        },
        "input_rasters_sha256": {
            name: hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for name, path in {
                "arrival_time": SOURCE / "arrival_time.tif",
                "fire_state": SOURCE / "fire_state.tif",
                "initial_ignitions": SOURCE / "initial_ignitions.tif",
                "domain": DOMAIN,
                "elevation": DEM,
            }.items()
        },
        "generated_files_sha256": {
            path.name: hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in sorted(OUTPUT.iterdir())
            if path.is_file()
        },
    }

    (OUTPUT / "visualization_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\n========== VISUALIZATION SUMMARY ==========")

    print("Initial ignition cells:", EXPECTED_IGNITIONS)
    print("Final reached cells:", cumulative[-1])
    print("Local zoom centre:", r, c)

    print(
        "Modelled reached-cell area (km2):",
        cumulative[-1] * cell_area / 1e6
    )

    print("Generated PNG figures:", len(
        list(OUTPUT.glob("*.png"))
    ))

    require(
        len(list(OUTPUT.glob("*.png"))) == 6,
        "Expected six generated figures"
    )

    print("Physical time: UNCALIBRATED")

    print("\nALL VISUALIZATIONS GENERATED SUCCESSFULLY")


if __name__ == "__main__":
    main()
