"""Step 07B.4: isolate dynamic HUD and slider costs; compare a fixed-size native HUD.
Run from the wildfire-hpc-project directory in the dedicated 3D environment.
All outputs are in build/visualization-3d; source rasters are read-only.
"""
import argparse
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
import rasterio

FUEL = [
    ('Forest', '#315b38'), ('Shrub', '#718347'), ('Grass', '#a6b76b'),
    ('Cropland', '#c5ac70'), ('Sparse vegetation', '#ac9981'),
    ('Built-up', '#a5a9ad'), ('Snow / water', '#547da0'),
    ('Wetland', '#559c91'), ('Mangrove', '#245b52'), ('Moss / lichen', '#929a68'),
]
FUEL_COUNTS = [3949807, 38203, 275280, 405098, 34478, 69502, 3344, 260, 0, 0]
SHAPE = (2456, 3782)
INPUTS = {
    'dem': 'data/processed/elevation/nainital_dem_utm44n.tif',
    'fuel': 'data/processed/fuel/nainital_fuel_classes_aligned_utm44n.tif',
    'domain': 'data/processed/simulation/nainital_simulation_domain_mask.tif',
    'csv': 'data/processed/firms/nainital_initial_ignitions.csv',
}
OUTPUTS = {k: 'data/processed/simulation/experiment_008_dt30/' + n + '.tif'
           for k, n in [('state', 'fire_state'), ('arrival', 'arrival_seconds'),
                        ('steps', 'arrival_time'), ('ignitions', 'initial_ignitions')]}
EVIDENCE = Path('docs/experiments/008_evidence')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify_hashes(expected):
    for path, sha in expected.items():
        require(digest(path) == sha, f'SHA256 mismatch: {path}')


def load(root):
    provenance = root / EVIDENCE / 'provenance'
    inputs = json.loads((provenance / 'input_manifest.json').read_text())
    outputs = json.loads((provenance / 'output_checksums.json').read_text())
    expected = {root / path: inputs[path]['sha256'] for path in INPUTS.values()}
    expected.update({root / path: outputs[path] for path in OUTPUTS.values()})
    verify_hashes(expected)
    print('[PASS] All eight original checksums', flush=True)
    paths = INPUTS | OUTPUTS
    with rasterio.open(root / paths['arrival']) as ds:
        shape, transform, crs = ds.shape, ds.transform, ds.crs
        require(shape == SHAPE and crs and crs.to_epsg() == 32644, 'Grid/CRS mismatch')
        require(ds.tags().get('TIME_UNIT') == 'SECONDS', 'Invalid arrival units')
        require(ds.tags().get('MODEL_CALIBRATION') == 'EXPERIMENTAL', 'Missing calibration tag')
    arrays = {}
    for key, path in paths.items():
        if key == 'csv':
            continue
        with rasterio.open(root / path) as ds:
            require(ds.shape == shape and ds.crs == crs and ds.transform == transform,
                    f'Raster alignment mismatch: {path}')
            arrays[key] = ds.read(1)
    z, fuel, domain, state, arrival, steps, ignition = (
        arrays[k] for k in ('dem', 'fuel', 'domain', 'state', 'arrival', 'steps', 'ignitions'))
    require(np.isin(domain, (0, 1)).all(), 'Invalid domain values')
    valid = domain == 1
    reached = arrival >= 0
    require(int(valid.sum()) == 4775972, 'Domain count mismatch')
    require(np.all(np.isfinite(z[valid]) & (z[valid] != -9999)), 'Invalid terrain')
    require(np.isin(fuel[valid], np.arange(1, 11)).all(), 'Invalid fuel code')
    require(np.bincount(fuel[valid].astype(np.int64), minlength=11)[1:].tolist() == FUEL_COUNTS,
            'Fuel distribution differs from simulation grid contract')
    require(np.isfinite(arrival).all(), 'Nonfinite arrival')
    require(np.all(reached | np.isin(arrival, (-4, -3, -2, -1))), 'Unexpected arrival sentinel')
    require(np.array_equal(reached, state == 1), 'Fire state mismatch')
    require(np.array_equal(state == 4, ~valid), 'Excluded state mismatch')
    require(np.array_equal(state == 3, arrival == -2), 'Nonburnable state mismatch')
    require(np.array_equal(state == 0, arrival == -3), 'Unburned state mismatch')
    require(np.array_equal(arrival, np.where(steps >= 0, steps * 30.0, steps)), 'Time-step mismatch')
    require(np.isin(ignition, (0, 1)).all(), 'Invalid ignition raster')
    require(np.array_equal(ignition == 1, arrival == 0), 'Initial ignition mismatch')
    require(np.all(valid[reached]) and not np.isin(fuel[reached], (6, 7)).any(), 'Invalid reached cell')
    require(int(reached.sum()) == 26880 and int(ignition.sum()) == 157, 'Reached/ignition counts mismatch')
    require(float(arrival.max()) <= 1800, 'Arrival after simulation duration')
    with (root / INPUTS['csv']).open(newline='') as f:
        seed_records = [(int(row['row']), int(row['col'])) for row in csv.DictReader(f)]
    seed_cells = set(zip(*np.where(ignition == 1)))
    require(len(seed_records) == len(set(seed_records)) == 157 and set(seed_records) == seed_cells,
            'Historical FIRMS CSV and ignition raster disagree')
    print('[PASS] Raster alignment, all fuel counts, states and 157 FIRMS seeds', flush=True)
    rr, cc = np.where(reached)
    order = np.argsort(arrival[rr, cc], kind='stable')
    rr, cc = rr[order], cc[order]
    times = arrival[rr, cc].astype(np.float64)
    area = abs(transform.a * transform.e - transform.b * transform.d)
    timeline = np.arange(0, 1801, 30)
    counts = np.searchsorted(times, timeline, side='right')
    with (root / EVIDENCE / 'tables/fire_growth_corrected.csv').open(newline='') as f:
        reference = list(csv.DictReader(f))
    require([int(row['elapsed_seconds']) for row in reference] == timeline.tolist(), 'Reference time grid mismatch')
    require([int(row['reached_cells']) for row in reference] == counts.tolist(), 'Growth reference mismatch')
    require(np.allclose([float(row['projected_reached_area_km2']) for row in reference],
                        counts * area / 1e6, rtol=0, atol=1e-8), 'Area reference mismatch')
    print('[PASS] All 61 recorded growth counts and projected areas', flush=True)
    print('Pixel area (m2):', area, flush=True)
    for t, count in zip(timeline[::10], counts[::10]):
        print(f'{t//60:02d}:00 | {count:,} reached cells | {count*area/1e6:.6f} km2', flush=True)
    return z, fuel, valid, transform, rr, cc, times, area, expected


