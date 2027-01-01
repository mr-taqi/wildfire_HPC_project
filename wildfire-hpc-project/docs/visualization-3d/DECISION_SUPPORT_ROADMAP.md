# From HPC wildfire spread simulation to experimental decision support

Proposed scope revision, 2027-01-02 IST. This is a plan, not a claim of completed capability. No source code changes to the propagation engine are included in this checkpoint.

## Current contribution and gap

The current Nainital engine uses aligned elevation, fuel, domain mask and FIRMS initialization, with a sequential reference and parallel OpenMP/MPI/CUDA development reported in project history. The protected environmental CUDA baseline is the source of truth; consult its experiment evidence before quoting actual speedups, hardware or scaling results. The present 3D program reads Experiment 008 outputs and displays precomputed arrival times. It does not run a live propagation engine or predict when/where ignition will occur. The 157 historical initialization cells are not evidence of simultaneous ignition in a real incident. The 30 s model step is experimental, not yet physically calibrated. Numerical consistency alone cannot establish forecast skill.

HPC contribution: reduce time-to-solution of a geospatial propagation workload, and eventually of independent scenario evaluations under uncertain conditions. Added visual detail does not demonstrate HPC speedup. Existing operational systems already provide probabilistic spread and decision support; do not claim the general idea is novel. The project target is a reproducible, parallel, regional research prototype with measured turnaround and explicitly qualified outputs.

## Proposed MVP: known ignition → modelled spread → exposure screening

1. Audit existing engine CLI/config and evidence at protected baseline. Identify whether scenario-specific wind, moisture and ignition settings are actually supported; do not invent parameter interfaces. Use a new feature branch after preserving visualization checkpoint. Do not overwrite Experiment 008 or original raster files.
2. Choose one incident or documented synthetic ignition setup. Establish a reference run and a small controlled set of scenarios (e.g. 8–16, using supported environmental parameters). Record inputs, units, scenario ID, hashes, seed where applicable, output directory and engine version. Use physically defensible ranges; until calibrated, label as sensitivity scenarios and model time.
3. Run the same scenario set using sequential and an already validated parallel backend. Save arrival grids per scenario or aggregate in a streaming reducer. Confirm equivalent outputs under the project's numerical tolerance. Expand to 32/64/100 runs only if measured runtime and storage justify it.
4. Compute reached-by-horizon scenario fractions and earliest/conditional arrival statistics. Mask excluded and nonburnable cells consistently; distinguish never reached by horizon from missing data. Export georeferenced outputs. Add a simple asset table; synthetic assets must be labelled synthetic, verified real assets must have source, geometry, CRS, date and accuracy metadata. Start with a few test locations or polygons, then add verified roads/settlements if feasible.
5. Show a ranked exposure table and map with modelled warning flags, not evacuation orders or safe-route recommendations. Use thresholds clearly documented as demonstration rules. Include all assumptions and uncertainties and an explicit experimental/not-for-operational-use label.
6. Validate against independent observations from the same historical incident, not the ignition inputs reused as validation. Check event timing, weather, spatial alignment, detection uncertainty and calibration; use later independent FIRMS detections carefully (not complete burned-area ground truth), and a suitable observed perimeter if available. Reserve a held-out event or time slice for evaluation. Without calibration, do not describe model time as a verified real-world ETA or scenario fractions as calibrated probabilities.

## Mathematical definitions and example

For scenario s, cell i and horizon H, let A_s(i) be nonnegative model arrival time; unreached is treated as +infinity for this aggregation, while excluded cells remain masked. Define I_s(i,H)=1 if A_s(i) <= H and 0 otherwise. The equal-weight scenario reach fraction is F(i,H)=(sum_s I_s(i,H))/N. This is not a real-world probability unless the ensemble and weights are justified and validated. A quantile/median conditional on reaching must report the number reached and denominator; do not silently treat unreached cells as zero. Earliest arrival is min_s A_s(i), or unavailable if no scenario reaches by H.

For an asset footprint G, first modeled arrival per scenario is min_{i in G} A_s(i). Compute the fraction of scenarios with asset arrival <= H and rank according to a stated rule. Proximity buffers, if used, must specify distance, CRS and meaning. Arrival at an asset cell is not a damage prediction. No vulnerability, resource availability or road safety is inferred.

Illustrative example only: 12 of 16 scenarios reach a sample asset by horizon H, so F=12/16=75%. If a demonstration screening threshold is 50%, flag it for analyst review. This is neither a measured probability nor an instruction to evacuate. Example data are not from Nainital results.

## HPC experiment design

The grid contains 9,288,592 total raster cells and 4,775,972 valid domain cells. A hypothetical dense update over 60 steps and 100 independent runs would account for 28,655,832,000 valid-cell-step opportunities (not measured operations or actual algorithm work; active/frontier schemes may differ). This explains why ensemble evaluation is a meaningful scalable workload.

For each backend record hardware, software, thread/rank/GPU configuration, same inputs, output equivalence, repetitions, median/p95 wall time, preprocessing/I/O and compute timings, peak memory, throughput (scenarios per unit wall time) and total scenario-to-report latency. Separate strong scaling of one fixed case from ensemble throughput. Speedup S=T_serial/T_parallel for equivalent work; CPU parallel efficiency E=S/p with p comparable workers (not a meaningful direct metric for GPU cores). Include warmup and transfers in end-to-end timing or clearly separate them. No new speedup claim without actual data. Benchmarking is valuable when it demonstrates faster delivery of the same trustworthy result, not when it replaces the decision-support goal.

## Acceptance and claims

- Reference case remains bitwise/checksum protected; scenario outputs separate and reproducible.
- At least one scenario input changes demonstrably, with documented effects and model assumptions. Equal-weight aggregation passes small hand-computable tests including unreachable and excluded cells.
- Asset exposure results match direct queries of the scenario grids. Output includes scenario count, horizon, units and uncertainty.
- Equivalent workload compared against sequential and parallel backends; actual results saved with evidence and commands.
- Independent validation and calibration remain a distinct gate for quantitative real-world forecast claims. Possible metrics: IoU for comparable observed perimeters, precision/recall for matched observations, arrival-time error where reliable observations exist, reliability/Brier score only for defensible probabilities.
- Until that gate passes, call this a research prototype for conditional scenario analysis and experimental exposure screening. No operational alerts, evacuation advice, guaranteed safe routes or claims of predicting ignition.

Suggested presentation title: HPC-Accelerated Wildfire Spread Modelling and Experimental Decision Support for Nainital. Today, only the spread simulation and visualization components are demonstrated; decision support is the proposed next milestone.

## External context (web references, not implemented project features)

- WFDSS FSPro overview: https://wfdss.firenet.gov/help/Content/20-Incidents/22-Analysis/FSPro-Overview%20and%20Tutorial.htm — scenario-based fire spread and risk-based decisions with values to protect.
- ELMFIRE user guide: https://elmfire.io/ — example of an existing fire spread modelling and forecasting system with georeferenced outputs.

## Deferred work

Visual polish, video export, continuous overlay, actual surface geology and subsurface modelling, live meteorological ingestion, validated real-world forecast and operational decision workflows. Prioritize the scenario-to-exposure MVP over further cosmetic iteration. Do not acquire geology now.
