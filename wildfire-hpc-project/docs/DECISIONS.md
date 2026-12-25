# Decision Log

| Date | Decision | Rationale / status |
|---|---|---|
| 2026-12-11 | Use Nainital district, Uttarakhand as the working study area | Forested mountainous terrain supports investigation of wind, slope, and settlement exposure. Confirm final subregion after data coverage inspection. |
| 2026-12-11 | Use historical satellite fire observations plus land-cover, terrain, weather, and asset layers | Supports a real-data, reproducible HPC prototype. |
| 2026-12-11 | Sequential C++ baseline first; OpenMP and MPI next | Enables correctness comparison before parallel optimization. |
| 2026-12-11 | CUDA is conditional on GPU access | GPU allocation/access is not yet confirmed. |
| 2026-12-11 | Use double buffering for grid updates | Prevents within-timestep cascading ignition and order-dependent updates. |

## Historical integration decisions - 25 December 2026

| Decision | Rationale |
|---|---|
| Python-based geospatial preprocessing | Keep the HPC core independent of geospatial transformation overhead. |
| Nominal and high-confidence detections | Conservative preliminary observation filtering. |
| Representative detection centroid cell | Reproducible baseline without claiming exact satellite footprint coverage. |
| Half-open initialization time window | Avoid temporal leakage from later observations. |
| District-wide multi-source baseline | Establish integration correctness before event-specific calibration. |
| All-or-nothing ignition validation | Prevent partially initialized simulation states. |
| Preserve persistent burning | Maintain compatibility with the original verified spread model. |
| Independent multi-source BFS | Verify arrival records and state correctness. |
| Separate historical executable | Preserve the original geographical regression executable. |
