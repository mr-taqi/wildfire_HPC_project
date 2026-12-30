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

## Geographical output decisions - 26 December 2026

| Decision | Rationale |
|---|---|
| GeoTIFF output | Preserve georeferencing and support GIS tools. |
| Separate state, arrival and ignition layers | Keep output semantics independently interpretable. |
| No output NoData value | Preserve explicit simulation state and sentinel codes. |
| Lossless compression | Reduce storage without changing pixel values. |
| Full pixel read-back validation | Detect output corruption or encoding errors. |
| Optional output directory | Maintain existing command-line compatibility. |
| Output outside propagation timing | Avoid mixing disk I/O with computational runtime. |
| Reconstruct progression from arrival records | Avoid storing a complete raster for every timestep. |
| Local progression figures | Improve visual interpretation without altering simulation physics. |
| Track selected figures and manifests | Preserve reproducible presentation evidence. |
| Ignore generated GeoTIFFs | Avoid committing regenerable raster datasets. |

## Historical weather decisions - 26 December 2026

| Decision | Rationale |
|---|---|
| ERA5 hourly single-level reanalysis | Historical atmospheric coverage. |
| Four original weather variables | Initial environmental data contract. |
| Native weather resolution retained | Avoid expanded hourly raster storage. |
| Bilinear spatial interpolation | Continuous interpolation of native fields. |
| Linear temporal interpolation | Weather access between recorded hours. |
| Interpolate original components first | Avoid circular-angle and nonlinear interpolation errors. |
| Precomputed geographical mapping | Avoid repeated coordinate transformations. |
| Float32 mapping and Float64 arithmetic | Balance storage and numerical consistency. |
| Little-endian versioned binary | Portable lightweight C++ input. |
| Separate native weather snapshot | Avoid repeated temporal calculations per cell. |
| Reject out-of-coverage queries | Avoid silent weather extrapolation. |
| Preserve deterministic reference | Maintain regression and correctness baseline. |

## Environmental propagation decisions - 26 December 2026

| Decision | Rationale |
|---|---|
| Separate environmental spread module | Independent rate validation |
| Preserve original baseline | Regression reference |
| Receiving-cell fuel and weather | Consistent target-centred evaluation |
| Directional elevation gradient | Direct terrain influence |
| Wind-eligible diagonals | Preserve four-neighbour calm baseline |
| No diagonal corner-cutting | Respect barriers |
| Independent incoming-edge progress | Prevent premature combined ignition |
| Pause temporarily ineligible diagonals | Retain accumulated travel |
| Persistent burning | Initial experimental simplification |
| Fixed configurable timestep | Explicit physical time accumulation |
| Timestep-boundary ignition | Preserve synchronous updates |
| Mathematical handbook | Traceability and project understanding |

## Full geographical environmental decisions — 27 December 2026

| Decision | Rationale |
|---|---|
| Separate Int16 reader; preserve Byte input | Maintain existing behaviour and signed DEM values |
| Reuse geographical classification | Avoid conflicting state rules |
| Require north-up metric projected grids | Preserve physical distance assumptions |
| Reject missing burnable elevation; neutralize missing non-burnable and excluded terrain | Avoid invalid gradients while preserving categorical barriers |
| Separate historical environmental executable | Preserve deterministic reference |
| Transfer environment vector by move | Avoid unnecessary large copies |
| Interval-beginning weather snapshots | Explicit temporal integration convention |
| Configurable integer duration and timestep | Controlled numerical comparisons |
| Optional physical GeoTIFF output | Separate computation from disk I/O |
| Preserve steps and seconds, negative sentinels, Float64 physical output | Traceability and numerical semantics |
| Experimental calibration metadata | Distinguish numerical output from operational prediction |
| Python visualization and fixed local comparison window | Preserve numerical outputs and compare identical geographical regions |
| Compare all timestep pairs; exclude seeds from arrival discrepancy | Avoid treating finer run as ground truth or diluting propagated-cell statistics |
| Provisional 15-second configuration | Measured numerical resolution/cost compromise |
| Archive original and corrected growth tables | Preserve evidence and clarify seed accounting |
| Preserve figures, logs, tables and hashes | Reproducibility and presentation evidence |
| Separate preliminary observations from repeated benchmarks | Defensible HPC performance evaluation |

## Experiment 009 - OpenMP decisions

Preserve the sequential default and historical CLI.

Use optional CMake OpenMP support and a runtime backend selector.

Use static row scheduling, independent target ownership and
deterministic candidate merging.

Retain sequential weather-provider calls.

Require exact output equivalence before benchmarking.

Use ten measured repetitions and median performance metrics.

Preserve Experiment 008 geographical outputs.

Proceed to MPI instead of adding unnecessary optimization
complexity to the validated OpenMP baseline.

## Experiment 010 - MPI decisions

| Decision | Rationale |
|---|---|
| Contiguous row decomposition | Balanced ownership and adjacent-rank communication |
| Blocking MPI_Sendrecv | Straightforward validated boundary exchange |
| Static fuel and elevation halos | Avoid redundant static communication |
| Dynamic fire-state halos | Preserve synchronous propagation |
| Reuse EnvironmentalSpread | Preserve existing physical formulas |
| Replicated weather mapping | Preserve validated global-index sampling |
| Portable geographical binary | GDAL-independent cluster execution |
| Collective MPI-IO | Avoid centralized output gathering |
| Separate GeoTIFF reconstruction | Preserve geographical output contract |
| Controlled TCP transport | Verified two-node execution |
| Four-CPU formal experiments | Respect training QoS restrictions |
| Python wait4 memory measurement | GNU time absent on compute nodes |
| Five measured repetitions | Resource-conscious experiment |
| Median propagation runtime | Consistent scaling reference |
| Isolated synthetic weak scaling tiles | Equivalent local computational workloads |
| Preserve raw evidence privately | Avoid unnecessary infrastructure disclosure |
| Independent CUDA backend | Preserve validated CPU implementations |

Communication optimization, distributed weather storage,
hybrid MPI/OpenMP execution and larger-scale testing remain
possible future improvements, not current requirements.

## Experiment 011 CUDA engineering decisions

- Preserve the existing environmental model, synchronous state transitions
  and independent directional progress.
- Use double precision and disable CUDA fused multiply-add contraction.
- Reuse host weather sampling and portable binary inputs.
- Keep CUDA optional for CPU-only builds.
- Compile on PARAM login02 and execute through Slurm on rdgpu01.
- Retain direct GCC/NVCC compilation because CMake was unavailable.
- Compare portable sequential and CUDA on the same node with identical inputs
  and output contracts; report propagation and application speedups separately.
- Distinguish imported evidence from actual execution.
- Preserve selected records in Git and keep original large archives externally.

Physical calibration is outside the demonstrated computational equivalence.
