"""Spatial and temporal ERA5 interpolation reference."""

import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def spatial_mapping(latitude, longitude, lat, lon):
    """Return NW node index and east/south fractions."""

    latitude = np.asarray(latitude, dtype=np.float64)
    longitude = np.asarray(longitude, dtype=np.float64)

    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)

    require(
        latitude.ndim == longitude.ndim == 1
        and len(latitude) >= 2
        and len(longitude) >= 2,
        "Invalid weather coordinate axes"
    )

    require(
        np.all(np.diff(latitude) < 0)
        and np.all(np.diff(longitude) > 0),
        "Unexpected coordinate axis ordering"
    )

    require(
        np.all(np.isfinite(lat))
        and np.all(np.isfinite(lon)),
        "Non-finite query coordinates"
    )

    lat, lon = np.broadcast_arrays(lat, lon)

    require(
        np.all(
            (lat <= latitude[0])
            & (lat >= latitude[-1])
            & (lon >= longitude[0])
            & (lon <= longitude[-1])
        ),
        "Query outside ERA5 geographical coverage"
    )

    # Latitude decreases from north to south.
    r = np.searchsorted(
        -latitude,
        -lat,
        side="right"
    ) - 1

    c = np.searchsorted(
        longitude,
        lon,
        side="right"
    ) - 1

    # Exact southern/eastern boundary nodes use
    # the final interpolation interval.
    r = np.clip(r, 0, len(latitude) - 2)
    c = np.clip(c, 0, len(longitude) - 2)

    fx = (
        (lon - longitude[c])
        / (longitude[c + 1] - longitude[c])
    )

    fy = (
        (latitude[r] - lat)
        / (latitude[r] - latitude[r + 1])
    )

    require(
        np.all((fx >= 0) & (fx <= 1))
        and np.all((fy >= 0) & (fy <= 1)),
        "Invalid spatial interpolation fractions"
    )

    nw = r * len(longitude) + c

    return nw, fx, fy


def bilinear(field, nw, fx, fy):
    """Interpolate a 2D weather field at mapped cells."""

    field = np.asarray(field, dtype=np.float64)

    require(
        field.ndim == 2
        and min(field.shape) >= 2,
        "Weather field must be two-dimensional"
    )

    require(
        np.all(np.isfinite(field)),
        "Weather field contains invalid values"
    )

    nw = np.asarray(nw)
    fx = np.asarray(fx, dtype=np.float64)
    fy = np.asarray(fy, dtype=np.float64)

    require(
        np.issubdtype(nw.dtype, np.integer),
        "Weather node indices must be integers"
    )

    nw, fx, fy = np.broadcast_arrays(nw, fx, fy)

    cols = field.shape[1]

    require(
        np.all(
            (nw >= 0)
            & (nw < field.size - cols)
            & (nw % cols < cols - 1)
        ),
        "Invalid northwestern node index"
    )

    require(
        np.all((fx >= 0) & (fx <= 1))
        and np.all((fy >= 0) & (fy <= 1)),
        "Invalid interpolation fractions"
    )

    # Convert to a sufficiently wide integer type.
    nw = nw.astype(np.int64)

    flat = field.reshape(-1)

    north = (
        (1 - fx) * flat[nw]
        + fx * flat[nw + 1]
    )

    south = (
        (1 - fx) * flat[nw + cols]
        + fx * flat[nw + cols + 1]
    )

    return (1 - fy) * north + fy * south


def temporal_bracket(times, timestamp):
    """Return bracketing time indices and later weight."""

    times = np.asarray(times, dtype=np.float64)
    timestamp = float(timestamp)

    require(
        times.ndim == 1
        and len(times) >= 2
        and np.all(np.isfinite(times))
        and np.all(np.diff(times) > 0),
        "Invalid weather time axis"
    )

    require(
        np.isfinite(timestamp)
        and times[0] <= timestamp <= times[-1],
        "Requested time outside ERA5 coverage"
    )

    hi = int(np.searchsorted(
        times, timestamp, side="left"
    ))

    if times[hi] == timestamp:
        return hi, hi, 0.0

    lo = hi - 1

    alpha = (
        (timestamp - times[lo])
        / (times[hi] - times[lo])
    )

    return lo, hi, float(alpha)


def interpolate_time(fields, times, timestamp):
    """Interpolate at native ERA5 resolution."""

    fields = np.asarray(fields)

    require(
        fields.ndim == 3
        and fields.shape[0] == len(times),
        "Weather and time dimensions differ"
    )

    lo, hi, alpha = temporal_bracket(
        times, timestamp
    )

    first = fields[lo].astype(np.float64)

    if lo == hi:
        return first

    second = fields[hi].astype(np.float64)

    return (1 - alpha) * first + alpha * second


def rotate_wind(u, v, cosine, sine):
    """Rotate true east/north into projected east/north.

    Projected true north has components (sine, cosine).
    Projected true east has components (cosine, -sine).
    """

    u = np.asarray(u, dtype=np.float64)
    v = np.asarray(v, dtype=np.float64)

    cosine = np.asarray(cosine, dtype=np.float64)
    sine = np.asarray(sine, dtype=np.float64)

    require(
        np.allclose(
            cosine * cosine + sine * sine,
            1.0,
            rtol=0,
            atol=2e-6
        ),
        "Invalid rotation basis"
    )

    east = u * cosine + v * sine
    north = -u * sine + v * cosine

    return east, north


