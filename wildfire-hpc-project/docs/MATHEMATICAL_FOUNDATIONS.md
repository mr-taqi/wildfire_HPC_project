# Mathematical Foundations of Wildfire Prediction Using HPC

**Study area:** Nainital district, Uttarakhand, India
**Version:** 1.0
**Development coverage:** Foundation through Experiment 007
**Date:** 26 December 2026

---

## 1. Purpose

This document explains the mathematical and computational
concepts used throughout the wildfire simulation project.

Each major concept is connected to its practical application,
implementation, assumptions and numerical examples.

The project is an experimental environmental wildfire
simulation and decision-support prototype, not an operational
or independently validated wildfire forecasting system.

## 2. Mathematical notation

| Symbol | Meaning | Unit |
|---|---|---|
| r | Raster row index | Dimensionless |
| c | Raster column index | Dimensionless |
| N_r | Number of rows | Dimensionless |
| N_c | Number of columns | Dimensionless |
| dx | Pixel width | m |
| dy | Positive pixel height | m |
| z | Elevation | m |
| u | Geographical eastward wind | m/s |
| v | Geographical northward wind | m/s |
| T | Air temperature | K or Celsius |
| Td | Dewpoint temperature | K or Celsius |
| RH | Relative humidity | Percent |
| R | Fire rate of spread | m/s |
| D | Travel distance | m |
| dt | Computational timestep duration | s |
| P | Accumulated edge travel distance | m |
| A | First-arrival timestep | Dimensionless |

All raster indices are zero-based.

## 3. Spatial discretization

### 3.1 Continuous space to discrete cells

The geographical study area is represented as a two-dimensional
raster grid.

The simulation does not represent every tree or individual
flame. Each cell represents an aggregate geographical area.

$$
N = N_r N_c
$$

Our grid contains:

$$
N = 2456 \times 3782 = 9288592
$$

Of these:

- Valid geographical cells: 4775972.
- Excluded cells: 4512620.
- Non-burnable cells inside the domain: 72846.
- Burnable cells: 4703126.

The valid geographical fraction is:

$$
f_{\mathrm{valid}} = \frac{4775972}{9288592}
$$

The rectangular raster includes areas outside the district.
The domain mask determines which cells belong to the actual
simulation region.

### 3.2 Row-major memory layout

A two-dimensional cell is represented by a flattened index:

$$
i = rN_c+c
$$

The reverse transformation is:

$$
r=\left\lfloor\frac{i}{N_c}\right\rfloor
$$

$$
c=i\bmod N_c
$$

Example:

For row 27 and column 1615:

$$
i=27(3782)+1615=103729
$$

Usage:

- Grid storage.
- Historical ignition mapping.
- Weather mapping.
- C++ array access.
- Future domain decomposition.

Implementation: include/Grid.hpp, src/Grid.cpp and
scripts/build_weather_mapping.py.

## 4. Coordinate reference systems

### 4.1 Geographical coordinates

EPSG:4326 represents geographical positions using latitude
and longitude in degrees.

ERA5 and historical FIRMS locations use geographical
coordinates.

Degrees are angular quantities, not constant distances
in metres.

### 4.2 Projected coordinates

EPSG:32644 is WGS 84 / UTM zone 44 North.

The simulation uses projected easting and northing
coordinates expressed in metres.

The nominal UTM zone number can be calculated from longitude:

$$
Z=\left\lfloor\frac{\lambda+180}{6}\right\rfloor+1
$$

For longitude 79.5 degrees east:

$$
Z=\left\lfloor\frac{259.5}{6}\right\rfloor+1=44
$$

The nominal central meridian is:

$$
\lambda_0=6Z-183
$$

For zone 44:

$$
\lambda_0=81^\circ E
$$

The study region lies west of the central meridian.

Actual WGS84/UTM coordinate transformations are performed
using GDAL/PROJ. We do not manually implement the complete
ellipsoidal Transverse Mercator projection equations.

### 4.3 Raster affine transformation

For a general GDAL geotransform:

$$
X=g_0+c g_1+r g_2
$$

$$
Y=g_3+c g_4+r g_5
$$

These equations refer to pixel corners.

For cell centres:

$$
X_c=g_0+(c+0.5)g_1+(r+0.5)g_2
$$

$$
Y_c=g_3+(c+0.5)g_4+(r+0.5)g_5
$$

Our north-up simulation raster has zero rotation terms.

| Geotransform component | Value |
|---|---:|
| g0 | 291374.2314960263 |
| g1 | 28.84150982418994 |
| g2 | 0 |
| g3 | 3276955.330264091 |
| g4 | 0 |
| g5 | -28.84301967413907 |

For the first cell, row 0 and column 0:

$$
X_c \approx 291388.6523
$$

$$
Y_c \approx 3276940.9088
$$

Increasing the row index moves south because g5 is negative.

### 4.4 Inverse raster mapping

For a north-up raster:

$$
c=\left\lfloor\frac{X-g_0}{g_1}\right\rfloor
$$

$$
r=\left\lfloor\frac{Y-g_3}{g_5}\right\rfloor
$$

This identifies the containing raster cell.

The floor operation is important. Rounding to the nearest
integer can incorrectly assign positions to neighbouring cells.

Usage: mapping FIRMS fire detection coordinates onto the
simulation raster.

Implementation: scripts/map_firms_observations.py.

### 4.5 Pixel area

The area of an affine raster pixel is the absolute determinant
of its spatial transformation matrix:

$$
A_{\mathrm{cell}}=|g_1g_5-g_2g_4|
$$

For our north-up raster:

$$
A_{\mathrm{cell}}=dx\,dy
$$

$$
A_{\mathrm{cell}}\approx831.8762353\ \mathrm{m^2}
$$

