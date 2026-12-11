# HPC-Based Wildfire Spread Simulation and Early Warning System

A research prototype that combines geospatial and environmental data with a parallel wildfire-spread simulator to estimate potential fire progression and identify exposed settlements, roads, and critical assets.

> **Status:** Foundation / data acquisition planning  
> **Study area (provisional lock):** Nainital district, Uttarakhand, India  
> **Project start:** 11 December 2026

## Objectives

- Build a reproducible wildfire-spread model in C++.
- Incorporate fuel/land-cover, terrain slope, and wind direction/speed.
- Compare a sequential baseline with OpenMP and MPI implementations.
- Evaluate CUDA only if usable GPU access is confirmed on the assigned HPC system.
- Estimate conditional fire-arrival windows and summarize potentially exposed assets.

## Repository layout

```text
wildfire-hpc-project/
├── configs/              # Model and experiment configuration
├── data/
│   ├── raw/               # Original downloads (not committed)
│   ├── processed/         # Clipped/reprojected model-ready data (not committed)
│   └── external/          # External reference data (not committed)
├── docs/                 # Scope, data, methodology, architecture
├── include/              # C++ headers
├── results/               # Figures, metrics and run logs
├── scripts/               # Data preparation and utility scripts
├── src/                   # C++ implementation
├── tests/                 # Unit and regression tests
└── README.md
```

## Initial technology plan

- **Core:** C++17 or newer
- **Parallelism:** OpenMP, MPI; CUDA subject to GPU availability
- **Geospatial preprocessing:** GDAL/OGR, PROJ, QGIS and/or Python tooling
- **Data formats:** GeoTIFF, CSV, NetCDF, GeoPackage/GeoJSON
- **Version control:** Git

## First milestones

1. Confirm study boundary and obtain small representative data subsets.
2. Build a common projected grid and align all raster inputs.
3. Implement and test a sequential double-buffered spread model.
4. Add wind and terrain effects with explicit, documented assumptions.
5. Parallelize and benchmark; validate output and limitations.

## Reproducibility and limitations

This is a decision-support **prototype**, not an operational warning service. Fire detections are satellite observations, not exact ignition times or complete fire perimeters. Spread estimates depend on simplified fuel, weather, terrain, and model assumptions. Every result must include its input-data period, spatial resolution, model parameters, and limitations.

See [`docs/`](docs/) for project scope, data sources, methodology, and architecture.
