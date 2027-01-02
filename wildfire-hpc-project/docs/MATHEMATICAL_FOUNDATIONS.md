# Mathematical Foundations of Wildfire Prediction Using HPC

**Study area:** Nainital district, Uttarakhand, India
**Version:** 2.0
**Development coverage:** Foundation through Experiment 011 (Sequential, OpenMP, MPI and CUDA)
**Date:** 30 December 2026

---

> **Reading note:** Parts I–III retain their historical experimental context. The final CUDA and cross-backend mathematics are in Part IV (sections 69–81); earlier future-work statements about HPC are superseded by the completed experiments, not by claims of physical forecasting accuracy.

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


---

# Part II - Full geographical environmental simulation

Experiment 008, 27 December 2026.

This supplement extends the mathematical foundations established
in Sections 1-37 with full-grid numerical examples, geographical
output mathematics, sensitivity analysis and measured computational
performance.

All physical propagation results remain experimental and uncalibrated.

## 38. Full geographical grid and indexing

The Nainital simulation uses:

- Rows R = 2456.
- Columns C = 3782.
- Total rectangular cells N = R * C.

$$
N = RC = 2456 \times 3782 = 9288592
$$

The row-major index is:

$$
i = rC+c
$$

The inverse mapping is:

$$
r = \lfloor i/C \rfloor
$$

$$
c = i \bmod C
$$

For row 100 and column 200:

$$
i = 100(3782)+200=378400
$$

All aligned raster arrays must associate this index with the
same geographical location.

Each target cell owns eight directed incoming-edge progress slots.

For direction index k:

$$
p(i,k)=8i+k,\qquad 0\leq k<8
$$

The total number of progress slots is:

$$
8N=74308736
$$

Implementation:

- Grid.cpp
- GeoInitialization.cpp
- EnvironmentalRunner.cpp

## 39. Signed elevation representation

A signed 16-bit integer occupies two bytes.

For a signed integer with b bits, its representable range is:

$$
-2^{b-1}\leq x\leq 2^{b-1}-1
$$

For b = 16:

$$
-32768\leq x\leq32767
$$

The actual Nainital DEM uses Int16 values with -9999
representing missing elevation.

The full elevation payload is:

$$
M_{\mathrm{DEM}}=2N=18577184\ \mathrm{bytes}
$$

Observed burnable elevation range:

- Minimum: 210 m.
- Maximum: 2632 m.
- Missing burnable elevations: zero.
- Missing valid-domain elevations: zero.

A zero or negative elevation is not automatically missing.
Missingness is determined by the raster NoData metadata.

NoData values must not participate in physical terrain gradients.

Implementation:

- GeoRaster.hpp
- GeoRaster.cpp
- GeoInitialization.cpp

## 40. Physical geographical geometry

The north-up geographical grid uses EPSG:32644.

Horizontal pixel dimension:

$$
d_x=28.84150982418994\ \mathrm{m}
$$

Vertical pixel dimension:

$$
d_y=28.84301967413907\ \mathrm{m}
$$

For a neighbouring offset (dr,dc):

$$
d=\sqrt{(dc\,d_x)^2+(dr\,d_y)^2}
$$

The diagonal distance is approximately:

$$
d_{\mathrm{diag}}=40.789122\ \mathrm{m}
$$

Projected pixel area is the absolute determinant of the
linear part of the affine transformation:

$$
A_{\mathrm{cell}}=|ae-bd|
$$

For the current unrotated raster:

$$
A_{\mathrm{cell}}=d_xd_y
=831.8762352909858\ \mathrm{m}^2
$$

This is projected planar area, not terrain surface area.

The cell-centre coordinate transformation is:

$$
x=x_0+a(c+0.5)+b(r+0.5)
$$

$$
y=y_0+d(c+0.5)+e(r+0.5)
$$

Here a,b,d,e are affine coefficients.

The environmental initializer accepts north-up projected
grids with metre linear units. Rotated and non-metric grids
are rejected by the current integration implementation.

Implementation:

- GeoInitialization.cpp
- EnvironmentalSpread.cpp
- visualize_environmental_simulation.py

## 41. Geographical classification and conservation

Let B, Q and X denote the sets of burnable, non-burnable
and excluded cells.

These categories form a disjoint partition:

$$
G=B\cup Q\cup X
$$

$$
N=|B|+|Q|+|X|
$$

Observed populations:

- Burnable: 4703126.
- Non-burnable: 72846.
- Excluded: 4512620.

Therefore:

$$
9288592=4703126+72846+4512620
$$

The valid geographical domain is:

$$
V=B\cup Q
$$

$$
|V|=4775972
$$

Let U(k) and F(k) denote the unburned and reached/burning
populations after computational update k.

For the persistent-burning model:

$$
U(k)+F(k)=|B|
$$

After historical ignition initialization:

$$
4702969+157=4703126
$$

After the 30-second-timestep experiment:

$$
4676246+26880=4703126
$$

For newly ignited population I(k):

$$
F(k+1)=F(k)+I(k+1)
$$

$$
U(k+1)=U(k)-I(k+1)
$$

This conservation relationship is checked by the historical
environmental driver.

Excluded environmental cells receive neutral elevation and
fuel values. Non-burnable cells retain their fuel code and
valid elevation; missing non-burnable elevation is neutralized.

These are implementation conventions, not physical terrain
measurements.

## 42. Physical historical time integration

Historical experiment:

- Start: 26 April 2024, 14:30 IST.
- End: 26 April 2024, 15:00 IST.
- Start Unix timestamp: 1714122000.
- End Unix timestamp: 1714123800.

Physical duration:

$$
D=t_{\mathrm{end}}-t_{\mathrm{start}}=1800\ \mathrm{s}
$$

For a fixed computational timestep:

$$
K=D/\Delta t
$$

The requested duration must be divisible by the timestep.

| Timestep | Updates |
|---:|---:|
| 30 s | 60 |
| 15 s | 120 |
| 10 s | 180 |

For update k, using one-based indexing, the weather snapshot
is sampled at the beginning of the interval:

$$
t_k=t_{\mathrm{start}}+(k-1)\Delta t
$$

The completed physical elapsed time is:

$$
\tau_k=k\Delta t
$$

For update 60 at a 30-second timestep:

$$
t_{60}=1714122000+59(30)=1714123770
$$

$$
\tau_{60}=1800\ \mathrm{s}
$$

The first equation identifies the weather evaluation time.
The second identifies the completed simulation time.

The current scheme samples time-varying environmental
conditions at the interval beginning. For a fixed eligible
edge with continuous rate R(t), exact accumulated travel
would be the time integral of R.

The implemented increment approximates that integral by:

$$
\Delta s_k=R(t_k)\Delta t
$$

This is a left-endpoint approximation, subject to the
existing eligibility, clamping and synchronous ignition rules.

It does not establish a convergence order for the complete
nonlinear propagation system.

Implementation:

- WeatherData.cpp
- EnvironmentalRunner.cpp
- environmental_sim_main.cpp

## 43. Full-domain historical weather validation

The existing spatial and temporal interpolation equations
are documented in Sections 14-17.

Experiment 008 reuses these algorithms without replacing
their mathematical implementation.

The native weather grid contains:

$$
6\times8=48
$$

spatial weather nodes.

Four original weather variables are available across
384 hourly timestamps:

$$
48\times4\times384=73728
$$

original scalar weather values.

The 30-second validation interval includes both endpoints:

$$
K_{\mathrm{snapshots}}=1800/30+1=61
$$

The total number of local weather samples is:

$$
4775972\times61=291334292
$$

Each sample contains nine numerical quantities:

$$
291334292\times9=2622008628
$$

field finiteness checks.

Observed results:

- Nonfinite values: zero.
- Relative humidity outside 0-100 percent: zero.
- Wind rotation magnitude tolerance failures: zero.
- Minimum RH: 14.249705758 percent.
- Maximum RH: 23.756936520 percent.
- Minimum wind speed: 3.335975727 m/s.
- Maximum wind speed: 6.182916164 m/s.
- Minimum temperature: 29.962125427 degrees Celsius.
- Maximum temperature: 39.402630007 degrees Celsius.

An orthogonal wind rotation preserves vector magnitude
in exact arithmetic:

$$
u_g^2+v_g^2=u^2+v^2
$$

The measured maximum magnitude discrepancy was
0.000000184 m/s.

The validation allowed the following tolerance because
the rotation coefficients are stored in Float32:

$$
\epsilon=2\times10^{-6}\max(1,\|\mathbf{w}\|)
$$

The complete domain validation tests numerical admissibility
and mapping membership. It is not an independent verification
of atmospheric observations at every fine-resolution cell.

The existing Python-C++ reference validation was also
repeated:

- Reference records: 1099.
- Numerical comparisons: 9891.
- Mismatches: zero.
- Maximum discrepancy: 5.258016244625e-13.

## 44. Physical arrival-time raster

The existing arrival array stores signed Int32
computational arrival timesteps.

The sentinel definitions are:

| Value | Meaning |
|---:|---|
| -4 | Unknown arrival |
| -3 | Unreached |
| -2 | Non-burnable |
| -1 | Excluded |
| 0 | Initial historical ignition |
| Positive | First arrival update |