The modelled reached area for n cells is:

$$
A_{\mathrm{reached}}=
\frac{n A_{\mathrm{cell}}}{10^6}
\quad\mathrm{km^2}
$$

Example from Experiment 004:

$$
A_{\mathrm{reached}}=
\frac{26200(831.8762353)}{10^6}
\approx21.7952\ \mathrm{km^2}
$$

This is modelled reached-cell area, not independently
observed burned area.

## 5. Digital elevation models and terrain

### 5.1 Elevation

SRTM provides estimated terrain elevation.

Elevation is denoted by:

$$
z=z(r,c)
$$

Elevation itself does not directly specify how steep
the terrain is.

### 5.2 Terrain gradient

The local terrain gradient is conceptually:

$$
\nabla z=
\left(
\frac{\partial z}{\partial x},
\frac{\partial z}{\partial y}
\right)
$$

A simple central-difference approximation is:

$$
\frac{\partial z}{\partial x}
\approx
\frac{z_E-z_W}{2dx}
$$

$$
\frac{\partial z}{\partial y}
\approx
\frac{z_N-z_S}{2dy}
$$

These illustrate finite-difference terrain mathematics.

The generated slope and aspect rasters depend on the GDAL
terrain-processing algorithm and options. These simple
central differences are not a claim that GDAL used exactly
this stencil.

### 5.3 Slope

Slope angle is related to gradient magnitude:

$$
\beta=
\tan^{-1}
\left(
\sqrt{
\left(\frac{\partial z}{\partial x}\right)^2+
\left(\frac{\partial z}{\partial y}\right)^2
}
\right)
$$

To convert radians to degrees:

$$
\beta_{\deg}=\beta\frac{180}{\pi}
$$

For a rise of 9 metres over 30 horizontal metres:

$$
G=\frac{9}{30}=0.3
$$

$$
\beta=\tan^{-1}(0.3)\approx16.70^\circ
$$

Percentage slope:

$$
G_{\%}=100G=30\%
$$

A slope of 30 percent is not a slope of 30 degrees.

### 5.4 Aspect

Aspect describes the orientation of the terrain slope.

The conventional downhill bearing can be expressed as:

$$
\theta_{\mathrm{aspect}}=
\operatorname{atan2}(-z_x,-z_y)
$$

Normalize the angle to clockwise degrees from north.

Flat terrain has no unique aspect.

Slope and aspect datasets have been prepared, but the
environmental spread-rate implementation currently uses
direct source-to-target elevation differences.

### 5.5 Directional terrain gradient

The actual environmental model uses:

$$
G_{s,t}=\frac{z_t-z_s}{D_{s,t}}
$$

where s is the source cell and t is the target cell.

Positive G means uphill travel.
Negative G means downhill travel.

This avoids ambiguity from separately stored aspect angles.

Implementation: src/EnvironmentalSpread.cpp.

## 6. Fuel classification

WorldCover categories are mapped to simplified experimental
fuel classes.

| Code | Fuel category | Factor | Burnable |
|---|---|---:|---|
| 0 | NoData | 0.0 | No |
| 1 | Forest | 1.0 | Yes |
| 2 | Shrub | 1.2 | Yes |
| 3 | Grass | 1.1 | Yes |
| 4 | Cropland | 0.6 | Yes |
| 5 | Sparse vegetation | 0.2 | Yes |
| 6 | Built-up | 0.0 | No |
| 7 | Snow or water | 0.0 | No |
| 8 | Wetland | 0.3 | Yes |
| 9 | Mangrove | 0.8 | Yes |
| 10 | Moss and lichen | 0.4 | Yes |

The fuel factor is dimensionless.

With all other influences neutral:

$$
R=R_0F_f
$$

For an experimental reference rate of 0.10 m/s:

- Forest: 0.10 m/s.
- Shrub: 0.12 m/s.
- Grass: 0.11 m/s.
- Cropland: 0.06 m/s.

The source and target must both be burnable.

The receiving-cell fuel factor controls the candidate
edge rate in the current implementation.

The factors are provisional engineering parameters,
not measured local fuel properties.

Implementation: configs/fuel_classes.yaml and
EnvironmentalSpread::fuelFactor.

The current C++ implementation mirrors the YAML values
rather than dynamically loading that YAML file.

## 7. Historical FIRMS initialization

### 7.1 Spatial mapping

Each accepted satellite fire detection is transformed
into the simulation coordinate system and assigned to
a containing raster cell.

Multiple detections may map to the same cell.

### 7.2 Deduplication

The initial cell set is:

$$
I=\{i_1,i_2,\ldots,i_k\}
$$

Only unique eligible cell indices are retained.

For our selected initialization:

$$
|I|=157
$$

The reference observation window is:

$$
07{:}00\le t<09{:}00
$$

on 26 April 2024 in UTC.

The simulation reference time is 09:00 UTC.

FIRMS detections indicate active-fire observations.
They are not necessarily the original fire ignition
locations or exact fire perimeter.

Implementation: scripts/map_firms_observations.py,
scripts/select_firms_ignitions.py and
src/HistoricalIgnition.cpp.

## 8. Cellular automata and discrete fire states

### 8.1 Fire-state representation

Each cell has one discrete state.

| State | Code |
|---|---:|
| Unburned | 0 |
| Burning | 1 |
| Burned | 2 |
| NonBurnable | 3 |
| Excluded | 4 |

The complete simulation state at step k is:

$$
S^{(k)}=\{S_{r,c}^{(k)}\}
$$

### 8.2 Four-neighbour topology

The cardinal neighbourhood is:

$$
\mathcal{N}_4(r,c)=
\{(r-1,c),(r+1,c),(r,c-1),(r,c+1)\}
$$

