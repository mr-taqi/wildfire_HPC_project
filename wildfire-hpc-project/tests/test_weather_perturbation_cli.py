"""Synthetic sequential weather CLI regression (no third-party dependencies)."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile
from test_scenario_cli import fixture

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    exe = str(args.executable.resolve())
    project = Path(__file__).resolve().parents[1]
    baseline = str(project / "configs/weather/baseline.conf")
    dry = str(project / "configs/weather/dry.conf")
    scenario = str(project / "configs/scenarios/baseline.conf")
    high = str(project / "configs/scenarios/reference_rate_high.conf")
    w = "--weather-perturbation"
    s = "--scenario"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        grid, weather = fixture(root)
        env = dict(os.environ, WILDFIRE_EXECUTION_MODE="sequential")
        def run(name, options=(), valid=True, mode="sequential", output=True,
                error=None):
            prefix = root / name
            command = [exe, str(grid), str(weather), "10000", "300", "30"]
            if output:
                command.append(str(prefix))
            command.extend(options)
            result = subprocess.run(command, capture_output=True, text=True,
                                    env=dict(env, WILDFIRE_EXECUTION_MODE=mode))
            paths = [Path(str(prefix) + suffix)
                     for suffix in ("_state.bin", "_arrival.bin")]
            if not valid:
                if result.returncode == 0 or any(p.exists() for p in paths):
                    raise RuntimeError(f"Invalid case accepted: {name}")
                if error and error not in result.stderr:
                    raise RuntimeError(f"Unexpected error: {result.stderr}")
                return
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            if output:
                return tuple(p.read_bytes() for p in paths)
            if any(p.exists() for p in paths):
                raise RuntimeError("Unexpected output")
        implicit = run("implicit")
        identity = run("identity", [w, baseline])
        if implicit != identity or identity != run("combined", [s, scenario, w, baseline]):
            raise RuntimeError("Identity mismatch")
        if identity != run("reverse", [w, baseline, s, scenario]):
            raise RuntimeError("Option order mismatch")
        high_old = run("high_old", [s, high])
        if high_old != run("high_identity", [s, high, w, baseline]):
            raise RuntimeError("High-rate identity mismatch")
        run("no_output", [w, baseline], output=False)
        print("[PASS] Legacy, identity, combined flags, reversed order, high rate and no-output CLI")
        dry_arrays = run("dry", [w, dry])
        if dry_arrays != run("dry_repeat", [w, dry]):
            raise RuntimeError("Non-deterministic perturbation")
        # A deliberately extreme dry fixture tests provider wiring.
        extreme = root / "extreme.conf"
        extreme.write_text("wind_speed_multiplier=1\nwind_direction_offset_deg=0\nrelative_humidity_offset_pp=-100\n")
        changed = run("extreme", [w, str(extreme)])
        if changed[0].count(1) <= identity[0].count(1):
            raise RuntimeError("Dry synthetic fixture did not increase reached cells")
        print(f"[PASS] Dry synthetic reach: {identity[0].count(1)} -> {changed[0].count(1)}")
        print("[PASS] Repeat perturbation arrays identical")
        invalid = root / "invalid.conf"
        invalid.write_text("wind_speed_multiplier=-1\nwind_direction_offset_deg=0\nrelative_humidity_offset_pp=0\n")
        for name, options in [
            ("invalid", [w, str(invalid)]), ("missing", [w, str(root/"absent")]),
            ("duplicate_weather", [w, baseline, w, baseline]),
            ("duplicate_scenario", [s, scenario, s, scenario]),
            ("unknown", ["--unknown", baseline]), ("missing_value", [w]),
            ("flag_value", [w, s])]:
            run(name, options, valid=False)
        run("parallel", [w, baseline], valid=False, mode="openmp",
            error="Explicit weather perturbations currently require sequential execution")
        print("[PASS] Invalid, missing, duplicate, unknown and premature OpenMP options rejected")
if __name__ == "__main__":
    main()
