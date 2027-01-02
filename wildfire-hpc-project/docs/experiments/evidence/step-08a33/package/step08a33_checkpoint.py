#!/usr/bin/env python3
"""Audit and checkpoint CUDA Step 08A.3.3 from project-local evidence. No push or cleanup."""
import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

HEAD = '170c5ad7e6ee8730390681f2bd54d468e8292075'
BASE = '6bec938c7014df1b9c9da4d415f04c8b48371be2'
BRANCH = 'feature/3d-wildfire-visualization'
TAG = 'v0.5.0-cuda-environmental'
APP = 'wildfire-hpc-project'
E = APP + '/docs/experiments/evidence/step-08a33'
A = E + '/archives'
DOC = APP + '/docs/experiments/016_cuda_scenario_results.md'
PACKAGE = 'Wildfire-HPC-Step-08A33.zip'
FILES = {
    APP+'/docs/experiments/016_cuda_scenario_configuration.md': (None, '8325c52b5f27991758929aa2cc07e5451cff98c21bc411ee57b6190c75620b1a'),
    APP+'/scripts/param/build_cuda.sh': ('3ae5e71734c325fed9d1842bad052fe3a776c407f1377acf557d93050f45e27a', 'e6e8fede775ed6a814f1ad8fa97d07261904669b6fb465e2dcad192c6995fda4'),
    APP+'/src/cuda_environmental_sim_main.cpp': ('e94b067070d8635c7e1387fa2622930ee9bdff64d948674dbfdd249975f8b176', 'c4fc4f1784b004fd01ce4e3578b5a30930e77691c867dedc1953b01ea37133fe'),
    APP+'/tests/test_scenario_cuda_cli.py': (None, 'ca116c8ba277f3464ffd360048455519fa82ffc80c43d215349a994673edbefd'),
}
ARCHIVES = {
    'evidence-197521.zip': 'eecd6a69303671a818867550b0a2b1874aedff91e5f21bee0663f04288188cf9',
    'provenance-197521.tar.gz': '8da925deaf8a0ec0aa852ab6994d223b040b9b47bbdf3a798e9325536c4be046',
    'download-197521.sha256': 'f38de44647998ebb4a5fd14c07b17b8fbe95ee8906397fdd359d2f97929a0932',
    PACKAGE: '6619f6d237adf8701ec5e87f74e96fdec461c3321835281378f4411f4e1db492',
}
INPUTS = ('349157534b37ad1922aaf53984dc61051864c0a3b9dde65606cf0e81414498f7', '1fa5e28bf2a3571e9a3808221f3c5154717bbcb14190b7ba83ba5adedb04ba7b')
EXPECTED = {'baseline': (26880, 'bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7', '84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0'), 'reference_rate_high': (66243, '66cb6bb45c6a5893d72370b0bff7bfbe65a39e9552e84dbc29975b1e2e079393', '102fb1a1b4ca45779bf0910383247449c3f4a786e2f1c8e6457384895f45698d')}
TIMINGS = {'propagation_seconds':'Propagation seconds','setup_seconds':'Setup seconds','simulation_loop_seconds':'Simulation loop seconds','final_audit_seconds':'Final audit seconds','output_seconds':'Output seconds'}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(p):
    require(p.is_file() and not p.is_symlink(), 'Missing or symlink: '+str(p))
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def manifest(data):
    out = {}
    for line in data.decode().splitlines():
        h, name = line.split('  ', 1)
        require(re.fullmatch('[0-9a-f]{64}', h) and name not in out, 'Invalid manifest entry')
        out[name] = h
    return out


def verify_manifest(data, name='SHA256SUMS'):
    records = manifest(data[name])
    require(set(records) == set(data)-{name}, 'Manifest inventory mismatch')
    require(all(sha(data[n]) == h for n,h in records.items()), 'Manifest checksum mismatch')
    return records


def unzip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), 'ZIP integrity failure')
        return {n:z.read(n) for n in z.namelist()}


