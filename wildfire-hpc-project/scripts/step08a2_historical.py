#!/usr/bin/env python3
"""Full-domain Step 08A.2 validation. Writes evidence outside the Git repository."""
import array
import csv
import hashlib
import json
import math
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HEAD = '3762964f1c08a27c0d68f17bbbe771e1c5e04d43'
BASE = '6bec938c7014df1b9c9da4d415f04c8b48371be2'
BRANCH = 'feature/3d-wildfire-visualization'
TAG = 'v0.5.0-cuda-environmental'
APP = 'wildfire-hpc-project'
PATCH_HASH = '6148be2d5dede119b4a4e2e9bb467c19da24ed5cfa4d08a294d1080319255715'
INPUTS = ('349157534b37ad1922aaf53984dc61051864c0a3b9dde65606cf0e81414498f7',
          '1fa5e28bf2a3571e9a3808221f3c5154717bbcb14190b7ba83ba5adedb04ba7b')
OUTPUTS = ('bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7',
           '84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0')
PATHS = ('CMakeLists.txt', 'configs/scenarios/baseline.conf',
         'configs/scenarios/reference_rate_high.conf', 'docs/experiments/012_scenario_configuration.md',
         'include/ScenarioConfig.hpp', 'src/ScenarioConfig.cpp',
         'src/portable_sequential_sim_main.cpp', 'tests/test_scenario_cli.py',
         'tests/test_scenario_config.cpp')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def check_refs(root):
    for args, expected in [(('branch', '--show-current'), BRANCH), (('rev-parse', 'HEAD'), HEAD),
                           (('rev-parse', 'refs/heads/master'), BASE),
                           (('rev-parse', 'refs/tags/'+TAG+'^{commit}'), BASE)]:
        require(git(root, *args).decode().strip() == expected, 'Unexpected Git ref: '+str(args))
    require(not git(root, 'diff', '--cached', '--name-only'), 'Staging area not empty')


def verify_patch(root, patch):
    require(digest(patch) == PATCH_HASH, 'Step 08A.1 patch checksum mismatch')
    expected = {APP+'/'+p for p in PATHS}
    def names(blob):
        return set(blob.decode().split('\0')) - {''}
    actual = names(git(root, 'diff', '--name-only', '-z', 'HEAD', '--', APP))
    actual |= names(git(root, 'ls-files', '--others', '--exclude-standard', '-z', '--', APP))
    require(actual == expected, 'Unexpected application changes: '+str(sorted(actual ^ expected)))
    tracked = names(git(root, 'ls-tree', '-r', '--name-only', '-z', HEAD, '--', APP))
    with tempfile.TemporaryDirectory(prefix='wf08a2-verify-') as tmp:
        scratch = Path(tmp)
        for name in expected & tracked:
            p = scratch/name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(git(root, 'show', HEAD+':'+name))
        subprocess.run(['git','apply','--no-index','--whitespace=error',str(patch)], cwd=scratch, check=True)
        for name in expected:
            p = root/name
            require(p.is_file() and not p.is_symlink() and p.read_bytes() == (scratch/name).read_bytes(),
                    'Patch byte mismatch: '+name)
    return {name: digest(root/name) for name in sorted(expected)}


def field(text, name):
    values = [line[len(name)+2:] for line in text.splitlines() if line.startswith(name+': ')]
    require(len(values) == 1, 'Missing or duplicate field: '+name)
    return values[0]


