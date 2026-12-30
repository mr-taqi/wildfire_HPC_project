# Final source snapshot audit — Experiment 011

**Audit date:** 30 December 2026  
**Scope:** Source/documentation review before final repository staging.

## Input and reproducibility

The archive `wildfire-final-source-audit-20261230.zip` contained 121 source
and documentation files, 316386 bytes, with matching SHA-256:

`ba9e80973eee69c28a9fa6dd139b82b429b5747f90cf4a96c5f59c5208b05cd2`

The ZIP member CRC integrity test passed. This snapshot excludes the
large data, evidence directories, Git history, compiled executables
and other omitted file types. Therefore this review is not a substitute
for a staged Git/evidence integrity check on the MacBook. Earlier verified
terminal reports supply the experimental results.

## Independent checks on the extracted snapshot

| Check | Result |
|---|---|
| ZIP integrity and supplied SHA-256 | Passed |
| Python source syntax (AST parse) | 20/20 passed |
| Bash syntax of PARAM build and Slurm scripts | 5/5 passed |
| CPU orchestration unit tests (`test_project_runner.py`) | 12/12 passed |
| CUDA orchestration unit tests (`test_cuda_workflow.py`) | 14/14 passed |
| Source review of CPU spread and CUDA evaluation | Shared formula and gating rules confirmed |
| CUDA synthetic comparison count derivation | 840072 discrete + 3360288 progress |
| Formal CUDA speedup calculation | 198.154390 propagation; 8.566038 wall |
| Mathematical documentation | Existing derivations retained; sections 69–81 added |

The independent unit tests were run using the extracted archive, not a
mock transcript. The test processes exited successfully. The independent
review did not repeat historical simulations, formal benchmarking, full
CTest, GPU execution or MPI deployment. Those passed previously on the
user's machines as reported in the experiment logs.

## Source-level review

- `src/EnvironmentalSpread.cpp::EnvironmentalSpread::evaluate` and
  `src/CUDAEnvironmentalRunner.cu::evaluate` use the same displacement,
  metric distance, wind projection, terrain gradient, fuel, exponential
  factors, maximum rate and diagonal eligibility tests.
- `src/EnvironmentalRunner.cpp` and CUDA `Impl::advance` preserve candidate
  weather order, stage edge progress before commit, maintain synchronous
  states and advance the clock only after successful commit.
- `tests/test_environmental_cuda.cpp::compare` compares two exact discrete
  values and eight progress values per cell. The general-case iteration
  and rejection paths explain the recorded 4,200,360 checks.
- `src/DomainDecomposition.cpp`, `src/HaloExchange.cpp` and
  `src/MPIEnvironmentalRunner.cpp` retain the row-decomposition/halo model.
- `scripts/run_cuda_workflow.py` dispatches the exact historical workload,
  checks trusted input/output hashes, checks the repeated benchmark
  records, compares aligned raster values and distinguishes imported
  evidence from live execution. The `--fresh-cpu` option exists and has
  dispatch unit coverage; the complete end-to-end fresh-CPU-plus-import
  invocation has not been demonstrated in the supplied logs. The saved
  CPU-reference import and actual live CUDA execution have passed.
- `CMakeLists.txt` keeps CUDA optional and registers the Python workflow
  tests. The direct build in `scripts/param/build_cuda.sh` is independently
  validated on PARAM; CUDA-enabled CMake remains unverified.

## Findings and disposition

| Finding | Disposition |
|---|---|
| Mathematical reference header stopped at Experiment 007 and lacked CUDA mathematics | Updated version/coverage; preserved historical chapters and appended sections 69–81 |
| README opening status and CPU-checkpoint CUDA wording were stale | Updated current status and marked the CPU checkpoint historical |
| Validation register and scope did not clearly distinguish current from earlier milestones | Added current experiment rows/status and clarified remaining empirical work |
| General Git ignore rule `*.log` may exclude required Experiment 011 log evidence | Final staging must explicitly include all manifest-listed evidence files, including ignored logs, and verify staged bytes against the manifest. Do not use broad force-add |
| Archive deliberately excludes evidence and datasets | Verify original archives and repository manifest locally; external manifests can reference files intentionally outside Git |
| Direct build and Slurm scripts are specific to the tested PARAM layout/workload | Documented; not a portable arbitrary-hardware deployment promise |
| No independently observed fire perimeter/arrival calibration or operational asset warning validation | Retain explicit research-prototype limitation |
| No CUDA-enabled CMake or multi-GPU validation | Do not claim these paths are tested |

No computational source edits are proposed by this documentation update.
This is a focused source and mathematical audit, not an exhaustive formal
proof, security audit, empirical model validation or independent execution
of every possible branch.

## Final checkpoint requirements

1. Verify the selected repository evidence root manifest (84 payload records
   plus the manifest itself at the time of the snapshot preparation).
2. Confirm original tracked CPU implementation unchanged.
3. Confirm 27/27 CTest entries on the MacBook using the established
   CPU-compatible configuration; the GPU synthetic suite was separately
   validated on PARAM. Retain the distinction between CTest entries,
   Python cases, and numerical comparisons.
4. Stage only explicitly intended project paths. Include manifest-listed
   ignored logs and verify staged bytes, not just working-copy files.
   Do not stage unrelated files in the parent Git repository.
5. Commit, push, create the agreed annotated CUDA baseline tag, and verify
   local/remote identities before declaring Git closure complete.

See `MATHEMATICAL_FOUNDATIONS.md`, `CUDA_DEPLOYMENT.md`,
`experiments/011_cuda_environmental_simulation.md` and
`experiments/011_cuda_evidence/README.md`.