Only valid in-bounds neighbours are considered.

### 8.3 Eight-neighbour topology

The eight-neighbour set adds the four diagonal neighbours:

$$
\mathcal{N}_8=
\mathcal{N}_4
\cup
\{(r-1,c-1),(r-1,c+1),
(r+1,c-1),(r+1,c+1)\}
$$

Our environmental model permits diagonals only when
wind and barrier conditions are satisfied.

### 8.4 Baseline transition equation

For an unburned cell in the original baseline:

$$
S_i^{(k+1)}=
\begin{cases}
\mathrm{Burning},&
\exists j\in\mathcal{N}_4(i):
S_j^{(k)}=\mathrm{Burning}\\
S_i^{(k)},&\mathrm{otherwise}
\end{cases}
$$

Burning cells remain burning in the current baseline.

Excluded and non-burnable cells remain unchanged.

### 8.5 Synchronous double buffering

All transitions read the current state:

$$
S_{\mathrm{next}}=F(S_{\mathrm{current}})
$$

The next state becomes current only after all updates
have completed.

This is a synchronous update scheme.

In-place asynchronous updating would allow a newly ignited
cell to propagate again during the same timestep and could
make the result depend on traversal order.

Implementation: src/FireState.cpp,
src/SpreadModel.cpp and src/SequentialRunner.cpp.

## 9. Distance metrics and baseline correctness

### 9.1 Euclidean distance

For two projected points:

$$
D=\sqrt{(X_2-X_1)^2+(Y_2-Y_1)^2}
$$

### 9.2 Manhattan distance

For an obstacle-free four-neighbour grid:

$$
D_M=|r_2-r_1|+|c_2-c_1|
$$

This gives the minimum number of cardinal moves.

Example:

From cell (2,3) to cell (5,7):

$$
D_M=3+4=7
$$

### 9.3 Cardinal and diagonal distances

Horizontal:

$$
D_E=dx
$$

Vertical:

$$
D_N=dy
$$

Diagonal:

$$
D_{\mathrm{diag}}=\sqrt{dx^2+dy^2}
$$

For the Nainital grid:

- Horizontal: approximately 28.8415 m.
- Vertical: approximately 28.8430 m.
- Diagonal: approximately 40.7891 m.

For a square cell, diagonal distance is sqrt(2) times
the cardinal distance.

Diagonal propagation must not be treated as having
the same travel distance as cardinal propagation.

### 9.4 Breadth-first search reference

The deterministic four-neighbour baseline corresponds
to a shortest-path problem with unit-weight edges.

For multiple initial cells:

$$
A_i=\min_{s\in I}d_G(s,i)
$$

where d_G denotes the shortest valid graph-path distance.

Obstacles remove cells or connections from the graph.

Breadth-first search independently validates baseline
arrival timesteps.

It is not the physical environmental propagation solver.

### 9.5 Growth on an infinite obstacle-free grid

For one ignition and persistent four-neighbour spread:

$$
N_{\mathrm{new}}(k)=4k,\quad k\ge1
$$

Cumulative reached cells:

$$
N_{\mathrm{reached}}(k)
=1+2k(k+1)
$$

For ten abstract steps:

$$
N_{\mathrm{reached}}(10)=221
$$

With 157 sources, an upper bound before overlap and
obstacle effects is:

$$
157(221)=34697
$$

Experiment 004 reached 26200 cells.

The ratio:

$$
\frac{26200}{34697}\times100
\approx75.51\%
$$

is a fraction of this idealized upper bound.
It is not prediction accuracy.

## 10. Arrival-time tracking

Initial burning cells have arrival timestep zero.

A newly reached cell records its first transition to
the Burning state.

$$
A_i=\min\{k:S_i^{(k)}=\mathrm{Burning}\}
$$

The existing sentinel values are:

| Value | Meaning |
|---|---|
| -1 | Excluded |
| -2 | NonBurnable |
| -3 | Unreached |
| -4 | UnknownArrival |

Arrival values remain persistent after first ignition.

For a fixed physical timestep:

$$
t_i=A_i\,dt
$$

Negative sentinels are preserved rather than multiplied
by the timestep duration.

Example:

If A_i = 10 and dt = 30 seconds:

$$
t_i=300\ \mathrm{s}=5\ \mathrm{min}
$$

Implementation: src/FireState.cpp and
EnvironmentalRunner::arrivalSeconds.

## 11. ERA5 weather data representation

Our weather dataset contains 384 hourly timestamps,
6 latitudes and 8 longitudes.

The four original variables are u10, v10, t2m and d2m.

The shape of each weather array is:

$$
(384,6,8)
$$

Weather samples per variable:

$$
384\times6\times8=18432
$$

Total original numerical values:

$$
18432\times4=73728
$$

The native weather grid is retained at its original
resolution instead of storing expanded hourly rasters.

### 11.1 Time indexing

For continuous hourly timestamps:

$$
t_k=t_0+3600k
$$

The historical reference hour is index 153.

The timestamp is represented using Unix epoch seconds.

### 11.2 UTC to IST

$$
t_{\mathrm{IST}}=t_{\mathrm{UTC}}+5.5\ \mathrm{hours}
$$

26 April 2024, 09:00 UTC corresponds to 14:30 IST.

UTC is retained internally to avoid ambiguous local times.

## 12. Wind vector mathematics

### 12.1 Components

U10 represents eastward wind velocity.

V10 represents northward wind velocity.

$$
\mathbf{w}=(u,v)
$$

Positive u means movement east.
Positive v means movement north.

### 12.2 Wind speed

$$
W=\sqrt{u^2+v^2}
$$

Example:

$$
u=3,\quad v=4
$$

