# Experiment 016 — CUDA full-domain scenario validation

## Environment and correctness

On 2 January 2027, the PARAM Rudra login02 build used GCC 12.3.0 and NVCC 12.3.52. Slurm job 197521 ran on rdgpu01 with an NVIDIA A100 80GB PCIe GPU, driver 545.23.06. It completed in 42 seconds with exit code 0:0. The existing CUDA regression suite passed 840,072 exact discrete comparisons and 3,360,288 progress comparisons (maximum absolute progress error 7.10543e-15). The sequential CLI fixture and CUDA CLI baseline, high-rate and all-eight-custom parameter tests passed; the CUDA multi-row sensitivity fixture reached 10 versus 41 cells. All four historical CPU/GPU runs used the protected 2,456 x 3,782 grid (9,288,592 cells), historical weather, 157 initial ignitions, 60 updates of 30 seconds, and explicit configurations with reference rates 0.10 and 0.20 m/s. The recorded SHA-256 digests of all eight state and arrival arrays match the corresponding Step 08A.2 references. This establishes numerical equivalence for these cases, not calibrated predictive accuracy.

## Preliminary performance

Speedup is sequential CPU time divided by CUDA GPU time, using the same scenario and PARAM job. Reported phase total is setup + simulation loop + final audit + output; propagation is already contained in the loop and is not added twice.

| Scenario | Reached | CPU propagation (s) | GPU propagation (s) | Speedup | CPU phase total (s) | GPU phase total (s) | Phase-total speedup |
|---|---:|---:|---:|---:|---:|---:|---:|
| baseline | 26880 | 11.798397 | 0.061150 | 192.94x | 13.132452 | 1.549906 | 8.47x |
| reference_rate_high | 66243 | 11.827910 | 0.081471 | 145.18x | 13.126402 | 1.572073 | 8.35x |

The propagation timer measures host wall time of the existing step method including weather sampling, transfers and GPU work, not a standalone kernel timer. The phase total is a sum of reported phases, not independent application wall time. Only one run per backend and scenario was recorded. Repeated controlled HPC benchmarks are deferred to Step 09B. These are experimental modelled reach results, not operational forecasts or warnings.

## Recovery and reproducibility

Job 197517 passed the GPU regression suite but failed at the sequential Python CLI test because the system Python 3.6.8 does not support subprocess.run(capture_output=True, text=True). Loading python/3.9 does not replace the python3 command on this cluster. The successful separate launcher loads python/3.9 and explicitly invokes /home/apps/python-3.9/bin/python3.9 (3.9.0); the source and executable hashes remained unchanged. Use the preserved recovery launcher in provenance-197521.tar.gz as the historical execution record. The original package launcher is preserved unchanged, including its Python limitation. Both job logs and accounting are archived.

The canonical evidence is in evidence/step-08a33/archives/ (original evidence ZIP, provenance TAR.GZ, download manifest and original development package). summary.csv and report.json are exact extracted copies for easy review. The checkpoint utility checks the tested source bytes against the PARAM transfer manifest and the committed Step 08A.2 references. The ZIP excludes raw .bin arrays; the runner verified them on PARAM before packaging. The recorded remote location is ~/wildfire_cuda_08a33/evidence-197521/; continuing retention must be checked separately. This checkpoint does not claim independent rehashing of the eight raw arrays or remote binaries on the Mac. COMMIT_SHA256SUMS uses repository-root paths and excludes itself. No Downloads cleanup or unrelated changes are part of this checkpoint.
