"""Multi-row scenario integration: compare MPI rank counts with sequential arrays."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def fixture(root):
    rows, cols = 9, 8
    n = rows * cols
    grid, weather = root / 'grid.bin', root / 'weather.bin'
    states = bytearray(n)
    states[2 * cols + 1] = states[5 * cols + 6] = 1
    grid.write_bytes(struct.pack('<8sQQdd', b'WFGRID01', rows, cols, 10., 10.)
                     + states + bytes([1] * n) + struct.pack(f'<{n}d', *([1000.] * n)))
    weather.write_bytes(struct.pack('<8s7I2q', b'WFWTHR01', 1, rows, cols, 2, 2, 2, n, 10000, 13600)
                        + struct.pack('<32d', *([0.] * 16 + [293.15] * 16))
                        + struct.pack(f'<{n}I', *range(n)) + bytes(n)
                        + struct.pack(f'<{4*n}f', *([0.] * (2*n) + [1.] * n + [0.] * n)))
    return grid, weather


def main():
    p = argparse.ArgumentParser()
    p.add_argument('sequential', type=Path)
    p.add_argument('mpi', type=Path)
    p.add_argument('launcher', type=Path)
    args = p.parse_args()
    configs = Path(__file__).resolve().parents[1] / 'configs/scenarios'
    env = dict(os.environ, WILDFIRE_EXECUTION_MODE='sequential', OMP_NUM_THREADS='1')
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        grid, weather = fixture(root)
        def run(name, ranks, config=None, valid=True, output=True, extra=()):
            prefix = root / name
            cmd = ([str(args.launcher), '-n', str(ranks), str(args.mpi)] if ranks
                   else [str(args.sequential)])
            cmd += [str(grid), str(weather), '10000', '300', '30']
            if output:
                cmd.append(str(prefix))
            if config is not None:
                cmd += ['--scenario', str(config)]
            cmd += list(extra)
            result = subprocess.run(cmd, env=env, text=True, capture_output=True, timeout=120)
            files = [Path(str(prefix) + suffix) for suffix in ('_state.bin', '_arrival.bin')]
            if not valid:
                require(result.returncode != 0 and not any(f.exists() for f in files),
                        'Invalid invocation accepted: ' + name)
                require(('scenario' in result.stderr.lower() or 'usage:' in result.stderr.lower()),
                        'Failure did not identify scenario/usage: ' + result.stderr)
                return
            require(result.returncode == 0, result.stdout + result.stderr)
            lines = result.stdout.splitlines()
            if ranks:
                require(lines.count(f'MPI ranks: {ranks}') == 2, 'Rank count mismatch')
                require('MPI HISTORICAL ENVIRONMENTAL SIMULATION PASSED' in lines, 'MPI completion missing')
            if not output:
                require(not any(f.exists() for f in files), 'Unexpected output')
                return
            arrays = tuple(f.read_bytes() for f in files)
            parameters = tuple(line for line in lines if '=' in line and line.split('=', 1)[0] in keys)
            require(len(parameters) == 8, 'Missing effective parameter record')
            return arrays, parameters

        custom = root / 'custom.conf'
        values = {'reference_rate': .16, 'wind_coefficient': .21, 'slope_coefficient': 1.7,
                  'humidity_coefficient': .8, 'reference_humidity': 55., 'maximum_rate': .8,
                  'diagonal_minimum_wind': 1.2, 'diagonal_maximum_angle': 35.}
        keys = set(values)
        custom.write_text(''.join(f'{k}={v}\n' for k, v in values.items()))
        counts = []
        for name, config in [('baseline', configs/'baseline.conf'),
                             ('reference_rate_high', configs/'reference_rate_high.conf'),
                             ('custom', custom)]:
            ref = run(name+'-seq', 0, config)
            counts.append(ref[0][0].count(1))
            require(ref[0][0][3*8+1] == 1, 'Fixture must propagate across a four-rank row boundary')
            for ranks in (1, 2, 4):
                require(run(f'{name}-{ranks}', ranks, config) == ref, 'MPI output or effective parameters differ')
                print(f'[PASS] {name}: {ranks} ranks, both arrays and effective parameters identical')
            if name == 'baseline':
                require(run('implicit', 4) == ref, 'Implicit defaults differ')
        require(counts[1] > counts[0], 'Sensitivity fixture did not distinguish rates')
        print(f'[PASS] Multi-row sensitivity: {counts[0]} vs {counts[1]} cells')
        run('no-prefix', 2, configs/'baseline.conf', output=False)
        invalid = root / 'invalid.conf'; invalid.write_text('reference_rate=0\n')
        run('invalid', 4, invalid, valid=False)
        run('missing', 4, root/'missing.conf', valid=False)
        run('malformed', 2, output=False, extra=('--scenario',), valid=False)
        print('[PASS] Implicit defaults, optional output and invalid invocation checks')


if __name__ == '__main__':
    main()