def self_test():

    passed = 0

    def check(condition, name):
        nonlocal passed

        require(bool(condition), name)

        passed += 1

        print("PASS:", name)

    def rejects(function, name):

        try:
            function()

        except ValueError:
            check(True, name)

        else:
            check(False, name)

    lat = np.array([30., 29., 28.])
    lon = np.array([78., 79., 80.])

    field = np.array([
        [2., 4., 6.],
        [6., 8., 10.],
        [10., 12., 14.]
    ])

    nw, fx, fy = spatial_mapping(
        lat, lon, 29.5, 78.5
    )

    check(
        int(nw) == 0,
        "Correct northwestern node"
    )

    check(
        np.isclose(fx, .5)
        and np.isclose(fy, .5),
        "Correct midpoint fractions"
    )

    check(
        np.isclose(
            bilinear(field, nw, fx, fy), 5.
        ),
        "Bilinear midpoint calculation"
    )

    # Verify every original weather node.

    yy, xx = np.meshgrid(
        lat, lon, indexing="ij"
    )

    nw, fx, fy = spatial_mapping(
        lat, lon, yy, xx
    )

    check(
        np.array_equal(
            bilinear(field, nw, fx, fy),
            field
        ),
        "All native weather nodes reproduced"
    )

    nw, fx, fy = spatial_mapping(
        lat, lon, 28., 80.
    )

    check(
        int(nw) == 4
        and fx == 1 and fy == 1,
        "Exact southeastern boundary"
    )

    check(
        bilinear(field, nw, fx, fy) == 14.,
        "Boundary interpolation value"
    )

    nw, fx, fy = spatial_mapping(
        lat, lon, 29.75, 78.25
    )

    check(
        np.isclose(
            bilinear(field, nw, fx, fy), 3.5
        ),
        "Asymmetric spatial interpolation"
    )

    weights = np.array([
        (1-fx)*(1-fy),
        fx*(1-fy),
        (1-fx)*fy,
        fx*fy
    ])

    check(
        np.isclose(weights.sum(), 1.)
        and np.all(weights >= 0),
        "Nonnegative normalized spatial weights"
    )

    check(
        np.isclose(
            bilinear(
                np.full((3, 3), 7.5),
                nw, fx, fy
            ),
            7.5
        ),
        "Constant field preserved"
    )

    # Exact reproduction of an analytical linear field.

    analytical = 3 * yy + 2 * xx + 7

    qlat = np.array([28.1, 29.4, 29.9])
    qlon = np.array([78.2, 79.7, 78.8])

    nw, fx, fy = spatial_mapping(
        lat, lon, qlat, qlon
    )

    check(
        np.allclose(
            bilinear(analytical, nw, fx, fy),
            3 * qlat + 2 * qlon + 7,
            rtol=0,
            atol=1e-10
        ),
        "Analytical linear spatial field reproduced"
    )

    for qlat, qlon in (
        (30.1, 79.),
        (27.9, 79.),
        (29., 77.9),
        (29., 80.1),
    ):

        rejects(
            lambda: spatial_mapping(
                lat, lon, qlat, qlon
            ),
            f"Outside spatial coverage rejected: {qlat},{qlon}"
        )

    rejects(
        lambda: spatial_mapping(
            lat, lon, np.nan, 79.
        ),
        "Invalid geographical coordinate rejected"
    )

    rejects(
        lambda: bilinear(
            field, 2, .5, .5
        ),
        "Invalid eastern neighbour rejected"
    )

    times = np.array([0, 3600, 7200])

    cube = np.stack([
        field,
        field + 4,
        field + 8
    ])

    check(
        temporal_bracket(times, 0)
        == (0, 0, 0.),
        "Exact initial time"
    )

    check(
        temporal_bracket(times, 7200)
        == (2, 2, 0.),
        "Exact final time"
    )

    check(
        temporal_bracket(times, 900)
        == (0, 1, .25),
        "Quarter-hour temporal weights"
    )

    check(
        np.array_equal(
            interpolate_time(cube, times, 3600),
            field + 4
        ),
        "Exact hourly field reproduced"
    )

    check(
        np.allclose(
            interpolate_time(cube, times, 1800),
            field + 2
        ),
        "Half-hour interpolation"
    )

    check(
        np.allclose(
            interpolate_time(cube, times, 900),
            field + 1
        ),
        "Quarter-hour interpolation"
    )

    rejects(
        lambda: temporal_bracket(times, -1),
        "Time before coverage rejected"
    )

    rejects(
        lambda: temporal_bracket(times, 7201),
        "Time after coverage rejected"
    )

    rejects(
        lambda: temporal_bracket(
            [0, 3600, 3600], 1800
        ),
        "Duplicate weather timestamp rejected"
    )

    nw, fx, fy = spatial_mapping(
        lat, lon, 29.5, 78.5
    )

    space_time = bilinear(
        interpolate_time(cube, times, 1800),
        nw, fx, fy
    )

    check(
        np.isclose(space_time, 7.),
        "Combined spatial-temporal interpolation"
    )

    east, north = rotate_wind(3., 4., 1., 0.)

    check(
        east == 3. and north == 4.,
        "Zero-angle wind rotation"
    )

    east, north = rotate_wind(0., 1., 0., 1.)

    check(
        east == 1. and north == 0.,
        "True north rotation sign"
    )

    east, north = rotate_wind(1., 0., 0., 1.)

    check(
        east == 0. and north == -1.,
        "True east rotation sign"
    )

    angle = np.radians(1.5)

    east, north = rotate_wind(
        3., 4.,
        np.cos(angle),
        np.sin(angle)
    )

    check(
        np.isclose(np.hypot(east, north), 5.),
        "Wind rotation preserves magnitude"
    )

    rejects(
        lambda: rotate_wind(3., 4., 1., 1.),
        "Invalid rotation basis rejected"
    )

    print(f"\nControlled interpolation tests: {passed}/{passed}")
    print("ALL INTERPOLATION TESTS PASSED")


if __name__ == "__main__":
    self_test()