$$
W=\sqrt{9+16}=5\ \mathrm{m/s}
$$

### 12.3 Wind-towards bearing

Clockwise degrees from geographical north:

$$
\theta_{\mathrm{towards}}=
\left(
\operatorname{atan2}(u,v)\frac{180}{\pi}
+360
\right)\bmod360
$$

Notice the order of arguments in atan2.

Using u = 3 and v = 4:

$$
\theta_{\mathrm{towards}}\approx36.87^\circ
$$

### 12.4 Meteorological wind-from bearing

Meteorological direction describes where wind originates.

$$
\theta_{\mathrm{from}}=
(\theta_{\mathrm{towards}}+180)\bmod360
$$

For the previous example:

$$
\theta_{\mathrm{from}}\approx216.87^\circ
$$

Calm wind has no unique direction.

Wind components are interpolated directly to avoid
discontinuities in angular values around 0 and 360 degrees.

## 13. Temperature and relative humidity

### 13.1 Kelvin-to-Celsius conversion

$$
T_C=T_K-273.15
$$

Example:

$$
293.15\ \mathrm{K}=20^\circ C
$$

### 13.2 Dewpoint

Dewpoint is the temperature at which an air parcel
would become saturated under the relevant conditions.

It is not vegetation fuel moisture.

### 13.3 Magnus approximation

Our preprocessing uses the Magnus approximation
over liquid water:

$$
e_s(T)=6.112
\exp\left(\frac{17.62T}{243.12+T}\right)
$$

where T is expressed in Celsius and vapour pressure
is approximately in hectopascals.

Relative humidity is:

$$
RH=100\frac{e_s(T_d)}{e_s(T)}
$$

For air temperature 20 C and dewpoint 10 C:

$$
RH\approx52.6\%
$$

When T = Td:

$$
RH=100\%
$$

Calculated humidity is not silently clipped during
weather preprocessing.

The experimental environmental spread model requires
input humidity within the range 0 to 100 percent.

Implementation: scripts/preprocess_era5.py and
src/WeatherData.cpp.

## 14. Bilinear spatial interpolation

The ERA5 weather grid is considerably coarser than
the geographical simulation grid.

For a query between surrounding nodes NW, NE, SW and SE:

$$
f_x=\frac{\lambda-\lambda_W}{\lambda_E-\lambda_W}
$$

Because latitude decreases in the stored array:

$$
f_y=\frac{\phi_N-\phi}{\phi_N-\phi_S}
$$

Both fractions must be between zero and one.

The four weights are:

$$
w_{NW}=(1-f_x)(1-f_y)
$$

$$
w_{NE}=f_x(1-f_y)
$$

$$
w_{SW}=(1-f_x)f_y
$$

$$
w_{SE}=f_xf_y
$$

Their sum is:

$$
\sum_iw_i=1
$$

The interpolated scalar value is:

$$
F=w_{NW}F_{NW}+w_{NE}F_{NE}
+w_{SW}F_{SW}+w_{SE}F_{SE}
$$

Example:

- NW = 2 m/s.
- NE = 4 m/s.
- SW = 6 m/s.
- SE = 8 m/s.
- fx = 0.25.
- fy = 0.25.

Weights are 0.5625, 0.1875, 0.1875 and 0.0625.

$$
F=0.5625(2)+0.1875(4)
+0.1875(6)+0.0625(8)=3.5
$$

We store the northwestern node index and the two fractions
rather than four explicit interpolation weights.

The same mapping is reused for all original weather variables.

Implementation: scripts/weather_interpolation.py,
scripts/build_weather_mapping.py and src/WeatherData.cpp.

Interpolation estimates values within the available field.
It does not create new measured fine-resolution weather.

## 15. Linear temporal interpolation

For a timestamp between two original weather hours:

$$
\alpha=\frac{t-t_0}{t_1-t_0}
$$

$$
F(t)=(1-\alpha)F(t_0)+\alpha F(t_1)
$$

Example:

09:00 wind component = 3 m/s.
10:00 wind component = 5 m/s.

At 09:15:

$$
\alpha=\frac{15}{60}=0.25
$$

$$
F=0.75(3)+0.25(5)=3.5\ \mathrm{m/s}
$$

At 09:30:

$$
F=0.5(3)+0.5(5)=4\ \mathrm{m/s}
$$

Queries outside acquired temporal coverage are rejected.

The model uses historical reanalysis interpolation, not
an operational weather forecasting system.

## 16. Combined spatial-temporal interpolation

Both bilinear spatial interpolation and linear temporal
interpolation are linear in the original weather values.

For fixed spatial weights:

$$
S(T(F))=T(S(F))
$$

Our implementation performs temporal interpolation first
at the original 48 weather nodes.

Spatial interpolation is then performed only for the
required simulation cells.

This avoids generating two large fine-resolution weather
fields before temporal interpolation.

Derived nonlinear quantities are calculated afterwards.

For example, generally:

$$
\left|\sum_iw_i\mathbf{v}_i\right|
\ne
\sum_iw_i|\mathbf{v}_i|
$$

This is why wind speed is calculated from interpolated
wind components rather than interpolated wind-speed values.

The same principle applies to wind direction and
relative humidity.

## 17. Projected wind rotation

Geographical true north and projected UTM grid north
are not exactly aligned.

The local projected direction of true north is estimated
using a central geographical finite difference.

Let P be the geographical-to-projected transformation.

$$
\mathbf{n}=
P(\lambda,\phi+\epsilon)
-
P(\lambda,\phi-\epsilon)
$$

The implementation uses:

$$
\epsilon=0.0001^\circ
$$

Normalize the projected north vector:

$$
\mathbf{\hat n}=
\frac{\mathbf{n}}{|\mathbf{n}|}
=(s,c)
$$

