# Experiment 001 - Sequential Synthetic Propagation

Date: 2026-12-18
Status: PASSED

## 1. Objective

Verify deterministic synchronous fire propagation
on a controlled synthetic grid containing
non-burnable barriers and excluded cells.

## 2. Experimental configuration

| Parameter | Value |
| --- | --- |
| Execution mode | Sequential C++ |
| Grid rows | 9 |
| Grid columns | 9 |
| Total cells | 81 |
| Burnable cells | 72 |
| Non-burnable cells | 5 |
| Excluded cells | 4 |
| Initial burning cells | 1 |
| Initial ignition | Row 4, column 2 |
| Barrier | Column 4, rows 2 through 6 |
| Excluded locations | Four corners |
| Simulation steps | 12 |
| Recorded snapshots | 13 |
| Neighbourhood | Four-neighbour |
| Update method | Synchronous double buffering |

Coordinates use zero-based indexing.

## 3. Initial grid

    X . . . . . . . X
    . . . . . . . . .
    . . . . # . . . .
    . . . . # . . . .
    . . F . # . . . .
    . . . . # . . . .
    . . . . # . . . .
    . . . . . . . . .
    X . . . . . . . X

Legend:

- . : Unburned
- F : Burning
- B : Burned
- # : Non-burnable
- X : Excluded

## 4. Observed results

The following values were recorded from the
actual standalone C++ simulation output.

| Timestep | Burning | Newly ignited | Unburned |
| ---: | ---: | ---: | ---: |
| 0 | 1 | Initial ignition | 71 |
| 1 | 5 | 4 | 67 |
| 2 | 12 | 7 | 60 |
| 3 | 20 | 8 | 52 |
| 4 | 28 | 8 | 44 |
| 5 | 36 | 8 | 36 |
| 6 | 40 | 4 | 32 |
| 7 | 46 | 6 | 26 |
| 8 | 54 | 8 | 18 |
| 9 | 63 | 9 | 9 |
| 10 | 68 | 5 | 4 |
| 11 | 71 | 3 | 1 |
| 12 | 72 | 1 | 0 |

All five non-burnable cells and all four
excluded cells remained unchanged.

## 5. Final grid

    X F F F F F F F X
    F F F F F F F F F
    F F F F # F F F F
    F F F F # F F F F
    F F F F # F F F F
    F F F F # F F F F
    F F F F # F F F F
    F F F F F F F F F
    X F F F F F F F X

## 6. Expected arrival timestep matrix

    X  5  4  5  6  7  8  9  X
    5  4  3  4  5  6  7  8  9
    4  3  2  3  #  7  8  9 10
    3  2  1  2  #  8  9 10 11
    2  1  0  1  #  9 10 11 12
    3  2  1  2  #  8  9 10 11
    4  3  2  3  #  7  8  9 10
    5  4  3  4  5  6  7  8  9
    X  5  4  5  6  7  8  9  X

The matrix represents expected shortest-path
arrival timesteps under the deterministic
four-neighbour transition rules.

The extended correctness test verified every
cell against this matrix at every snapshot.

This is a test reference matrix, not output
from a dedicated arrival-time tracking module.

## 7. Validation results

- All 12 requested timesteps completed.
- All 72 reachable burnable cells ignited.
- Non-burnable barrier preserved.
- Excluded cells preserved.
- No direct diagonal propagation.
- No within-timestep cascading.
- Total cell count remained constant.
- All 1053 expected cell-state comparisons passed.

## 8. Interpretation

The fire propagated around the barrier through
eligible neighbouring cells.

The target at row 4, column 5 first ignited at
timestep 9, despite being only three grid
positions away along the blocked direct path.

The experiment demonstrates computational
propagation correctness and spatial constraints.

## 9. Limitations

This experiment uses synthetic data and
unconditional neighbour ignition.

Computational timesteps do not represent
seconds, minutes or hours.

No runtime benchmark or physical predictive
accuracy claim is made.

## 10. Conclusion

The initial sequential deterministic wildfire
propagation baseline passed the controlled
synthetic experiment and complete spatial
state validation.


## 11. Arrival-time tracking validation - 2026-12-24

Status: PASSED IN DEBUG AND RELEASE

Section 6 preserves the original reference
matrix established on 2026-12-18.

A dedicated arrival-time tracking module has
since been implemented within FireState.

The actual standalone arrival matrix matches
all 81 entries of the original reference.

The extended experiment now verifies both
cell state and stored arrival at every snapshot.

| Validation | Result |
| --- | ---: |
| Snapshots | 13 |
| Cell-state comparisons | 1053 |
| Arrival-record comparisons | 1053 |
| Final matrix matches | 81/81 |
| Reached cells | 72 |
| Unreached cells | 0 |
| Non-burnable cells | 5 |
| Excluded cells | 4 |
| Unknown prior arrivals | 0 |
| Latest arrival timestep | 12 |

The cell at row 4, column 5 records its
first arrival at timestep 9.

Debug and Release simulation outputs are
byte-for-byte identical.

The results establish computational arrival
correctness for this synthetic experiment,
not physical predictive accuracy.

See [Arrival-Time Tracking](ARRIVAL_TIME_TRACKING.md).
