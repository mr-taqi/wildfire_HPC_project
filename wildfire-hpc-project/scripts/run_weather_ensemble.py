#!/usr/bin/env python3
"""Step 08A.4.3: nine equally weighted historical weather scenarios.
Run from wildfire-hpc-project. No propagation source is changed.
"""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from contextlib import ExitStack
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window
from rasterio.plot import plotting_extent

BASE = "6b9a1b309e95d56600bdc1f9725609ee0399a29c"
MASTER = "6bec938c7014df1b9c9da4d415f04c8b48371be2"
BRANCH = "feature/3d-wildfire-visualization"
TAG = "v0.5.0-cuda-environmental"
DT, DURATION, START = 30, 1800, 1714122000
ROWS, COLS = 2456, 3782
N = ROWS * COLS
GRID = "data/processed/simulation/experiment_010a/nainital_grid_v1.bin"
WEATHER = "data/processed/era5/cpp_input/nainital_weather_v1.bin"
DEM = "data/processed/elevation/nainital_dem_utm44n.tif"
FUEL = "data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif"
DOMAIN = "data/processed/simulation/nainital_simulation_domain_mask.tif"
SCENARIO = "configs/scenarios/baseline.conf"
SCRIPT = "scripts/run_weather_ensemble.py"
DOC = "docs/experiments/019_historical_weather_ensemble.md"
ARCH = "docs/experiments/evidence/step-08a43"
PREV = "docs/experiments/evidence/step-08a42"
INPUTS = {
    GRID: "349157534b37ad1922aaf53984dc61051864c0a3b9dde65606cf0e81414498f7",
    WEATHER: "1fa5e28bf2a3571e9a3808221f3c5154717bbcb14190b7ba83ba5adedb04ba7b",
    DEM: "ff5218f6ff243a8974fd4f69b29f9700d8fe6f6b65992171c59215cb2e5eabca",
    FUEL: "1f487927d30fa5eae28ced27a77655c1d09a9c56c99b5201a1669264eb75060c",
    DOMAIN: "50bbe577bcc56c5f74c790444000827fe708b15a04f7b19446d990c3ce8554da",
    SCENARIO: "d94127b9bdd56a9060fefb41c76cab15a4858e12a86902ed112759e3c1781ad3",
}
REF = {
    "baseline": (26880, "bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7",
                 "84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0"),
    "dry": (30768, "bc547ab5fb1ff2460642e06fe6c60527f90ab49d9c9d948e881ea67b6c83a15d",
            "ef677151ce3c951f9db9c0466752650074caae04793a143f53e899428bfcc630"),
}
CASES = [
    ("baseline", 1, 0, 0), ("lower_wind", .75, 0, 0),
    ("elevated_wind", 1.25, 0, 0), ("stronger_wind", 1.5, 0, 0),
    ("clockwise_wind", 1, 30, 0), ("anticlockwise_wind", 1, -30, 0),
    ("dry", 1, 0, -10), ("humid", 1, 0, 10),
    ("combined", 1.5, 0, -10),
]
FIELDS = {
    "reach_count": ("uint8", 255, "scenario count"),
    "reach_fraction": ("float32", -9999, "fraction of selected scenarios"),
    "earliest_arrival_seconds": ("float32", -9999, "seconds since ignition"),
    "conditional_mean_arrival_seconds": ("float32", -9999, "seconds since ignition"),
    "conditional_sd_arrival_seconds": ("float32", -9999, "seconds; population SD"),
}

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def dump(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")

def manifest(root, dest, files):
    root, dest = Path(root), Path(dest)
    files = sorted(set(Path(x) for x in files))
    with dest.open("x") as f:
        for x in files:
            f.write(f"{sha(x)}  {x.relative_to(root).as_posix()}\n")
    verify_manifest(root, dest)

def verify_manifest(root, path):
    for line in Path(path).read_text().splitlines():
        digest, name = line.split("  ", 1)
        need(sha(Path(root)/name) == digest, "Checksum mismatch: " + name)

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

def check_refs():
    root = Path.cwd()
    outer = Path(git("rev-parse", "--show-toplevel"))
    need(root.samefile(outer/"wildfire-hpc-project"), "Run from nested project root")
    need(git("branch", "--show-current") == BRANCH, "Wrong branch")
    need(git("rev-parse", "HEAD") == BASE, "Wrong parent")
    need(git("rev-parse", "refs/heads/master") == MASTER, "Master changed")
    need(git("rev-parse", TAG+"^{commit}") == MASTER, "Tag changed")
    need(not git("diff", "--cached", "--name-only"), "Index not empty")
    need(not git("diff", "HEAD", "--name-only", "--", "."), "Tracked project files changed")
    need(git("ls-files", "--others", "--exclude-standard", "--", ".").splitlines()
         == [SCRIPT], "Unexpected project files; only new runner expected")

def config(case):
    _, m, theta, rh = case
    return (f"wind_speed_multiplier={m:g}\n"
            f"wind_direction_offset_deg={theta:g}\n"
            f"relative_humidity_offset_pp={rh:g}\n")

def aligned(ds, template):
    return (ds.shape == template.shape and ds.crs == template.crs
            and ds.transform == template.transform and ds.count == 1)

def aggregate_block(initial, states, steps, dt=DT, duration=DURATION):
    """Return maps; independently validate against direct conditional residuals."""
    valid = (initial == 0) | (initial == 1)
    seed = initial == 1
    hit = states == 1
    need(np.all(np.where(initial[None] == 4, (states == 4) & (steps == -1), True)),
         "Excluded barrier changed")
    need(np.all(np.where(initial[None] == 3, (states == 3) & (steps == -2), True)),
         "Non-burnable barrier changed")
    need(np.all(np.where(seed[None], hit & (steps == 0), True)), "Seed changed")
    need(np.all(np.where(initial[None] == 0,
                         ((states == 0) & (steps == -3)) |
                         (hit & (steps > 0) & (steps <= duration//dt)), True)),
         "Invalid arrival/state combination")
    k = states.shape[0]
    count = hit.sum(axis=0, dtype=np.int32)
    reached = count > 0
    times = np.where(hit, steps * dt, 0).astype(np.float64)
    total = times.sum(axis=0)
    sumsq = np.square(times).sum(axis=0)
    denom = np.maximum(count, 1)
    mean = total/denom
    variance = sumsq/denom - mean**2
    need(np.all(variance >= -1e-8), "Negative variance")
    sd = np.sqrt(np.maximum(variance, 0))
    earliest = np.min(np.where(hit, times, duration+dt), axis=0)
    # Independent direct residual calculation (not E[t^2]-E[t]^2).
    direct = np.sqrt(np.where(hit, (times-mean[None])**2, 0).sum(axis=0)/denom)
    need(np.allclose(sd, direct, atol=1e-4, rtol=1e-9), "SD formula mismatch")
    need(np.all((earliest[reached] <= mean[reached]+1e-9) &
                (mean[reached] <= duration)), "Arrival bounds")
    need(np.all(count[seed] == k) and np.all(mean[seed] == 0)
         and np.all(sd[seed] == 0), "Seed aggregation mismatch")
    out = {
        "reach_count": np.where(valid, count, 255).astype("uint8"),
        "reach_fraction": np.where(valid, count/k, -9999).astype("float32"),
        "earliest_arrival_seconds": np.where(reached, earliest, -9999).astype("float32"),
        "conditional_mean_arrival_seconds": np.where(reached, mean, -9999).astype("float32"),
        "conditional_sd_arrival_seconds": np.where(reached, sd, -9999).astype("float32"),
    }
    return out, count, hit

def make_rasters(output, template, initial, states, steps):
    k = len(states)
    histogram = np.zeros(k+1, dtype=np.int64)
    overlap = np.zeros((k, 3), dtype=np.int64)
    reached_counts = np.zeros(k, dtype=np.int64)
    cumulative = np.zeros((k, DURATION//DT+1), dtype=np.int64)
    earlier = np.zeros(k, dtype=np.int64)
    later = np.zeros(k, dtype=np.int64)
    equal = np.zeros(k, dtype=np.int64)
    r, c = initial.shape
    with ExitStack() as stack:
        writers = {}
        for key, (dtype, nodata, unit) in FIELDS.items():
            path = output/(key+".tif")
            dst = stack.enter_context(rasterio.open(
                path, "w", driver="GTiff", height=r, width=c, count=1,
                dtype=dtype, nodata=nodata, crs=template.crs,
                transform=template.transform, compress="deflate", tiled=True,
                blockxsize=256, blockysize=256))
            dst.set_band_description(1, key)
            dst.update_tags(scenario_count=k, equal_weights="true",
                            units=unit, timestep_seconds=DT,
                            duration_seconds=DURATION, calibration="EXPERIMENTAL",
                            semantics="Conditional on known ignition and selected scenarios; not calibrated probability")
            writers[key] = dst
        for y in range(0, r, 96):
            end = min(y+96, r)
            win = Window(0, y, c, end-y)
            ini = initial[y:end]
            st = np.stack([a[y:end] for a in states])
            ar = np.stack([a[y:end] for a in steps])
            maps, count, hit = aggregate_block(ini, st, ar)
            valid = (ini == 0) | (ini == 1)
            histogram += np.bincount(count[valid], minlength=k+1)
            for i in range(k):
                common = hit[0] & hit[i]
                reached_counts[i] += np.count_nonzero(hit[i])
                overlap[i] += [np.count_nonzero(common),
                               np.count_nonzero(hit[i] & ~hit[0]),
                               np.count_nonzero(hit[0] & ~hit[i])]
                earlier[i] += np.count_nonzero(common & (ar[i] < ar[0]))
                later[i] += np.count_nonzero(common & (ar[i] > ar[0]))
                equal[i] += np.count_nonzero(common & (ar[i] == ar[0]))
                cumulative[i] += np.bincount(ar[i][hit[i]], minlength=DURATION//DT+1)
            for key, array in maps.items():
                writers[key].write(array, 1, window=win)
    # Full raster read-back against raw-array recomputation, including metadata.
    with ExitStack() as stack:
        readers = {key:stack.enter_context(rasterio.open(output/(key+".tif"))) for key in FIELDS}
        for key, ds in readers.items():
            dtype, nodata, _ = FIELDS[key]
            need(aligned(ds, template) and ds.dtypes[0] == dtype and ds.nodata == nodata,
                 "GeoTIFF metadata mismatch: "+key)
        for y in range(0, r, 96):
            end = min(y+96,r)
            win = Window(0,y,c,end-y)
            maps, _, _ = aggregate_block(initial[y:end],
                np.stack([a[y:end] for a in states]),
                np.stack([a[y:end] for a in steps]))
            for key, ds in readers.items():
                need(np.array_equal(ds.read(1, window=win), maps[key]),
                     "Raster readback mismatch: "+key)
    need(int(histogram.sum()) == int(np.count_nonzero((initial==0)|(initial==1))),
         "Histogram coverage")
    need(int(np.dot(histogram, np.arange(k+1))) == int(reached_counts.sum()),
         "Reach count conservation")
    need(np.array_equal(overlap[:,0]+overlap[:,1], reached_counts)
         and np.all(overlap[:,0]+overlap[:,2] == reached_counts[0]), "Overlap conservation")
    need(np.array_equal(earlier+later+equal,overlap[:,0]), "Arrival comparison conservation")
    cumulative = cumulative.cumsum(axis=1)
    need(np.array_equal(cumulative[:,-1], reached_counts), "Progression conservation")
    return histogram, reached_counts, overlap, cumulative, earlier, later, equal

def selftest():
    # seed; three eligible cells (one never reached); two barriers.
    initial = np.array([[1,0,0,0,3,4]], dtype="uint8")
    states = np.array([[[1,1,0,0,3,4]], [[1,1,1,0,3,4]], [[1,0,1,0,3,4]]],dtype="uint8")
    steps = np.array([[[0,1,-3,-3,-2,-1]], [[0,3,2,-3,-2,-1]], [[0,-3,4,-3,-2,-1]]],dtype="int32")
    maps, count, _ = aggregate_block(initial,states,steps)
    need(count.tolist()==[[3,2,2,0,0,0]], "Synthetic counts")
    need(np.allclose(maps["reach_fraction"][0,:4],[1,2/3,2/3,0]), "Synthetic fractions")
    need(maps["earliest_arrival_seconds"].tolist()==[[0,30,60,-9999,-9999,-9999]],"Synthetic earliest")
    need(maps["conditional_mean_arrival_seconds"].tolist()==[[0,60,90,-9999,-9999,-9999]],"Synthetic mean")
    need(maps["conditional_sd_arrival_seconds"].tolist()==[[0,30,30,-9999,-9999,-9999]],"Synthetic SD")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        with rasterio.open(root/"template.tif","w",driver="GTiff",height=1,width=6,count=1,
                           dtype="uint8",crs="EPSG:32644",transform=from_origin(500000,3300000,30,30)) as ds:
            ds.write(initial,1)
        with rasterio.open(root/"template.tif") as ds:
            hist, totals, *_ = make_rasters(root,ds,initial,list(states),list(steps))
        need(hist.tolist()==[1,0,2,1] and totals.tolist()==[2,3,2],"Synthetic histogram")
    bad = steps.copy()
    bad[0,0,4] = 0
    try:
        aggregate_block(initial,states,bad)
    except RuntimeError:
        pass
    else:
        raise RuntimeError("Invalid barrier not rejected")
    print("[PASS] Synthetic aggregation, sentinels, independent SD and GeoTIFF round-trip",flush=True)

def plots(output, records, cumulative, template_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm
    from matplotlib.ticker import FuncFormatter
    names = [x["case"].replace("_"," ") for x in records]
    vals = [x["reached_cells"] for x in records]
    fig, ax = plt.subplots(figsize=(10,5.2),layout="constrained")
    bars=ax.barh(names[::-1], vals[::-1], color=["#b45309" if n=="combined" else "#307b8d" for n in names[::-1]])
    ax.bar_label(bars,fmt="%d",padding=4,fontsize=9)
    ax.set_xlim(0,max(vals)*1.17)
    ax.set_xlabel("Reached cells after 30 simulated minutes")
    ax.set_title("Nainital | Controlled weather sensitivity")
    ax.grid(axis="x",alpha=.2)
    fig.savefig(output/"scenario_comparison.png",dpi=180); plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,5.5),layout="constrained")
    for name,series in zip(names,cumulative):
        ax.plot(np.arange(len(series))*DT/60,series,label=name,linewidth=2 if name in ("baseline","dry","combined") else 1.2)
    ax.set(xlabel="Simulated minutes",ylabel="Cumulative reached cells",title="Nainital | Scenario progression")
    ax.grid(alpha=.25); ax.legend(ncol=2,fontsize=8)
    fig.savefig(output/"scenario_progression.png",dpi=180); plt.close(fig)
    with rasterio.open(template_path) as dem, rasterio.open(output/"reach_count.tif") as cnt:
        full=Window(0,0,dem.width,dem.height)
        # A deterministic local detail: densest 256x256 non-overlapping tile.
        best=(-1,None)
        for y in range(0,dem.height,256):
            for x in range(0,dem.width,256):
                w=Window(x,y,min(256,dem.width-x),min(256,dem.height-y))
                a=cnt.read(1,window=w)
                n=int(np.count_nonzero((a>0)&(a!=255)))
                if n>best[0]: best=(n,w)
        for label,win in [("full",full),("detail",best[1])]:
            elevation=dem.read(1,window=win,masked=True)
            counts=cnt.read(1,window=win)
            extent=plotting_extent(elevation,dem.window_transform(win))
            fig,axes=plt.subplots(2,2,figsize=(12,9),layout="constrained")
            for ax,key,title,cmap,vmax in zip(axes.flat,
                    ["reach_fraction","earliest_arrival_seconds","conditional_mean_arrival_seconds","conditional_sd_arrival_seconds"],
                    ["Scenario reach fraction","Earliest arrival (min)","Conditional mean arrival (min)","Conditional arrival SD (min)"],
                    ["YlOrRd","viridis_r","viridis_r","magma"],[1,30,30,15]):
                ax.imshow(elevation,cmap="Greys_r",extent=extent,alpha=.55,interpolation="nearest")
                with rasterio.open(output/(key+".tif")) as src:
                    a=src.read(1,window=win)
                valid=(counts>0)&(counts!=255)
                data=np.ma.array(a if key=="reach_fraction" else a/60,mask=~valid)
                im=ax.imshow(data,extent=extent,cmap=cmap,vmin=0,vmax=vmax,interpolation="nearest")
                fig.colorbar(im,ax=ax,shrink=.73)
                ax.set_title(title,fontsize=11)
                ax.set_xlabel("Easting (km)"); ax.set_ylabel("Northing (km)")
                ax.xaxis.set_major_formatter(FuncFormatter(lambda v,_:f"{v/1000:.1f}"))
                ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_:f"{v/1000:.1f}"))
            fig.suptitle("Nainital | Nine weather scenarios — experimental, not calibrated probability\n"+
                         ("Full domain" if label=="full" else "Detail: tile with greatest number of ensemble-reached cells")+
                         " | unreached and barriers not coloured",fontsize=14)
            fig.savefig(output/("ensemble_maps_"+label+".png"),dpi=160); plt.close(fig)
    print("[PASS] Four scientific figures generated",flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--executable",type=Path)
    args=parser.parse_args()
    selftest()
    if args.self_test: return
    need(args.executable is not None,"Provide --executable from validated Step 08A.4.2 closure")
    root=Path.cwd().resolve()
    check_refs()
    for name,digest in INPUTS.items():
        need(sha(root/name)==digest,"Protected input changed: "+name)
    verify_manifest(root,root/PREV/"source.sha256")
    verify_manifest(root/PREV,root/PREV/"archive.sha256")
    exe=args.executable.resolve()
    previous=json.loads((root/PREV/"revalidated/revalidation-report.json").read_text())
    need(sha(exe)==previous["executable_sha256"],"Executable differs from revalidated binary")
    need(not (root/DOC).exists() and not (root/ARCH).exists(),"Evidence destination exists")
    final=root/"results/geospatial/step-08a43"
    need(not final.exists(),"Results already exist; do not overwrite")
    need(shutil.disk_usage(final.parent).free > 1_500_000_000,"Need at least 1.5 GB free disk")
    with (root/GRID).open("rb") as f:
        magic,rows,cols,pw,ph=struct.unpack("<8sQQdd",f.read(40))
    need((magic,rows,cols)==(b"WFGRID01",ROWS,COLS) and (root/GRID).stat().st_size==40+10*N,
         "Portable grid format mismatch")
    initial=np.memmap(root/GRID,dtype="uint8",mode="r",offset=40,shape=(ROWS,COLS))
    packed_fuel=np.memmap(root/GRID,dtype="uint8",mode="r",offset=40+N,shape=(ROWS,COLS))
    packed_elevation=np.memmap(root/GRID,dtype="<f8",mode="r",offset=40+2*N,shape=(ROWS,COLS))
    need([int(np.count_nonzero(initial==v)) for v in [0,1,3,4]]==[4702969,157,72846,4512620],
         "Initial state accounting mismatch")
    with rasterio.open(root/DEM) as dem,rasterio.open(root/FUEL) as fuel,rasterio.open(root/DOMAIN) as domain:
        need(dem.shape==(ROWS,COLS) and dem.crs.to_epsg()==32644 and aligned(fuel,dem) and aligned(domain,dem),
             "Raster alignment mismatch")
        t=dem.transform
        need(t.b==0 and t.d==0 and math.isclose(t.a,pw,rel_tol=1e-12) and
             math.isclose(-t.e,ph,rel_tol=1e-12),"Pixel geometry mismatch")
        for y in range(0,ROWS,96):
            end=min(y+96,ROWS); w=Window(0,y,COLS,end-y)
            ini=initial[y:end]; f=fuel.read(1,window=w); dm=domain.read(1,window=w)
            e=dem.read(1,window=w)
            need(np.array_equal(dm, (ini!=4).astype("uint8")), "Domain mismatch")
            need(np.array_equal(packed_fuel[y:end],np.where(dm==1,f,0)), "Fuel mismatch")
            need(np.array_equal(np.isin(f,[6,7])&(dm==1),ini==3), "Non-burnable mismatch")
            expected=np.where((dm==1)&(e!=dem.nodata),e,0)
            need(np.array_equal(packed_elevation[y:end],expected),"Elevation mismatch")
    print("[PASS] Protected source, executable, inputs and full raster alignment verified",flush=True)
    work=Path(tempfile.mkdtemp(prefix="step-08a43-work-",dir=final.parent))
    print("Results workspace:",work,flush=True)
    maps_dir=work/"maps"; maps_dir.mkdir()
    case_dir=work/"cases"; case_dir.mkdir()
    records=[]; states=[]; steps=[]
    env=dict(os.environ,WILDFIRE_EXECUTION_MODE="sequential")
    for case in CASES:
        name,m,theta,rh=case
        folder=case_dir/name; folder.mkdir()
        conf=folder/"weather.conf"; conf.write_text(config(case))
        spread=folder/"scenario.conf"; shutil.copyfile(root/SCENARIO,spread)
        command=[str(exe),str(root/GRID),str(root/WEATHER),str(START),str(DURATION),str(DT),
                 str(folder/"result"),"--scenario",str(spread),"--weather-perturbation",str(conf)]
        dump(folder/"command.json",command)
        print("==========",name,"==========",flush=True)
        with (folder/"simulation.log").open("x") as log:
            proc=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT)
        text=(folder/"simulation.log").read_text()
        need(proc.returncode==0, "Simulation failed; inspect "+str(folder/"simulation.log"))
        for token in ["Execution mode: SEQUENTIAL","Weather perturbation: explicit",
                      "Completed updates: 60","Elapsed physical seconds: 1800.000000",
                      "SEQUENTIAL HISTORICAL ENVIRONMENTAL SIMULATION PASSED",
                      "[PASS] Geographical barriers preserved","[PASS] Historical ignitions preserved",
                      "[PASS] Persistent arrival validity","[PASS] Global state accounting"]:
            need(token in text,"Missing simulation audit: "+token)
        for line in config(case).splitlines():
            key,val=line.split("=")
            match=re.search(r"^"+key+r"=(.+)$",text,re.M)
            need(match and float(match.group(1))==float(val),"Weather config not applied: "+key)
        st=folder/"result_state.bin"; ar=folder/"result_arrival.bin"
        need(st.stat().st_size==N and ar.stat().st_size==4*N,"Unexpected output size")
        state=np.memmap(st,mode="r",dtype="uint8",shape=(ROWS,COLS))
        arrival=np.memmap(ar,mode="r",dtype="<i4",shape=(ROWS,COLS))
        count=int(np.count_nonzero(state==1))
        need(int(re.search(r"Final burning cells:\s*(\d+)",text).group(1))==count,"Count mismatch")
        hs,ha=sha(st),sha(ar)
        if name in REF:
            need((count,hs,ha)==REF[name],"Reference mismatch: "+name)
        records.append(dict(case=name,wind_speed_multiplier=m,wind_direction_offset_deg=theta,
                            relative_humidity_offset_pp=rh,reached_cells=count,
                            projected_reached_area_km2=count*pw*ph/1e6,
                            state_sha256=hs,arrival_sha256=ha,
                            propagation_seconds=float(re.search(r"Propagation seconds:\s*([\d.]+)",text).group(1))))
        states.append(state); steps.append(arrival)
        print("[PASS]",name,"reached cells:",count,"reference hash check" if name in REF else "",flush=True)
    with rasterio.open(root/DEM) as dem:
        hist,totals,overlap,cumulative,earlier,later,equal=make_rasters(maps_dir,dem,initial,states,steps)
    need(totals.tolist()==[x["reached_cells"] for x in records],"Aggregated count mismatch")
    for i,row in enumerate(records):
        common,added,lost=map(int,overlap[i])
        row.update(change_percent=100*(row["reached_cells"]-records[0]["reached_cells"])/records[0]["reached_cells"],
                   common_with_baseline=common,only_this_scenario=added,only_baseline=lost,
                   jaccard=common/(common+added+lost),
                   earlier_common_cells=int(earlier[i]),later_common_cells=int(later[i]),
                   equal_arrival_common_cells=int(equal[i]))
    with (work/"scenario_summary.csv").open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0])); writer.writeheader(); writer.writerows(records)
    with (work/"progression.csv").open("x",newline="") as f:
        writer=csv.writer(f); writer.writerow(["seconds"]+[x["case"] for x in records])
        for i, row in enumerate(cumulative.T): writer.writerow([i*DT]+row.tolist())
    report=dict(development_parent=BASE,backend="SEQUENTIAL",scenario_count=len(CASES),
                calibration="EXPERIMENTAL",formal_benchmark=False,weighting="equal; selected scenarios only",
                start_epoch=START,duration_seconds=DURATION,timestep_seconds=DT,total_cells=N,
                eligible_cells=int(hist.sum()),excluded_cells=4512620,nonburnable_cells=72846,
                initial_ignitions=157,pixel_area_m2=pw*ph,
                union_reached_cells=int(hist[1:].sum()),all_scenarios_reached_cells=int(hist[-1]),
                scenario_count_histogram=hist.tolist(),state_arrival_values_validated=2*N*len(CASES),
                raster_values_readback=5*N,baseline_and_dry_hashes_verified=True,
                executable_sha256=sha(exe),runner_sha256=sha(root/SCRIPT),inputs_sha256=INPUTS,
                cases=records)
    dump(work/"report.json",report)
    plots(maps_dir,records,cumulative,root/DEM)
    for name,digest in INPUTS.items(): need(sha(root/name)==digest,"Input changed during run")
    need(sha(exe)==previous["executable_sha256"],"Executable changed during run")
    check_refs()
    dump(work/"environment.json",dict(python=sys.version,numpy=np.__version__,rasterio=rasterio.__version__,
          git_parent=BASE,backend="SEQUENTIAL"))
    manifest(work,work/"SHA256SUMS",[p for p in work.rglob("*") if p.is_file()])
    # Close memory maps before renaming the successful workspace.
    states.clear(); steps.clear()
    work.rename(final)
    # Keep commands, exact configs, logs, figures, CSVs and checksums in Git.
    # Large raw arrays and GeoTIFFs stay in the ignored results directory.
    archive=root/ARCH
    archive.mkdir(parents=True,exist_ok=False)
    for src in sorted(final.rglob("*")):
        if src.is_file() and src.suffix not in (".bin",".tif"):
            dest=archive/src.relative_to(final)
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dest)
            need(sha(src)==sha(dest),"Archive copy mismatch")
    (archive/"README.md").write_text(
        "# Historical weather ensemble evidence\n\n"
        "Full output SHA256SUMS refers to results/geospatial/step-08a43, including locally retained "
        "binary arrays and GeoTIFFs. archive.sha256 covers the compact tracked evidence itself. "
        "Archived commands record the original temporary execution paths. "
        "The runner regenerates the experiment from verified inputs and executable.\n")
    manifest(archive,archive/"archive.sha256",[p for p in archive.rglob("*") if p.is_file()])
    doc=root/DOC
    lines=["# Experiment 019 — Historical weather ensemble","",
        f"Development parent: `{BASE}`.","",
        "Nine equally weighted deterministic weather perturbations, using the same historical Nainital "
        "grid, ERA5 inputs, ignition cells, baseline spread parameters and 60 updates of 30 s. "
        "The high reference-rate case is not part of this weather-only ensemble.","",
        "| Scenario | Wind multiplier | Clockwise offset (deg) | RH offset (pp) | Reached cells | Projected area (km²) | Change (%) |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for r in records:
        lines.append(f"| {r['case']} | {r['wind_speed_multiplier']:g} | {r['wind_direction_offset_deg']:g} | "
                     f"{r['relative_humidity_offset_pp']:g} | {r['reached_cells']} | "
                     f"{r['projected_reached_area_km2']:.4f} | {r['change_percent']:+.2f} |")
    lines += ["",f"Union reached cells: {report['union_reached_cells']}. "
        f"Reached by all nine: {report['all_scenarios_reached_cells']}.","",
        "## Mathematics and encodings","",
        "For cell i, count C_i is the sum of reached indicators across K=9 scenarios; "
        "reach fraction is C_i/K. Arrival indices are converted to seconds by multiplying by 30. "
        "Earliest arrival is the minimum over reaching scenarios. Conditional mean is the sum of their "
        "arrival seconds divided by C_i. Population SD is sqrt(sum(t²)/C_i − mean²), independently "
        "checked using squared residuals. A single reaching scenario has conditional SD zero, "
        "which does not imply low uncertainty. Initial ignitions have zero arrival. "
        "Unreached eligible cells have count/fraction zero and arrival NoData. "
        "Excluded and non-burnable cells have NoData for all five products "
        "(255 for count, −9999 for floating maps).","",
        "## Validation and limitations","",
        "Synthetic aggregation and GeoTIFF round-trip passed. Baseline and dry outputs match Experiment 018 "
        "exactly. Every scenario was checked against original geographical state/arrival encodings; "
        "all five output rasters were read back and checked against raw arrays. "
        "Count conservation, overlap conservation, arrival comparison and cumulative progression passed.","",
        "These are selected-scenario reach fractions conditional on the specified ignitions and 30-minute "
        "horizon, not calibrated wildfire probabilities. Conditional arrival summaries exclude scenarios "
        "that do not reach a cell; they are not unconditional forecasts. The effective humidity adjustment "
        "does not reconstruct thermodynamic weather. Pixel-count area is projected area, not observed "
        "burned area. Sequential only; formal ensemble scaling, asset exposure, operational forecasting "
        "and independent physical calibration remain outside this experiment.","",
        "Evidence: `evidence/step-08a43/`. Full arrays and georeferenced maps: "
        "`results/geospatial/step-08a43/` (local ignored storage)."]
    doc.write_text("\n".join(lines)+"\n")
    verify_manifest(final,final/"SHA256SUMS")
    print("\n========== ENSEMBLE SUMMARY ==========",flush=True)
    for r in records: print(f"{r['case']:22s} {r['reached_cells']:8d} {r['change_percent']:+8.2f}%")
    print("Union reached cells:",report["union_reached_cells"])
    print("All-nine reached cells:",report["all_scenarios_reached_cells"])
    print("Scenario count histogram:",hist.tolist())
    print("[PASS] All scenario arrays, conservation checks and GeoTIFF read-back validated")
    print("[PASS] Evidence and report generated; no staging or commit performed")
    print("Results:",final)
    print("Evidence:",archive)
    print("[READY] STEP 08A.4.3 REVIEW BEFORE CHECKPOINT")

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("[FAIL]",exc,file=sys.stderr)
        raise