def best_window(reached_rows, reached_cols, shape, tile=256):
    best_count, best = -1, None
    for r0 in range(0, shape[0], tile // 2):
        for c0 in range(0, shape[1], tile // 2):
            r1, c1 = min(r0+tile, shape[0]), min(c0+tile, shape[1])
            count = int(((reached_rows >= r0) & (reached_rows < r1) &
                         (reached_cols >= c0) & (reached_cols < c1)).sum())
            if count > best_count:
                best_count, best = count, (r0, r1, c0, c1)
    return best, best_count


def sample_axis(start, stop, stride):
    a = np.arange(start, stop, stride, dtype=np.int64)
    if a[-1] != stop - 1:
        a = np.append(a, stop - 1)
    return a


def coordinates(transform, rr, cc, origin):
    r, c = rr + .5, cc + .5
    return (transform.c + transform.a*c + transform.b*r - origin[0],
            transform.f + transform.d*c + transform.e*r - origin[1])


def drape(rows, cols, sampled_z, good, rr, cc, actual):
    """Interpolate the exact two-triangle display surface at original cell centres.
    For masked/absent faces retain the actual DEM elevation instead.
    """
    i = np.clip(np.searchsorted(rows, rr, side='right')-1, 0, len(rows)-2)
    j = np.clip(np.searchsorted(cols, cc, side='right')-1, 0, len(cols)-2)
    u = (rr-rows[i]) / (rows[i+1]-rows[i])
    v = (cc-cols[j]) / (cols[j+1]-cols[j])
    a, b = sampled_z[i,j], sampled_z[i+1,j]
    c, d = sampled_z[i+1,j+1], sampled_z[i,j+1]
    interpolated = np.where(u >= v, a+(b-a)*u+(c-b)*v, a+(d-a)*v+(c-d)*u)
    # Where a marker lies at a sampled boundary vertex with no face on the
    # chosen side, actual elevation is still the correct vertex elevation.
    inside = good[i,j] & (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
    return np.where(inside, interpolated, actual), int((~inside).sum())


def self_test():
    a = sample_axis(0, 6, 4)
    require(a.tolist() == [0, 4, 5], 'Sample endpoints')
    z = np.array([[0., 10.], [20., 40.]])
    axis = np.array([0, 4])
    r, c = np.array([0, 4, 2, 3, 1]), np.array([0, 4, 2, 1, 3])
    got, fallback = drape(axis, axis, z, np.ones((1, 1), bool), r, c, np.zeros(5))
    require(np.allclose(got, [0, 40, 20, 20, 15]), f'Triangle interpolation {got}')
    got, fallback = drape(axis, axis, z, np.zeros((1,1), bool), r, c, np.full(5, 42.))
    require(np.all(got == 42) and fallback == 5, 'Masked-face fallback')
    best, count = best_window(np.array([1, 2, 9]), np.array([1, 2, 9]), (10,10), tile=4)
    require(best == (0,4,0,4) and count == 2, 'Cluster selection')
    print('[PASS] Synthetic geometry and cluster-selection unit checks', flush=True)


class Playback:
    """Model time advances in exact 30-second steps; display timing is independent."""
    def __init__(self, interval=0.5):
        require(math.isfinite(interval) and interval > 0, 'Invalid playback interval')
        self.interval = interval
        self.seconds = 0
        self.playing = False
        self.next_tick = math.inf

    def seek(self, value):
        self.seconds = int(np.clip(round(float(value)/30)*30, 0, 1800))
        self.playing = False
        self.next_tick = math.inf

    def toggle(self, now):
        if self.playing:
            self.seek(self.seconds)
        else:
            if self.seconds == 1800:
                self.seconds = 0
            self.playing = True
            self.next_tick = now + self.interval

    def tick(self, now):
        if not self.playing or now < self.next_tick:
            return False
        self.seconds = min(self.seconds + 30, 1800)
        self.next_tick = now + self.interval
        if self.seconds == 1800:
            self.seek(1800)
        return True


def playback_self_test():
    p = Playback(.5)
    p.toggle(10)
    require(not p.tick(10.49) and p.tick(10.5) and p.seconds == 30, 'First playback tick')
    p.toggle(10.6)
    require(not p.tick(12) and p.seconds == 30, 'Pause failed')
    p.toggle(12)
    require(p.tick(12.5) and p.seconds == 60, 'Resume failed')
    p.seek(960)
    require(not p.playing and p.seconds == 960 and not p.tick(20), 'Scrub pause failed')
    p.seek(1770)
    p.toggle(20)
    require(p.tick(20.5) and p.seconds == 1800 and not p.playing, 'End stop failed')
    p.toggle(21)
    require(p.seconds == 0 and p.playing, 'Replay failed')
    p.seek(0)
    require(not p.playing and p.seconds == 0, 'Reset failed')
    p.toggle(30)
    for i in range(1,61):
        require(p.tick(30+i*.5) and p.seconds == i*30, 'Full timeline tick mismatch')
    require(not p.playing and not p.tick(100), 'Full playback end failed')
    print('[PASS] Playback logic: all 61 states, pause, resume, seek, reset, replay', flush=True)


def sample_trees(z, fuel, valid, transform, window, origin, exaggeration, count, seed):
    """One illustrative tree per selected forest cell; jitter stays in that cell.

    Full-resolution display only. Reject cells adjacent to masked triangles,
    so every tree base is interpolated on a real rendered terrain triangle.
    """
    r0, r1, c0, c1 = window
    local_valid = valid[r0:r1, c0:c1]
    local_z = z[r0:r1, c0:c1].astype(np.float64)
    good = (local_valid[:-1, :-1] & local_valid[1:, :-1] &
            local_valid[1:, 1:] & local_valid[:-1, 1:])
    eligible = ((fuel[r0+1:r1-1, c0+1:c1-1] == 1) &
                good[:-1, :-1] & good[1:, :-1] & good[:-1, 1:] & good[1:, 1:])
    rr, cc = np.where(eligible)
    rr, cc = rr + r0 + 1, cc + c0 + 1
    rng = np.random.default_rng(seed)
    n = min(count, len(rr))
    chosen = rng.choice(len(rr), size=n, replace=False)
    rr, cc = rr[chosen], cc[chosen]
    fr = rr + rng.uniform(-.24, .24, n)
    fc = cc + rng.uniform(-.24, .24, n)
    require(np.array_equal(np.floor(fr+.5).astype(int), rr) and
            np.array_equal(np.floor(fc+.5).astype(int), cc), 'Tree jitter changed source cell')
    require(np.all(valid[rr, cc] & (fuel[rr, cc] == 1)), 'Tree outside forest domain')
    require(len(np.unique(rr*z.shape[1]+cc)) == n, 'Duplicate source tree cells')
    x, y = coordinates(transform, fr, fc, origin)
    ground, fallback = drape(np.arange(r0, r1), np.arange(c0, c1), local_z,
                             good, fr, fc, z[rr, cc])
    require(fallback == 0, 'Tree has no rendered ground face')
    points = np.column_stack((x, y, ground*exaggeration))
    height = rng.uniform(12., 24., n)
    width = rng.uniform(5., 10., n)
    scales = np.column_stack((width, width, height*exaggeration))
    greens = np.array([[39, 91, 46], [52, 111, 57], [67, 124, 62],
                       [34, 78, 43], [82, 132, 65]], dtype=np.uint8)
    colors = greens[rng.integers(0, len(greens), n)]
    require(np.isfinite(points).all() and np.isfinite(scales).all() and
            np.all(scales > 0), 'Invalid tree geometry')
    return points, scales, colors, rr, cc, len(chosen), int(eligible.sum())


TREE_QUALITY = {
    # trunk sides, crown sides, normalized crown tiers
    'full': (7, 9, ((.25, .76, .50), (.43, .90, .39), (.61, 1., .27))),
    'balanced': (5, 6, ((.25, .83, .50), (.52, 1., .33))),
    'fast': (4, 5, ((.25, 1., .50),)),
}


def tree_actors(points, scales, colors, quality='full'):
    """Two GPU glyph actors for all trees, not thousands of separate actors."""
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk
    vtk_points = vtk.vtkPoints()
    vtk_points.SetData(numpy_to_vtk(np.ascontiguousarray(points), deep=True))
    instances = vtk.vtkPolyData()
    instances.SetPoints(vtk_points)
    for name, values in [('Tree scale', scales), ('Crown RGB', colors)]:
        arr = numpy_to_vtk(np.ascontiguousarray(values), deep=True)
        arr.SetName(name)
        instances.GetPointData().AddArray(arr)
    # Normalized trunk: cylinder axis is initially Y, rotated to Z.
    trunk = vtk.vtkCylinderSource()
    trunk.SetRadius(.045)
    trunk.SetHeight(.63)
    trunk.SetCenter(0, .315, 0)
    trunk_sides, crown_sides, tiers = TREE_QUALITY[quality]
    trunk.SetResolution(trunk_sides)
    rotation = vtk.vtkTransform()
    rotation.RotateX(90)
    trunk_filter = (vtk.vtkTransformFilter() if hasattr(vtk, "vtkTransformFilter")
                    else vtk.vtkTransformPolyDataFilter())
    trunk_filter.SetTransform(rotation)
    trunk_filter.SetInputConnection(trunk.GetOutputPort())
    trunk_filter.Update()
    # Reusable crown tiers, all pointing upward along Z.
    crown = vtk.vtkAppendPolyData()
    for base, top, radius in tiers:
        cone = vtk.vtkConeSource()
        cone.SetDirection(0, 0, 1)
        cone.SetCenter(0, 0, (base+top)/2)
        cone.SetHeight(top-base)
        cone.SetRadius(radius)
        cone.SetResolution(crown_sides)
        cone.CappingOn()
        cone.Update()
        crown.AddInputData(cone.GetOutput())
    crown.Update()
    result = []
    for source, is_crown in [(trunk_filter.GetOutput(), False), (crown.GetOutput(), True)]:
        mapper = vtk.vtkGlyph3DMapper()
        mapper.SetInputData(instances)
        mapper.SetSourceData(source)
        mapper.ScalingOn()
        mapper.SetScaleArray('Tree scale')
        mapper.SetScaleModeToScaleByVectorComponents()
        mapper.SetScaleFactor(1.)
        mapper.OrientOff()
        mapper.SetClamping(False)
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        prop = actor.GetProperty()
        prop.SetAmbient(.42)
        prop.SetDiffuse(.58)
        if is_crown:
            mapper.SetScalarModeToUsePointFieldData()
            mapper.SelectColorArray('Crown RGB')
            mapper.SetColorModeToDirectScalars()
            mapper.ScalarVisibilityOn()
        else:
            mapper.ScalarVisibilityOff()
            prop.SetColor(.34, .22, .12)
        result.append(actor)
    return result


def glyph_triangle_count(actors):
    import vtk
    total = 0
    for actor in actors:
        tri = vtk.vtkTriangleFilter()
        tri.SetInputData(actor.GetMapper().GetSource(0))
        tri.Update()
        total += tri.GetOutput().GetNumberOfPolys()
    return total


def trees_self_test():
    from affine import Affine
    z = np.arange(100, dtype=float).reshape(10, 10)
    fuel = np.ones((10, 10), dtype=np.uint8)
    fuel[4, 4] = 4
    valid = np.ones_like(fuel, dtype=bool)
    valid[6, 6] = False
    transform = Affine(30, 0, 100, 0, -30, 300)
    params = (z, fuel, valid, transform, (0, 10, 0, 10), (100, 0), 2., 100, 2027)
    a = sample_trees(*params)
    b = sample_trees(*params)
    require(all(np.array_equal(x, y) for x, y in zip(a, b)), 'Tree sampling not reproducible')
    points, scales, colors, rr, cc, n, eligible = a
    require(n == eligible == 54, f'Unexpected eligible synthetic cell count: {n}')
    # Planar DEM: z(r,c)=10*r+c, verify the interpolated bases independently.
    fractional_c = points[:, 0]/30-.5
    fractional_r = (300-points[:, 1])/30-.5
    require(np.allclose(points[:, 2], 2*(10*fractional_r+fractional_c)), 'Tree base off terrain')
    require(np.all(fuel[rr, cc] == 1) and np.all(valid[rr, cc]), 'Invalid source forest cells')
    empty = sample_trees(*params[:-2], 0, 2027)
    require(empty[0].shape == (0, 3), 'Zero tree request failed')
    for quality, expected in [('full', 72), ('balanced', 36), ('fast', 20)]:
        actors = tree_actors(points, scales, colors, quality)
        require(len(actors) == 2 and all(a.GetMapper().GetInput().GetNumberOfPoints() == n for a in actors),
                'Glyph instance count mismatch')
        require(glyph_triangle_count(actors) == expected, 'Unexpected glyph triangle count: '+quality)
        print(f'[PASS] {quality}: {expected} triangles per tree', flush=True)
    print('[PASS] Tree reproducibility, forest mask, cell ownership, terrain contact and two glyph pipelines', flush=True)


def directed_boundary(tri, n_points):
    """Return oriented edges belonging to exactly one top triangle."""
    edges = np.concatenate((tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]))
    low = np.minimum(edges[:, 0], edges[:, 1])
    high = np.maximum(edges[:, 0], edges[:, 1])
    keys = low * np.int64(n_points) + high
    order = np.argsort(keys, kind='stable')
    k = keys[order]
    starts = np.r_[0, np.flatnonzero(k[1:] != k[:-1]) + 1]
    counts = np.diff(np.r_[starts, len(k)])
    require(np.all(counts <= 2), 'Non-manifold terrain edge')
    pairs = starts[counts == 2]
    require(np.array_equal(edges[order[pairs]], edges[order[pairs+1]][:, ::-1]),
            'Inconsistent terrain winding')
    return edges[order[starts[counts == 1]]]


def solid_earth_geometry(points, tri, thickness):
    """Close the displayed terrain footprint, not the unsampled raster domain.

    Thickness is in display-coordinate metres below the lowest rendered summit/
    valley surface (not a measured geological depth). Top geometry is unchanged
    except for splitting coincident corner-only contacts into independent fans.
    Returns a shared-index top/shell geometry and shell triangle RGB colours.
    """
    require(math.isfinite(thickness) and thickness > 0, 'Invalid base thickness')
    points = np.asarray(points, dtype=np.float64)
    tri = np.asarray(tri, dtype=np.int64).copy()
    require(len(tri) and np.isfinite(points).all(), 'Invalid terrain for base')
    # Existing north-up grid is CCW viewed from above; retain triangle order.
    u = points[tri[:, 1], :2] - points[tri[:, 0], :2]
    v = points[tri[:, 2], :2] - points[tri[:, 0], :2]
    cross = u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]
    require(np.all(cross != 0), 'Degenerate terrain triangle')
    flip = cross < 0
    tri[flip] = tri[flip][:, [0, 2, 1]]
    edges = directed_boundary(tri, len(points))
    require(len(edges) > 0, 'Terrain has no perimeter')
    out = np.bincount(edges[:, 0], minlength=len(points))
    incoming = np.bincount(edges[:, 1], minlength=len(points))
    require(np.array_equal(out, incoming), 'Open top boundary chain')
    pinches = np.flatnonzero(out > 1)
    if len(pinches):
        # Raster holes/islands can touch at one vertex. Split disconnected
        # incident triangle fans so vertical edges never become non-manifold.
        original_n = len(points)
        flat = tri.ravel().copy()
        order = np.argsort(flat, kind='stable')
        ordered = flat[order]
        extra = []
        for vertex in pinches:
            incident = order[np.searchsorted(ordered, vertex, 'left'):
                             np.searchsorted(ordered, vertex, 'right')] // 3
            fans = []
            remaining = set(map(int, incident))
            while remaining:
                seed = min(remaining)
                remaining.remove(seed)
                fan = [seed]
                neighbors = set(tri[seed]) - {vertex}
                changed = True
                while changed:
                    changed = False
                    for face in sorted(remaining):
                        others = set(tri[face]) - {vertex}
                        if neighbors & others:
                            fan.append(face)
                            neighbors.update(others)
                            remaining.remove(face)
                            changed = True
                fans.append(fan)
            for fan in fans[1:]:
                new_id = original_n + len(extra)
                extra.append(points[vertex])
                idx = np.asarray(fan)
                tri[idx] = np.where(tri[idx] == vertex, new_id, tri[idx])
        if extra:
            points = np.vstack((points, extra))
        edges = directed_boundary(tri, len(points))
    n = len(points)
    boundary = np.unique(edges)
    require(np.all(np.bincount(edges[:, 0], minlength=n)[boundary] == 1) and
            np.all(np.bincount(edges[:, 1], minlength=n)[boundary] == 1),
            'Base perimeter is not a collection of closed loops')
    floor = float(points[:, 2].min() - thickness)
    require(math.isfinite(floor) and floor < points[:, 2].min(), 'Invalid base elevation')
    bottom = points.copy()
    bottom[:, 2] = floor
    # Four muted, illustrative earth/rock bands; no geological attribution.
    fractions = (.10, .35, .68)
    colors = np.array([[103, 77, 49], [150, 116, 80], [115, 94, 74], [87, 77, 67]])
    blocks = [points, bottom]
    rings = [boundary]
    for fraction in fractions:
        layer = points[boundary].copy()
        layer[:, 2] += fraction*(floor-layer[:, 2])
        rings.append(np.arange(len(boundary)) + 2*n + (len(rings)-1)*len(boundary))
        blocks.append(layer)
    rings.append(boundary+n)
    local = np.full(n, -1, dtype=np.int64)
    local[boundary] = np.arange(len(boundary))
    ia, ib = local[edges[:, 0]], local[edges[:, 1]]
    # Each wall shares the opposite directed edge with the terrain top.
    # Reversed top triangulation closes the floor without bridging holes.
    shell = [tri[:, ::-1]+n]
    rgb = [np.tile(np.array([76, 67, 57], dtype=np.uint8), (len(tri), 1))]
    midpoint = points[edges].mean(axis=1)
    texture = (5*np.sin(midpoint[:, 0]/83 + midpoint[:, 1]/131) +
               4*np.sin(midpoint[:, 0]/31 - midpoint[:, 1]/47))
    for i, (upper, lower) in enumerate(zip(rings, rings[1:])):
        a, b, c, d = upper[ia], upper[ib], lower[ib], lower[ia]
        shell.extend((np.column_stack((b,a,d)), np.column_stack((b,d,c))))
        color = np.clip(np.rint(colors[i] + texture[:, None]), 0, 255).astype(np.uint8)
        rgb.extend((color, color))
    return (np.vstack(blocks), tri, np.concatenate(shell), np.concatenate(rgb),
            floor, len(edges), len(pinches))


def base_self_test():
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    def check(good, label):
        r, c = np.indices((good.shape[0]+1, good.shape[1]+1))
        points = np.column_stack((c.ravel()*30., -r.ravel()*30., (r+c).ravel()*13.))
        ids = np.arange(r.size).reshape(r.shape)
        a,b,c,d = (ids[:-1,:-1][good], ids[1:,:-1][good],
                   ids[1:,1:][good], ids[:-1,1:][good])
        tri = np.concatenate((np.column_stack((a,b,c)), np.column_stack((a,c,d))))
        used, inv = np.unique(tri, return_inverse=True)
        points, tri = points[used], inv.reshape(tri.shape)
        p, top, shell, rgb, floor, edges, pinches = solid_earth_geometry(points, tri, 350.)
        require(np.array_equal(p[top], points[tri]), 'Top geometry changed')
        require(floor == points[:, 2].min()-350., 'Base depth incorrect')
        require(len(shell) == len(top)+8*edges and rgb.shape == (len(shell),3)
                and rgb.dtype == np.uint8, 'Base triangle/color counts')
        closed = np.concatenate((top,shell))
        require(len(directed_boundary(closed,len(p))) == 0, 'Solid has an open edge')
        # Independently verify topology with VTK feature-edge filter.
        mesh = vtk.vtkPolyData()
        vp = vtk.vtkPoints()
        vp.SetData(numpy_to_vtk(p, deep=True))
        mesh.SetPoints(vp)
        cells = vtk.vtkCellArray()
        cells.SetData(numpy_to_vtkIdTypeArray(np.arange(len(closed)+1, dtype=np.int64)*3, deep=True),
                      numpy_to_vtkIdTypeArray(closed.ravel(), deep=True))
        mesh.SetPolys(cells)
        f = vtk.vtkFeatureEdges()
        f.SetInputData(mesh)
        f.BoundaryEdgesOn(); f.NonManifoldEdgesOn()
        f.FeatureEdgesOff(); f.ManifoldEdgesOff(); f.Update()
        require(f.GetOutput().GetNumberOfCells() == 0, 'VTK found open/non-manifold edges')
        # Volume independently integrates the linear height over each top triangle.
        a,b,c = p[closed[:,0]],p[closed[:,1]],p[closed[:,2]]
        signed = np.einsum('ij,ij->i',a,np.cross(b,c)).sum()/6
        expected = 450.*np.sum(p[top,2].mean(axis=1)-floor)
        require(np.isclose(signed,expected,rtol=1e-10), 'Incorrect solid volume or winding')
        other = solid_earth_geometry(points, tri, 700.)
        require(other[4] == floor-350. and np.array_equal(other[0][other[1]],p[top]),
                'Thickness altered top')
        print(f'[PASS] Solid Earth {label}: {edges} perimeter edges, {pinches} corner contacts, closed VTK mesh', flush=True)
    check(np.ones((3,4),bool), 'rectangle')
    mask = np.ones((5,6),bool); mask[1:3,2:4] = False; mask[0,0:2] = False
    check(mask, 'irregular outline + hole')
    check(np.array([[1,0,0,1],[0,1,0,0],[0,0,1,0]],bool), 'islands + corner contacts')
    # Actual 256x256 detail-grid dimensions with synthetic elevations.
    mask = np.ones((255,255),bool); mask[20:40,20:40] = False
    check(mask, 'detail-size synthetic grid')



class FirePrefix:
    """Keep coordinates/scalars immutable; change only visible vertex connectivity.

    All arrivals are already sorted. One VTK vertex cell per reached point.
    VTK owns the small connectivity arrays; the dataset and mapper stay fixed.
    """
    def __init__(self, mesh):
        self.mesh = mesh
        self.capacity = mesh.GetNumberOfPoints()
        self.ids = np.arange(self.capacity+1, dtype=np.int64)
        self.count = None
        self.updates = 0

    def set_count(self, count):
        import vtk
        from vtk.util.numpy_support import numpy_to_vtkIdTypeArray
        count = int(count)
        require(0 <= count <= self.capacity, 'Invalid visible fire count')
        if count == self.count:
            return False
        cells = vtk.vtkCellArray()
        cells.SetData(numpy_to_vtkIdTypeArray(self.ids[:count+1], deep=True),
                      numpy_to_vtkIdTypeArray(self.ids[:count], deep=True))
        self.mesh.SetVerts(cells)
        self.mesh.Modified()
        self.count = count
        self.updates += 1
        return True


def make_fire_actor(points, minutes, point_size):
    """Bind the mutable vertex prefix directly to a native VTK polydata mapper.

    Avoid PyVista add_mesh's internal algorithms/possibly unexecuted output.
    PyVista still manages the surrounding scene and native actor registration.
    """
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk
    from matplotlib import colormaps

    points = np.ascontiguousarray(points, dtype=np.float64)
    minutes = np.ascontiguousarray(minutes, dtype=np.float64)
    require(points.shape == (len(minutes), 3) and len(minutes) > 0 and
            np.isfinite(points).all() and np.isfinite(minutes).all() and
            np.all(minutes[1:] >= minutes[:-1]), 'Invalid fire point/scalar arrays')
    mesh = vtk.vtkPolyData()
    vp = vtk.vtkPoints()
    vp.SetData(numpy_to_vtk(points, deep=True))
    mesh.SetPoints(vp)
    values = numpy_to_vtk(minutes, deep=True)
    values.SetName('Arrival (min)')
    mesh.GetPointData().SetScalars(values)
    prefix = FirePrefix(mesh)
    prefix.set_count(len(minutes))

    lut = vtk.vtkLookupTable()
    lut.SetNumberOfTableValues(256)
    lut.SetTableRange(0., 30.)
    lut.Build()
    for i, rgba in enumerate(colormaps['YlOrRd'](np.linspace(0., 1., 256))):
        lut.SetTableValue(i, *map(float, rgba))
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(mesh)
    mapper.SetLookupTable(lut)
    mapper.SetScalarRange(0., 30.)
    mapper.SetScalarModeToUsePointData()
    mapper.SetColorModeToMapScalars()
    mapper.ScalarVisibilityOn()
    mapper.Update()
    require(mapper.GetInput() == mesh and
            mapper.GetInput().GetNumberOfPoints() == len(minutes) and
            mapper.GetInput().GetNumberOfVerts() == len(minutes),
            'Direct VTK fire mapper binding failed')

    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    prop = actor.GetProperty()
    prop.SetRepresentationToPoints()
    prop.SetPointSize(point_size)
    prop.LightingOff()
    prop.SetRenderPointsAsSpheres(False)

    bar = vtk.vtkScalarBarActor()
    bar.SetLookupTable(lut)
    bar.SetTitle('Arrival time (min)')
    bar.SetOrientationToHorizontal()
    bar.SetPosition(.63, .08)
    bar.SetWidth(.34)
    bar.SetHeight(.07)
    bar.SetNumberOfLabels(4)
    bar.SetLabelFormat('%.1f')
    for text_prop in (bar.GetTitleTextProperty(), bar.GetLabelTextProperty()):
        text_prop.SetColor(1., 1., 1.)
        text_prop.SetFontFamilyToArial()
        text_prop.BoldOff()
        text_prop.ItalicOff()
        text_prop.ShadowOff()
    return actor, prefix, bar


class CameraPriority:
    """Do not compete with native camera renders. No model checkpoint is skipped."""
    def __init__(self, quiet_seconds=.15):
        self.quiet_seconds = quiet_seconds
        self.last_motion = -math.inf

    def motion(self, now):
        self.last_motion = now

    def blocked(self, now, active):
        return bool(active or now-self.last_motion < self.quiet_seconds)


class DefaultCameraView:
    """Save the complete launch camera and restore it in place, not scene state."""
    def __init__(self, camera):
        import vtk
        self.snapshot = vtk.vtkCamera()
        self.snapshot.DeepCopy(camera)

    def restore(self, camera):
        camera.DeepCopy(self.snapshot)
        camera.Modified()


def camera_home_self_test():
    import vtk
    def state(camera):
        return (camera.GetPosition(), camera.GetFocalPoint(), camera.GetViewUp(),
                camera.GetViewAngle(), camera.GetParallelScale(),
                camera.GetParallelProjection(), camera.GetClippingRange(),
                camera.GetWindowCenter(), camera.GetRoll())
    for projection in (0, 1):
        camera = vtk.vtkCamera()
        camera.SetPosition(8000., -6000., 5000.)
        camera.SetFocalPoint(1000., 1500., 800.)
        camera.SetViewUp(0., 0., 1.)
        camera.SetViewAngle(28.)
        camera.SetParallelScale(4200.)
        camera.SetParallelProjection(projection)
        camera.SetClippingRange(100., 30000.)
        camera.SetWindowCenter(.02, -.03)
        expected = state(camera)
        renderer = vtk.vtkRenderer()
        renderer.SetActiveCamera(camera)
        home = DefaultCameraView(renderer.GetActiveCamera())
        playback = Playback(.5)
        playback.seek(960)
        playback.toggle(10.)
        play_state = (playback.seconds, playback.playing, playback.next_tick)
        actor = vtk.vtkActor()
        actor.VisibilityOff()
        renderer.AddActor(actor)
        for _ in range(2):
            camera.Azimuth(45.)
            camera.Elevation(15.)
            camera.Roll(12.)
            camera.SetPosition(1., 2., 3.)
            camera.SetFocalPoint(4., 5., 6.)
            camera.Zoom(2.)
            camera.SetParallelProjection(1-projection)
            camera.SetClippingRange(1., 50.)
            camera.SetWindowCenter(0., 0.)
            require(state(camera) != expected, 'Synthetic camera did not move')
            home.restore(renderer.GetActiveCamera())
            require(renderer.GetActiveCamera() == camera, 'Camera object replaced')
            for actual, original in zip(state(camera), expected):
                require(np.allclose(actual, original, rtol=0, atol=1e-10),
                        'Default camera property not restored')
            require((playback.seconds, playback.playing, playback.next_tick) == play_state,
                    'Camera reset changed playback state')
            require(not actor.GetVisibility(), 'Camera reset changed actor visibility')
    print('[PASS] Default camera reset: repeated restores, both projections, playback and visibility unchanged', flush=True)


class FrameStats:
    def __init__(self):
        self.frames = []
        self.deferred = 0
        self.previous_end = None
        self.previous_group = None

    def discontinuity(self):
        self.previous_end = None
        self.previous_group = None

    def add(self, group, update, render, end, changed):
        gap = None if self.previous_end is None or group != self.previous_group else end-self.previous_end
        self.frames.append((group, update, render, gap, changed))
        self.previous_end = end
        self.previous_group = group

    def report(self):
        print('========== STEP 07B PLAYBACK PROFILE ==========', flush=True)
        print(f'Camera-priority deferred timer checks: {self.deferred}', flush=True)
        if not self.frames:
            print('No timed playback frames yet.', flush=True)
        for group in sorted({f[0] for f in self.frames}):
            frames = [f for f in self.frames if f[0] == group]
            updates = np.array([f[1] for f in frames])*1000
            renders = np.array([f[2] for f in frames])*1000
            gaps = np.array([f[3] for f in frames if f[3] is not None])*1000
            def summary(a):
                return (f'{np.median(a):.1f}/{np.percentile(a,95):.1f} ms'
                        if len(a) else 'n/a')
            print(f'{group} | frames={len(frames)} | connectivity changes={sum(f[4] for f in frames)}', flush=True)
            print(f'  update median/p95: {summary(updates)} | render median/p95: {summary(renders)}', flush=True)
            print(f'  uninterrupted frame gap median/p95: {summary(gaps)}', flush=True)
        print('Render timings are CPU-side render-call durations, not GPU-only timings.', flush=True)


def performance_self_test():
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, vtk_to_numpy
    points = np.column_stack((np.arange(61,dtype=float), np.zeros((61,2))))
    actor, prefix, bar = make_fire_actor(points, np.arange(61,dtype=float)*.5, 7)
    mesh = prefix.mesh
    vp = mesh.GetPoints()
    values = mesh.GetPointData().GetScalars()
    mapper = actor.GetMapper()
    renderer = vtk.vtkRenderer()
    renderer.AddActor(actor)
    renderer.AddViewProp(bar)
    mapper.Update()
    require(mapper.GetInput() == mesh and prefix.capacity == 61 and
            bar.GetLookupTable() == mapper.GetLookupTable(), 'Native actor registration mismatch')
    for n in list(range(1,62)) + [61, 0, 17, 17, 1, 61]:
        expected_change = prefix.count != n
        require(prefix.set_count(n) == expected_change, 'Redundant connectivity change')
        mapper.Update()
        require(mapper.GetInput() == mesh and mesh.GetNumberOfVerts() == n and
                mesh.GetNumberOfCells() == n and mesh.GetNumberOfPoints() == 61,
                'Persistent fire mesh count mismatch')
        require(np.array_equal(vtk_to_numpy(mesh.GetVerts().GetConnectivityArray()),np.arange(n)),
                'Wrong visible prefix')
        require(mesh.GetPoints() == vp and mesh.GetPointData().GetScalars() == values and
                np.array_equal(vtk_to_numpy(values), np.arange(61)*.5), 'Static fire data changed')
    gate = CameraPriority(.15); p = Playback(.5); p.toggle(0.)
    gate.motion(.5)
    require(gate.blocked(.5, True) and gate.blocked(.6, False), 'Camera priority failure')
    require(p.seconds == 0 and not gate.blocked(.7, False) and p.tick(.7) and p.seconds == 30,
            'Camera resume skipped checkpoint')
    for i in range(1,60):
        require(p.tick(.7+i*.51) and p.seconds == (i+1)*30, 'Deferred playback sequence failed')
    require(not p.playing and p.seconds == 1800, 'Deferred playback end failed')
    print('[PASS] Native VTK actor/mapper and shared arrival-colour legend registration', flush=True)
    print('[PASS] Persistent VTK fire mesh: all 61 prefixes, zero, backward seek, repeat and immutable scalars', flush=True)
    print('[PASS] Camera-priority scheduling: all checkpoints retained after deferral', flush=True)


def render_probe(window, renderer, wrapper_render, world_actors, context, samples=3, dirty_render=None):
    """Measure unchanged scene and isolated variants; always restore visibility and swap state."""
    import platform
    import vtk
    print(f'========== STEP 07B.3 RENDER PROBE: {context} ==========', flush=True)
    print(f'Platform: {platform.platform()} | VTK: {vtk.vtkVersion.GetVTKVersion()}', flush=True)
    print(f'Window: {window.GetClassName()} | size: {window.GetSize()} | actual: {window.GetActualSize()} | '
          f'MSAA: {window.GetMultiSamples()} | swap: {window.GetSwapBuffers()}', flush=True)
    print(f'FXAA: {renderer.GetUseFXAA()} | depth peeling: {renderer.GetUseDepthPeeling()}', flush=True)
    if context == 'key':
        caps = window.ReportCapabilities() or ''
        for line in caps.splitlines():
            if any(token in line.lower() for token in ('opengl vendor', 'opengl renderer', 'opengl version')):
                print(line.strip(), flush=True)
    saved = [(actor, actor.GetVisibility()) for actor in world_actors]
    swap = window.GetSwapBuffers()
    def measure(label, call):
        # Warm-up once; report raw times and renderer timing separately.
        call()
        elapsed, internal = [], []
        for _ in range(samples):
            start = time.perf_counter()
            call()
            elapsed.append((time.perf_counter()-start)*1000)
            internal.append(renderer.GetLastRenderTimeInSeconds()*1000)
        print(f'{context} | {label} | wall median {np.median(elapsed):.1f} ms | '
              f'renderer median {np.median(internal):.1f} ms | '
              f'wall samples {[round(x,1) for x in elapsed]}', flush=True)
    try:
        measure('full PyVista', wrapper_render)
        measure('full native VTK', window.Render)
        if context == 'timer' or context == 'self-test':
            if dirty_render is not None:
                measure('full native VTK changing HUD + slider', dirty_render)
            for actor, _ in saved:
                actor.SetVisibility(False)
            measure('world actors hidden native VTK', window.Render)
            for actor, visible in saved:
                actor.SetVisibility(visible)
            window.SetSwapBuffers(False)
            measure('full native VTK no swap', window.Render)
    finally:
        for actor, visible in saved:
            actor.SetVisibility(visible)
        window.SetSwapBuffers(swap)
        window.Render()
    print(f'[PASS] {context} probe complete; original actor visibility and swap settings restored', flush=True)


def render_probe_self_test():
    import vtk
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetSize(160, 120)
    renderer = vtk.vtkRenderer()
    window.AddRenderer(renderer)
    sphere = vtk.vtkSphereSource()
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(sphere.GetOutputPort())
    actor = vtk.vtkActor(); actor.SetMapper(mapper)
    hidden = vtk.vtkActor(); hidden.SetMapper(mapper); hidden.VisibilityOff()
    renderer.AddActor(actor); renderer.AddActor(hidden)
    try:
        renderer.ResetCamera(); window.Render()
        swap = window.GetSwapBuffers()
        render_probe(window, renderer, window.Render, [actor, hidden], 'self-test', samples=1)
        require(actor.GetVisibility() and not hidden.GetVisibility() and window.GetSwapBuffers() == swap,
                'Render probe failed to restore scene')
        # Deliberately fail wrapper; state must be restored by finally.
        def fail():
            raise ValueError('synthetic failure')
        try:
            render_probe(window, renderer, fail, [actor, hidden], 'self-test', samples=1)
        except ValueError:
            pass
        else:
            raise RuntimeError('Expected probe exception')
        require(actor.GetVisibility() and not hidden.GetVisibility() and window.GetSwapBuffers() == swap,
                'Render probe exception restoration failed')
        print('[PASS] Render diagnostic offscreen test and restoration on failure', flush=True)
    finally:
        window.Finalize()


def make_fixed_hud():
    """Persistent, fixed-font overlay: no corner-annotation autosizing."""
    import vtk
    hud = vtk.vtkTextActor()
    hud.SetTextScaleModeToNone()
    hud.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
    hud.SetPosition(.98, .98)
    prop = hud.GetTextProperty()
    prop.SetFontFamilyToArial()
    prop.SetFontSize(16)
    prop.SetColor(1., 1., 1.)
    prop.SetJustificationToRight()
    prop.SetVerticalJustificationToTop()
    prop.BoldOff()
    prop.ItalicOff()
    prop.ShadowOff()
    return hud


def update_hud(corner, fixed, mode, text):
    """Avoid redundant text mutations; keep one visible HUD."""
    if mode == 'corner':
        if (corner.GetText(3) or '') != text:
            corner.SetText(3, text)
    else:
        if (fixed.GetInput() or '') != text:
            fixed.SetInput(text)


def measure_ui_variants(window, renderer, corner, fixed, rep, prefix, actor,
                        text_pair, value_pair, count_pair, samples):
    """Paired A/B measurements on the same scene; restore every changed property."""
    saved = (corner.GetText(3) or '', fixed.GetInput() or '',
             corner.GetVisibility(), fixed.GetVisibility(), rep.GetValue(),
             rep.GetShowSliderLabel(), prefix.count, actor.GetVisibility())
    records = []
    cases = [
        ('legacy unchanged', 'corner', True, False, False, False),
        ('legacy HUD only', 'corner', True, True, False, False),
        ('legacy slider only', 'corner', True, False, True, False),
        ('legacy HUD + slider', 'corner', True, True, True, False),
        ('fixed unchanged', 'fixed', True, False, False, False),
        ('fixed HUD only', 'fixed', True, True, False, False),
        ('fixed HUD + slider', 'fixed', True, True, True, False),
        ('slider only label hidden', 'fixed', False, False, True, False),
        ('fixed HUD + slider label hidden', 'fixed', False, True, True, False),
        ('fire only', 'fixed', True, False, False, True),
        ('legacy full dynamic', 'corner', True, True, True, True),
        ('fixed full dynamic', 'fixed', True, True, True, True),
        ('fixed full dynamic label hidden', 'fixed', False, True, True, True),
    ]
    try:
        for label, mode, show_label, change_text, change_slider, change_fire in cases:
            corner.SetVisibility(mode == 'corner')
            fixed.SetVisibility(mode == 'fixed')
            rep.SetShowSliderLabel(show_label)
            update_hud(corner, fixed, mode, text_pair[0])
            rep.SetValue(value_pair[0])
            prefix.set_count(count_pair[0])
            actor.SetVisibility(bool(count_pair[0]))
            window.Render()
            # Warm up by doing a real mutation, not an unchanged frame.
            for i in range(samples + 1):
                idx = 1 - i % 2
                start = time.perf_counter()
                if change_text:
                    update_hud(corner, fixed, mode, text_pair[idx])
                if change_slider:
                    rep.SetValue(value_pair[idx])
                if change_fire:
                    prefix.set_count(count_pair[idx])
                    actor.SetVisibility(bool(count_pair[idx]))
                before = time.perf_counter()
                window.Render()
                end = time.perf_counter()
                if i:
                    records.append(dict(condition=label, hud_mode=mode,
                        slider_label=int(show_label), sample=i,
                        mutation_ms=(before-start)*1000, render_ms=(end-before)*1000,
                        wall_ms=(end-start)*1000,
                        renderer_ms=renderer.GetLastRenderTimeInSeconds()*1000))
            rows = records[-samples:]
            print(f'{label} | wall median {np.median([r["wall_ms"] for r in rows]):.1f} ms | '
                  f'render median {np.median([r["render_ms"] for r in rows]):.1f} ms | '
                  f'wall samples {[round(r["wall_ms"], 1) for r in rows]}', flush=True)
    finally:
        old_corner, old_fixed, cv, fv, value, show, count, visibility = saved
        corner.SetText(3, old_corner)
        fixed.SetInput(old_fixed)
        corner.SetVisibility(cv)
        fixed.SetVisibility(fv)
        rep.SetShowSliderLabel(show)
        rep.SetValue(value)
        prefix.set_count(count)
        actor.SetVisibility(visibility)
        window.Render()
    require((corner.GetText(3) or '', fixed.GetInput() or '',
             corner.GetVisibility(), fixed.GetVisibility(), rep.GetValue(),
             rep.GetShowSliderLabel(), prefix.count, actor.GetVisibility()) == saved,
            'UI probe restoration mismatch')
    print('[PASS] UI probe restored text, slider, label, fire prefix and visibility', flush=True)
    return records


def ui_self_test():
    import vtk
    corner = vtk.vtkCornerAnnotation()
    fixed = make_fixed_hud()
    corner.SetText(3, 'original corner')
    fixed.SetInput('original fixed')
    fixed.VisibilityOff()
    rep = vtk.vtkSliderRepresentation2D()
    rep.SetMinimumValue(0)
    rep.SetMaximumValue(1800)
    rep.SetValue(60)
    rep.ShowSliderLabelOn()
    actor, prefix, _ = make_fire_actor(np.zeros((3,3)), np.arange(3)*.5, 7)
    prefix.set_count(1)
    class Renderer:
        def GetLastRenderTimeInSeconds(self):
            return 0.
    class Window:
        def __init__(self, fail=False):
            self.calls = 0
            self.fail = fail
        def Render(self):
            self.calls += 1
            if self.fail and self.calls == 3:
                raise ValueError('synthetic render failure')
    before = fixed.GetMTime()
    update_hud(corner, fixed, 'fixed', 'original fixed')
    require(fixed.GetMTime() == before, 'Redundant HUD mutation')
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        rows = measure_ui_variants(Window(), Renderer(), corner, fixed, rep, prefix, actor,
                                  ('one', 'two'), (0,30), (1,2), 2)
    require(len(rows) == 26 and len({r['condition'] for r in rows}) == 13,
            'Wrong probe matrix')
    try:
        measure_ui_variants(Window(True), Renderer(), corner, fixed, rep, prefix, actor,
                            ('one', 'two'), (0,30), (1,2), 2)
    except ValueError:
        pass
    else:
        raise RuntimeError('Expected synthetic render failure')
    require(corner.GetText(3) == 'original corner' and fixed.GetInput() == 'original fixed'
            and corner.GetVisibility() and not fixed.GetVisibility()
            and rep.GetValue() == 60 and rep.GetShowSliderLabel()
            and prefix.count == 1 and actor.GetVisibility(), 'Exception restoration failed')
    print('[PASS] UI matrix and exception restoration (mock rendering; not performance evidence)', flush=True)


def render(root, args, data):
    import pyvista as pv
    from matplotlib.colors import to_rgb
    z, fuel, valid, transform, rr, cc, times, area, expected = data
    if args.view == 'detail':
        window, cluster_count = best_window(rr, cc, z.shape)
        print('Automatically selected detail window:', window, '| final reached:', cluster_count, flush=True)
    else:
        window = (0, z.shape[0], 0, z.shape[1])
    r0, r1, c0, c1 = window
    stride = args.stride or (1 if args.view == 'detail' else 4)
    rows, cols = sample_axis(r0, r1, stride), sample_axis(c0, c1, stride)
    require(len(rows) > 1 and len(cols) > 1, 'Not enough terrain samples')
    grid_c, grid_r = np.meshgrid(cols, rows)
    xx, yy = coordinates(transform, grid_r, grid_c, (0,0))
    origin = (float(xx.min()), float(yy.min()))
    xx, yy = xx-origin[0], yy-origin[1]
    sampled_z = z[np.ix_(rows, cols)].astype(np.float64)
    v = valid[np.ix_(rows, cols)]
    good = v[:-1,:-1] & v[1:,:-1] & v[1:,1:] & v[:-1,1:]
    ids = np.arange(v.size, dtype=np.int64).reshape(v.shape)
    a, b, c, d = ids[:-1,:-1][good], ids[1:,:-1][good], ids[1:,1:][good], ids[:-1,1:][good]
    tri = np.concatenate((np.column_stack((a,b,c)), np.column_stack((a,c,d))))
    require(len(tri)>0, 'No valid faces')
    used = np.unique(tri)
    remap = np.full(v.size, -1, dtype=np.int64)
    remap[used] = np.arange(used.size)
    points = np.column_stack((xx.ravel()[used], yy.ravel()[used], sampled_z.ravel()[used]*args.exaggeration))
    top_tri = remap[tri]
    all_points, top_tri, shell_tri, shell_rgb, floor, edge_count, pinches = solid_earth_geometry(
        points, top_tri, args.base_thickness)
    # Compact shell point IDs: do not send unused top interior vertices to VTK.
    shell_used, shell_ids = np.unique(shell_tri, return_inverse=True)
    shell_faces = np.column_stack((np.full(len(shell_tri),3,dtype=np.int64),
                                   shell_ids.reshape(shell_tri.shape))).ravel()
    base = pv.PolyData(all_points[shell_used], shell_faces)
    base.cell_data['Earth RGB'] = shell_rgb
    n_top = int(top_tri.max())+1
    faces = np.column_stack((np.full(len(top_tri),3,dtype=np.int64),top_tri)).ravel()
    terrain = pv.PolyData(all_points[:n_top].copy(), faces)
    require(terrain.n_points == n_top and terrain.n_cells == len(tri), 'Terrain topology mismatch')
    require(base.n_cells == len(shell_tri), 'Base topology mismatch')
    print(f'[PASS] Solid Earth: {edge_count:,} boundary edges | {base.n_cells:,} shell triangles | '
          f'{pinches} corner contacts | floor {floor:.2f} | thickness {args.base_thickness:g} display m', flush=True)
    del all_points, shell_tri, shell_rgb, shell_ids, shell_used, shell_faces
    palette = np.array([[0,0,0]] + [[round(255*x) for x in to_rgb(color)] for _,color in FUEL], dtype=np.uint8)
    # Flat categorical colour, sampled at the upper-left source cell of each tile.
    codes = fuel[np.ix_(rows,cols)][:-1,:-1][good]
    terrain.cell_data['Fuel RGB'] = palette[np.concatenate((codes,codes))]
    local = (rr>=r0)&(rr<r1)&(cc>=c0)&(cc<c1)
    lr, lc, lt = rr[local], cc[local], times[local]
    x,y = coordinates(transform, lr, lc, origin)
    zz, fallback = drape(rows,cols,sampled_z,good,lr,lc,z[lr,lc])
    # Display-only lift to reduce z-fighting. XY is never shifted.
    lift = 8 if args.view == 'detail' else 30
    fire_points = np.column_stack((x,y,zz*args.exaggeration+lift))
    require(len(fire_points)>0 and np.isfinite(fire_points).all(), 'Invalid overlay coordinates')
    require(len(fire_points)==(26880 if args.view=='overview' else cluster_count), 'Overlay count mismatch')
    print('Mesh vertices:', terrain.n_points, '| triangles:', terrain.n_cells, flush=True)
    print('Overlay final points:', len(fire_points), '| actual DEM fallback:', fallback, flush=True)
    print('[PASS] Original cell-centre XY preserved in overlay', flush=True)
    tree_data = None
    if args.trees:
        tree_data = sample_trees(z, fuel, valid, transform, window, origin,
                                 args.exaggeration, args.trees, args.tree_seed)
        print('Eligible forest cells:', tree_data[6], '| illustrative trees:', tree_data[5],
              '| seed:', args.tree_seed, flush=True)
        require(tree_data[5] > 0, 'No eligible forest cells for trees')
        print('[PASS] All tree bases on rendered terrain; unique valid forest cells', flush=True)
    work = root / 'build/visualization-3d'
    work.mkdir(parents=True, exist_ok=True)
    evidence_dir = args.ui_evidence_dir or work
    evidence_dir.mkdir(parents=True, exist_ok=True)
    plotter = pv.Plotter(window_size=tuple(args.window_size), title=f'Wildfire HPC | {args.view.title()}')
    try:
        plotter.set_background('#14222c', top='#354750')
        terrain_actor = plotter.add_mesh(terrain, scalars='Fuel RGB', rgb=True, preference='cell',
                         show_scalar_bar=False, smooth_shading=True, ambient=.48, diffuse=.52, specular=.03)
        base_actor = plotter.add_mesh(base, scalars='Earth RGB', rgb=True, preference='cell',
                                      show_scalar_bar=False, smooth_shading=False,
                                      ambient=.42, diffuse=.58, specular=.02, reset_camera=False)
        base_actor.SetVisibility(not args.hide_base)
        vegetation = []
        if tree_data is not None:
            vegetation = tree_actors(*tree_data[:3], quality=args.tree_quality)
            tree_triangles = glyph_triangle_count(vegetation) * tree_data[5]
            print(f'Tree quality: {args.tree_quality} | tree triangles: {tree_triangles:,} | '
                  f'terrain + tree triangles: {tree_triangles + terrain.n_cells:,}', flush=True)
            for tree_actor in vegetation:
                plotter.add_actor(tree_actor, reset_camera=False)
            print('[PASS] Two instanced vegetation actors constructed', flush=True)
        actor, prefix, fire_bar = make_fire_actor(
            fire_points, lt / 60., 6 if args.view == 'overview' else 7)
        plotter.add_actor(actor, reset_camera=False)
        plotter.renderer.AddViewProp(fire_bar)
        # Check the actual actor AFTER registration with the PyVista renderer.
        mapper = actor.GetMapper()
        mapper.Update()
        require(mapper.GetInput() == prefix.mesh and prefix.capacity == len(lt) and
                mapper.GetInput().GetNumberOfPoints() == len(lt),
                'Fire actor registration changed native mapper input')
        print(f'[PASS] Direct VTK fire mapper registered: {prefix.capacity:,} points', flush=True)
        seed_count = int(np.searchsorted(lt,0,side='right'))
        seed_actor = None
        if seed_count:
            seed_actor = plotter.add_mesh(pv.PolyData(fire_points[:seed_count] + [0,0, lift*.5]), color='#5ce5ff',
                             style='points', point_size=9, lighting=False, show_scalar_bar=False)
        plotter.add_text('WILDFIRE HPC  |  NAINITAL', position='upper_left', font_size=17, color='white')
        hud = plotter.add_text('', position='upper_right', font_size=12, color='white')
        fixed_hud = make_fixed_hud()
        plotter.renderer.AddViewProp(fixed_hud)
        hud.SetVisibility(args.hud_mode == 'corner')
        fixed_hud.SetVisibility(args.hud_mode == 'fixed')
        plotter.add_text(f'{args.view.title()} | stride {stride} | vertical exaggeration {args.exaggeration:g}x\n'
                         'Cyan: FIRMS initialization | coloured points: modelled arrival\n'
                         'Trees: illustrative; positions and sizes not measured\n'
                         'Earth block: illustrative; not measured geology\n'
                         'Experimental model; not an observed perimeter or operational forecast',
                         position='lower_left', font_size=9, color='white')
        # Legend is categorical and includes all classes present in the verified domain.
        plotter.add_legend({name:color for (name,color),count in zip(FUEL,FUEL_COUNTS) if count},
                           bcolor='#23343d', border=False, size=(.14,.18), loc='center left')
        plotter.add_axes()
        plotter.view_isometric()
        plotter.reset_camera()
        plotter.camera.zoom(1.15)
        playback = Playback(args.frame_interval)
        stats = FrameStats()
        gate = CameraPriority()
        current = { 'slider':None, 'error':None, 'last_toggle':-math.inf, 'last_save':-math.inf, 'last_tree_toggle':-math.inf, 'trees_visible':bool(vegetation), 'base_visible':not args.hide_base, 'last_base_toggle':-math.inf}
        current['last_view_reset'] = -math.inf
        current.update(probe_pending=False, probe_busy=False, last_probe=-math.inf, timer_busy=False)
        world_actors = [terrain_actor, base_actor, actor, *vegetation]
        if seed_actor is not None:
            world_actors.append(seed_actor)
        def display_render():
            if args.render_path == 'native':
                plotter.ren_win.Render()
            else:
                plotter.render()
        # Capture after all widgets and the initial camera setup are ready.
        home = None
        def hud_text(t, playing):
            n = int(np.searchsorted(lt,t,side='right'))
            total = int(np.searchsorted(times,t,side='right'))
            status = 'PLAYING' if playing else ('COMPLETE' if t == 1800 else 'PAUSED')
            return (f'{status} | {t//60:02d}:{t%60:02d} / 30:00\n'
                    f'District reached: {total:,}\nProjected area: {total*area/1e6:.3f} km2\n'
                    f'View-region reached: {n:,}\n'
                    f'Illustrative trees: {tree_data[5] if tree_data is not None and current["trees_visible"] else 0:,}')
        def refresh(profile=False):
            start = time.perf_counter()
            t = playback.seconds
            slider = current['slider']
            if slider is not None:
                rep = slider.GetRepresentation()
                if rep.GetValue() != t:
                    rep.SetValue(t)
            n = int(np.searchsorted(lt,t,side='right'))
            changed = prefix.set_count(n)
            if bool(actor.GetVisibility()) != bool(n):
                actor.SetVisibility(bool(n))
            update_hud(hud, fixed_hud, args.hud_mode, hud_text(t, playback.playing))
            before_render = time.perf_counter()
            if profile:
                display_render()
            else:
                plotter.render()
            end = time.perf_counter()
            if profile:
                group = f'trees={"on" if current["trees_visible"] else "off"}, base={"on" if current["base_visible"] else "off"}'
                stats.add(group, before_render-start, end-before_render, end, changed)

        def scrub(value, widget=None):
            if current['probe_busy'] or current['probe_pending']:
                return
            stats.discontinuity()
            playback.seek(value)
            if widget is not None:
                current['slider'] = widget
            refresh()

        current['slider'] = plotter.add_slider_widget(
            scrub, (0,1800), value=0, title='Model seconds',
            pointa=(.30,.91), pointb=(.65,.91), interaction_event='end',
            pass_widget=True, color='white', fmt='%.0f',
            slider_width=.025, tube_width=.008, title_height=.022)

        current['slider'].GetRepresentation().SetShowSliderLabel(args.slider_label == 'visible')

        def pause_on_drag(_obj, _event):
            if playback.playing:
                playback.seek(playback.seconds)
                stats.discontinuity()
                # Don't change slider value while the mouse is dragging it.
        current['slider'].AddObserver('StartInteractionEvent', pause_on_drag)

        def toggle():
            if current['probe_busy'] or current['probe_pending']:
                return
            now = time.monotonic()
            if now - current['last_toggle'] < .25:
                return  # Some native key events arrive twice.
            current['last_toggle'] = now
            stats.discontinuity()
            playback.toggle(now)
            refresh()
            print('Playback:', 'playing' if playback.playing else 'paused',
                  '| model seconds:', playback.seconds, flush=True)

        def reset():
            if current['probe_busy'] or current['probe_pending']:
                return
            stats.discontinuity()
            playback.seek(0)
            refresh()
            print('Playback: reset to 0 seconds', flush=True)

        def reset_view():
            if current['probe_busy'] or current['probe_pending']:
                return
            now = time.monotonic()
            if home is None or now-current['last_view_reset'] < .25:
                return
            current['last_view_reset'] = now
            stats.discontinuity()
            gate.motion(now)
            home.restore(plotter.renderer.GetActiveCamera())
            plotter.render()
            print('Default camera restored | model seconds:', playback.seconds,
                  '| playback:', 'playing' if playback.playing else 'paused', flush=True)

        def timer_probe():
            # Adjacent model checkpoints, selected to include a real change in local fire geometry.
            candidates = [(int(t), int(t+30)) for t in range(0,1800,30)
                          if np.searchsorted(lt,t,side='right') != np.searchsorted(lt,t+30,side='right')]
            require(bool(candidates), 'No changing fire checkpoint pair')
            t0,t1 = min(candidates, key=lambda pair: abs(pair[0]-playback.seconds))
            counts = tuple(int(np.searchsorted(lt,t,side='right')) for t in (t0,t1))
            play_state = (playback.seconds, playback.playing, playback.next_tick)
            print(f'========== STEP 07B.4 UI ISOLATION | {t0}/{t1} s | counts {counts} ==========', flush=True)
            records = measure_ui_variants(plotter.ren_win, plotter.renderer, hud, fixed_hud,
                        current['slider'].GetRepresentation(), prefix, actor,
                        (hud_text(t0,False),hud_text(t1,False)), (t0,t1), counts, args.ui_samples)
            require(play_state == (playback.seconds, playback.playing, playback.next_tick),
                    'Probe modified playback state')
            stamp = time.time_ns()
            path = evidence_dir / f'step07b4-ui-probe-{stamp}.csv'
            for record in records:
                record.update(t0=t0,t1=t1,count0=counts[0],count1=counts[1],
                              width=plotter.ren_win.GetActualSize()[0],height=plotter.ren_win.GetActualSize()[1],
                              trees_visible=int(current['trees_visible']),base_visible=int(current['base_visible']))
            with path.open('x', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(records[0]))
                writer.writeheader(); writer.writerows(records)
            print('UI probe raw CSV:', path, flush=True)
            stats.discontinuity()

        def request_probe():
            now = time.monotonic()
            if playback.playing or current['probe_busy'] or current['probe_pending']:
                print('Pause playback and release the mouse before pressing K.', flush=True)
                return
            if now-current['last_probe'] < 1.:
                return
            current['last_probe'] = now
            current['probe_busy'] = True
            try:
                import pyvista as pv
                print(f'PyVista: {pv.__version__} | timed render path: {args.render_path}', flush=True)
                print('Render probe running. Keep the window visible and do not interact until complete.', flush=True)
                render_probe(plotter.ren_win, plotter.renderer, plotter.render, world_actors, 'key')
                current['probe_pending'] = True
            except Exception as exc:
                print('[FAIL] Key render probe:', repr(exc), flush=True)
            finally:
                current['probe_busy'] = False

        def timer(_obj, _event):
            if current['error'] is not None or current['timer_busy'] or current['probe_busy']:
                return
            current['timer_busy'] = True
            try:
                if current['probe_pending']:
                    current['probe_pending'] = False
                    current['probe_busy'] = True
                    try:
                        timer_probe()
                    except Exception as exc:
                        current['error'] = exc
                        print('[FAIL] Timer render probe:', repr(exc), flush=True)
                    finally:
                        current['probe_busy'] = False
                    return
                now = time.monotonic()
                if not playback.playing or now < playback.next_tick:
                    return
                style = _obj.GetInteractorStyle()
                active = style is not None and style.GetState() != 0
                if not args.no_camera_priority and gate.blocked(now, active):
                    stats.deferred += 1
                    stats.discontinuity()
                    return
                if playback.tick(now):
                    refresh(profile=True)
                    if not playback.playing:
                        print('Playback: complete at 1800 seconds', flush=True)
                        stats.report()
            except Exception as exc:
                current['error'] = exc
                playback.seek(playback.seconds)
                print('[FAIL] Playback timer:', repr(exc), flush=True)
            finally:
                current['timer_busy'] = False

        def toggle_trees():
            if current['probe_busy'] or current['probe_pending']:
                return
            now = time.monotonic()
            if not vegetation or now-current['last_tree_toggle'] < .4:
                return
            current['last_tree_toggle'] = now
            stats.discontinuity()
            current['trees_visible'] = not current['trees_visible']
            for tree_actor in vegetation:
                tree_actor.SetVisibility(current['trees_visible'])
            refresh()
            print('Illustrative trees:', 'visible' if current['trees_visible'] else 'hidden', flush=True)

        def toggle_base():
            if current['probe_busy'] or current['probe_pending']:
                return
            now = time.monotonic()
            if now-current['last_base_toggle'] < .4:
                return
            current['last_base_toggle'] = now
            stats.discontinuity()
            current['base_visible'] = not current['base_visible']
            base_actor.SetVisibility(current['base_visible'])
            # Only render; do not rebuild fire data or alter playback state.
            plotter.renderer.ResetCameraClippingRange()
            plotter.render()
            print('Illustrative Earth block:', 'visible' if current['base_visible'] else 'hidden', flush=True)

        def save():
            if current['probe_busy'] or current['probe_pending']:
                return
            now = time.monotonic()
            if now - current['last_save'] < .25:
                return
            current['last_save'] = now
            stats.discontinuity()
            t = playback.seconds
            path = work / f'wildfire_ui_optimized_{args.tree_quality}_{args.trees}_{args.view}_{t:04d}s_{"on" if current["trees_visible"] else "off"}_base_{"on" if current["base_visible"] else "off"}.png'
            plotter.screenshot(str(path))
            print('Screenshot:', path, flush=True)

        plotter.add_text('P: play/pause  |  0: reset time  |  V: reset view  |  T: trees  |  B: Earth  |  S: screenshot  |  D: profile | K: probe',
                         position='lower_edge', font_size=11, color='white')
        plotter.add_key_event('p', toggle)
        plotter.add_key_event('0', reset)
        # PyVista already binds V to its generic isometric view. Replace it.
        plotter.clear_events_for_key('v')
        plotter.add_key_event('v', reset_view)
        plotter.add_key_event('s', save)
        plotter.add_key_event('t', toggle_trees)
        plotter.add_key_event('b', toggle_base)
        plotter.add_key_event('d', stats.report)
        plotter.add_key_event('k', request_probe)
        refresh()
        print('P: play/pause | 0: reset time | v: reset view | drag slider: seek and pause | t: trees | b: Earth block | s: screenshot | d: profile', flush=True)
        print('K: controlled render benchmark (pause first) | timed render path:', args.render_path, flush=True)
        print('HUD mode:', args.hud_mode, '| slider label:', args.slider_label, flush=True)
        print('Target display interval:', args.frame_interval, 'seconds per 30 model seconds', flush=True)
        # VTK's repeating event timer, not a blocking Python animation loop.
        iren = plotter.iren.interactor
        iren.Initialize()
        home = DefaultCameraView(plotter.renderer.GetActiveCamera())
        print('[PASS] Launch camera saved; V restores the original view', flush=True)
        style = iren.GetInteractorStyle()
        require(style is not None and hasattr(style, 'GetState'), 'Missing VTK camera style')
        def camera_motion(_obj, _event):
            gate.motion(time.monotonic())
        style_observers = [style.AddObserver(event, camera_motion) for event in
                           ('StartInteractionEvent', 'InteractionEvent', 'EndInteractionEvent')]
        print('Camera-priority playback:', 'disabled (comparison mode)' if args.no_camera_priority else
              'enabled; defer during camera interaction and 150 ms after motion', flush=True)
        observer = iren.AddObserver('TimerEvent', timer)
        timer_id = iren.CreateRepeatingTimer(100)
        require(timer_id > 0, 'VTK could not create a repeating timer')
        try:
            plotter.show(auto_close=False)
        finally:
            iren.DestroyTimer(timer_id)
            iren.RemoveObserver(observer)
            for handle in style_observers:
                style.RemoveObserver(handle)
        stats.report()
        if stats.frames:
            path = evidence_dir / f'step07b4-playback-{time.time_ns()}.csv'
            with path.open('x', newline='') as stream:
                writer = csv.writer(stream)
                writer.writerow(['group','update_ms','render_ms','gap_ms','connectivity_changed'])
                for group, update, duration, gap, changed in stats.frames:
                    writer.writerow([group,update*1000,duration*1000,'' if gap is None else gap*1000,int(changed)])
            print('Playback raw CSV:', path, flush=True)
        if current['error'] is not None:
            raise RuntimeError('Playback callback failed') from current['error']
    finally:
        plotter.close()
    print('[PASS] Preview window returned normally', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--view', choices=('overview','detail'), default='detail')
    parser.add_argument('--stride', type=int, choices=(1,2,4,8))
    parser.add_argument('--exaggeration', type=float, default=2.)
    parser.add_argument('--frame-interval', type=float, default=.5, help='Wall seconds per 30 model seconds')
    parser.add_argument('--validate-only', action='store_true')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--trees', type=int, default=12000, help='Illustrative tree budget (0 disables)')
    parser.add_argument('--tree-seed', type=int, default=2027)
    parser.add_argument('--tree-quality', choices=tuple(TREE_QUALITY), default='balanced')
    parser.add_argument('--base-thickness', type=float, default=350., help='Display metres below lowest rendered terrain point')
    parser.add_argument('--no-camera-priority', action='store_true', help='Allow timed renders during camera motion for A/B comparison')
    parser.add_argument('--hide-base', action='store_true', help='Start with illustrative Earth block hidden; B toggles visibility')
    parser.add_argument('--render-path', choices=('pyvista','native'), default='pyvista', help='Timed playback render path for A/B comparison')
    parser.add_argument('--probe-self-test', action='store_true', help='Run extra offscreen diagnostic test and exit')
    parser.add_argument('--hud-mode', choices=('corner','fixed'), default='fixed')
    parser.add_argument('--slider-label', choices=('visible','hidden'), default='visible')
    parser.add_argument('--ui-evidence-dir', type=Path, help='Optional external directory for probe and profile CSVs')
    parser.add_argument('--ui-samples', type=int, choices=range(2,11), default=3)
    parser.add_argument('--window-size', type=int, nargs=2, default=(1500, 950), metavar=('WIDTH', 'HEIGHT'))
    args = parser.parse_args()
    require(all(320 <= x <= 4096 for x in args.window_size), 'Invalid window dimensions')
    require(np.isfinite(args.exaggeration) and args.exaggeration>0, 'Invalid exaggeration')
    require(math.isfinite(args.frame_interval) and args.frame_interval > 0, 'Invalid frame interval')
    require(0 <= args.trees <= 25000 and args.tree_seed >= 0, 'Invalid tree budget or seed')
    require(not args.trees or (args.view == 'detail' and args.stride in (None, 1)),
            'Trees require --view detail --stride 1; use --trees 0 for other views')
    require(math.isfinite(args.base_thickness) and args.base_thickness > 0, 'Invalid base thickness')
    self_test()
    playback_self_test()
    trees_self_test()
    base_self_test()
    performance_self_test()
    camera_home_self_test()
    if args.self_test or args.probe_self_test:
        ui_self_test()
    if args.probe_self_test:
        render_probe_self_test()
        return
    if args.self_test:
        return
    root = Path.cwd()
    data = load(root)
    try:
        if not args.validate_only:
            render(root,args,data)
    finally:
        verify_hashes(data[-1])
        print('[PASS] All eight originals unchanged', flush=True)
    print('[PASS] WILDFIRE UI OPTIMIZATION PREVIEW COMPLETE', flush=True)


if __name__ == '__main__':
    main()