def run_case(out, name, exe, grid, weather, start, duration, dt, n, initial, scenario=None):
    target = out/name
    target.mkdir()
    prefix = target/'result'
    cmd = [str(exe), str(grid), str(weather), str(start), str(duration), str(dt), str(prefix)]
    if scenario is not None:
        cmd += ['--scenario', str(scenario)]
        shutil.copyfile(scenario, target/'scenario.conf')
    (target/'command.json').write_text(json.dumps(cmd, indent=2)+'\n')
    print('\n========== '+name.upper()+' ==========', flush=True)
    with (target/'simulation.log').open('w') as stream:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            stream.write(line)
            print(line, end='', flush=True)
        require(proc.wait() == 0, 'Execution failed: '+name)
    text = (target/'simulation.log').read_text()
    require('SEQUENTIAL HISTORICAL ENVIRONMENTAL SIMULATION PASSED' in text.splitlines(), 'Missing success marker')
    for key, value in [('Total cells',n), ('Initial burning cells',initial),
                       ('Completed updates',duration//dt), ('Elapsed physical seconds',duration)]:
        require(float(field(text,key)) == value, 'Unexpected '+key+' in '+name)
    paths = (target/'result_state.bin', target/'result_arrival.bin')
    require(tuple(p.stat().st_size for p in paths) == (n,n*4), 'Array length mismatch')
    counts = [0]*5
    growth = [0]*(duration//dt+1)
    # Chunked analysis: bounded memory; preserve raw bytes and arrival sentinels.
    with paths[0].open('rb') as states, paths[1].open('rb') as arrivals:
        for offset in range(0,n,262144):
            size = min(262144,n-offset)
            s = states.read(size)
            a = array.array('i'); a.frombytes(arrivals.read(size*4))
            require(len(s)==size and len(a)==size, 'Truncated arrays')
            for state, arrival in zip(s,a):
                if state == 1:
                    require(0 <= arrival < len(growth), 'Invalid reached arrival')
                    growth[arrival] += 1
                else:
                    require((state,arrival) in ((0,-3),(3,-2),(4,-1)), 'Invalid state/arrival pair')
                counts[state] += 1
    require(growth[0] == initial and counts[1] == int(field(text,'Final burning cells')), 'Reached count mismatch')
    require(counts[1]-initial == int(field(text,'Newly ignited cells')), 'New ignition count mismatch')
    timing = {k: float(field(text,k)) for k in ('Setup seconds','Weather snapshot seconds','Propagation seconds','Simulation loop seconds','Final audit seconds','Output seconds')}
    require(all(math.isfinite(v) and v>=0 for v in timing.values()), 'Invalid timing')
    return {'name':name,'counts':counts,'growth':growth,'hashes':tuple(digest(p) for p in paths),'timing':timing}


def compare(out, first, second, n):
    totals = dict(both_reached=0, baseline_only=0, alternative_only=0, neither_reached=0,
                  common_earlier=0, common_equal=0, common_later=0)
    with (out/first/'result_state.bin').open('rb') as sa, (out/second/'result_state.bin').open('rb') as sb, \
         (out/first/'result_arrival.bin').open('rb') as aa, (out/second/'result_arrival.bin').open('rb') as ab:
        for offset in range(0,n,262144):
            m = min(262144,n-offset)
            x,y = sa.read(m),sb.read(m)
            u,v = array.array('i'),array.array('i')
            u.frombytes(aa.read(m*4)); v.frombytes(ab.read(m*4))
            require(len(x)==len(y)==len(u)==len(v)==m,'Comparison array length mismatch')
            for a,b,i,j in zip(x,y,u,v):
                if a==1 and b==1:
                    totals['both_reached']+=1
                    totals['common_earlier' if j<i else 'common_later' if j>i else 'common_equal']+=1
                elif a==1: totals['baseline_only']+=1
                elif b==1: totals['alternative_only']+=1
                else: totals['neither_reached']+=1
    require(sum(totals[k] for k in ('both_reached','baseline_only','alternative_only','neither_reached'))==n,'Comparison accounting mismatch')
    return totals


def main():
    require(sys.byteorder=='little' and array.array('i').itemsize==4, 'Requires little-endian 32-bit int arrays')
    root = Path(subprocess.check_output(['git','rev-parse','--show-toplevel'], text=True).strip())
    app = root/APP
    dest = Path.home()/'Downloads/Wildfire-HPC/Step-08A'
    require(root.resolve() not in dest.resolve().parents and dest.resolve()!=root.resolve(), 'Evidence must be external')
    previous = dest/'step08a1-run-8kkWUH'
    recovery = previous/'recovery-OcNXI0'
    original = previous/'original-portable-sequential'
    candidate = recovery/'build/wildfire_portable_sequential_sim'
    patch = dest/'step08a_package/step08a1.patch'
    grid = app/'data/processed/simulation/experiment_010a/nainital_grid_v1.bin'
    weather = app/'data/processed/era5/cpp_input/nainital_weather_v1.bin'
    check_refs(root)
    source = verify_patch(root,patch)
    require(tuple(digest(p) for p in (grid,weather))==INPUTS, 'Protected input hash mismatch')
    print('[PASS] Exact source patch, protected refs and both historical input checksums',flush=True)
    with grid.open('rb') as stream:
        magic,rows,cols,dx,dy=struct.unpack('<8sQQdd',stream.read(40))
    n=rows*cols; area=dx*dy/1e6
    require((magic,rows,cols)==(b'WFGRID01',2456,3782) and grid.stat().st_size==40+10*n,'Grid dimensions or size mismatch')
    require(math.isclose(dx*dy,831.8762352909858,rel_tol=1e-12),'Pixel area mismatch')
    binary_hashes={str(p):digest(p) for p in (original,candidate)}
    out=Path(tempfile.mkdtemp(prefix='step08a2-run-',dir=dest))
    print('Evidence and raw output directory:',out,flush=True)
    # Revalidate the exact pair of executables before the costly full-domain runs.
    with (out/'synthetic-recheck.log').open('w') as log:
        subprocess.run([sys.executable,str(app/'tests/test_scenario_cli.py'),str(candidate),'--original',str(original)],stdout=log,stderr=subprocess.STDOUT,check=True)
    print((out/'synthetic-recheck.log').read_text(),end='',flush=True)
    shutil.copyfile(recovery/'terminal.log',out/'step08a1-recovery.log')
    cases=[]
    for name,exe,config in [('original',original,None),('implicit',candidate,None),('explicit',candidate,app/'configs/scenarios/baseline.conf'),('high',candidate,app/'configs/scenarios/reference_rate_high.conf')]:
        result=run_case(out,name,exe,grid,weather,1714122000,1800,30,n,157,config)
        require(result['counts'][3:]==[72846,4512620], 'Barrier totals changed')
        if name!='high':
            require(result['hashes']==OUTPUTS, 'Historical reference output digest mismatch: '+name)
            require(result['counts'][1]==26880,'Historical reached count mismatch')
            print('[PASS] Both arrays match protected Experiment 011 hashes',flush=True)
        cases.append(result)
    overlap=compare(out,'explicit','high',n)
    require(overlap['both_reached']+overlap['baseline_only']==cases[2]['counts'][1] and overlap['both_reached']+overlap['alternative_only']==cases[3]['counts'][1], 'Overlap count mismatch')
    check_refs(root)
    require(verify_patch(root,patch)==source, 'Source changed during runs')
    require(tuple(digest(p) for p in (grid,weather))==INPUTS,'Inputs changed during runs')
    require(all(digest(Path(p))==h for p,h in binary_hashes.items()),'Executable changed during runs')
    with (out/'summary.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n'); writer.writerow(['scenario','reached_cells','newly_reached_cells','projected_reached_km2','state_sha256','arrival_sha256','propagation_seconds'])
        for c in cases: writer.writerow([c['name'],c['counts'][1],c['counts'][1]-157,c['counts'][1]*area,*c['hashes'],c['timing']['Propagation seconds']])
    with (out/'growth.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(['elapsed_seconds',*[c['name']+'_reached' for c in cases]])
        running=[0]*len(cases)
        for k in range(61):
            for i,c in enumerate(cases): running[i]+=c['growth'][k]
            writer.writerow([30*k,*running])
    metadata={'checkpoint':HEAD,'platform':platform.platform(),'input_sha256':dict(zip(map(str,(grid,weather)),INPUTS)),'binary_sha256':binary_hashes,'source_sha256':source,'start_epoch':1714122000,'duration_seconds':1800,'timestep_seconds':30,'pixel_area_m2':dx*dy,'cases':cases,'overlap':overlap,'calibration':'EXPERIMENTAL','formal_benchmark':False}
    (out/'report.json').write_text(json.dumps(metadata,indent=2)+'\n')
    files=sorted(p for p in out.rglob('*') if p.is_file() and p.suffix!='.bin')
    manifest=out/'SHA256SUMS';manifest.write_text(''.join(digest(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in files))
    archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files+[manifest]:z.write(p,p.relative_to(out))
    with zipfile.ZipFile(archive) as z:require(z.testzip() is None,'Evidence ZIP failed integrity check')
    print('\n'+(out/'summary.csv').read_text(),end='')
    print('Spatial overlap:',json.dumps(overlap))
    print('[PASS] Three baseline runs match protected state and arrival hashes')
    print('[PASS] Historical inputs, executable hashes, source and protected refs unchanged')
    print('[PASS] STEP 08A.2 HISTORICAL SCENARIO RUNS COMPLETE')
    print('Upload evidence ZIP:',archive)
    print('Raw arrays retained externally:',out)


if __name__=='__main__':
    try: main()
    except (Exception, KeyboardInterrupt) as exc:
        print('[FAIL] '+str(exc),file=sys.stderr)
        print('Do not delete evidence or reapply the patch. No commit or push was attempted.',file=sys.stderr)
        sys.exit(1)