def audit(archives):
    require(set(archives)==set(ARCHIVES) and all(sha(b)==ARCHIVES[n] for n,b in archives.items()), 'Archive differs from independently audited bytes')
    require(manifest(archives['download-197521.sha256'])=={n:ARCHIVES[n] for n in ('evidence-197521.zip','provenance-197521.tar.gz')}, 'Download manifest mismatch')
    ev = unzip(archives['evidence-197521.zip'])
    require(len(verify_manifest(ev))==22, 'Expected 22 evidence hashes')
    pkg = {n.removeprefix('step08a33_package/'):b for n,b in unzip(archives[PACKAGE]).items()}
    require(len(verify_manifest(pkg))==4, 'Original package mismatch')
    with tarfile.open(fileobj=io.BytesIO(archives['provenance-197521.tar.gz']), mode='r:gz') as t:
        members=t.getmembers()
        require(len(members)==11 and len({m.name for m in members})==11 and all(m.isfile() for m in members), 'Provenance inventory mismatch')
        prov={m.name:t.extractfile(m).read() for m in members}
    require(prov['CHECKPOINT.txt']==ev['CHECKPOINT.txt']==(HEAD+'\n').encode(), 'Checkpoint mismatch')
    require(prov['SOURCE_SHA256SUMS']==ev['SOURCE_SHA256SUMS'], 'Source manifest disagreement')
    require(prov['build/SHA256SUMS']==ev['binary-SHA256SUMS'], 'Binary manifest disagreement')
    require(prov['cuda_scenarios.slurm']==pkg['cuda_scenarios.slurm'], 'Original launcher disagreement')
    require(manifest(prov['recovery-launcher.sha256'])=={'cuda_scenarios_py39.slurm':sha(prov['cuda_scenarios_py39.slurm'])}, 'Recovery launcher checksum mismatch')
    require(prov['job-id.txt'].strip()==b'197517' and prov['job-id-recovery.txt'].strip()==b'197521', 'Job ID mismatch')
    require(b"unexpected keyword argument 'capture_output'" in prov['cuda-scenarios-197517.log'], 'Original failure evidence missing')
    require(b'Python 3.9.0' in prov['cuda-scenarios-197521.log'] and b'[PASS] STEP 08A.3.3 CUDA SCENARIO VALIDATION COMPLETE' in prov['cuda-scenarios-197521.log'], 'Recovery completion evidence missing')
    accounting=prov['accounting-197521.txt'].decode()
    require(re.search(r'^197517\s+\S+\s+FAILED\s+00:00:03\s+1:0\s+rdgpu01',accounting,re.M) and re.search(r'^197521\s+\S+\s+COMPLETED\s+00:00:42\s+0:0\s+rdgpu01',accounting,re.M), 'Accounting mismatch')
    source=manifest(ev['SOURCE_SHA256SUMS'])
    for n,b in [('CHECKPOINT.txt',ev['CHECKPOINT.txt']),('run_gpu.py',pkg['run_gpu.py']),('cuda_scenarios.slurm',pkg['cuda_scenarios.slurm'])]:
        require(source[n]==sha(b), 'Transfer manifest mismatch: '+n)
    r=json.loads(ev['report.json'])
    require(r['checkpoint']==HEAD and r['job_id']=='197521' and r['formal_benchmark'] is False and tuple(r['input_sha256'])==INPUTS, 'Report provenance mismatch')
    require(r['binary_sha256']==manifest(ev['binary-SHA256SUMS']), 'Report binary mismatch')
    require([(c['scenario'],c['backend']) for c in r['cases']]==[(s,b) for s in EXPECTED for b in ('sequential','cuda')], 'Case inventory mismatch')
    rows=list(csv.DictReader(io.StringIO(ev['summary.csv'].decode())))
    require(len(rows)==4,'CSV case count mismatch')
    for c,row in zip(r['cases'],rows):
        s,b=c['scenario'],c['backend']; folder=s+'-'+b
        require(all(row[k]==str(v) for k,v in c.items()), 'CSV and JSON mismatch')
        require((c['reached_cells'],c['state_sha256'],c['arrival_sha256'])==EXPECTED[s], 'Protected reference mismatch')
        require(sha(ev[folder+'/scenario.conf'])==r['config_sha256'][s]==source['source/configs/scenarios/'+s+'.conf'], 'Configuration mismatch')
        log=ev[folder+'/simulation.log'].decode()
        for key,val in {'Total cells':'9288592','Initial burning cells':'157','Completed updates':'60','Elapsed physical seconds':'1800.000000','Final burning cells':str(c['reached_cells']),'Scenario parameters':'explicit'}.items():
            require(re.findall('^'+re.escape(key)+': (.+)$',log,re.M)==[val], 'Simulation log mismatch: '+key)
        for key,label in TIMINGS.items():
            vals=re.findall('^'+label+': (.+)$',log,re.M)
            require(len(vals)==1 and float(vals[0])==c[key], 'Timing mismatch')
        require(b.upper()+' HISTORICAL ENVIRONMENTAL SIMULATION PASSED' in log, 'Simulation completion missing')
        cmd=json.loads(ev[folder+'/command.json'])
        require(cmd[3:6]==['1714122000','1800','30'] and cmd[7]=='--scenario' and cmd[8].endswith('/'+s+'.conf'), 'Command provenance mismatch')
    for text in ('840072','3360288','7.10543e-15','ALL CUDA EQUIVALENCE TESTS PASSED'):
        require(text in ev['cuda-regression.log'].decode(),'Regression evidence missing')
    for s in (*EXPECTED,'custom'):
        require(f'[PASS] {s}: CUDA and sequential arrays and effective parameters identical' in ev['cuda-cli.log'].decode(),'CUDA CLI evidence missing')
    require(b'Sensitivity fixture reached 2 vs 4 cells' in ev['sequential-cli.log'] and b'Invalid and missing configurations rejected before output' in ev['sequential-cli.log'],'Sequential CLI evidence missing')
    require(b'NVIDIA A100 80GB PCIe' in ev['nvidia-smi.log'] and b'V12.3.52' in ev['build.log'],'Hardware/build evidence missing')
    print('[PASS] Archive hashes, 22 evidence hashes, provenance, 4 runs and 8 recorded output hashes')
    return ev,r,source


