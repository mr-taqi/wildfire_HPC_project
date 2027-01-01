#!/usr/bin/env python3
"""Step 08A.3.1: scoped patch, independent build and OpenMP numerical regression."""
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HEAD='3093bcc066e792911ea463df96efcc898796e0f0'
BASE='6bec938c7014df1b9c9da4d415f04c8b48371be2'
BRANCH='feature/3d-wildfire-visualization'
TAG='v0.5.0-cuda-environmental'
APP='wildfire-hpc-project'
INPUTS=('349157534b37ad1922aaf53984dc61051864c0a3b9dde65606cf0e81414498f7','1fa5e28bf2a3571e9a3808221f3c5154717bbcb14190b7ba83ba5adedb04ba7b')
EXPECTED={'baseline':(26880,'bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7','84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0'),'reference_rate_high':(66243,'66cb6bb45c6a5893d72370b0bff7bfbe65a39e9552e84dbc29975b1e2e079393','102fb1a1b4ca45779bf0910383247449c3f4a786e2f1c8e6457384895f45698d')}
N=9288592
# Byte hashes of the exact four scoped files, generated from the audited archive and Step 08A.1 patch.
FILES = {'wildfire-hpc-project/docs/experiments/014_openmp_scenario_configuration.md': (None, 'cd758cbe3f3af9056ab20ddd58d82ae9a9f7e3066e5787140a944370c67bd724'), 'wildfire-hpc-project/src/environmental_sim_main.cpp': ('aad33e6bc8f01bd736fd769621759be6d8e1c3c898687a588c9d2616847ac3fb', 'fe047bbb31bf00b3cedb23304c22e4bcdcd14b01b21bae7564c0ed0fb87a5fe1'), 'wildfire-hpc-project/src/portable_sequential_sim_main.cpp': ('d0681d1237b29eb33e486f2cc737719a0218b7fad5091305a0887ff1397e6d66', '327a6e9ae8cf64c0a609effc42389fbea58a1fa77465aa9fe8a4a927de291dab'), 'wildfire-hpc-project/tests/test_scenario_openmp_cli.py': (None, '7d6266d5a0a56cc11f29fd4f182ca0f0a8902eb5eb398c6625c17c30aaefceee')}

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args])

def refs(root):
    for args,expected in [(('branch','--show-current'),BRANCH),(('rev-parse','HEAD'),HEAD),(('rev-parse','refs/heads/master'),BASE),(('rev-parse',f'refs/tags/{TAG}^{{commit}}'),BASE)]:
        require(git(root,*args).decode().strip()==expected,'Unexpected Git reference: '+str(args))
    require(not git(root,'diff','--cached','--name-only'),'Index must be empty')

def status_paths(root):
    return (set(git(root,'diff','--name-only','-z','HEAD','--',APP).decode().split('\0')) | set(git(root,'ls-files','--others','--exclude-standard','-z','--',APP).decode().split('\0'))) - {''}

def patch_state(root):
    actual=status_paths(root)
    require(actual in (set(),set(FILES)), 'Unexpected application changes: '+str(actual))
    for path,(before,after) in FILES.items():
        if before:
            require(hashlib.sha256(git(root,'show',HEAD+':'+path)).hexdigest()==before,'Committed source mismatch: '+path)
        else:
            require(not git(root,'ls-tree',HEAD,'--',path),'Unexpected committed path: '+path)
        f=root/path; expected=after if actual else before
        require((f.is_file() and not f.is_symlink() and digest(f)==expected) if expected else not f.exists(),'Working file mismatch: '+path)
    return bool(actual)