where s and c denote sine and cosine components
of the local rotation.

Since UTM is conformal, the corresponding perpendicular
east basis is:

$$
\mathbf{\hat e}=(c,-s)
$$

The wind transformation is:

$$
\begin{bmatrix}
u_g\\v_g
\end{bmatrix}
=
\begin{bmatrix}
c&s\\-s&c
\end{bmatrix}
\begin{bmatrix}
u\\v
\end{bmatrix}
$$

Therefore:

$$
u_g=uc+vs
$$

$$
v_g=-us+vc
$$

For a normalized rotation:

$$
c^2+s^2=1
$$

Wind magnitude is preserved mathematically:

$$
u_g^2+v_g^2=u^2+v^2
$$

Finite-precision storage introduces small numerical errors.

Measured true-north rotation across the Nainital domain:

- Minimum: approximately 0.498 degrees.
- Maximum: approximately 1.054 degrees.
- Mean: approximately 0.753 degrees.

Implementation: scripts/build_weather_mapping.py and
src/WeatherData.cpp.

## 18. Directional environmental spread

### 18.1 Direction vector

For source-to-target offsets dr and dc:

$$
d_E=dc\,dx
$$

$$
d_N=-dr\,dy
$$

The minus sign accounts for increasing raster rows
moving south.

Distance:

$$
D=\sqrt{d_E^2+d_N^2}
$$

The unit direction vector is:

$$
\mathbf{\hat d}=
\left(\frac{d_E}{D},\frac{d_N}{D}\right)
$$

### 18.2 Dot product

The wind component along the propagation direction is:

$$
W_{\parallel}=
\mathbf{w}_g\cdot\mathbf{\hat d}
$$

$$
W_{\parallel}=
u_g\frac{d_E}{D}
+
v_g\frac{d_N}{D}
$$

Equivalently, for bearing theta:

$$
W_{\parallel}=u_g\sin\theta+v_g\cos\theta
$$

For a 5 m/s eastward wind:

- Eastward spread: +5 m/s.
- Westward spread: -5 m/s.
- Northward spread: 0 m/s.
- Northeastward spread on a square grid: approximately 3.536 m/s.

These are wind projections, not fire spread rates.

## 19. Experimental spread-rate equation

The project currently uses a parameterized engineering
model inspired by environmental fire-spread principles.

It is not the complete Rothermel model.

$$
R_{\mathrm{raw}}=
R_0F_fF_wF_sF_h
$$

The bounded exponential function is:

$$
E(x)=\exp(\operatorname{clamp}(x,-10,10))
$$

The individual factors are:

$$
F_w=E(k_wW_{\parallel})
$$

$$
F_s=E(k_sG)
$$

$$
F_h=E\left(
k_h\frac{RH_{\mathrm{ref}}-RH}{100}
\right)
$$

The final eligible-edge rate is:

$$
R=\min(R_{\max},R_{\mathrm{raw}})
$$

If the edge is ineligible, its propagation rate is zero.

### 19.1 Current experimental parameters

| Parameter | Value | Unit |
|---|---:|---|
| Reference rate R0 | 0.10 | m/s |
| Wind coefficient kw | 0.15 | s/m |
| Terrain coefficient ks | 2.0 | Dimensionless |
| Humidity coefficient kh | 1.0 | Dimensionless |
| Reference humidity | 50 | Percent |
| Maximum rate | 1.0 | m/s |

These are uncalibrated experimental parameters.

The maximum rate and exponent limits are numerical
engineering safeguards, not universal physical limits.

### 19.2 Wind example

For a flat forest cell and neutral humidity:

$$
R_E=0.1\exp(0.15\times5)
$$

$$
R_E\approx0.2117\ \mathrm{m/s}
$$

Against the same wind:

$$
R_W=0.1\exp(-0.15\times5)
$$

$$
R_W\approx0.04724\ \mathrm{m/s}
$$

### 19.3 Terrain example

For G = 0.3:

$$
F_s=\exp(2\times0.3)
$$

$$
F_s\approx1.8221
$$

### 19.4 Humidity example

At RH = 20 percent:

$$
F_h=\exp((50-20)/100)
$$

$$
F_h\approx1.3499
$$

Relative humidity is only an atmospheric dryness proxy.

### 19.5 Combined example

Suppose:

- Forest fuel factor = 1.0.
- Assisting wind = 5 m/s.
- Uphill gradient = 0.3.
- Relative humidity = 20 percent.

$$
R=0.1(1.0)e^{0.75}e^{0.6}e^{0.3}
$$

$$
R=0.1e^{1.65}
\approx0.5207\ \mathrm{m/s}
$$

For a 30-metre edge, the constant-rate traversal time
would be approximately 57.6 seconds before timestep
quantization.

This example illustrates the experimental equation.
It is not an observed or calibrated historical rate.

Implementation: src/EnvironmentalSpread.cpp.

## 20. Wind-dependent diagonal eligibility

A diagonal edge is eligible only when:

1. Source and target are valid and burnable.
2. Both intermediate cardinal cells are traversable.
3. Wind magnitude reaches the configured threshold.
4. Wind assists the candidate direction.
5. The alignment angle satisfies the configured limit.

The wind alignment cosine is:

$$
a=
\frac{\mathbf{w}_g\cdot\mathbf{\hat d}}
{|\mathbf{w}_g|}
$$

For eligible non-calm wind:

$$
a=\cos\theta
$$

Our experimental thresholds are:

$$
W_{\min}=1\ \mathrm{m/s}
$$

$$
\theta_{\max}=45^\circ
$$

The alignment criterion is:

$$
a+10^{-12}\ge\cos45^\circ
$$

and the assisting component must be positive.