def document(r):
    rows=[]
    total=lambda c:sum(c[k] for k in ('setup_seconds','simulation_loop_seconds','final_audit_seconds','output_seconds'))
    for a,b in zip(r['cases'][::2],r['cases'][1::2]):
        rows.append(f"| {a['scenario']} | {a['reached_cells']} | {a['propagation_seconds']:.6f} | {b['propagation_seconds']:.6f} | {a['propagation_seconds']/b['propagation_seconds']:.2f}x | {total(a):.6f} | {total(b):.6f} | {total(a)/total(b):.2f}x |")
    return ('''# Experiment 016 — CUDA full-domain scenario validation

## Environment and correctness

On 2 January 2027, the PARAM Rudra login02 build used GCC 12.3.0 and NVCC 12.3.52. Slurm job 197521 ran on rdgpu01 with an NVIDIA A100 80GB PCIe GPU, driver 545.23.06. It completed in 42 seconds with exit code 0:0. The existing CUDA regression suite passed 840,072 exact discrete comparisons and 3,360,288 progress comparisons (maximum absolute progress error 7.10543e-15). The sequential CLI fixture and CUDA CLI baseline, high-rate and all-eight-custom parameter tests passed; the CUDA multi-row sensitivity fixture reached 10 versus 41 cells. All four historical CPU/GPU runs used the protected 2,456 x 3,782 grid (9,288,592 cells), historical weather, 157 initial ignitions, 60 updates of 30 seconds, and explicit configurations with reference rates 0.10 and 0.20 m/s. The recorded SHA-256 digests of all eight state and arrival arrays match the corresponding Step 08A.2 references. This establishes numerical equivalence for these cases, not calibrated predictive accuracy.

## Preliminary performance

Speedup is sequential CPU time divided by CUDA GPU time, using the same scenario and PARAM job. Reported phase total is setup + simulation loop + final audit + output; propagation is already contained in the loop and is not added twice.

| Scenario | Reached | CPU propagation (s) | GPU propagation (s) | Speedup | CPU phase total (s) | GPU phase total (s) | Phase-total speedup |
|---|---:|---:|---:|---:|---:|---:|---:|
'''+ '\n'.join(rows)+'''

The propagation timer measures host wall time of the existing step method including weather sampling, transfers and GPU work, not a standalone kernel timer. The phase total is a sum of reported phases, not independent application wall time. Only one run per backend and scenario was recorded. Repeated controlled HPC benchmarks are deferred to Step 09B. These are experimental modelled reach results, not operational forecasts or warnings.

## Recovery and reproducibility

Job 197517 passed the GPU regression suite but failed at the sequential Python CLI test because the system Python 3.6.8 does not support subprocess.run(capture_output=True, text=True). Loading python/3.9 does not replace the python3 command on this cluster. The successful separate launcher loads python/3.9 and explicitly invokes /home/apps/python-3.9/bin/python3.9 (3.9.0); the source and executable hashes remained unchanged. Use the preserved recovery launcher in provenance-197521.tar.gz as the historical execution record. The original package launcher is preserved unchanged, including its Python limitation. Both job logs and accounting are archived.

The canonical evidence is in evidence/step-08a33/archives/ (original evidence ZIP, provenance TAR.GZ, download manifest and original development package). summary.csv and report.json are exact extracted copies for easy review. The checkpoint utility checks the tested source bytes against the PARAM transfer manifest and the committed Step 08A.2 references. The ZIP excludes raw .bin arrays; the runner verified them on PARAM before packaging. The recorded remote location is ~/wildfire_cuda_08a33/evidence-197521/; continuing retention must be checked separately. This checkpoint does not claim independent rehashing of the eight raw arrays or remote binaries on the Mac. COMMIT_SHA256SUMS uses repository-root paths and excludes itself. No Downloads cleanup or unrelated changes are part of this checkpoint.
''').encode()