Physical arrival conversion is piecewise:

$$
T(a)=
\begin{cases}
a,&a<0\\
a\Delta t,&a\geq0
\end{cases}
$$

Negative values are categorical codes, not elapsed seconds.

For example, at a 30-second timestep:

- Arrival 17 becomes 510 seconds.
- Arrival 0 remains 0.
- Excluded sentinel -1 remains -1.
- Non-burnable sentinel -2 remains -2.

The positive arrival example corresponds to 14:38:30 IST.

The physical raster uses Float64 storage and contains
experimental calibration metadata.

The original arrival-step raster remains available.

Implementation:

- FireState.cpp
- EnvironmentalRunner.cpp
- GeoOutput.cpp

## 45. Reconstructing geographical extent from arrival records

For simulation time t, the cumulative reached-cell set is:

$$
F(t)=\{i:0\leq T_i\leq t\}
$$

Using an indicator function:

$$
N(t)=\sum_{i=0}^{N-1}
\mathbf{1}_{0\leq T_i\leq t}
$$

For the persistent-burning model:

$$
t_1\leq t_2\Rightarrow F(t_1)\subseteq F(t_2)
$$

This property applies within one simulation run.
It does not require different timestep configurations
to produce nested reached-cell sets.

The original 30-second simulation checkpoints are:

| Elapsed minutes | Reached cells |
|---:|---:|
| 0 | 157 |
| 5 | 1702 |
| 10 | 5277 |
| 15 | 9893 |
| 20 | 15055 |
| 25 | 20636 |
| 30 | 26880 |

For an interval ending at time t:

$$
I(t)=N(t)-N(t-\Delta t)
$$

At initialization, the 157 seed cells are recorded separately
from propagation-generated ignitions.

The original archived growth CSV counts the initial seeds
as an initial increment. The corrected CSV distinguishes
initial seeds from newly reached cells.

## 46. Projected reached-cell area

Projected geographical extent is calculated from
the reached population:

$$
A(t)=N(t)A_{\mathrm{cell}}
$$

In square kilometres:

$$
A_{\mathrm{km^2}}(t)=
\frac{N(t)A_{\mathrm{cell}}}{10^6}
$$

For the final 30-second-timestep result:

$$
A=
\frac{26880(831.8762352909858)}{10^6}
$$

$$
A=22.3608332046217\ \mathrm{km}^2
$$

Final sensitivity results:

| Timestep | Cells | Projected area in km2 |
|---:|---:|---:|
| 30 s | 26880 | 22.360833 |
| 15 s | 28744 | 23.911451 |
| 10 s | 29449 | 24.497923 |

These values represent modelled reached-cell area.
They do not measure actual fire consumption, observed
burn severity or burned terrain surface area.

## 47. Scientific raster visualization

Categorical visualization associates each discrete state
with a fixed display colour.

Continuous arrival-time visualization uses a normalized
physical arrival value:

$$
z=\frac{T-T_{\min}}{T_{\max}-T_{\min}}
$$

For the historical 30-minute experiment:

$$
z=T/1800
$$

Examples:

- 0 seconds: normalized value 0.
- 900 seconds: normalized value 0.5.
- 1800 seconds: normalized value 1.

Negative arrival sentinels are masked before
applying the arrival-time colour scale.

The colour indicates elapsed arrival time, not temperature
or fire intensity.

The terrain background uses elevation values independently.

A display transform does not modify the original numerical
raster or increase its underlying geographical resolution.

Implementation:

- visualize_environmental_simulation.py

## 48. Local geographical window selection

The visualization script evaluates overlapping
256 by 256 cell windows with a stride of 128 cells.

For a candidate window W:

$$
C(W)=\sum_{i\in W}\mathbf{1}_{T_i\geq0}
$$

The selected visualization window maximizes the count among
the evaluated candidate windows:

$$
W^*=\operatorname*{arg\,max}_{W}C(W)
$$

Actual selected bounds, using half-open array indices:

- Rows: [640,896).
- Columns: [1664,1920).

Total cells:

$$
256^2=65536
$$

Reached cells after 30 minutes:

$$
C(W^*)=3882
$$

Window projected area:

$$
65536A_{\mathrm{cell}}/10^6
\approx54.52\ \mathrm{km}^2
$$

The selected window's reached-cell area is approximately
3.23 square kilometres.

This is a high-density visualization window, not a
scientifically established hazard ranking.

## 49. Timestep discretization and sensitivity

For one edge of length d and a constant eligible spread rate R:

$$
T_{\mathrm{exact}}=d/R
$$

Ignoring floating-point tolerance, the boundary-quantized
arrival is:

$$
T_{\mathrm{discrete}}=
\left\lceil\frac{T_{\mathrm{exact}}}{\Delta t}\right\rceil
\Delta t
$$

The single-edge discretization delay satisfies:

$$
0\leq T_{\mathrm{discrete}}-T_{\mathrm{exact}}<\Delta t
$$

For an exact travel time of 63 seconds:

| Timestep | Discrete arrival | Delay |
|---:|---:|---:|
| 30 s | 90 s | 27 s |
| 15 s | 75 s | 12 s |
| 10 s | 70 s | 7 s |

This simplified bound does not bound the total error of a
multi-edge, time-varying environmental simulation.

Relative population change from run A to run B is:

$$
\delta_N=
100\frac{N_B-N_A}{N_A}
$$

Observed changes:

- 30 s to 15 s: approximately +6.93 percent.
- 15 s to 10 s: approximately +2.45 percent.
- 30 s to 10 s: approximately +9.56 percent.

The decreasing aggregate difference is encouraging but does
not establish formal numerical convergence.

## 50. Spatial agreement between numerical solutions

For reached-cell sets A and B:

$$
I=|A\cap B|
$$

$$
U=|A\cup B|=|A|+|B|-I
$$

Jaccard similarity, also called intersection over union:

$$
J(A,B)=\frac{I}{U}
$$

For the 15-second and 10-second simulations:

$$
I=28737
$$

$$
U=28744+29449-28737=29456
$$

$$
J=28737/29456=0.975590712
$$

The spatial agreement is approximately 97.559 percent.

The asymmetric differences are:

$$
|A\setminus B|=7
$$

$$
|B\setminus A|=712
$$

The symmetric difference is:

$$
|A\triangle B|=7+712=719
$$

Observed pairwise results:

| Comparison | Intersection | Union | IoU |
|---|---:|---:|---:|
| 30 vs 15 | 26880 | 28744 | 0.935151684 |
| 30 vs 10 | 26880 | 29449 | 0.912764440 |
| 15 vs 10 | 28737 | 29456 | 0.975590712 |

The 30-second reached set is contained in both finer sets
at the final simulation time.

The 15-second reached set is not strictly contained in
the 10-second reached set.

Implementation:

- analyze_timestep_sensitivity.py

## 51. Arrival-time discrepancy statistics

Let C be the common reached-cell set after excluding
the identical time-zero ignition cells.

For each i in C:

$$
e_i=T_i^A-T_i^B
$$

The mean absolute discrepancy is:

$$
MAE=\frac{1}{n}\sum_{i=1}^{n}|e_i|
$$

The root mean squared discrepancy is:

$$
RMSE=\sqrt{\frac{1}{n}\sum_{i=1}^{n}e_i^2}
$$

The maximum absolute discrepancy is:

$$
E_{\max}=\max_i|e_i|
$$

The mean signed discrepancy is:

$$
ME=\frac{1}{n}\sum_{i=1}^{n}e_i
$$

A positive ME indicates that run A generally reaches
common cells later than run B.

For the 15-second versus 10-second comparison:

$$
n=28737-157=28580
$$

Observed values:

- MAE: 20.963086 s.
- RMSE: 26.788656 s.
- Maximum absolute discrepancy: 105 s.
- Mean signed discrepancy: 19.829076 s.

Complete results:

| Pair | MAE (s) | RMSE (s) | Maximum (s) | Signed mean (s) |
|---|---:|---:|---:|---:|
| 30 vs 15 | 56.835872 | 68.106133 | 255 | 56.823523 |
| 30 vs 10 | 75.717547 | 88.891311 | 310 | 75.706320 |
| 15 vs 10 | 20.963086 | 26.788656 | 105 | 19.829076 |

These discrepancies compare numerical solutions, not
predictions against observed historical arrival times.

Cells reached only by one run are accounted for separately
through spatial agreement metrics.

Histogram bins count discrepancy values falling within
specified numerical intervals.

For bin j:

$$
H_j=\sum_i\mathbf{1}_{b_j\leq e_i<b_{j+1}}
$$

The final histogram interval includes its right endpoint
under NumPy histogram conventions.

## 52. Full-grid memory and storage mathematics

Observed EnvironmentalCell size:

$$
S_{\mathrm{environment}}=16\ \mathrm{bytes}
$$

Environmental vector payload:

$$
M_{\mathrm{environment}}=16N=148617472\ \mathrm{bytes}
$$

Eight Float64 progress values per rectangular cell:

$$
M_{\mathrm{progress}}=8N(8)=594469888\ \mathrm{bytes}
$$

Two one-byte state buffers and one Int32 arrival array:

