# Step 07B.4 — Validated HUD optimization and tree-density comparison

Parent checkpoint: `8b52a00b7d072de1c9a64233649c9a1dfc821eb8`. Protected master/tag: `6bec938c7014df1b9c9da4d415f04c8b48371be2` / `v0.5.0-cuda-environmental`.

## Implementation and experiment

`../../scripts/visualization-3d/prototypes/wildfire_ui_optimized.py` is the exact tested candidate, preserved without changing its source defaults. Use explicit launch arguments below. Persistent native fixed-font VTK text replaces expensive legacy corner-annotation updates. Persistent fire geometry and the slider remain intact. The UI isolation probe measures 13 conditions, three samples per condition, on Apple M1, PyVista 0.49.2 / VTK 9.7.3, actual UI probe framebuffer 3360 x 2100. Full dynamic wall medians: 2604.957041 ms legacy and 11.976125 ms fixed. Speedup S = T_legacy / T_fixed = 217.51x; reduction = 100(1 - T_fixed/T_legacy) = 99.54%. This is a rendering optimization, not an HPC solver speedup. The precise internal VTK cost is not separately profiled.

Density runs used the same fixed HUD, native rendering, balanced trees, detail stride 1, requested window 1500 x 950, default camera and seed 2027. Each density has one 60-frame playback run and 59 uninterrupted frame intervals. Actual framebuffer dimensions were not logged in these density runs. Timings are CPU-side render-call wall durations, not GPU-only time. P95 uses linear interpolation at rank 0.95(n-1) in the sorted sample. The triangle count for terrain, Earth shell and vegetation is T(N)=130050+138210+36N; excludes other primitives.

| Trees | Triangles | Median render (ms) | P95 render (ms) | Median gap (ms) | P95 gap (ms) |
|---:|---:|---:|---:|---:|---:|
| 12000 | 700260 | 24.98 | 34.90 | 587.21 | 607.19 |
| 18000 | 916260 | 26.27 | 36.04 | 596.53 | 605.30 |
| 24000 | 1132260 | 24.63 | 28.39 | 596.77 | 605.02 |

24,000 trees selected for high-quality interactive demonstration; 12,000 retained as reference/fallback. Doubling trees increased the three-component mesh count by 61.69%, with median render time changing by -1.40% and median gap by +1.63%. One sequential run per case cannot establish that higher density improves rendering. The selected P95 render time is below the 33.3 ms target in this run, not a guarantee across camera angles, resolutions or devices. Actual model playback cadence is approximately 0.597 seconds per 30 model seconds, not 30 FPS animation. Camera-priority deferral remains enabled. A recurring VTK no-current-renderer warning was observed; all runs nevertheless completed normally. Screenshot visual comparison remains separate; PNGs retained in the original external density ZIP, not included in this commit.

## Scientific invariants and limitations

All eight original checksums unchanged in each run; all 61 growth counts and projected areas verified. 157 FIRMS initialization cells, final 26,880 district reached cells, 3,882 detail reached cells, projected reached area 22.360833 km² at experimental model time 1800 seconds. Terrain 65,536 vertices, 130,050 triangles, Earth shell 138,210 triangles. 24,000 illustrative trees occupy unique eligible forest cells; these are not a measured tree inventory. This work does not change the simulation engine or establish a calibrated wildfire forecast.

## Reproduce from the application directory

```bash
build/visualization-3d/.venv/bin/python scripts/visualization-3d/prototypes/wildfire_ui_optimized.py --view detail --stride 1 --trees 24000 --tree-quality balanced --render-path native --hud-mode fixed --slider-label visible --window-size 1500 950
```

Use `--trees 12000` as a fallback. Evidence: `evidence/step-07b4/` contains the actual Mac CSVs and logs, density raw CSVs and summary, Linux preliminary evidence (not Mac performance), and SHA-256 manifest. Full screenshot archive is retained locally. Step 08A scenario configuration follows; Step 07C–D remain planned for lighting, materials, footprint overlays, visualization quality and presentation export.
