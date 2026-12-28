#!/bin/bash
#SBATCH --job-name=wf_mpi_scale
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=1
#SBATCH --time=00:15:00
#SBATCH --output=benchmarks/strong_%j.out
#SBATCH --error=benchmarks/strong_%j.err

set -euo pipefail

module load compiler/gcc/12.3
module load compiler/openmpi/4.1.5

cd "$SLURM_SUBMIT_DIR"

export OMP_NUM_THREADS=1
export OMP_DYNAMIC=FALSE
export LC_ALL=C

NODES="$SLURM_JOB_NUM_NODES"

BASE="$PWD/benchmarks/job_${SLURM_JOB_ID}"

mkdir "$BASE"
mkdir "$BASE/logs"
mkdir "$BASE/memory"

GRID="$PWD/inputs/nainital_grid_v1.bin"

WEATHER="$PWD/inputs/nainital_weather_v1.bin"

EXE="$PWD/build-mpi/wildfire_mpi_environmental_sim"

echo "========== BENCHMARK ENVIRONMENT =========="

{
    date -Is
    echo "Job ID: $SLURM_JOB_ID"
    echo "Allocated nodes: $SLURM_JOB_NODELIST"
    echo "Allocated tasks: $SLURM_NTASKS"
    echo "Transport: OB1 + self,vader,tcp"

    scontrol show hostnames "$SLURM_JOB_NODELIST"

    lscpu

    g++ --version

    mpirun --version

    sha256sum "$EXE" "$GRID" "$WEATHER"

} > "$BASE/environment.txt"

cat "$BASE/environment.txt"

MAX_RANKS="${SLURM_NTASKS:?Missing task allocation}"

CONFIGS=()

if [ "$NODES" -eq 1 ]; then

    for P in 1 2 4 8 16 32 48
    do

        if [ "$P" -le "$MAX_RANKS" ]; then

            CONFIGS+=("$P")

        fi

    done

elif [ "$NODES" -eq 2 ]; then

    for P in 2 4 8 16 32 48 96
    do

        if [ "$P" -le "$MAX_RANKS" ]; then

            CONFIGS+=("$P")

        fi

    done

else

    echo "Unsupported node count"

    exit 1

fi

if [ "${#CONFIGS[@]}" -eq 0 ]; then

    echo "No valid MPI configuration"

    exit 1

fi

echo "Authorized job allocation: $MAX_RANKS"

echo "Selected process counts: ${CONFIGS[*]}"

CSV="$BASE/measurements.csv"

echo "nodes,ranks,repetition,warmup,propagation_seconds,simulation_loop_seconds,setup_seconds,max_rank_rss_kib,sum_rank_peak_rss_kib,final_reached" \
    > "$CSV"

field() {

    awk -F ': ' -v key="$1" \
        '$1 == key {print $2}' "$2"

}

run_case() {

    local P="$1"

    local REP="$2"

    local WARMUP="$3"

    local PPN=$((P / NODES))

    local NAME="n${NODES}_p${P}_r${REP}"

    local LOG="$BASE/logs/${NAME}.log"

    local MEMORY="$BASE/memory/$NAME"

    mkdir "$MEMORY"

    echo "========== $NAME =========="

    mpirun \
        --mca pml ob1 \
        --mca btl self,vader,tcp \
        --map-by "ppr:${PPN}:node" \
        --bind-to core \
        --report-bindings \
        -np "$P" \
        "$PWD/benchmark_rank.sh" \
        "$MEMORY" \
        "$EXE" \
        "$GRID" \
        "$WEATHER" \
        1714122000 \
        1800 \
        30 \
        > "$LOG" 2>&1

    grep -q \
        "MPI HISTORICAL ENVIRONMENTAL SIMULATION PASSED" \
        "$LOG"

    test "$(field 'Initial burning cells' "$LOG")" = "157"

    test "$(field 'Newly ignited cells' "$LOG")" = "26723"

    test "$(field 'Final burning cells' "$LOG")" = "26880"

    test "$(field 'Final unburned cells' "$LOG")" = "4676246"

    test "$(field 'Completed updates' "$LOG")" = "60"

    test "$(field 'Elapsed physical seconds' "$LOG")" = "1800.000000"

    test "$(field 'Output seconds' "$LOG")" = "0.000000"

    local PROP

    local LOOP

    local SETUP

    PROP="$(field 'Propagation seconds' "$LOG")"

    LOOP="$(field 'Simulation loop seconds' "$LOG")"

    SETUP="$(field 'Setup seconds' "$LOG")"

    local FILES

    FILES="$(find "$MEMORY" -name '*.rss_kib' | wc -l)"

    test "$FILES" -eq "$P"

    local RSS

    RSS="$(awk '
        NF != 1 || $1 !~ /^[0-9]+$/ || $1 <= 0 {
            bad=1
        }
        {
            sum += $1
            if ($1 > max) max=$1
        }
        END {
            if (bad || NR == 0) exit 1
            printf "%d,%d", max, sum
        }
    ' "$MEMORY"/*.rss_kib)"

    echo "$NODES,$P,$REP,$WARMUP,$PROP,$LOOP,$SETUP,$RSS,26880" \
        >> "$CSV"

    echo "Ranks: $P"

    echo "Propagation seconds: $PROP"

    echo "Memory KiB (maximum rank, sum of rank peaks): $RSS"

    echo "[PASS] Numerical accounting"

}

echo ""
echo "========== WARM-UP EXECUTIONS =========="

for P in "${CONFIGS[@]}"
do

    run_case "$P" 0 1

done

echo ""
echo "========== MEASURED EXECUTIONS =========="

for REP in 1 2 3 4 5
do

    if (( REP % 2 == 1 )); then

        for P in "${CONFIGS[@]}"
        do

            run_case "$P" "$REP" 0

        done

    else

        for ((I=${#CONFIGS[@]}-1; I>=0; I--))
        do

            run_case "${CONFIGS[$I]}" "$REP" 0

        done

    fi

done

echo ""
echo "========== BENCHMARK RESULTS =========="

cat "$CSV"

echo ""
echo "ALL STRONG SCALING BENCHMARKS PASSED"