$$
M_{\mathrm{state}}=N(1+1+4)=55731552\ \mathrm{bytes}
$$

Combined numerical payload of these three components:

$$
M_{\mathrm{core}}=16N+64N+6N
$$

$$
M_{\mathrm{core}}=86(9288592)=798818912\ \mathrm{bytes}
$$

This excludes input rasters, weather arrays, temporary
buffers, allocator overhead and external libraries.

Expanded weather storage for all 61 validation timestamps
would require nine Float64 values per valid cell:

$$
M_{\mathrm{expanded}}=4775972(61)(9)(8)
$$

$$
M_{\mathrm{expanded}}=20976069024\ \mathrm{bytes}
$$

Approximately 19.54 GiB.

One native four-field weather snapshot has a numerical
payload of:

$$
48(4)(8)=1536\ \mathrm{bytes}
$$

The complete weather binary occupies 100888344 bytes.

On-demand interpolation avoids materializing the entire
fine-resolution weather cube.

The environment vector is transferred using C++ move
semantics to avoid an unnecessary deep copy of its storage.

The four output raster payloads require:

$$
M_{\mathrm{output}}=N(1+4+8+1)
$$

$$
M_{\mathrm{output}}=130040288\ \mathrm{bytes}
$$

For exact compressed file sizes S_j, the payload-to-file
compression ratio is:

$$
CR=\frac{M_{\mathrm{output}}}{\sum_j S_j}
$$

This is a numerical-payload-to-file-size ratio, not a
codec-only compression measurement.

Binary storage unit conversions:

$$
1\ \mathrm{MiB}=2^{20}\ \mathrm{bytes}
$$

$$
1\ \mathrm{GiB}=2^{30}\ \mathrm{bytes}
$$

Maximum resident set size and macOS peak memory footprint
are different process memory measurements.

Both are preserved independently in the benchmark records.

## 53. Measured computational performance

Weather sample throughput is:

$$
Q=\frac{N_{\mathrm{samples}}}{T_{\mathrm{sampling}}}
$$

For the full-domain validation:

$$
Q=\frac{291334292}{5.745520417}
$$

Approximately 50.71 million samples per second.

This includes the validator's numerical checking workload.

For a propagation run:

$$
T_{\mathrm{avg}}=\frac{T_{\mathrm{propagation}}}{K}
$$

Observed results:

| Timestep | Updates | Runtime (s) | Mean ms/update |
|---:|---:|---:|---:|
| 30 s | 60 | 7.948324 | 132.472 |
| 15 s | 120 | 15.968093 | 133.067 |
| 10 s | 180 | 24.098947 | 133.883 |

Relative computational cost is:

$$
C_{B/A}=\frac{T_B}{T_A}
$$

For the 10-second versus 30-second run:

$$
C_{10/30}=\frac{24.098947}{7.948324}
\approx3.032
$$

For the existing full-grid traversal and bounded number of
directions per target, the computational complexity is:

$$
O(NK)
$$

For fixed physical duration D:

$$
O\left(\frac{ND}{\Delta t}\right)
$$

The measured runtime increases approximately in proportion
to the update count.

The physical-time-to-computation ratio is:

$$
F=\frac{D}{T_{\mathrm{propagation}}}
$$

For the original run without geographical export:

$$
F=\frac{1800}{7.944268}\approx226.58
$$

This is not parallel speedup.

The measured complete process runtime was 8.82 seconds.
The propagation-only runtime excludes setup, final audit
and geographical output.

The export-enabled 30-second run required 0.686465 seconds
for geographical output.

All reported performance observations are individual
development executions, not repeated comparative HPC
benchmark distributions.

## 54. Future formal HPC benchmarking mathematics

The following metrics extend the earlier future-HPC
discussion. They are proposed for subsequent controlled
OpenMP and MPI experiments, not completed Experiment 008
parallel results.

For n repeated runtime measurements:

$$
\bar{T}=\frac{1}{n}\sum_{i=1}^{n}T_i
$$

Sample standard deviation:

$$
s=\sqrt{\frac{\sum_i(T_i-\bar{T})^2}{n-1}}
$$

Coefficient of variation:

$$
CV=100s/\bar{T}
$$

Parallel speedup:

$$
S_p=T_1/T_p
$$

Parallel efficiency:

$$
E_p=100S_p/p
$$

Runtime reduction:

$$
R_p=100\left(1-\frac{T_p}{T_1}\right)
$$

Illustrative example, not an observed parallel result:

- Sequential propagation time: 7.944268 seconds.
- Hypothetical four-thread runtime: 2.5 seconds.

$$
S_4=7.944268/2.5\approx3.178
$$

$$
E_4=100(3.178)/4\approx79.44\%
$$

Strong scaling holds the total problem size fixed while
increasing processing elements.

Weak scaling increases the total problem size approximately
in proportion to the processing elements, preserving
approximately constant work per processing element.

For ideal weak scaling relative to a one-element reference:

$$
E_{\mathrm{weak}}=
100\frac{T_1(N_1)}{T_p(pN_1)}
$$

The sequential and parallel runs must use consistent
physical parameters, inputs, numerical correctness criteria,
timing boundaries and documented hardware conditions.

A provisional benchmark protocol is ten measured repetitions
per configuration following warm-up runs, with median,
mean, sample standard deviation and runtime range reported.

Formal benchmarking, independent predictive validation,
scientific calibration and operational decision support
remain future development milestones.

See:

- [Experiment 008](experiments/008_geographical_environmental_simulation.md)
- [Performance and Benchmarks](BENCHMARKS.md)
- [Validation](VALIDATION.md)

### Experiment 008 checkpoint clarifications

The O(NK) discussion describes the full-grid traversal with bounded neighbour count, not a strict worst-case bound for every operation. With M mapped cells and q_k candidate weather lookups at update k, binary-search mapping can contribute O(sum_k q_k log M) additional work. If each candidate performs a bounded number of local weather calculations, an indicative total bound is O(NK + sum_k q_k log M), excluding setup, I/O and external library costs. For this fixed dataset the observed update cost was nearly constant.

Exact compressed raster sizes and numerical-payload-to-file-size ratios are available in [raster storage records](benchmarks/experiment_008_raster_storage.csv). For example, a raster with N cells and S bytes per cell has raw payload NS; dividing by its measured complete GeoTIFF file size gives the payload-to-file-size ratio, including file metadata and tiling overhead. The ratio is not a measurement of LZW codec performance in isolation.

The historical model's 15-second setting is provisional. Neither the observed IoU nor arrival-time discrepancies establish accuracy against independently observed fire spread.

## 55. OpenMP row decomposition

For R rows, C columns and P processing elements:

    N = R*C

    q = floor(R/P)

    r = R mod P

The first r balanced partitions contain q+1 rows.
The remaining partitions contain q rows.

    start(p) = p*q + min(p,r)

Example:

    R = 2456
    C = 3782
    P = 8

    q = 307
    r = 0

    cells_per_partition = 307*3782
                        = 1,161,074

This is an illustrative balanced contiguous partition.
Actual static scheduling is managed by the OpenMP runtime.

## 56. Row-major indexing and independent ownership

For zero-based row i and column j:

    k = i*C + j

For incoming direction d from 0 through 7:

    edge_index = 8*k + d

Example: cell 100 owns progress indices 800 through 807.

Distinct target cells own disjoint progress locations.

## 57. Integer parallel reduction

Define I(i) as 1 when target i newly ignites, otherwise 0.

    B_new = sum(I(i))

For disjoint worker candidate sets:

    B_new = sum(B_worker)

Example:

    B_final = 157 + 26,723
            = 26,880

Integer addition preserves exact counts within the
validated integer range.

## 58. Full-grid computational work

For N cells and K updates:

    W = N*K

Example:

    W = 9,288,592*60
      = 557,315,520

Three additional parallel full-grid phases:

    3*W = 1,671,946,560 cell visits

Cell visits are not floating-point operation counts.

## 59. Numerical equivalence

For sequential reference x(i) and parallel value y(i):

    mismatch_count = sum(x(i) != y(i))

    max_difference = max(abs(x(i)-y(i)))

For M arrays, N elements and J comparison pairs:

    comparisons = M*N*J

Experiment 009-C:

    comparisons = 4*9,288,592*5
                = 185,771,840

Combined geographical comparisons:

    185,771,840 + 185,771,840 + 297,234,944
    = 668,778,624

Observed mismatches: zero.

## 60. Repeated runtime statistics

Arithmetic mean:

    mean = sum(T_i)/n

For ten sorted observations using zero-based indexing:

    median = (T_sorted[4]+T_sorted[5])/2

Sample standard deviation:

    s = sqrt(sum((T_i-mean)^2)/(n-1))

Coefficient of variation:

    CV_percent = 100*s/mean

Eight-thread example:

    mean = 1.9062156 s
    median = 1.888080 s
    s = 0.0330220549 s
    CV = 1.7323358 percent

Median runtime is less sensitive to extreme observations.

## 61. Parallel speedup and efficiency

    S_P = T_sequential/T_parallel

    E_P = 100*S_P/P

Example:

    S_8 = 7.745488/1.888080
        = 4.102309

    E_8 = 51.278865 percent