The implementation applies the minimum threshold to
the total projected wind magnitude, not directly to
the along-edge component.

The dot-product criterion avoids calculating inverse
cosines for each edge.

For an eastward wind on square cells, a northeast
diagonal lies exactly at the 45-degree boundary.

Diagonal corner-cutting is prohibited even when wind
alignment is favourable.

Implementation: src/EnvironmentalSpread.cpp and
src/EnvironmentalRunner.cpp.

## 21. Physical travel time

For constant spread rate:

$$
\tau=\frac{D}{R}
$$

Example:

$$
D=30\ \mathrm{m},\quad R=0.1\ \mathrm{m/s}
$$

$$
\tau=300\ \mathrm{s}
$$

For a square 30-metre diagonal:

$$
D_{\mathrm{diag}}=30\sqrt{2}
$$

At the same assumed eligible rate:

$$
\tau_{\mathrm{diag}}\approx424.26\ \mathrm{s}
$$

This demonstrates why diagonal travel distance matters.

The actual model additionally enforces wind eligibility.

## 22. Time-dependent propagation accumulation

For a varying eligible edge rate, the conceptual
travel distance is:

$$
P(t)=\int_{t_{\mathrm{start}}}^{t}R(\tau)\,d\tau
$$

The implemented discrete accumulation is:

$$
P^{(k+1)}=
\min\left(D,P^{(k)}+R^{(k)}dt\right)
$$

This is a left-endpoint explicit time integration rule
when weather is sampled at the beginning of each step.

The initial experimental timestep is 30 seconds.

For R = 0.1 m/s:

$$
\Delta P=0.1(30)=3\ \mathrm{m}
$$

After nine steps:

$$
P=27\ \mathrm{m}
$$

After ten steps:

$$
P=30\ \mathrm{m}
$$

The target ignites at 300 seconds.

### 22.1 Independent directed edges

Every target owns eight independent incoming progress values.

For each eligible burning source j:

$$
P_{j,i}^{(k+1)}=
\min(D_{j,i},P_{j,i}^{(k)}+R_{j,i}^{(k)}dt)
$$

The target ignites if any single incoming path completes:

$$
\exists j:
P_{j,i}^{(k+1)}+10^{-9}\ge D_{j,i}
$$

Different edge distances are not added together.

Two opposing paths that have each travelled 15 metres
do not complete a 30-metre path.

### 22.2 Paused diagonal progress

If an initially eligible diagonal becomes temporarily
ineligible:

$$
P^{(k+1)}=P^{(k)}
$$

Its progress is retained.

When wind becomes eligible again, accumulation resumes.

### 22.3 Changing weather example

For the first 30-second step, R = 0.1 m/s.

For the second step, R = 0.1 exp(0.75) m/s.

$$
P_2=3+3e^{0.75}
$$

$$
P_2\approx9.351\ \mathrm{m}
$$

This behaviour is covered by the controlled
environmental runner tests.

Implementation: src/EnvironmentalRunner.cpp.

## 23. Timestep quantization

For a constant eligible rate and initial zero progress:

$$
n=\left\lceil\frac{D}{R\,dt}\right\rceil
$$

The recorded arrival time is approximately:

$$
t_{\mathrm{arrival}}=n\,dt
$$

The small numerical ignition tolerance can affect
values extremely close to exact boundaries.

For 30 metres and a 10-second timestep:

| Condition | Rate (m/s) | Quantized arrival |
|---|---:|---:|
| Assisting 5 m/s wind | 0.21170 | 150 s |
| Calm | 0.10000 | 300 s |
| Opposing 5 m/s wind | 0.04724 | 640 s |

For an isolated constant-rate edge, rounding up to the
step boundary adds less than one timestep of idealized
quantization delay, apart from numerical tolerance.

Across multiple edges, these delays can accumulate.

Changing weather and eligibility can create additional
discretization differences.

Newly ignited cells do not use the remaining fraction
of a timestep to ignite other cells.

Timestep sensitivity testing is still required.

## 24. Physical clock

With fixed timestep duration:

$$
t_{\mathrm{elapsed}}=k\,dt
$$

Absolute historical simulation time:

$$
t_{\mathrm{UTC}}=
t_{\mathrm{reference}}+t_{\mathrm{elapsed}}
$$

The future geographical environmental driver will use this
relationship to request time-varying weather snapshots.

The existing synthetic runner accepts a weather provider
rather than managing historical timestamps directly.

## 25. Numerical correctness and floating-point arithmetic

### 25.1 Absolute error

$$
e_{\mathrm{abs}}=|x_{\mathrm{actual}}-x_{\mathrm{reference}}|
$$

### 25.2 Maximum absolute error

$$
e_{\max}=\max_i|x_i-y_i|
$$

Experiment 005 acceptance tolerance:

$$
e_{\max}\le10^{-9}
$$

Observed maximum Python-C++ discrepancy:

$$
e_{\max}\approx5.2580\times10^{-13}
$$

A total of 19782 numerical comparisons across Debug
and Release builds produced zero tolerance violations.

### 25.3 Coordinate round-trip error

For original projected coordinates X,Y and transformed
round-trip coordinates X',Y':

$$
e_{\mathrm{roundtrip}}
=\sqrt{(X'-X)^2+(Y'-Y)^2}
$$

Observed maximum:

$$
e_{\mathrm{roundtrip}}\approx2.8421\times10^{-9}\ \mathrm{m}
$$

This measures coordinate transformation consistency,
not the accuracy of the underlying terrain data.

### 25.4 Interpolation normalization error

$$
e_w=\left|\sum_iw_i-1\right|
$$

Observed maximum:

$$
e_w\approx1.1102\times10^{-16}
$$

