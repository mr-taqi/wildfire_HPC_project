"""Explicit CUDA workflows for the validated Experiment 011 workload."""

import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import socket
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
COUNT = 9288592
INPUTS = {
    "nainital_grid_v1.bin": "349157534b37ad1922aaf53984dc61051864c0a3b9dde65606cf0e81414498f7",
    "nainital_weather_v1.bin": "1fa5e28bf2a3571e9a3808221f3c5154717bbcb14190b7ba83ba5adedb04ba7b",
}
OUTPUTS = {
    "result_state.bin": "bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7",
    "result_arrival.bin": "84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0",
}
RASTERS = ("fire_state.tif", "arrival_time.tif",
           "arrival_seconds.tif", "initial_ignitions.tif")
EXECUTABLES = ("test_environmental_cuda", "wildfire_cuda_environmental_sim",
               "wildfire_portable_sequential_sim")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        h = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(manifest, directory, expected=None):
    """Reject duplicate names, invalid hashes, and unsafe manifest paths."""
    directory = Path(directory).resolve()
    records = {}
    for line in Path(manifest).read_text(encoding="utf-8").splitlines():
        parts = line.split(maxsplit=1)
        require(len(parts) == 2, "Invalid manifest line")
        checksum, name = parts
        path = Path(name)
        require(len(checksum) == 64 and
                all(c in "0123456789abcdef" for c in checksum),
                "Invalid SHA-256 value")
        require(not path.is_absolute() and ".." not in path.parts,
                "Unsafe manifest path")
        name = path.as_posix()
        require(name not in records, "Duplicate manifest entry: " + name)
        target = (directory / path).resolve()
        require(directory in target.parents, "Manifest path escaped directory")
        require(target.is_file() and digest(target) == checksum,
                "Checksum mismatch: " + name)
        records[name] = checksum
    require(bool(records), "Empty manifest")
    if expected is not None:
        require(set(records) == set(expected), "Manifest file coverage mismatch")
    return records


def verify_inputs(grid, weather):
    for path, name in ((grid, "nainital_grid_v1.bin"),
                       (weather, "nainital_weather_v1.bin")):
        require(digest(path) == INPUTS[name], "Historical input mismatch: " + name)


def verify_outputs(directory):
    directory = Path(directory)
    for name, expected in OUTPUTS.items():
        path = directory / name
        size = COUNT * (4 if "arrival" in name else 1)
        require(path.stat().st_size == size, "Output size mismatch: " + name)
        require(digest(path) == expected, "Reference output mismatch: " + name)


def field(text, key):
    values = [line[len(key) + 2:] for line in text.splitlines()
              if line.startswith(key + ": ")]
    require(len(values) == 1, "Missing or duplicate field: " + key)
    return values[0]


def historical_log(path, backend):
    text = Path(path).read_text(encoding="utf-8")
    require(backend.upper() + " HISTORICAL ENVIRONMENTAL SIMULATION PASSED"
            in text.splitlines(), "Historical simulation marker missing")
    for key, expected in (("Total cells", 9288592), ("Completed updates", 60),
                          ("Final burning cells", 26880),
                          ("Elapsed physical seconds", 1800)):
        require(float(field(text, key)) == expected, "Unexpected " + key)
    result = {}
    for key in ("Setup seconds", "Weather snapshot seconds", "Propagation seconds",
                "Simulation loop seconds", "Final audit seconds", "Output seconds"):
        value = float(field(text, key))
        require(math.isfinite(value) and value >= 0, "Invalid timing: " + key)
        result[key] = value
    require(result["Propagation seconds"] > 0, "Non-positive propagation time")
    return result


def synthetic_log(path):
    text = Path(path).read_text(encoding="utf-8")
    require("ALL CUDA EQUIVALENCE TESTS PASSED" in text.splitlines(),
            "CUDA synthetic test marker missing")
    discrete = int(field(text, "Exact discrete comparisons"))
    progress = int(field(text, "Progress comparisons"))
    error = float(field(text, "Maximum progress error"))
    require(discrete == 840072 and progress == 3360288,
            "Synthetic comparison coverage mismatch")
    require(math.isfinite(error) and 0 <= error <= 1e-8,
            "Synthetic numerical tolerance exceeded")
    return {"exact_discrete_comparisons": discrete,
            "progress_comparisons": progress, "maximum_progress_error_m": error}