Speedup is dimensionless.
Efficiency is expressed as a percentage.

## 62. Runtime reduction

    reduction = 100*(1-T_parallel/T_sequential)

Example:

    reduction = 75.623486 percent

Runtime reduction is not the same as speedup.

## 63. Amdahl's law

For an idealized parallel fraction f:

    S(P) = 1/((1-f)+f/P)

For effective serial fraction s:

    s_effective = (1/S(P)-1/P)/(1-1/P)

Eight-thread example:

    s_effective = 0.135732

This is the Karp-Flatt effective serial fraction.
It includes effects of parallel overhead and imbalance.
It is not a directly measured serial-code fraction.

Heterogeneous Apple M1 cores limit the equal-worker
assumptions of the idealized model.

## 64. Aggregate processing cost and overhead

    cost_P = P*T_P

    overhead_P = P*T_P-T_sequential

Eight-thread example:

    cost_8 = 15.104640 thread-seconds

    overhead_8 = 7.359152 thread-seconds

These are nominal aggregate processing-time quantities,
not measured CPU utilization or additional wall-clock time.

## 65. Strong and weak scaling

Strong scaling keeps the problem size constant while
changing processing element count.

Experiment 009:

    grid_cells = 9,288,592

    simulated_seconds = 1800

    timestep_seconds = 30

    updates = 60

Weak scaling approximately preserves the workload per
processing element as their number increases.

Experiment 009 establishes strong scaling only.

## 66. End-to-end performance

    S_wall = T_wall_sequential/T_wall_parallel

Example:

    S_wall = 8.265210/2.419316
           = 3.416342

Simulation-time-to-computation-time ratio:

    ratio = simulated_duration/T_wall_parallel

    ratio = 1800/2.419316
          = 744.012085

This ratio is not parallel speedup or evidence of
operational wildfire prediction accuracy.

## 67. Memory measurement

    RSS_MiB = RSS_bytes/2^20

Examples:

    sequential_RSS = 957.210938 MiB

    eight_thread_RSS = 957.625000 MiB

    RSS_difference = 0.414062 MiB

RSS is process resident memory, not total allocated memory.

## 68. Experiment 009 measured mathematical summary

| Quantity | Result |
|---|---:|
| Sequential median propagation | 7.745488 s |
| Eight-thread median propagation | 1.888080 s |
| Propagation speedup | 4.102309 |
| Parallel efficiency | 51.278865 percent |
| Runtime reduction | 75.623486 percent |
| Effective serial fraction | 0.135732 |
| Nominal parallel overhead | 7.359152 thread-seconds |
| End-to-end speedup | 3.416342 |
| Geographical comparisons | 668,778,624 |
| Observed mismatches | 0 |

See [Experiment 009](experiments/009_openmp_environmental_simulation.md)
for implementation traceability and experimental limitations.

## MPI distributed-memory mathematics — Experiment 010

### 1. Balanced row-wise domain decomposition

Let R be the global row count, C the column count,
P the process count and p the zero-based MPI rank.

The quotient and remainder are:

$$
q=\left\lfloor\frac{R}{P}\right\rfloor,
\qquad r=R\bmod P
$$

The number of rows owned by rank p is:

$$
L_p=q+\mathbf{1}_{p<r}
$$

The starting global row is:

$$
s_p=pq+\min(p,r)
$$

The exclusive ending row is:

$$
e_p=s_p+L_p
$$

The local cell count is:

$$
N_p=L_pC
$$

These formulas ensure contiguous ownership, complete coverage,
and a maximum row-count imbalance of one row.

Example: R=2456, C=3782, P=4.

Each process owns 614 rows and 2322148 geographical cells.

The starting rows are 0, 614, 1228 and 1842.

Example of an uneven decomposition: P=3.

The quotient is 818 and the remainder is 2.

The local row counts are 819, 819 and 818.

### 2. Global and local index mapping

For local row i and column j:

$$
g=s_p+i
$$

The row-major global cell index is:

$$
I_g=gC+j
$$

The local cell index is:

$$
I_l=iC+j
$$

Conversely, for a globally owned row:

$$
i=g-s_p
$$

Example: rank 2 of the four-rank Nainital domain,
local row 10, column 20.

Global row = 1228 + 10 = 1238.

Global cell index = 1238 * 3782 + 20 = 4682136.

This global index is required when sampling the validated
historical weather mapping.

### 3. Halo storage and communication

A row-decomposed rank needs one upper and one lower
ghost row to evaluate adjacent cells, including diagonals.

Let b represent bytes per exchanged cell value.

For an interior rank, the sent payload per exchange is:

$$
V_{\mathrm{rank}}=2Cb
$$

There are P-1 inter-partition boundaries.

Each boundary transfers one row in both directions:

$$
V_{\mathrm{global}}=2(P-1)Cb
$$

For dynamic UInt8 fire states, b=1.

Example: C=3782 and P=4.

Global dynamic payload per update:

2 * 3 * 3782 = 22692 bytes.

Over 60 updates:

$$
V_{\mathrm{dynamic,total}}=60(22692)=1361520
$$

Static fuel and elevation data require 1+8 bytes per
cell of each exchanged row.

The total static halo payload is:

$$
V_{\mathrm{static}}=2(P-1)C(9)
$$

For four ranks this is 204228 bytes.

These formulas count logical sent payload only.
They exclude MPI protocol overhead, collective traffic,
and transport-specific copies.

### 4. Communication time model

A simplified message time model is:

$$
T_{\mathrm{message}}=\alpha+\beta m
$$

Here alpha is the message startup latency, beta is time
per transferred byte, and m is the message size in bytes.

The approximate parallel runtime includes:

$$
T_P \approx T_{\mathrm{computation}}
+T_{\mathrm{communication}}
+T_{\mathrm{synchronization}}
$$

These terms describe conceptual costs.
Experiment 010 does not separately measure alpha and beta.

### 5. Collective reductions

The global newly ignited count is:

$$
G=\sum_{p=0}^{P-1}G_p
$$

Example: local ignition counts 10, 15, 7 and 8
produce a global count of 40.

MPI_Allreduce with MPI_SUM distributes the result
to every rank.

Collective validation uses the maximum local error flag:

$$
F=\max_{p=0}^{P-1}f_p
$$

where each local flag is either zero or one.

The distributed update proceeds only if F=0.

Maximum measured rank duration is:

$$
T=\max_{p=0}^{P-1}T_p
$$

This reflects the slowest measured process rather than
the average process duration.

### 6. Portable binary representation

For N=RC cells, the portable geographical input contains:

- 40 header bytes.
- N state bytes.
- N fuel bytes.
- 8N elevation bytes.

Therefore:

$$
B_{\mathrm{grid}}=40+10N
$$

For N=9288592:

$$
B_{\mathrm{grid}}=92885960\ \mathrm{bytes}
$$

### 7. Distributed file offsets

For rank p, define the first global cell index:

$$
a_p=s_pC
$$

The byte offset for a contiguous array of values of
size b is:

$$
O_p=a_pb
$$

The state output uses b=1 and the arrival output uses b=4.

Example: rank 2, starting row 1228.

The first global cell index is 4644296.

State output offset = 4644296 bytes.

Arrival output offset = 18577184 bytes.

The complete output size is:

$$
B_{\mathrm{output}}=N+4N=5N
$$

For the Nainital domain this is 46442960 bytes.

### 8. Physical arrival-time reconstruction

Let a be the persistent arrival step and delta-t be
the computational timestep in seconds.

$$
t_a=
\begin{cases}
a\Delta t,&a\geq0\\
a,&a<0
\end{cases}
$$

Example: arrival step 20 and timestep 30 seconds
produce 600 modelled elapsed seconds.

A sentinel of -2 remains -2 rather than becoming -60.

Initial ignition identification is:

$$
I(a)=\mathbf{1}_{a=0}
$$

### 9. Strong scaling

The total problem size remains constant.

Speedup is:

$$
S(P)=\frac{\widetilde T_1}{\widetilde T_P}
$$

The tilde denotes the median measured propagation runtime.

Parallel efficiency is:

$$
E(P)=\frac{S(P)}{P}\times100
$$

Runtime reduction is:

$$
R(P)=\left(1-\frac{\widetilde T_P}
{\widetilde T_1}\right)\times100
$$

Actual Experiment 010 example:

One-rank median = 13.574181 seconds.

Two-node four-rank median = 4.664159 seconds.

Speedup = 2.91031695.

Parallel efficiency = 72.7579 percent.

Runtime reduction = 65.6395 percent.

The reference is one MPI rank on PARAM.

### 10. Weak scaling

The workload per process is held constant:

$$
N_P=PN_0
$$

Weak scaling efficiency is:

$$
E_w(P)=
\frac{\widetilde T_1(N_0)}
{\widetilde T_P(PN_0)}\times100
$$

Actual Experiment 010 example:

N0 = 524288 cells.

P = 4.

Global workload = 2097152 cells.

Baseline median = 1.364507 seconds.

Two-node four-rank median = 1.444784 seconds.

Weak scaling efficiency = 94.4437 percent.

Runtime growth is:

$$
G_w(P)=\left(
\frac{\widetilde T_P}{\widetilde T_1}-1
\right)\times100
$$