### 25.5 Float32 and Float64

Float32 occupies four bytes.
Float64 occupies eight bytes.

Weather mapping fractions and rotation components use
Float32 storage, while interpolation uses Float64 arithmetic.

The propagation progress array uses Float64.

Floating-point arithmetic cannot represent every real
number exactly.

Numerical tolerances are therefore required for independently
evaluated continuous quantities.

## 26. Descriptive statistics

### 26.1 Arithmetic mean

$$
\bar x=\frac{1}{N}\sum_{i=1}^{N}x_i
$$

### 26.2 Population standard deviation

$$
\sigma=\sqrt{
\frac{1}{N}\sum_{i=1}^{N}(x_i-\bar x)^2
}
$$

NumPy's default standard deviation uses this population
definition.

### 26.3 Mean vector

Wind components may be averaged independently:

$$
\bar u=\frac{1}{N}\sum_i u_i
$$

$$
\bar v=\frac{1}{N}\sum_i v_i
$$

Resultant mean-vector magnitude:

$$
W_{\mathrm{resultant}}=
\sqrt{\bar u^2+\bar v^2}
$$

This differs from mean wind speed:

$$
\bar W=\frac{1}{N}\sum_i\sqrt{u_i^2+v_i^2}
$$

For the historical ignition cells at the reference hour:

- Mean projected east component: 5.06676 m/s.
- Mean projected north component: -0.51650 m/s.
- Resultant mean-vector magnitude: approximately 5.09 m/s.
- Arithmetic mean wind speed: approximately 5.10 m/s.

The mean vector points approximately 95.82 degrees
clockwise from grid north.

## 27. Geographical fire-growth accounting

For nonnegative arrival timesteps:

$$
N_{\mathrm{reached}}(k)
=\sum_i\mathbf{1}(0\le A_i\le k)
$$

The indicator function equals one when its condition
is true and zero otherwise.

Newly reached cells at step k:

$$
N_{\mathrm{new}}(k)
=\sum_i\mathbf{1}(A_i=k)
$$

Cumulative reached cells:

$$
N_{\mathrm{reached}}(k)
=\sum_{j=0}^{k}N_{\mathrm{new}}(j)
$$

Area:

$$
A(k)=N_{\mathrm{reached}}(k)A_{\mathrm{cell}}
$$

Implementation: scripts/visualize_simulation.py.

The arrival raster allows reconstruction of cumulative
reached-cell snapshots without storing all original
fire-state grids.

This reconstruction describes cumulative reach, not
necessarily the currently active burning perimeter.

## 28. HPC memory mathematics

### 28.1 General array storage

$$
M=N_{\mathrm{elements}}b
$$

where b is the bytes per element.

### 28.2 Expanded weather storage

For 384 hours, four original Float32 variables and
9288592 rectangular simulation cells:

$$
M=384(4)(9288592)(4)
$$

This is approximately 57.07 decimal GB.

### 28.3 Compact weather mapping

Each mapped cell stores:

- UInt32 simulation index: 4 bytes.
- UInt8 northwestern weather index: 1 byte.
- Two Float32 fractions: 8 bytes.
- Two Float32 rotation components: 8 bytes.

Total:

$$
M_{\mathrm{cell}}=21\ \mathrm{bytes}
$$

For the valid domain:

$$
M_{\mathrm{mapping}}=4775972(21)
$$

$$
M_{\mathrm{mapping}}=100295412\ \mathrm{bytes}
$$

The actual compressed mapping archive occupies
54779954 bytes.

Compression reduction:

$$
100\left(1-
\frac{54779954}{100295412}\right)
\approx45.38\%
$$

The complete portable weather binary is 100888344 bytes.

### 28.4 Portable binary size

For H hours, J native weather nodes and C mapped cells:

$$
M_{\mathrm{binary}}
=36+8H+32HJ+21C
$$

For H = 384, J = 48 and C = 4775972:

$$
M_{\mathrm{binary}}=100888344
$$

The header contains an eight-byte signature and seven
four-byte unsigned integers.

### 28.5 Native weather snapshot

The four temporally interpolated Float64 fields require:

$$
M_{\mathrm{snapshot}}=4(48)(8)=1536\ \mathrm{bytes}
$$

Container overhead is additional.

### 28.6 Physical propagation storage

Eight Float64 progress values per rectangular cell:

$$
M_{\mathrm{progress}}=9288592(8)(8)
$$

$$
M_{\mathrm{progress}}=594469888\ \mathrm{bytes}
$$

Approximately 594.47 decimal MB.

Environmental arrays, temporary candidates, weather data
and fire-state storage are additional.

### 28.7 Fire-state storage

Two one-byte cell-state buffers plus one four-byte
arrival-time array:

$$
M_{\mathrm{fire}}=N(2+4)
$$

$$
M_{\mathrm{fire}}=55731552\ \mathrm{bytes}
$$

These calculations exclude container and allocator overhead.

### 28.8 Decimal and binary storage units

$$
1\ \mathrm{MB}=10^6\ \mathrm{bytes}
$$

$$
1\ \mathrm{MiB}=2^{20}\ \mathrm{bytes}
$$

Storage reports must distinguish these units.

## 29. Computational complexity

Let N be rectangular simulation cells, K timesteps,
and q the bounded neighbourhood size.

For the original full-grid cellular automaton:

$$
T(N,K)=O(KNq)
$$

Because q is at most four in the baseline:

$$
T(N,K)=O(KN)
$$

The environmental runner considers at most eight
neighbour directions and scans the complete grid.

Candidate edge evaluation depends on the current
fire-front population.

The current weather sample-by-cell interface performs
a binary search over mapped cells:

$$
O(\log C)
$$

where C is the mapped-cell count.