def benchmark_summary(directory):
    directory = Path(directory)
    expected = {"benchmark_measurements.csv"}
    for backend in ("sequential", "cuda"):
        for rep in range(6):
            for name in ("expected_outputs.sha256", "output-verification.log",
                         "simulation.log", "wall_seconds.txt"):
                expected.add("{}_r{}/{}".format(backend, rep, name))
    verify_manifest(directory.parent / "benchmark-files-196884.sha256",
                    directory, expected)
    with (directory / "benchmark_measurements.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    require(len(rows) == 12, "Expected 12 benchmark executions")
    keys = {(r["backend"], int(r["repetition"])) for r in rows}
    require(keys == {(b, i) for b in ("sequential", "cuda") for i in range(6)},
            "Benchmark repetition coverage mismatch")
    metrics = ("propagation_seconds", "simulation_seconds", "wall_seconds")
    measured = {b: {m: [] for m in metrics} for b in ("sequential", "cuda")}
    for row in rows:
        backend, rep = row["backend"], int(row["repetition"])
        require(int(row["warmup"]) == int(rep == 0), "Warmup mismatch")
        run_dir = directory / "{}_r{}".format(backend, rep)
        timing = historical_log(run_dir / "simulation.log", backend)
        expected_lines = ["{}  {}".format(h, n) for n, h in OUTPUTS.items()]
        require(set((run_dir / "expected_outputs.sha256").read_text().splitlines())
                == set(expected_lines), "Benchmark reference hash mismatch")
        require(set((run_dir / "output-verification.log").read_text().splitlines())
                == {n + ": OK" for n in OUTPUTS}, "Missing output verification")
        for m, log_key in (("setup_seconds", "Setup seconds"),
                           ("snapshot_seconds", "Weather snapshot seconds"),
                           ("propagation_seconds", "Propagation seconds"),
                           ("simulation_seconds", "Simulation loop seconds"),
                           ("audit_seconds", "Final audit seconds"),
                           ("output_seconds", "Output seconds")):
            require(float(row[m]) == timing[log_key], "Timing/log mismatch: " + m)
        require(float(row["wall_seconds"]) ==
                float((run_dir / "wall_seconds.txt").read_text().strip()),
                "Wall time/log mismatch")
        for metric in metrics:
            value = float(row[metric])
            require(math.isfinite(value) and value > 0, "Invalid benchmark timing")
            if rep:
                measured[backend][metric].append(value)
    result = {}
    for metric in metrics:
        cpu = statistics.median(measured["sequential"][metric])
        gpu = statistics.median(measured["cuda"][metric])
        result[metric] = {"sequential_median_seconds": cpu,
                          "cuda_median_seconds": gpu, "speedup": cpu / gpu,
                          "runtime_reduction_pct": 100 * (1 - gpu / cpu)}
    return result


def compare_geography(reference, cuda_geo):
    import numpy as np
    import rasterio
    records = []
    for backend, directory in (
        ("openmp", reference / "openmp_4"),
        ("mpi", reference / "mpi_4" / "geotiffs"),
        ("cuda", cuda_geo),
    ):
        for name in RASTERS:
            with rasterio.open(str(reference / "sequential" / name)) as a:
                with rasterio.open(str(directory / name)) as b:
                    require(a.shape == b.shape == (2456, 3782) and
                            a.count == b.count == 1 and a.crs == b.crs and
                            a.transform == b.transform and a.dtypes == b.dtypes,
                            "Raster metadata mismatch: " + backend + "/" + name)
                    same_nodata = a.nodata == b.nodata or (
                        a.nodata is not None and b.nodata is not None
                        and math.isnan(a.nodata) and math.isnan(b.nodata))
                    require(same_nodata, "Raster NoData mismatch: " + name)
                    mismatches = int(np.count_nonzero(a.read(1) != b.read(1)))
                    require(mismatches == 0, "Raster mismatch: " + backend + "/" + name)
                    records.append({"backend": backend, "array": name,
                                    "comparisons": COUNT, "mismatches": mismatches})
    return records


def write_report(output, report):
    (output / "workflow_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("Execution mode:", report["mode"])
    print("Report:", output / "workflow_report.json")
    print("CUDA WORKFLOW PASSED")


def evidence(args):
    val = args.validation.resolve()
    bench = args.benchmark.resolve()
    verify_inputs(args.grid, args.weather)
    verify_manifest(val / "cuda-equivalence-196870.log.sha256", val,
                    {"cuda-equivalence-196870.log"})
    verify_manifest(val / "cuda-historical-196876.log.sha256", val,
                    {"cuda-historical-196876.log"})
    synthetic = synthetic_log(val / "cuda-equivalence-196870.log")
    gpu = val / "historical-196876"
    verify_manifest(gpu / "SHA256SUMS", gpu, set(OUTPUTS) | {"simulation.log"})
    verify_outputs(gpu)
    historical_log(gpu / "simulation.log", "cuda")
    verify_manifest(val / "historical-equivalence.sha256", val,
                    {"historical_equivalence.csv"} |
                    {"cuda_geotiffs/" + n for n in RASTERS})
    verify_manifest(bench / "cuda-benchmark-196884.log.sha256", bench,
                    {"cuda-benchmark-196884.log"})
    require("FORMAL CPU-CUDA BENCHMARK PASSED" in
            (bench / "cuda-benchmark-196884.log").read_text().splitlines(),
            "Benchmark success marker missing")
    benchmark = benchmark_summary(bench / "benchmark-196884")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    if args.fresh_cpu:
        command = [sys.executable, str(ROOT / "scripts/run_project.py"),
                   "--repeats", str(args.repeats)]
        # No CUDA dispatch flag: use original CPU workflow.
        with (output / "cpu_demonstration.log").open("w", encoding="utf-8") as log:
            process = subprocess.Popen(command, cwd=str(ROOT), stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, universal_newlines=True)
            for line in process.stdout:
                print(line, end="", flush=True)
                log.write(line)
            require(process.wait() == 0, "CPU demonstration failed")
        text = (output / "cpu_demonstration.log").read_text()
        require("WILDFIRE HPC DEMONSTRATION COMPLETE" in text.splitlines(),
                "CPU demonstration marker missing")
        reference = Path(field(text, "Results"))
        if not reference.is_absolute():
            reference = ROOT / reference
    else:
        reference = args.cpu_reference.resolve()
    verify_outputs(reference / "mpi_4")
    records = compare_geography(reference, val / "cuda_geotiffs")
    with (output / "geographical_equivalence.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    write_report(output, {"mode": "IMPORTED_PARAM_CUDA_EVIDENCE",
                          "live_cuda_execution": False,
                          "fresh_cpu_execution": args.fresh_cpu,
                          "cpu_reference": str(reference),
                          "validation_evidence": str(val), "benchmark_evidence": str(bench),
                          "validation_jobs": [196870, 196876], "benchmark_job": 196884,
                          "input_sha256": INPUTS, "output_sha256": OUTPUTS,
                          "synthetic": synthetic, "formal_benchmark": benchmark,
                          "raw_cuda_mpi_comparisons": 2 * COUNT,
                          "geographical_comparisons": sum(r["comparisons"] for r in records),
                          "geographical_mismatches": 0})


def run_logged(command, log):
    start = time.monotonic()
    with Path(log).open("w", encoding="utf-8") as stream:
        subprocess.run([str(x) for x in command], stdout=stream,
                       stderr=subprocess.STDOUT, check=True)
    elapsed = time.monotonic() - start
    print(Path(log).read_text(), end="")
    return elapsed


def live(args):
    require(sys.platform.startswith("linux"), "Live CUDA requires a CUDA-capable Linux system")
    require(not socket.gethostname().split(".")[0].startswith("login"),
            "Do not execute GPU tests on a login node")
    build = args.build_dir.resolve()
    verify_manifest(build / "SHA256SUMS", build, EXECUTABLES)
    for name in EXECUTABLES:
        require(os.access(str(build / name), os.X_OK), "Executable unavailable: " + name)
    verify_inputs(args.grid, args.weather)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    run_logged([build / EXECUTABLES[0]], output / "synthetic.log")
    synthetic = synthetic_log(output / "synthetic.log")
    timings = {}
    for backend, exe in (("sequential", EXECUTABLES[2]), ("cuda", EXECUTABLES[1])):
        target = output / backend
        target.mkdir()
        wall = run_logged([build / exe, args.grid.resolve(), args.weather.resolve(),
                           "1714122000", "1800", "30", target / "result"],
                          target / "simulation.log")
        verify_outputs(target)
        timings[backend] = historical_log(target / "simulation.log", backend)
        timings[backend]["wall_seconds"] = wall
    write_report(output, {"mode": "LIVE_CUDA_EXECUTION", "live_cuda_execution": True,
                          "node": socket.gethostname(), "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
                          "input_sha256": INPUTS, "output_sha256": OUTPUTS,
                          "synthetic": synthetic, "raw_reference_comparisons": 2 * COUNT,
                          "raw_mismatches": 0, "single_run_timings": timings,
                          "formal_benchmark": False})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="mode")
    imported = subs.add_parser("cuda-evidence", help="Verify and import previously executed PARAM evidence")
    imported.add_argument("--validation", type=Path, required=True)
    imported.add_argument("--benchmark", type=Path, required=True)
    choice = imported.add_mutually_exclusive_group(required=True)
    choice.add_argument("--cpu-reference", type=Path)
    choice.add_argument("--fresh-cpu", action="store_true")
    imported.add_argument("--repeats", type=int, default=1)
    imported.add_argument("--grid", type=Path, default=ROOT / "data/processed/simulation/experiment_010a/nainital_grid_v1.bin")
    imported.add_argument("--weather", type=Path, default=ROOT / "data/processed/era5/cpp_input/nainital_weather_v1.bin")
    actual = subs.add_parser("cuda-live", help="Execute CPU and CUDA tests and historical simulations")
    actual.add_argument("--build-dir", type=Path, required=True)
    actual.add_argument("--grid", type=Path, required=True)
    actual.add_argument("--weather", type=Path, required=True)
    for sub in (imported, actual):
        sub.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.mode == "cuda-evidence":
        require(args.repeats >= 1, "Repeats must be positive")
        evidence(args)
    elif args.mode == "cuda-live":
        live(args)
    else:
        parser.error("Select cuda-evidence or cuda-live")


if __name__ == "__main__":
    main()