def git(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args])


def names(data):
    return set(data.decode().split('\0'))-{''}


def refs(root,expected):
    for ref,value in [('HEAD',expected),('refs/heads/master',BASE),('refs/tags/'+TAG+'^{commit}',BASE)]:
        require(git(root,'rev-parse',ref).decode().strip()==value,'Protected reference mismatch: '+ref)
    require(git(root,'branch','--show-current').decode().strip()==BRANCH,'Wrong branch')


def checkpoint(root,archives,ev,r,source,commit):
    refs(root,HEAD)
    for p,(before,after) in FILES.items():
        if before:
            require(sha(git(root,'show',HEAD+':'+p))==before,'Parent source mismatch: '+p)
        else:
            require(not git(root,'ls-tree',HEAD,'--',p),'New path already committed: '+p)
        require(file_sha(root/p)==after,'Tested source mismatch: '+p)
    dirs=[APP+'/'+d for d in ('src','include','tests','configs/scenarios','scripts/param')]
    transferred={APP+'/'+n[7:]:h for n,h in source.items() if n.startswith('source/')}
    inventory=names(git(root,'ls-tree','-r','--name-only','-z',HEAD,'--',*dirs)) | {p for p in FILES if any(p.startswith(d+'/') for d in dirs)}
    require(set(transferred)==inventory,'Transferred source inventory differs from repository')
    for p,h in transferred.items():
        require(file_sha(root/p)==h,'Transfer source mismatch: '+p)
        if p not in FILES:
            require(sha(git(root,'show',HEAD+':'+p))==h,'Parent transfer mismatch: '+p)
    reference=git(root,'show',HEAD+':'+APP+'/docs/experiments/evidence/step-08a2/summary.csv').decode()
    rows={row['scenario']:row for row in csv.DictReader(reference.splitlines())}
    for s,k in [('baseline','explicit'),('reference_rate_high','high')]:
        row=rows[k]; require((int(row['reached_cells']),row['state_sha256'],row['arrival_sha256'])==EXPECTED[s],'Committed reference mismatch')
    paths=[root/APP/'data/processed/simulation/experiment_010a/nainital_grid_v1.bin', root/APP/'data/processed/era5/cpp_input/nainital_weather_v1.bin']
    require(tuple(map(file_sha,paths))==INPUTS,'Local historical input mismatch')
    print(f'[PASS] Four development files, {len(transferred)} transferred source files, local inputs and committed references')
    files={A+'/'+n:b for n,b in archives.items()}
    files.update({E+'/'+n:ev[n] for n in ('summary.csv','report.json')})
    files[E+'/package/step08a33_checkpoint.py']=Path(__file__).read_bytes()
    files[DOC]=document(r)
    hashes={**{p:v[1] for p,v in FILES.items()},**{p:sha(b) for p,b in files.items()}}
    m=E+'/COMMIT_SHA256SUMS'
    files[m]=''.join(h+'  '+p+'\n' for p,h in sorted(hashes.items())).encode()
    expected=set(FILES)|set(files); hashes[m]=sha(files[m])
    require(len(expected)==13,'Unexpected commit inventory')
    staged=names(git(root,'diff','--cached','--name-only','-z'))
    require(staged<=expected,'Unrelated staged changes; refusing to continue')
    actual=names(git(root,'diff','HEAD','--name-only','-z','--',APP)) | names(git(root,'ls-files','--others','--exclude-standard','-z','--',APP))
    require(set(FILES)<=actual and actual<=expected,'Unexpected project changes: '+str(sorted(actual-expected)))
    require(not (set(files)&names(git(root,'ls-tree','-r','--name-only','-z',HEAD,'--',APP))),'Evidence already tracked')
    for p,b in files.items():
        target=root/p
        require(root.resolve() in target.resolve().parents,'Unsafe output path: '+p)
        if target.exists() or target.is_symlink():
            require(file_sha(target)==sha(b),'Existing file differs: '+p)
    for p in staged:
        require(sha(git(root,'show',':'+p))==hashes[p],'Staged content mismatch: '+p)
    print('[PASS] Exactly 13 intended commit paths; unrelated files excluded')
    if not commit:
        print('Read-only audit complete. Use --commit to create the local checkpoint.')
        return
    for p,b in files.items():
        target=root/p
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as f: f.write(b)
    evidence=sorted(p for p in expected if p.startswith(E+'/'))
    git(root,'add','--',*sorted(expected-set(evidence)))
    git(root,'add','-f','--',*evidence)
    require(names(git(root,'diff','--cached','--name-only','-z'))==expected,'Staging inventory mismatch')
    for p,h in hashes.items():
        require(sha(git(root,'show',':'+p))==h,'Staged checksum mismatch: '+p)
    # Binary archive bytes are checked by SHA-256, text by both SHA-256 and whitespace.
    text=sorted(p for p in expected if not p.endswith(('.zip','.tar.gz')))
    git(root,'-c','core.whitespace=blank-at-eol,blank-at-eof,space-before-tab,cr-at-eol','diff','--cached','--check','--',*text)
    refs(root,HEAD)
    print('[PASS] All staged bytes and text whitespace verified',flush=True)
    subprocess.run(['git','-C',str(root),'commit','-m','Validate configurable CUDA scenarios on PARAM and archive evidence'],check=True)
    new=git(root,'rev-parse','HEAD').decode().strip()
    require(git(root,'rev-parse','HEAD^').decode().strip()==HEAD,'Commit parent mismatch')
    require(names(git(root,'diff-tree','--no-commit-id','--name-only','-r','-z',HEAD,new))==expected,'Committed inventory mismatch')
    for p,h in hashes.items():
        require(sha(git(root,'show',new+':'+p))==h,'Committed checksum mismatch: '+p)
    refs(root,new)
    require(not git(root,'diff','--cached','--name-only'),'Index not empty')
    require(not git(root,'status','--porcelain','--',APP),'Project has remaining changes')
    print('[PASS] Exactly 13 files committed; protected refs unchanged; project clean')
    print('New HEAD:',new)
    print('No remote push or cleanup performed.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--commit',action='store_true')
    parser.add_argument('--package',type=Path,help='Original development ZIP, if not yet archived in project')
    args=parser.parse_args()
    root=Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip())
    archives={}
    for n in ARCHIVES:
        p=root/A/n
        if n==PACKAGE and not p.exists():
            p=args.package or Path.home()/'Downloads/Wildfire-HPC'/PACKAGE
        require(file_sha(p)==ARCHIVES[n],'Archive mismatch: '+str(p))
        archives[n]=p.read_bytes()
    ev,r,source=audit(archives)
    checkpoint(root,archives,ev,r,source,args.commit)


if __name__=='__main__':
    try:
        main()
    except (Exception,KeyboardInterrupt) as e:
        print('[FAIL]',e,file=sys.stderr)
        print('No automatic reset, deletion or cleanup performed. Inspect Git status before retrying.',file=sys.stderr)
        sys.exit(1)
