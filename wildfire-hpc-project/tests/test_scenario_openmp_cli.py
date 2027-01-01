"""Compare portable CPU scenarios under the actual OpenMP runtime."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from test_scenario_cli import fixture


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    exe = Path(sys.argv[1]).resolve()
    configs = Path(__file__).resolve().parents[1] / 'configs/scenarios'
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        grid, weather = fixture(root)
        def run(name, mode, threads, config, valid=True):
            prefix = root / name
            env = dict(os.environ, WILDFIRE_EXECUTION_MODE=mode,
                       OMP_NUM_THREADS=str(threads), OMP_DYNAMIC='FALSE', OMP_THREAD_LIMIT=str(threads))
            cmd = [str(exe), str(grid), str(weather), '10000', '300', '30', str(prefix)]
            if config is not None:
                cmd += ['--scenario', str(config)]
            p = subprocess.run(cmd, env=env, capture_output=True, text=True)
            files = [Path(str(prefix) + suffix) for suffix in ('_state.bin', '_arrival.bin')]
            if not valid:
                require(p.returncode != 0 and not any(f.exists() for f in files), 'Invalid invocation accepted')
                return
            require(p.returncode == 0, p.stdout + p.stderr)
            require(f'Execution mode: {mode.upper()}' in p.stdout.splitlines(), 'Mode mismatch')
            require(f'Configured team size: {threads}' in p.stdout.splitlines(), 'Thread team mismatch')
            return tuple(f.read_bytes() for f in files)
        for name, count in [('baseline', 2), ('reference_rate_high', 4)]:
            config = configs / (name + '.conf')
            ref = run(name+'-seq', 'sequential', 1, config)
            require(ref[0].count(1) == count, 'Synthetic expected count mismatch')
            for t in (1, 2, 4):
                require(run(f'{name}-{t}', 'openmp', t, config) == ref, 'OpenMP arrays differ')
                print(f'[PASS] {name}: {t} threads, both arrays byte-identical')
            if name == 'baseline':
                require(run('implicit', 'openmp', 4, None) == ref, 'OpenMP implicit defaults differ')
        run('invalid-mode', 'invalid', 1, None, False)
        run('missing-config', 'openmp', 4, root/'missing.conf', False)
        print('[PASS] OpenMP implicit defaults and invalid invocation checks')


if __name__ == '__main__':
    main()