The measured runtime growth is 5.8832 percent.

This synthetic experiment maintains equivalent local work
and excludes active propagation between repeated tiles.

### 11. Equal-process-count placement comparison

For identical P, compare one-node and two-node runtimes:

$$
D(P)=
\frac{\widetilde T_{\mathrm{two},P}
-\widetilde T_{\mathrm{one},P}}
{\widetilde T_{\mathrm{one},P}}\times100
$$

For P=4:

One-node median = 4.841838 seconds.

Two-node median = 4.664159 seconds.

The two-node placement reduces runtime by approximately
3.67 percent.

This is a placement-related observation, not an isolated
measurement of network latency.

### 12. Distributed memory model

An approximate per-rank memory model is:

$$
M(P)\approx\frac{M_d}{P}+M_r+M_h(P)
$$

where Md is distributable memory, Mr is replicated
and process-local memory, and Mh is halo memory.

The aggregate approximation is:

$$
M_{\mathrm{total}}(P)\approx
M_d+PM_r+PM_h(P)
$$

For measured per-process peak RSS values:

$$
M_{\max}=\max_p M_p
$$

$$
M_{\mathrm{sum}}=\sum_p M_p
$$

Actual strong scaling example:

Baseline maximum rank RSS = 961.0859375 MiB.

Two-node four-rank maximum rank RSS = 324.64453125 MiB.

The relative reduction is:

$$
R_M=\left(1-\frac{M_P}{M_1}\right)\times100
$$

The measured per-rank memory reduction is approximately
66.22 percent.

The sum of rank peaks is not necessarily simultaneous
application-wide peak memory.

### 13. Arithmetic mean

For n measured runtime values:

$$
\bar T=\frac{1}{n}\sum_{i=1}^{n}T_i
$$

For the five one-rank strong scaling measurements,
the arithmetic mean is 13.5743932 seconds.

### 14. Median

For sorted runtime measurements with odd n:

$$
\widetilde T=T_{((n+1)/2)}
$$

Our five measured one-rank timings, in ascending order, are:

13.562717, 13.573648, 13.574181, 13.579351, 13.582069.

The median is the third value: 13.574181 seconds.

The warm-up is excluded before computing statistics.

### 15. Sample standard deviation

$$
s=\sqrt{
\frac{\sum_{i=1}^{n}(T_i-\bar T)^2}{n-1}
}
$$

The one-rank strong scaling sample standard deviation
is approximately 0.00742347 seconds.

### 16. Coefficient of variation

$$
CV=\frac{s}{\bar T}\times100
$$

Using the measured one-rank strong scaling statistics:

$$
CV=
\frac{0.00742347}{13.5743932}\times100
\approx0.0547\%
$$

A smaller CV indicates more consistent measured runtimes
relative to the mean.

### 17. Relative runtime range

$$
R_T=\frac{T_{\max}-T_{\min}}
{\widetilde T}\times100
$$

For the measured one-rank strong scaling runs:

Maximum = 13.582069 seconds.

Minimum = 13.562717 seconds.

Median = 13.574181 seconds.

Relative range = approximately 0.142565 percent.

### 18. Geographical equivalence metric

For two aligned arrays A and B:

$$
M=\sum_{i=0}^{N-1}\mathbf{1}_{A_i\ne B_i}
$$

Exact numerical equivalence requires M=0.

Experiment 010 recorded zero mismatches across 966013568
repeated geographical comparisons.

These repeated comparison operations do not represent
966013568 unique cells.

### 19. Computational acceleration relative to modelled time

$$
A_t=\frac{T_{\mathrm{simulated}}}
{T_{\mathrm{propagation}}}
$$

Using the best formal strong scaling median:

$$
A_t=\frac{1800}{4.664159}\approx385.92
$$

This means that the propagation phase computes the
experimental 1800-second scenario approximately 386 times
faster than modelled physical time.

It is not MPI parallel speedup or proof of physical
forecasting accuracy.

### 20. Controlled MPI comparison accounting

The controlled environmental test executes two general cases
for each process configuration:

- A 31 x 37 environmental grid.
- A one-row-per-rank grid with nine columns.

The tested MPI process counts are 1, 2, 3, 4 and 8.

Each general case executes 120 updates.

The total number of general-case update comparisons is:

$$
U=5(2)(120)=1200
$$

The number of cell-step comparison positions is:

$$
Q=120\left[5(31)(37)+9(1+2+3+4+8)\right]
$$

Therefore:

$$
Q=707640
$$

Each cell owns eight directional propagation progress slots.

The number of directional progress comparisons is:

$$
Q_{\mathrm{progress}}=8Q=5661120
$$

These counts exclude additional initial-state, rejected-step
and specialized diagonal boundary checks.

### 21. Scope of collective error validation

Collective error validation protects explicitly guarded
validation and candidate-update stages.

It does not establish recovery from arbitrary process failures,
MPI transport failures or all possible allocation failures.

### 22. Distributed computational complexity

For N=RC geographical cells, balanced decomposition gives
approximately N/P owned cells per process.

The complexity of a full local grid scan is:

$$
O(N/P)
$$

The two dynamic boundary rows introduce O(C) halo payload
per interior rank per update.

Across the process group, the logical dynamic halo payload
is O(PC).

Directional spread evaluation additionally depends on the
number of active candidate cells.

These are algorithmic complexity estimates, not guarantees
of proportional runtime improvement.

### 23. Median for an even number of observations

For an even number n of sorted measurements:

$$
\widetilde{T}=
\frac{T_{(n/2)}+T_{(n/2+1)}}{2}
$$

Example: for sorted measurements 2, 4, 6 and 8 seconds,
the median is (4+6)/2 = 5 seconds.

The general benchmark analysis uses the statistical median
function, supporting both odd and even sample counts.
---

# Part IV — CUDA, integrated validation and final mathematical reference (Experiment 011)

**Status:** implemented and validated for the historical workload on 30 December 2026.
The formulas in this part supplement rather than replace Parts I–III. Earlier
sections describe the dates and experimental status of their original checkpoints.

## 69. One mathematical model, four execution backends

The physical input and transition rule do not depend on the execution backend.
Sequential is the reference; OpenMP distributes target work among threads;
MPI assigns contiguous rows and exchanges halos; CUDA assigns target work
to GPU threads, with weather sampled on the host. The parallel backends are
separate implementations, not a demonstrated hybrid MPI–CUDA or MPI–OpenMP run.

For target $i=rC+c$ and incoming direction $d$, the source coordinates are
$(r-\Delta r_d,c-\Delta c_d)$. The actual direction order in both the CPU
and CUDA environmental runners is:

| d | row offset | column offset | Source-to-target direction |
|---:|---:|---:|---|
| 0 | -1 | 0 | North |
| 1 | 0 | 1 | East |
| 2 | 1 | 0 | South |
| 3 | 0 | -1 | West |
| 4 | -1 | 1 | Northeast |
| 5 | 1 | 1 | Southeast |
| 6 | 1 | -1 | Southwest |
| 7 | -1 | -1 | Northwest |

All reads used for propagation belong to the current state. The state/fuel
relationship is checked: Unburned, Burning and Burned are traversable and
require positive fuel factor; NonBurnable requires zero fuel factor.
Only Burning sources propagate, only Unburned targets ignite. Excluded cells
remain outside the simulated geographical domain.

For a valid source and target, the source-to-target metric distance and
along-edge weather/terrain terms are:

$$
D=\sqrt{(\Delta c\,dx)^2+(-\Delta r\,dy)^2},
\quad
W_\parallel=\frac{u_g\Delta c\,dx-v_g\Delta r\,dy}{D},
\quad
G=\frac{z_t-z_s}{D}.
$$

The same provisional rate equation in `EnvironmentalSpread::evaluate` is
implemented in the CUDA `evaluate` kernel:

$$
E(x)=\exp(\min(10,\max(-10,x))),
\quad
R=\min(R_{\max},R_0 F_{f,t} E(k_w W_\parallel)
E(k_s G) E(k_h(RH_{\rm ref}-RH)/100)).
$$

Units and default parameters are given in section 19. The target fuel factor
multiplies the rate; the source fuel factor is an eligibility condition.
For a diagonal edge both adjacent cardinal corner cells must be traversable;
$W=\sqrt{u_g^2+v_g^2}\ge1$ m/s, $W_\parallel>0$ and

$$
W_\parallel/W+10^{-12}\ge\cos(45^\circ).
$$

For example, on a square cell with eastward and northward wind components
both 3 m/s, a northeast edge is aligned with the wind:
$W_\parallel=W=\sqrt{18}$ m/s, so the angular criterion passes, if the
corner and fuel conditions also pass. A calm diagonal does not qualify.
The tolerance is dimensionless and does not waive the positive projection
or wind-speed condition.

The per-edge progress update and ignition predicate are:

$$
P_{i,d}^{k+1}=
\begin{cases}
\min(D,P_{i,d}^k+R_{i,d}^k\Delta t),&\text{eligible burning source},\\
P_{i,d}^k,&\text{otherwise},
\end{cases}
\qquad
I_i=\mathbf 1_{\{\exists d:P_{i,d}^{k+1}+10^{-9}\ge D_d
\text{ on an evaluated eligible edge}\}}.
$$