Direct mapped-position queries avoid that search.

Future runtime optimizations must preserve correctness.

## 30. Performance measurement

Elapsed runtime:

$$
T=t_{\mathrm{end}}-t_{\mathrm{start}}
$$

Observed runtime ratio:

$$
Q=\frac{T_1}{T_2}
$$

Weather binary loading and validation measurements:

- Debug: 0.261711 seconds.
- Release: 0.0726115 seconds.

$$
Q\approx3.60
$$

These were sequential single-run measurements.
They do not establish parallel speedup.

## 31. Future HPC mathematics - not yet implemented

The following concepts are reserved for the upcoming
parallel implementation.

### 31.1 Parallel speedup

$$
S_p=\frac{T_1}{T_p}
$$

### 31.2 Parallel efficiency

$$
E_p=\frac{S_p}{p}
$$

Percentage efficiency:

$$
E_{p,\%}=100E_p
$$

### 31.3 Amdahl's law

For parallelizable fraction f:

$$
S_p=\frac{1}{(1-f)+f/p}
$$

These formulas will be used with actual measurements
after OpenMP and MPI implementation.

No measured parallel speedup is currently claimed.

### 31.4 Domain decomposition

The future MPI model will partition the simulation grid
among ranks.

Neighbour-dependent updates require exchanging relevant
boundary or halo information.

The exact decomposition and communication strategy
must be documented after implementation.

## 32. Future predictive validation - not yet implemented

Potential validation metrics include:

$$
\mathrm{MAE}=
\frac{1}{N}\sum_i|t_i^{\mathrm{pred}}-t_i^{\mathrm{obs}}|
$$

$$
\mathrm{RMSE}=
\sqrt{
\frac{1}{N}
\sum_i(t_i^{\mathrm{pred}}-t_i^{\mathrm{obs}})^2
}
$$

For defensible predicted and observed spatial sets:

$$
\mathrm{IoU}=\frac{|P\cap O|}{|P\cup O|}
$$

The precise validation strategy must account for
the limitations of active-fire satellite observations.

No historical predictive accuracy, IoU, MAE or RMSE
has yet been established.

## 33. Future critical asset exposure

A possible arrival-based asset exposure definition is:

$$
t_{\mathrm{asset}}=\min_{i\in B}t_i
$$

where B is a defensibly mapped asset footprint or
exposure region.

Only valid reached-cell arrivals are considered.

A future response margin could be expressed as:

$$
t_{\mathrm{margin}}=
t_{\mathrm{asset}}-t_{\mathrm{current}}
-t_{\mathrm{response}}
$$

These are prospective concepts, not implemented
or operationally validated decision rules.

Actual emergency decisions remain the responsibility
of authorized personnel.

## 34. Implementation traceability

| Concept | Main implementation |
|---|---|
| Row-major grid indexing | src/Grid.cpp |
| Synchronous fire-state updates | src/FireState.cpp |
| Four-neighbour propagation | src/SpreadModel.cpp |
| Baseline execution | src/SequentialRunner.cpp |
| Historical ignition initialization | src/HistoricalIgnition.cpp |
| FIRMS raster mapping | scripts/map_firms_observations.py |
| Historical ignition selection | scripts/select_firms_ignitions.py |
| Reached-area reconstruction | scripts/visualize_simulation.py |
| Weather preprocessing | scripts/preprocess_era5.py |
| Spatial and temporal interpolation | scripts/weather_interpolation.py |
| Projected wind rotation | scripts/build_weather_mapping.py |
| Portable numerical representation | scripts/export_weather_binary.py |
| C++ local weather calculation | src/WeatherData.cpp |
| Directional rate calculations | src/EnvironmentalSpread.cpp |
| Directed-edge travel accumulation | src/EnvironmentalRunner.cpp |

## 35. Verified mathematical correctness results

- Python weather preprocessing: 8 controlled checks.
- Python interpolation: 31 controlled checks.
- C++ weather interface: 35 controlled checks.
- Environmental rate model: 40 controlled checks.
- Environmental runner: 34 controlled checks.
- Experiment 007 regression: 44 of 44 CTest suite executions.

Controlled correctness tests demonstrate agreement
with explicitly defined computational rules.

They do not establish independent physical predictive accuracy.

## 36. Scientific foundations and limitations

Relevant research and technical documentation include:

- Rothermel, R. C. (1972). A Mathematical Model for
  Predicting Fire Spread in Wildland Fuels.
  USDA Forest Service Research Paper INT-115.
- Andrews, P. L. (2018). The Rothermel Surface Fire
  Spread Model and Associated Developments:
  A Comprehensive Explanation.
  USDA Forest Service RMRS-GTR-371.
- GDAL raster data model and geotransform documentation.
- ECMWF / Copernicus ERA5 hourly single-level reanalysis.
- NASA FIRMS active-fire product documentation.
- ESA WorldCover land-cover product documentation.
- SRTM elevation product documentation.

The complete Rothermel model is not implemented.

The current model uses experimental exponential factors
and simplified land-cover fuel classes.

Atmospheric humidity is not measured fuel moisture.
ERA5 10-metre wind is not measured midflame wind.
Local mountain wind dynamics are unresolved.
Burn duration and fuel consumption are not represented
by the current persistent-burning model.
Parameters and physical arrival estimates remain uncalibrated.

## 37. Documentation maintenance

Update this document whenever the project introduces:

- New mathematical equations.
- New numerical methods.
- New propagation assumptions.
- New physical parameters.
- OpenMP or MPI performance measurements.
- Predictive validation metrics.
- Critical asset exposure calculations.

Record actual implementation locations, units,
worked examples, measured results and limitations.

Do not label planned mathematical concepts as
completed functionality.
