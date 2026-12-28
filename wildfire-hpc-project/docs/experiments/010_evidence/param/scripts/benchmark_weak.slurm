#!/bin/bash
#SBATCH --job-name=wf_mpi_weak
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=1
#SBATCH --time=00:10:00
#SBATCH --output=benchmarks/weak_%j.out
#SBATCH --error=benchmarks/weak_%j.err

set -euo pipefail

module load compiler/gcc/12.3
module load compiler/openmpi/4.1.5

cd "$SLURM_SUBMIT_DIR"

export LC_ALL=C
export OMP_NUM_THREADS=1

NODES="$SLURM_JOB_NUM_NODES"

BASE="$PWD/benchmarks/weak_job_${SLURM_JOB_ID}"

EXE="$PWD/build-mpi/wildfire_mpi_weak_scaling"

mkdir "$BASE"
mkdir "$BASE/logs"
mkdir "$BASE/memory"

echo "========== WEAK SCALING ENVIRONMENT =========="

{
    date -Is

    echo "Job ID: $SLURM_JOB_ID"
    echo "Nodes: $SLURM_JOB_NODELIST"
    echo "Allocated ranks: $SLURM_NTASKS"
    echo "Transport: OB1 + self,vader,tcp"

    lscpu

    g++ --version

    mpirun --version

    sha256sum "$EXE"

} > "$BASE/environment.txt"

if [ "$NODES" -eq 1 ]; then

    CONFIGS=(1 2 4)

elif [ "$NODES" -eq 2 ]; then

    CONFIGS=(2 4)

else

    exit 1

fi

CSV="$BASE/measurements.csv"

echo "nodes,ranks,repetition,warmup,cells_per_rank,global_cells,reached_per_rank,global_reached,propagation_seconds,max_rank_rss_kib,sum_rank_peak_rss_kib" \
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

    local LOG="$BASE/logs/$NAME.log"

    local MEMORY="$BASE/memory/$NAME"

    mkdir "$MEMORY"

    echo "========== $NAME =========="

    mpirun \
        --stdin none \
        --mca pml ob1 \
        --mca btl self,vader,tcp \
        --map-by "ppr:${PPN}:node" \
        --bind-to core \
        --report-bindings \
        -np "$P" \
        "$PWD/benchmark_rank.sh" \
        "$MEMORY" \
        "$EXE" \
        > "$LOG" 2>&1

    grep -q \
        "MPI WEAK SCALING TEST PASSED" \
        "$LOG"

    test "$(field 'MPI ranks' "$LOG")" = "$P"

    test "$(field 'Cells per rank' "$LOG")" = "524288"

    test "$(field 'Global cells' "$LOG")" = "$((524288 * P))"

    test "$(field 'Completed updates' "$LOG")" = "60"

    test "$(field 'Reached cells per rank' "$LOG")" = "252"

    test "$(field 'Global reached cells' "$LOG")" = "$((252 * P))"

    local PROP

    PROP="$(field 'Propagation seconds' "$LOG")"

    test "$(find "$MEMORY" -name '*.rss_kib' | wc -l)" -eq "$P"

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

    echo "$NODES,$P,$REP,$WARMUP,524288,$((524288*P)),252,$((252*P)),$PROP,$RSS" \
        >> "$CSV"

    echo "Propagation seconds: $PROP"

    echo "Memory KiB: $RSS"

    echo "[PASS] Weak scaling numerical accounting"

}

echo "========== WARM-UP EXECUTIONS =========="

for P in "${CONFIGS[@]}"
do

    run_case "$P" 0 1

done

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

echo "========== WEAK SCALING RESULTS =========="

cat "$CSV"

echo "ALL WEAK SCALING BENCHMARKS PASSED"