The ignition tolerance is in metres; progress on an ineligible edge pauses.
A target's incoming progress values are not summed. The new state of a
candidate is Burning if any evaluated eligible incoming edge completes;
otherwise the old state is preserved. The first-arrival index is set to
$k+1$ only when the previous arrival is Unreached. The simulation starts
with timestep zero and samples weather at $t_0+k\Delta t$.

Worked controlled example (`tests/test_environmental_cuda.cpp`, `controlled`):
a flat 1 × 3 grid with 30 m cells, neutral weather, forest and 30 s updates
adds 3 m each update. Cell 0 is initially burning; cell 1 reaches 30 m at
step 10 (300 s); cell 2 reaches 30 m at step 20 (600 s). Cell 1 does not
propagate during its own ignition update. This is an exact test of the
discrete model, not a measured real wildfire.

Implementation: `src/EnvironmentalSpread.cpp`, `src/EnvironmentalRunner.cpp`,
`src/MPIEnvironmentalRunner.cpp`, `src/CUDAEnvironmentalRunner.cu` (`discover`,
`evaluate`, `commit`, `Impl::advance`); `include/EnvironmentalSpread.hpp`.

## 70. GPU execution geometry and indexing

CUDA uses a one-dimensional launch. For a kernel with $B$ threads per
block, block index $b$ and thread index $j$:

$$
i=bB+j,\qquad 0\le j<B,\qquad
L=\left\lceil\frac{n}{B}\right\rceil
=\left\lfloor\frac{n-1}{B}\right\rfloor+1\quad(n>0).
$$

The final block may contain threads outside the logical input range. Each
kernel returns immediately if its index is out of bounds. Zero-candidate
evaluation and commit launches are skipped. For discovery, $n=N=RC$;
for evaluation and commit, $n=Q_k$, the candidate count in update $k$.
The block size defaults to 256, with synthetic tests at 128, 256 and 512.

For the full geographical discovery launch:

| B | Blocks | Launched thread slots | Out-of-range slots |
|---:|---:|---:|---:|
| 128 | 72,568 | 9,288,704 | 112 |
| 256 | 36,284 | 9,288,704 | 112 |
| 512 | 18,142 | 9,288,704 | 112 |

Example: block 10, thread 5, B=256 gives index 2565, corresponding to
raster row 0, column 2565. In evaluation this same index denotes an entry
in the compact candidate array, not necessarily geographical cell 2565.
The candidate's `target` field supplies the global cell index.

Theoretical launch padding is not a measured occupancy or GPU utilization
percentage. Occupancy depends on registers, shared memory, hardware limits
and scheduling, and was not profiled in this experiment.

Implementation: `CUDAEnvironmentalRunner::Impl::blocks`, the three CUDA
kernels, and `include/CUDAEnvironmentalRunner.hpp`.

## 71. Candidate compaction and deterministic ordering

Define the discovery indicator

$$
q_i^k=\mathbf 1_{\{S_i^k=\mathrm{Unburned}\}}
       \mathbf 1_{\{\exists j\in\mathcal N_8(i):S_j^k=\mathrm{Burning}\}},
\qquad Q_k=\sum_{i=0}^{N-1} q_i^k.
$$

Discovery checks the eight neighbouring locations for a Burning source.
This is a broader predicate than eligible spread: a discovered candidate
can later have every edge rejected, for instance because of diagonal wind.
The count satisfies $0\le Q_k\le N$. Each candidate thread atomically
increments the count and writes its target index into the old count's
position. GPU execution order is not guaranteed, so the host sorts the
indices in ascending order before invoking the existing weather provider.

Example: candidates 17, 2, 9 could be compacted in that order, then become
2, 9, 17 before weather sampling. The sort does not change the candidate
set. `test_environmental_cuda.cpp` checks CPU and GPU weather invocation
order at every general-case step.

A distinct target owns eight progress entries:

$$
\operatorname{slot}(i,d)=8i+d,\qquad d=0,\ldots,7.
$$

For $i=2565$, the first and last slots are 20,520 and 20,527. Two distinct
target indices have non-overlapping progress ranges. The per-step newly
ignited count is $\sum_i I_i$, accumulated with an integer atomic addition;
discovery and error flags also use atomic operations. The count is not a
floating-point reduction.

## 72. Synchronous staged commit and failure boundaries

CUDA first discovers candidates from the current state, downloads candidate
IDs and samples weather, then calculates pending directional updates.
It checks errors before copying current state into the next buffer and
committing valid updates. After commit completion, the buffers swap and
the completed-step counter increases by one.

$$
(S^{k+1},A^{k+1},P^{k+1})=
\operatorname{Commit}(S^k,A^k,P^k,\operatorname{Pending}^k).
$$

An invalid weather sample or invalid computed spread result is rejected
before commit. A device/runtime failure during commit makes the runner
unusable; the code does not promise transaction recovery from arbitrary
hardware failures. An empty candidate step still advances the clock
and preserves the existing state. At update 60, elapsed time is
$60(30)=1800$ s.

This distinction matters: target ownership prevents conflicting writes
to progress/state and double buffering prevents same-step propagation;
neither alone means arbitrary failures are recoverable.

## 73. Device memory, layout and transfer calculations

Let $N=9,288,592$. Cell state is one byte (`CellState`); arrival is four
bytes (`ArrivalTime`); progress uses eight Float64 values per target;
candidate indices are UInt32. Fixed explicitly allocated device payload,
excluding environment structure storage and candidate/pending capacity:

| Array | Formula | Bytes at historical N |
|---|---|---:|
| Current and next state | $2N$ | 18,577,184 |
| Persistent arrivals | $4N$ | 37,154,368 |
| Directional progress | $8N(8)$ | 594,469,888 |
| Candidate ID capacity | $4N$ | 37,154,368 |
| Three unsigned counters (4 bytes each on validated ABI) | $3(4)$ | 12 |
| Fixed subtotal | $74N+12$ | 687,355,820 |

The fixed subtotal is approximately 655.51 MiB. Let $e$ denote
`sizeof(EnvironmentalCell)`, $c$ denote `sizeof(Candidate)`, $p$ denote
`sizeof(Pending)`, and $Q_{\max}$ be the maximum candidate count so far.
Then the explicit device allocation model after initialization is

$$
M_{\rm device}=74N+12+Ne+Q_{\max}(c+p).
$$

Actual allocated capacities may be larger than the current count because
`DeviceBuffer::reserve` grows and reuses buffers. The formula excludes
CUDA context/runtime overhead, host allocations, allocator bookkeeping
and temporary overlap during buffer growth. It is not a measurement of
peak GPU memory. C++ structures may contain padding, so do not substitute
the sum of their member sizes for `sizeof` without checking the ABI.

For illustration only, with 16-byte `EnvironmentalCell`, 32-byte `Candidate`
and 72-byte `Pending` layouts, the base including environment is
$90N+12=835,973,292$ bytes (about 797.25 MiB); a candidate capacity of
1,000 adds $104,000$ bytes. The structure sizes and candidate capacity in
this example are assumptions, not measured job telemetry.

Host–device movement per nonempty successful update includes $4Q_k$ bytes
of IDs device-to-host, $cQ_k$ bytes of sampled candidate data host-to-device,
and three 4-byte counters downloaded after each of discovery, evaluation
and commit (36 bytes total). This gives a logical payload estimate of

$$
V_{\rm PCIe,k}=(4+c)Q_k+36.
$$

The state copy is device-to-device, $N$ bytes per update, and is not
PCIe traffic. Initial uploads include two state arrays, arrivals and
environment. Final download returns $N+4N=5N=46,442,960$ bytes for state
and arrival; synthetic `download(true)` also returns $64N$ bytes of
progress. The historical application uses `download()` without progress.
These calculations exclude synchronization and runtime overhead, and
are not measured PCIe throughput.

Implementation: `DeviceBuffer`, `Candidate`, `Pending`,
`CUDAEnvironmentalRunner::Impl`, and `download` in
`src/CUDAEnvironmentalRunner.cu`; `include/EnvironmentalRunner.hpp`,
`include/CellState.hpp`, `include/FireState.hpp`.

## 74. Work complexity, parallelism and bottlenecks

Discovery inspects at most eight neighbours per cell, so work is $O(N)$
per update. With $Q_k$ candidates, evaluation and commit have $O(Q_k)$
bounded directional work. Host sorting contributes $O(Q_k\log Q_k)$;
weather sampling searches the sorted mapping of $M$ mapped cells and
performs bounded interpolation, contributing $O(Q_k\log M)$.
The full next-state device copy is $O(N)$. An indicative total work bound is

$$
O\left(KN+\sum_{k=0}^{K-1}Q_k(1+\log Q_k+\log M)\right)
$$

with the sorting term interpreted as zero for an empty candidate set.
This excludes setup, I/O, library internals and hardware/runtime overhead.

For the historical run $KN=60(9,288,592)=557,315,520$ discovery
cell positions. This count is not the number of floating-point operations
or active fire edges. The host weather path and global state copy remain
even with GPU execution; compaction avoids launching one rate-evaluation
thread for every geographical cell when only a small front is active.
There is no measured kernel-level FLOP rate, occupancy, bandwidth,
multi-GPU strong scaling or GPU weak scaling result.

