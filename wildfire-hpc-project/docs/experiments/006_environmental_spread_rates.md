# Experiment 006 - Environmental Spread Rates

Date: 26 December 2026.

## Objective

Implement a configurable environmental rate-of-spread
model independently of geographical I/O and propagation.

## Implementation

- include/EnvironmentalSpread.hpp
- src/EnvironmentalSpread.cpp
- tests/test_environmental_spread.cpp

The model uses receiving-cell fuel factors, directional
wind projection, directional elevation gradient and
atmospheric humidity as a dryness proxy.

The experimental reference rate is 0.10 m/s.
Wind, terrain and humidity coefficients are 0.15, 2.0
and 1.0 respectively.

Reference humidity is 50 percent.

Exponents are bounded between -10 and 10.
The maximum rate is 1.0 m/s.

Cardinal propagation is allowed between valid burnable
cells.

Diagonal propagation requires total wind magnitude
of at least 1.0 m/s, positive assisting wind,
alignment within 45 degrees and clear intermediate
cardinal cells.

The complete equations and examples are documented in
../MATHEMATICAL_FOUNDATIONS.md.

## Results

- Core Debug: 9/9 CTest suites passed.
- Core Release: 9/9 passed.
- Geographical Debug: 11/11 passed.
- Geographical Release: 11/11 passed.
- Total: 40/40 suite executions passed.
- Detailed controlled spread checks: 40/40.

The original baseline and weather modules are unchanged.

## Limitations

The model is an uncalibrated experimental engineering
formulation, not a complete Rothermel implementation.

Temperature is available but does not have a separate
rate multiplier.

The fuel factors are provisional and humidity is
only an atmospheric dryness proxy.
