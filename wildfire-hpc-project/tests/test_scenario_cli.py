"""Synthetic integration check for explicit scenario configuration."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile


def fixture(root):
    n = 8
    grid = root / 'grid.bin'
    weather = root / 'weather.bin'
    grid.write_bytes(struct.pack('<8sQQdd', b'WFGRID01', 1, n, 10., 10.)
                     + bytes([1] + [0] * (n - 1)) + bytes([1] * n)
                     + struct.pack('<8d', *([1000.] * n)))
    weather.write_bytes(struct.pack('<8s7I2q', b'WFWTHR01', 1, 1, n, 2, 2, 2, n, 10000, 13600)
                        + struct.pack('<32d', *([0.] * 16 + [293.15] * 16))
                        + struct.pack('<8I', *range(n)) + bytes(n)
                        + struct.pack('<32f', *([0.] * (2*n) + [1.] * n + [0.] * n)))
    return grid, weather


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('executable', type=Path)
    parser.add_argument('--original', type=Path)
    args = parser.parse_args()
    configs = Path(__file__).resolve().parents[1] / 'configs/scenarios'
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        grid, weather = fixture(root)

        def run(name, scenario=None, executable=args.executable, valid=True):
            prefix = root / name
            command = [str(executable.resolve()), str(grid), str(weather), '10000', '300', '30', str(prefix)]
            if scenario is not None:
                command += ['--scenario', str(scenario)]
            result = subprocess.run(command, capture_output=True, text=True)
            files = [Path(str(prefix) + suffix) for suffix in ('_state.bin', '_arrival.bin')]
            if not valid:
                if result.returncode == 0 or any(p.exists() for p in files):
                    raise RuntimeError('Invalid scenario was accepted or produced output')
                return
            if result.returncode:
                raise RuntimeError(result.stdout + result.stderr)
            return tuple(p.read_bytes() for p in files)

        implicit = run('implicit')
        explicit = run('explicit', configs / 'baseline.conf')
        if implicit != explicit:
            raise RuntimeError('Implicit and explicit defaults differ')
        print('[PASS] Implicit and explicit default arrays byte-identical')
        if args.original:
            if run('original', executable=args.original) != explicit:
                raise RuntimeError('Original engine differs from candidate defaults')
            print('[PASS] Original executable and explicit defaults byte-identical')
        high = run('high', configs / 'reference_rate_high.conf')
        counts = [values[0].count(1) for values in (explicit, high)]
        if counts[1] <= counts[0]:
            raise RuntimeError('Sensitivity fixture did not reach more cells')
        print(f'[PASS] Sensitivity fixture reached {counts[0]} vs {counts[1]} cells')
        invalid = root / 'invalid.conf'
        invalid.write_text('reference_rate=0\n')
        run('invalid', invalid, valid=False)
        run('missing', root / 'absent.conf', valid=False)
        print('[PASS] Invalid and missing configurations rejected before output')


if __name__ == '__main__':
    main()