## 75. Precision, error bounds and equivalence accounting

Float64 arithmetic is used for progress and spread quantities. The validated
NVCC build uses `--fmad=false --prec-div=true --prec-sqrt=true --ftz=false`.
A fused multiply-add computes $a b+c$ with a single rounding, whereas
separate multiplication and addition can round twice. Disabling contraction
reduces differences in the tested arithmetic path; transcendental functions
and other platform differences may still differ numerically. The flags do
not guarantee universal bitwise equivalence of every floating-point value.

Synthetic validation explicitly compares state and arrival values exactly
and progress values with an absolute tolerance:

$$
e_{i,d}=|P^{CPU}_{i,d}-P^{GPU}_{i,d}|,
\qquad e_{i,d}\le10^{-8}\ \mathrm m.
$$

Observed maximum progress error is $7.10543\times10^{-15}$ m, or about
$7.11\times10^{-7}$ of the tolerance. The ignition tolerance $10^{-9}$ m
is separate from the progress-equivalence tolerance. Exact state/arrival
checks remain necessary; passing a floating-point tolerance alone would
not prove identical ignition times.

The count is derived from `test_environmental_cuda.cpp::compare`, not
estimated. Each call compares two discrete and eight progress values
per cell. General cases compare initial state plus all steps, and changing
weather cases add a rejected-step comparison. The rejection test contributes
three more cell positions; independent controlled assertions are not
included in these counters.

$$
Q_{\rm test}=3+3(13)+4(42)+6(4)+3(31)(37)(122)=420036.
$$

Thus $2Q_{\rm test}=840072$ exact discrete comparisons,
$8Q_{\rm test}=3360288$ progress comparisons, and the total is 4,200,360.
All passed on PARAM job 196870 and were reproduced in job 196913.

For each numerical output array, the historical mismatch count is

$$
M(A,B)=\sum_{i=0}^{N-1}\mathbf 1_{A_i\ne B_i}.
$$

| Verification operation | Formula | Values covered | Mismatches |
|---|---|---:|---:|
| Historical CPU–CUDA raw arrays | $2N$ | 18,577,184 | 0 |
| Historical CPU–CUDA GeoTIFF arrays | $4N$ | 37,154,368 | 0 |
| Historical CUDA audit total | $6N$ | 55,731,552 | 0 |
| Four-backend workflow raster comparisons | $3(4N)$ | 111,463,104 | 0 |
| Additional raw identity coverage in workflow | $2N$ | 18,577,184 | 0 |
| Combined historical workflow coverage | $14N$ | 130,040,288 | 0 |

The workflow checks raw files against the trusted reference hashes rather
than performing a new element-by-element raw comparison; the earlier
historical audit directly compared raw values. SHA-256 produces a 256-bit
(32-byte, 64 hexadecimal character) digest for a byte sequence. Matching
the trusted digest and expected file length is strong practical evidence
of identity, not a mathematical proof that collisions cannot exist.
Hashing is an integrity mechanism, not encryption or numerical accuracy.

The fire-state output is $N$ bytes and the arrival output $4N$ bytes,
both little-endian portable arrays. Raster metadata (dimensions, CRS,
transform, dtype and NoData) also matches. Counts across stages repeat
the same geographical values and represent verification operations, not
independent observations. Do not add the historical audit, combined
workflow and live workflow as if they were independent scientific samples.

Implementation: `tests/test_environmental_cuda.cpp`,
`scripts/run_cuda_workflow.py` (`digest`, `verify_manifest`, `verify_outputs`,
`compare_geography`, `synthetic_log`), `scripts/reconstruct_mpi_geotiffs.py`.

## 76. Formal CUDA performance mathematics

The actual benchmark (job 196884) uses five measured repetitions per
backend, after one warmup per backend, on the same PARAM `rdgpu01` node:
Intel Xeon Gold 6240R versus one NVIDIA A100 80GB PCIe. Both use the same
historical input and output identities. The CPU is the portable sequential
application, not the MacBook measurement and not MPI rank 1.
Execution order alternates. The node was not explicitly exclusive and CPU
affinity was not explicitly pinned.

Let $\widetilde T$ be the median of the five measured positive runtimes.
For each timing scope $m$,

$$
S_m=\frac{\widetilde T_{\rm CPU,m}}{\widetilde T_{\rm CUDA,m}},
\qquad
R_m=100\left(1-\frac{\widetilde T_{\rm CUDA,m}}
{\widetilde T_{\rm CPU,m}}\right)=100(1-1/S_m).
$$

| Timing scope | CPU median (s) | CUDA median (s) | Speedup | Reduction (%) |
|---|---:|---:|---:|---:|
| Propagation | 12.267342 | 0.061908 | 198.154390 | 99.495343 |
| Simulation loop | 12.267555 | 0.061996 | 197.876557 | 99.494634 |
| Application wall time | 13.620 | 1.590 | 8.566038 | 88.325991 |

The five measured propagation observations (seconds) are:

| Repetition | Sequential | CUDA |
|---:|---:|---:|
| 1 | 12.272003 | 0.062529 |
| 2 | 12.312217 | 0.061034 |
| 3 | 12.256427 | 0.061908 |
| 4 | 12.255980 | 0.060984 |
| 5 | 12.267342 | 0.062085 |

Warmups 12.249865 s and 0.061530 s are excluded. From sections 60 and
MPI statistics, using the sample standard deviation ($n-1$ denominator):

| Statistic | CPU | CUDA |
|---|---:|---:|
| Mean (s) | 12.2727938 | 0.061708 |
| Sample standard deviation (s) | 0.0231036372 | 0.0006772411 |
| CV (%) | 0.188251 | 1.097493 |
| Minimum (s) | 12.255980 | 0.060984 |
| Maximum (s) | 12.312217 | 0.062529 |

These are descriptive statistics, not confidence intervals or a guarantee of
future performance. All twelve warmup/measured executions verified the
state and arrival reference hashes. Formal measurements and regenerated
statistics are in `experiments/011_cuda_evidence/benchmark/`.

The CUDA propagation timer includes candidate discovery, host weather
sampling, sorting, transfers, evaluation, commit and synchronization.
It is not isolated GPU kernel timing. The simulation loop includes weather
snapshot generation and loop overhead. Application wall time also includes
setup, audit, output and process overhead. Separate phase medians need not
sum to the median complete wall time. Do not derive thread efficiency by
dividing 198.15 by the number of CUDA threads or GPU cores; the CPU/GPU
comparison is heterogeneous and is not a homogeneous $P$-worker scaling run.

Implementation: `src/cuda_environmental_sim_main.cpp`,
`src/portable_sequential_sim_main.cpp`, `scripts/param/cuda_benchmark.slurm`,
`scripts/analyze_cuda_benchmarks.py`, `scripts/run_cuda_workflow.py`.

## 77. Amdahl-style interpretation and modelled-time ratio

The actual formal application acceleration is 8.566038, much smaller
than the propagation acceleration. To illustrate Amdahl's law (not an
implemented model or an independent measurement), define the approximate
CPU propagation fraction using the separate medians:

$$
f=12.267342/13.620\approx0.900686,\qquad
S_{\rm ideal}=\frac{1}{(1-f)+f/198.154390}\approx9.63.
$$

This illustration assumes unchanged non-propagation costs. The observed
application speedup is 8.57, not 9.63, because actual setup, audit and
output costs change and phase medians are not exactly additive. The
infinite-acceleration ideal limit for this estimated fraction is
$1/(1-f)\approx10.07$. This is not a hard bound on redesigned code,
only an illustrative fixed-cost model.

Simulated-duration-to-computation ratios are distinct from CPU–GPU speedup:

$$
F_{\rm propagation}=1800/0.061908\approx29075.40,\qquad
F_{\rm app}=1800/1.590\approx1132.08.
$$

This describes how quickly the experimental scenario was computed, not
how accurately it predicts fire arrival, not forecast lead time, and not
the time available for evacuation. The numerical scenario is not an
operational emergency-response model.

Independent live job 196913 produced 0.061986 s CUDA propagation time.
Its relative difference from the formal median is
$100(0.061986-0.061908)/0.061908\approx0.1260\%$.
It corroborates the benchmark but is a single execution and does not
replace the formal sample.

## 78. Final geographical accounting and arrival example

At completion of the 30-second-step historical scenario:

$$
N=4512620+72846+4676246+26880=9288592.
$$

Initial burnable population is $4702969+157=4703126$.
New ignitions are $26880-157=26723$.
The modelled reached fraction of burnable cells is

$$
f_B=26880/4703126\approx0.00571535
$$

or approximately 0.5715%. The denominator is burnable cells, not all grid
cells. A projected reached-cell area estimate is

$$
A=26880(28.84150982418994)(28.84301967413907)/10^6
\approx22.3608\ \mathrm{km^2}.
$$

These are reached model cells, not independently observed burned area.
The model does not implement burnout in the tested scenario.

