# CUDA deployment and universal runner

## Supported environments

CPU-only builds work without NVIDIA CUDA. Actual GPU execution requires
compatible NVIDIA hardware and a suitable driver/runtime.
The validated PARAM path compiles on login02 with GCC 12.3 and CUDA 12.3,
targets sm_80, and executes on rdgpu01 through Slurm.

## Permanent direct build

On login02, with the repository source available:

```bash
bash /path/to/source/scripts/param/build_cuda.sh \
    /path/to/source /path/to/new-build-directory
```

The build directory must not exist. The script produces
`test_environmental_cuda`, `wildfire_cuda_environmental_sim`,
`wildfire_portable_sequential_sim`, `build.log` and `SHA256SUMS`.
From inside the build directory run `sha256sum -c SHA256SUMS`.

## Slurm scripts

The validated scripts in `scripts/param/` reproduce Experiment 011:

- `cuda_equivalence.slurm`: synthetic correctness.
- `cuda_historical.slurm`: full historical simulation.
- `cuda_benchmark.slurm`: repeated formal performance benchmark.
- `cuda_live_workflow.slurm`: independent live runner.

The first three expect this workspace layout:

```text
experiment-workspace/
    build/
        test_environmental_cuda
        wildfire_cuda_environmental_sim
        wildfire_portable_sequential_sim
    inputs/
        nainital_grid_v1.bin
        nainital_weather_v1.bin
    historical-inputs.sha256
    cuda-executables.sha256
    portable-sequential-executable.sha256
```

From the workspace root, generate executable manifests after compilation:

```bash
sha256sum build/test_environmental_cuda \
    build/wildfire_cuda_environmental_sim > cuda-executables.sha256
sha256sum build/wildfire_portable_sequential_sim \
    > portable-sequential-executable.sha256
```

Use the validated input manifest in
`docs/experiments/011_cuda_evidence/validation/historical-inputs.sha256`
and verify both input files from the `inputs/` directory.
The live Slurm script instead expects `source/` and `build/` in an independent
deployment directory, with `inputs/` and the input manifest in its parent.
Inspect paths, manifests, node and resource requirements before submission.
Submit from the intended workspace (`SLURM_SUBMIT_DIR`).
Do not execute GPU programs on login nodes.

## CPU workflow

From the repository root:

```bash
python scripts/run_project.py
python scripts/run_project.py --build-only
```

## Imported GPU evidence

```bash
python scripts/run_project.py cuda-evidence \
    --validation /path/to/param-evidence-196876 \
    --benchmark /path/to/param-benchmark-196884 \
    --cpu-reference /path/to/cpu-demonstration \
    --output /path/to/new-evidence-report
```

Use the complete external evidence directories, not merely selected repository
records. This verifies imported results and does not execute CUDA locally.
Use `--help` for fresh CPU execution and input options.

## Live GPU workflow

Within an allocated GPU compute environment:

```bash
python3 scripts/run_project.py cuda-live \
    --build-dir /path/to/build \
    --grid /path/to/nainital_grid_v1.bin \
    --weather /path/to/nainital_weather_v1.bin \
    --output /path/to/new-live-output
```

The runner executes synthetic tests, portable sequential and CUDA historical
simulations, and checks reference hashes. It requires Experiment 011 input
identities. Live timings are single-run measurements, not a formal benchmark.

## Analysis

```bash
python scripts/analyze_cuda_benchmarks.py \
    /path/to/benchmark_measurements.csv /path/to/new-analysis-directory
```

The analysis expects one warmup and five measured runs per backend.

## Build limitation

The optional CUDA-enabled CMake path remains unverified. The independently
validated direct GCC/NVCC path does not require CMake.