def logged(cmd,log,env):
    with log.open('w') as f:
        p=subprocess.Popen(list(map(str,cmd)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env)
        for line in p.stdout:
            print(line,end='',flush=True); f.write(line)
        require(p.wait()==0,'Command failed; see '+str(log))

def field(text,key):
    values=re.findall(r'^'+re.escape(key)+r': (.+)$',text,re.M)
    require(len(values)==1,'Missing or duplicate field: '+key)
    return values[0]

def main():
    pkg=Path(__file__).resolve().parent
    for line in (pkg/'SHA256SUMS').read_text().splitlines():
        sha,name=line.split('  ',1); require(digest(pkg/name)==sha,'Package hash mismatch: '+name)
    root=Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip())
    app=root/APP; refs(root)
    already=patch_state(root)
    grid=app/'data/processed/simulation/experiment_010a/nainital_grid_v1.bin'
    weather=app/'data/processed/era5/cpp_input/nainital_weather_v1.bin'
    require(tuple(map(digest,(grid,weather)))==INPUTS,'Historical input checksum mismatch')
    configs=app/'configs/scenarios'; config_hashes={name:digest(configs/(name+'.conf')) for name in EXPECTED}
    # Check scenario files against the committed checkpoint before use.
    for name,sha in config_hashes.items():
        require(hashlib.sha256(git(root,'show',HEAD+':'+APP+'/configs/scenarios/'+name+'.conf')).hexdigest()==sha,'Scenario config changed')
    dest=Path.home()/'Downloads/Wildfire-HPC/Step-08A'; dest.mkdir(parents=True,exist_ok=True)
    require(root.resolve() not in dest.resolve().parents and dest.resolve()!=root.resolve(),'Build must be outside repository')
    out=Path(tempfile.mkdtemp(prefix='step08a31-run-',dir=dest)); build=out/'build'
    print('Evidence directory:',out,flush=True)
    opts=['-DCMAKE_BUILD_TYPE=Release','-DBUILD_TESTING=ON','-DWILDFIRE_ENABLE_OPENMP=ON','-DWILDFIRE_ENABLE_GDAL=ON','-DWILDFIRE_ENABLE_MPI=OFF','-DWILDFIRE_ENABLE_CUDA=OFF','-DWILDFIRE_ENABLE_RUNNER_TESTS=ON']
    if platform.system()=='Darwin':
        llvm=subprocess.check_output(['brew','--prefix','llvm'],text=True).strip(); omp=subprocess.check_output(['brew','--prefix','libomp'],text=True).strip()
        require(Path(llvm+'/bin/clang++').is_file() and Path(omp+'/lib/libomp.dylib').is_file(),'Existing Homebrew LLVM/libomp required')
        opts += [f'-DCMAKE_CXX_COMPILER={llvm}/bin/clang++',f'-DOpenMP_CXX_FLAGS=-fopenmp -I{omp}/include','-DOpenMP_CXX_LIB_NAMES=omp',f'-DOpenMP_omp_LIBRARY={omp}/lib/libomp.dylib']
    opts += [f'-DPython3_EXECUTABLE={sys.executable}']
    if not already:
        subprocess.run(['git','-C',str(root),'apply','--check',str(pkg/'step08a31.patch')],check=True)
        subprocess.run(['git','-C',str(root),'apply',str(pkg/'step08a31.patch')],check=True)
    require(patch_state(root),'Expected patch missing'); print('[PASS] Exact scoped patch verified',flush=True)
    env=dict(os.environ, WILDFIRE_EXECUTION_MODE='sequential',OMP_NUM_THREADS='4',OMP_DYNAMIC='FALSE')
    env.pop('OMP_THREAD_LIMIT',None)
    configure=['cmake','-S',app,'-B',build,*opts]
    (out/'build-command.json').write_text(json.dumps(list(map(str,configure)),indent=2)+'\n')
    logged(configure,out/'configure.log',env)
    logged(['cmake','--build',build,'-j','4'],out/'build.log',env)
    logged(['ctest','--test-dir',build,'--output-on-failure'],out/'ctest.log',env)
    exe=build/'wildfire_portable_sequential_sim'; geo=build/'wildfire_environmental_sim'
    logged([sys.executable,app/'tests/test_scenario_cli.py',exe],out/'sequential-cli.log',env)
    logged([sys.executable,app/'tests/test_scenario_openmp_cli.py',exe],out/'openmp-cli.log',env)
    # GDAL CLI rejects a missing explicit scenario before attempting to read any raster.
    probe=subprocess.run([str(geo),*(['unused']*5),'1714122000','1800','30','--scenario',str(out/'absent.conf')],env=env,text=True,capture_output=True)
    (out/'gdal-cli.log').write_text(probe.stdout+probe.stderr)
    require(probe.returncode!=0 and 'Cannot open scenario:' in probe.stderr,'GDAL scenario CLI rejection failed')
    print('[PASS] GDAL application scenario option recognized',flush=True)
    binary_hash=digest(exe); cases=[]
    for name,(count,state_hash,arrival_hash) in EXPECTED.items():
        for threads in (1,2,4):
            label=f'{name}-{threads}'; folder=out/label; folder.mkdir(); prefix=folder/'result'; cfg=configs/(name+'.conf')
            runenv=dict(env,WILDFIRE_EXECUTION_MODE='openmp',OMP_NUM_THREADS=str(threads),OMP_THREAD_LIMIT=str(threads))
            cmd=[str(exe),str(grid),str(weather),'1714122000','1800','30',str(prefix),'--scenario',str(cfg)]
            (folder/'command.json').write_text(json.dumps({'argv':cmd,'environment':{k:runenv[k] for k in ('WILDFIRE_EXECUTION_MODE','OMP_NUM_THREADS','OMP_THREAD_LIMIT','OMP_DYNAMIC')}},indent=2)+'\n'); shutil.copyfile(cfg,folder/'scenario.conf')
            print('\n========== '+label+' ==========',flush=True)
            log=folder/'simulation.log'; logged(cmd,log,runenv); text=log.read_text()
            for k,v in [('Execution mode','OPENMP'),('Configured team size',str(threads)),('Total cells',str(N)),('Initial burning cells','157'),('Completed updates','60'),('Final burning cells',str(count))]: require(field(text,k)==v,'Unexpected '+k)
            require(float(field(text,'Elapsed physical seconds'))==1800 and 'OPENMP HISTORICAL ENVIRONMENTAL SIMULATION PASSED' in text.splitlines(),'Invalid completion')
            paths=[folder/'result_state.bin',folder/'result_arrival.bin']; require(tuple(p.stat().st_size for p in paths)==(N,4*N),'Output size mismatch')
            require(tuple(map(digest,paths))==(state_hash,arrival_hash),'Sequential reference hash mismatch: '+label)
            cases.append({'scenario':name,'threads':threads,'reached_cells':count,'state_sha256':state_hash,'arrival_sha256':arrival_hash,'propagation_seconds':float(field(text,'Propagation seconds'))})
            print('[PASS] Both full-domain arrays match Step 08A.2',flush=True)
    refs(root); require(patch_state(root),'Patch changed'); require(tuple(map(digest,(grid,weather)))==INPUTS,'Input changed'); require(digest(exe)==binary_hash,'Binary changed')
    require(all(digest(configs/(name+'.conf'))==sha for name,sha in config_hashes.items()),'Configuration changed')
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(cases[0]),lineterminator='\n');w.writeheader();w.writerows(cases)
    (out/'report.json').write_text(json.dumps({'checkpoint':HEAD,'platform':platform.platform(),'input_sha256':INPUTS,'binary_sha256':binary_hash,'config_sha256':config_hashes,'cases':cases,'formal_benchmark':False},indent=2)+'\n')
    files=sorted(p for p in out.rglob('*') if p.is_file() and build not in p.parents and p.suffix!='.bin')
    manifest=out/'SHA256SUMS';manifest.write_text(''.join(digest(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in files)); archive=out.with_suffix('.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files+[manifest]: z.write(p,p.relative_to(out))
    with zipfile.ZipFile(archive) as z: require(z.testzip() is None,'Archive integrity failure')
    print((out/'summary.csv').read_text(),end='');print('[PASS] STEP 08A.3.1 OPENMP SCENARIO VALIDATION COMPLETE');print('Upload evidence ZIP:',archive)

if __name__=='__main__':
    try: main()
    except (Exception,KeyboardInterrupt) as exc:
        print('[FAIL]',exc,file=sys.stderr);print('No commit or push performed. Keep the evidence and patch; exact patched state is accepted on rerun.',file=sys.stderr);sys.exit(1)