For arrival step 20, the reported elapsed arrival is $20(30)=600$ s;
the corresponding model clock is 09:10 UTC on 26 April 2024 (14:40 IST).
Initial ignitions have elapsed time 0, while excluded/non-burnable/
unreached/unknown values remain negative sentinels, not negative physical
arrival durations.

## 79. Supplementary data-preparation mathematics and distinctions

These are small source-level operations supplementing the earlier chapters.

- `scripts/preprocess_era5.py::read_weather_file` applies available GDAL
  scale and offset: $x_{\rm decoded}=x_{\rm stored}s+o$, after reading
  and validating the values. For example, a hypothetical stored 1000,
  scale 0.01 and offset 250 yields 260 K. This is an illustrative encoding,
  not a claimed ERA5 metadata value from the dataset. The preprocessing
  computes atmospheric RH without clipping, preserving supersaturation
  for diagnostics. The spread runner separately rejects candidate
  humidity outside [0,100] or non-finite values before state commit.
- `scripts/landcover_analysis.py` and `scripts/fuel_classification.py`
  compute class pixel counts $n_c=\sum_i\mathbf1_{valid_i\land class_i=c}$
  and $100 n_c/N_{\rm valid}$ (four decimal places in exported statistics).
  On a hypothetical 1000-valid-cell raster with 250 forest pixels the
  fraction is 25%. A pixel-count fraction of a geographic lat/lon raster
  is not automatically an area-weighted district fraction.
- The ERA5 mapping stores a UInt8 northwest node index; for a weather grid
  with $C_w=8$, the four flattened node offsets are $j,j+1,j+C_w,j+C_w+1$.
  Example $j=9$ gives 9, 10, 17, 18. Native weather arrays have flattened
  time-major position $(hR_w+r_w)C_w+c_w$. The fixed weather binary size
  $36+8H+32HR_wC_w+21M$ evaluates to 100,888,344 bytes, as in section 28.
  Coordinate and interpolation transforms are delegated to GDAL/PROJ and
  the project's explicit interpolation functions.
- Absolute arrival disagreement and IoU in Experiment 008 compare numerical
  discretizations (30, 15, 10 s), not simulated versus observed wildfire
  perimeters. The common propagated set excludes time-zero ignitions.
  Formulas in sections 49–51 apply without modification to those comparisons.
- MPI weak scaling (`src/mpi_weak_scaling_main.cpp`) constructs 512 × 1024
  cells per rank, 60 updates, four ignitions per local tile and excluded
  first/last tile rows. For four ranks the domain contains 2,097,152 cells
  and 16 initial ignitions. This is not the Nainital strong-scaling workload.
- CPU demonstration benchmarking (`scripts/run_project.py`) uses sequential
  for the OpenMP baseline, one MPI rank for MPI strong scaling and one rank
  of the separate synthetic case for MPI weak scaling. Weak efficiency is
  $100\widetilde T_1/\widetilde T_p$, without an extra division by $p$.
  These demonstration runtimes are not substitutes for formal benchmarks.

## 80. Consolidated formula-to-source index

This index locates the main project-authored mathematical operations.
Earlier numbered sections contain derivations and examples. C++ standard
library, GDAL, PROJ, NumPy, MPI and CUDA library internals are dependencies;
their full internal algorithms are not reimplemented or reverse-engineered
by the project.

| Concept | Mathematical section | Implementation |
|---|---|---|
| Cell counts, row-major indexing, bounds | 3, 38, 56, 69–70 | `src/Grid.cpp`, `include/Grid.hpp`, CUDA kernels |
| CRS and affine position/area | 4, 40, 46 | `scripts/map_firms_observations.py`, `src/GeoRaster.cpp`, `scripts/visualize_environmental_simulation.py` |
| Terrain gradient and elevation | 5, 18–19, 39 | `src/GeoInitialization.cpp`, `src/EnvironmentalSpread.cpp` |
| Fuel mapping and class fractions | 6, 41, 79 | `configs/fuel_classes.yaml`, `scripts/fuel_classification.py`, `scripts/landcover_analysis.py` |
| Historical ignition selection and deduplication | 7, 78 | `scripts/select_firms_ignitions.py`, `src/HistoricalIgnition.cpp` |
| Cardinal automaton, BFS, arrival | 8–10 | `src/SpreadModel.cpp`, `src/SequentialRunner.cpp`, `src/FireState.cpp`, `tests/test_arrival_time.cpp` |
| Weather data decoding and derived variables | 11–13, 79 | `scripts/preprocess_era5.py`, `src/WeatherData.cpp` |
| Bilinear and temporal interpolation | 14–16, 79 | `scripts/weather_interpolation.py`, `scripts/build_weather_mapping.py`, `src/WeatherData.cpp` |
| Local true-north basis and wind rotation | 17 | `scripts/build_weather_mapping.py`, `src/WeatherData.cpp` |
| Directional projection, fuel, slope, RH rate | 18–20, 69 | `include/EnvironmentalSpread.hpp`, `src/EnvironmentalSpread.cpp`, CUDA `evaluate` |
| Independent edge integration and time quantization | 21–24, 69, 72 | `src/EnvironmentalRunner.cpp`, `src/MPIEnvironmentalRunner.cpp`, CUDA `evaluate` and `commit` |
| Weather/portable grid layout and precision | 25, 28, MPI 6–8, 73, 79 | `scripts/export_weather_binary.py`, `src/WeatherData.cpp`, `include/PortableGrid.hpp` |
| Output area and time mapping | 44–48, 78 | `src/GeoOutput.cpp`, `scripts/reconstruct_mpi_geotiffs.py`, visualization scripts |
| IoU, MAE, RMSE, signed difference | 49–51 | `scripts/analyze_timestep_sensitivity.py` |
| OpenMP ownership, reductions, complexity | 55–58 | `src/EnvironmentalRunner.cpp`, `src/FireState.cpp` |
| MPI decomposition, halo, offsets, reductions | MPI 1–8, 20–23 | `src/DomainDecomposition.cpp`, `src/HaloExchange.cpp`, `src/MPIEnvironmentalRunner.cpp`, `src/mpi_environmental_sim_main.cpp` |
| Strong/weak scaling, efficiency and RSS | 60–68, MPI 9–19, 79 | `scripts/benchmark_openmp.py`, `scripts/analyze_mpi_benchmarks.py`, `src/mpi_weak_scaling_main.cpp` |
| GPU thread indexing and candidate compaction | 70–71 | `src/CUDAEnvironmentalRunner.cu` |
| GPU memory and transfer accounting | 73–74 | `src/CUDAEnvironmentalRunner.cu` |
| Exact and tolerance-based comparisons | 25, 59, MPI 18, 75 | CUDA/CPU tests, `scripts/run_project.py`, `scripts/run_cuda_workflow.py` |
| Runtime statistics and speedup | 26, 54, 60–66, MPI 13–19, 76–77 | `scripts/analyze_cuda_benchmarks.py`, CPU analysis scripts |
| SHA-256 verification and provenance | 75 | `scripts/run_cuda_workflow.py`, `scripts/param/build_cuda.sh`, Slurm scripts |

## 81. Current scope and scientific limitations

The historical chapters that described OpenMP, MPI or CUDA as future
work are retained as historical development records. Those four
computational backends are now implemented and validated for the tested
workload. Formal performance measurement is no longer pending for them.

Empirical wildfire rate calibration, uncertainty quantification, independent
real-fire perimeter and arrival validation, fuel moisture dynamics, spotting,
fire suppression, explicit extinction/burnout and operational asset-specific
warnings are not demonstrated by these results. Section 32's predictive
validation metrics and section 33's exposure/lead-time concepts remain
proposals, not delivered forecasting outputs. Real emergency decisions
require authorized experts and independent operational validation.

The source archive used for this documentation review contains 121 source
and documentation files; it excludes large data and evidence directories.
The recorded PARAM and MacBook results come from the previously verified
experiment logs and local reports, not from a newly repeated GPU simulation
during the document audit. See `FINAL_SOURCE_AUDIT.md` for the independent
review checks and limitations.


## 82. Configurable weather perturbations and controlled sensitivity

After historical weather interpolation, apply a nonnegative wind multiplier m
and a clockwise direction offset theta to the east/north velocity components:

    u' = m (u cos(theta) + v sin(theta))
    v' = m (-u sin(theta) + v cos(theta))

Theta is converted from degrees to radians. Positive rotation is clockwise
for the direction of motion, not a meteorological wind-from bearing.
Apply the same rotation and scaling to the projected wind pair; update wind
speed consistently. The effective relative humidity is
RH' = clamp(RH + delta_RH, 0, 100), where delta_RH is in percentage points.
Temperature and dew point are unchanged. The identity configuration returns
the original sample exactly. See `src/WeatherPerturbation.cpp`.

In the controlled sequential historical dry-weather case, delta_RH = -10 pp
and the wind transformation is identity. Baseline N = 26,880, dry N = 30,768.
The net count change is 3,888 and the relative change is
100 * (30,768 - 26,880) / 26,880 = 14.4643%.
With the documented projected pixel area A = 831.8762352909858 m²,
net area change = 3,888 * A / 1e6 = approximately 3.23 km².
This is experimental model sensitivity, not real-fire forecast accuracy.
See Experiment 018 for the numerical evidence.
