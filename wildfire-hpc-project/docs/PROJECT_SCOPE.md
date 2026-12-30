# Project Scope and Research Questions

## Working title
HPC-Based Wildfire Spread Simulation and Early Warning Decision-Support Prototype

## Study area
Nainital district, Uttarakhand, India. This is the selected working study area because it offers forested, mountainous terrain where slope and wind can influence spread and where exposure of settlements and roads is relevant. The exact model domain will be a clearly documented forested subregion or clipped district extent, chosen after inspecting fire detections, land cover, terrain, and data coverage. Do not silently treat the entire administrative district as uniformly combustible.

## Problem
Wildfire response benefits from understanding where a detected fire could plausibly spread under specified environmental conditions and which nearby assets may be exposed. This project develops a computational prototype to explore those scenarios using historical observations and geospatial inputs.

## Objectives
1. Prepare aligned geospatial inputs for land cover/fuel proxy, elevation/slope, wind, historical fire detections, and exposed assets.
2. Implement a sequential C++ cellular spread model using separate current/next state buffers to avoid update-order artefacts.
3. Extend spread to account for wind direction/speed, terrain slope, and fuel class through transparent simplified rules.
4. Compare sequential and parallel results for correctness and performance using OpenMP and MPI.
5. Produce scenario maps, conditional arrival-time estimates, and exposure summaries.

## Research questions
- How do wind and terrain alter simulated spread direction and rate relative to an isotropic baseline?
- Can the parallel implementations reproduce the sequential model's results within defined tolerances?
- What speedup and efficiency are achieved across grid sizes and process/thread counts?
- Which mapped settlements, roads, and facilities fall within simulated exposure zones?

## Scope boundaries
- Historical/offline analysis, not live operational dispatch or certified public warning.
- Satellite active-fire detections are evidence of observed thermal anomalies, not complete fire perimeters or exact ignition times.
- Initial fuel representation will use land-cover classes as proxies unless a defensible local fuel dataset is found.
- CUDA is optional and depends on confirmed GPU allocation/access.
- Arrival time is conditional on model assumptions and must be presented as an estimate/range, not a prediction guarantee.

## Deliverables
- Reproducible data-preparation workflow and metadata.
- Sequential C++ reference simulator.
- OpenMP and MPI variants with correctness/performance comparison.
- Optional CUDA prototype if GPU access is available.
- Maps and report documenting assumptions, validation, results, and limitations.

## Implementation status — 30 December 2026

The original objectives and scope above are retained as the project plan.
The complete clipped Nainital district grid, with excluded and non-burnable
cells preserved, is the validated historical numerical domain. Sequential,
OpenMP, MPI and optional CUDA implementations have been computationally
validated and benchmarked for the tested workloads. GPU access was confirmed
on PARAM Rudra, and the direct CUDA build and live workflow were validated.

Geographical fire-state and conditional arrival-time maps are available.
Independent observed spread calibration, asset-specific exposure and
operational warning/action recommendations are not demonstrated deliverables
of the current computational checkpoint.
