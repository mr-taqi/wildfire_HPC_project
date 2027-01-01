# Wildfire HPC — Step 07 visualization checkpoint

Recorded 2027-01-02 (IST). Evidence: the user's pasted MacBook terminal logs for Steps 07A, 07B, 07B.1, 07B.2 and 07B.3, and the Step 07A launch screenshot. The logs were reviewed, not independently rerun on the MacBook. This checkpoint documents visualization, not a new propagation experiment.

## Baseline and scope

- Protected master: `6bec938c7014df1b9c9da4d415f04c8b48371be2`.
- Protected tag: `v0.5.0-cuda-environmental` (must resolve to the same commit).
- Isolated branch: `feature/3d-wildfire-visualization`.
- Interpreter: `build/visualization-3d/.venv/bin/python` (native ARM64 environment).
- Runtime artifacts remain in ignored `build/visualization-3d/`; archival source copies are proposed under `scripts/visualization-3d/prototypes/`.
- All seven source/output rasters and the FIRMS CSV in the original checksum contract remain read-only; the eight files are verified by the existing script. No propagation engine change is part of this checkpoint.

## Development record

| Step | Artifact | Outcome |
| --- | --- | --- |
| 06A.1 | `wildfire_tree_optimized.py` | Validated baseline: reproducible forest glyphs; balanced quality 36 triangles/tree. |
| 07A | `wildfire_solid_earth.py` | Passed MacBook run: boundary walls, bottom, illustrative strata, thickness, B toggle. |
| 07B | `wildfire_playback_optimized.py` | Superseded: mapper input capacity assertion failed during PyVista integration; all numerical and checksum tests had passed. Retained for traceability, not recommended for execution. |
| 07B.1 | `wildfire_playback_fixed.py` | Passed: explicitly registered native VTK mapper, persistent fire geometry, profiles, camera-priority deferrals. |
| 07B.2 | `wildfire_camera_home.py` | Passed: V restores launch camera; reset at 810, 930 and 1140 model seconds preserved playing state. |
| 07B.3 | `wildfire_render_diagnostics.py` | Passed diagnostic runs; isolated slowdown to combined HUD/slider changes. Current diagnostic prototype, not a performance fix. |

All six archived source hashes are recorded in `evidence/prototypes.sha256`. They match the files supplied in the chat and the expected checksums in earlier installation commands. MacBook logs confirm original-data checks and protected Git references at the end of successful runs. The user reported camera movement defers playback until interaction stops; this is intentional camera-priority scheduling, not a completed concurrent-animation solution.

## Numerical invariants

| Quantity | Reported value |
| --- | ---: |
| Raster dimensions | 2456 × 3782 |
| Valid domain cells | 4,775,972 |
| Historical FIRMS initialization cells | 157 |
| Model time interval | 30 s |
| Model horizon | 1800 s (experimental; physical calibration not established) |
| Growth checkpoints | 61 including t=0 |
| Pixel projected area | 831.8762352909858 m² |
| Final district reached cells | 26,880 |
| Final projected reached area | 22.360833 km² |
| Detail window (r0,r1,c0,c1) | (640,896,1664,1920) |
| Final detail reached cells | 3,882 |
| Initial detail reached cells | 22 (launch screenshot) |

Growth checkpoints excerpt from the verified MacBook output:

| Model elapsed | District reached | Projected reached area (km²) |
| --- | ---: | ---: |
| 00:00 | 157 | 0.130605 |
| 05:00 | 1,702 | 1.415853 |
| 10:00 | 5,277 | 4.389811 |
| 15:00 | 9,893 | 8.229752 |
| 20:00 | 15,055 | 12.523897 |
| 25:00 | 20,636 | 17.166598 |
| 30:00 | 26,880 | 22.360833 |

The counts show model-reached cells, not independently observed burned area. Agreement between backends or reference tables establishes numerical consistency, not physical predictive accuracy.

## Scene and controls

- Detailed 256 × 256 sampled terrain: 65,536 vertices, 130,050 triangles.
- Earth shell: 1,020 perimeter edges, 138,210 shell triangles; floor 960 display metres; 350 display metres below lowest rendered surface. Vertical exaggeration 2×. Bands and thickness are illustrative, not measured geological strata.
- Forest: 58,306 eligible cells; 12,000 illustrative trees, balanced quality 432,000 triangles, seed 2027. No measured individual tree positions or heights.
- 700,260 scene triangles from terrain, shell and trees combined (excludes other primitives).
- P play/pause; 0 reset model time; V reset view; T trees; B Earth block; S screenshot; D profile; K controlled probe (diagnostic version, paused).
- Source screenshot: [Step 07A launch](evidence/step-07a-launch.webp). It shows the solid block and initial state, not an observed fire perimeter. Camera framing, lighting and readability remain improvement targets.

## Performance evidence

Step 07B.1: 60 frames each, Earth on. Trees on: median update 0.5 ms, render call 2573.2 ms, frame gap 2608.0 ms. Trees off: 0.4 ms, 2449.5 ms, 2494.3 ms. Step 07B.2: 54 frames with Earth on, render median 2613.5 ms; six with Earth off, 2558.6 ms (small sample, not controlled A/B). The original target interval is 500 ms per model checkpoint.

Step 07B.3 environment as reported: PyVista 0.49.2, VTK 9.7.3, macOS ARM64, vtkCocoaRenderWindow, Apple M1 OpenGL 4.1 Metal backend, actual framebuffer 3360 × 2100, MSAA 4, FXAA off, depth peeling off, buffer swap on. Each condition has three timed samples after one warm-up; two probes were reported. See `evidence/step-07-render-probe.csv` for transcribed wall and renderer medians and wall samples (not raw complete logs).

Normal native VTK timer renders measured 12.7 and 11.5 ms; combined HUD and slider mutation measured 2358.7 and 2344.5 ms. This reproduces the major delay without changing the fire geometry. It does not identify which widget is responsible. Unchanged-scene render calls are not a guarantee of sustained dynamic FPS. Render call durations are wall-clock measures, not GPU-only timings. The VTK camera-interactor warning was previously observed; its cause and impact remain unresolved.

## Next action and exit criterion

One bounded diagnostic: compare HUD-only, slider-only, combined changes, and unchanged scene with the same timer context. If necessary test cached/static glyphs or alternate UI representation and a dynamic fire-only control. Retain the full geometry. Acceptance: numerical invariants unchanged, controls and restoration pass, measure actual frame gaps on MacBook, and test concurrent camera/playback without deferrals before claiming smoothness. Target median frame gap near 500 ms; report p95 and actual achieved time. If the fix is not straightforward, retain camera-priority playback for the demo and shift to the decision-support MVP.

Step 07C (lighting/materials/framing) and Step 07D (continuous reached-cell overlay) remain pending presentation enhancements, subordinate to decision-support functionality. Actual surface geology and subsurface geological modelling are future scope; no geology acquisition in this phase.
