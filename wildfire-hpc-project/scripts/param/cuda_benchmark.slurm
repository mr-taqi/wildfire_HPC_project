#!/bin/bash -l

#SBATCH --job-name=wildfire-cuda-benchmark
#SBATCH --partition=gpu
#SBATCH --nodelist=rdgpu01
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gres=gpu:1
#SBATCH --mem=8G
#SBATCH --time=00:15:00
#SBATCH --output=cuda-benchmark-%j.log

set -eo pipefail

cd "$SLURM_SUBMIT_DIR"

module load compiler/gcc/12.3
module load cuda/12.3

export LC_ALL=C
export OMP_NUM_THREADS=1
export OMP_DYNAMIC=FALSE

echo "========== FORMAL BENCHMARK ENVIRONMENT =========="

hostname
date

echo "Job ID: $SLURM_JOB_ID"

lscpu
nvidia-smi

echo ""
echo "========== VERIFY EXECUTABLES AND INPUTS =========="

sha256sum -c cuda-executables.sha256

sha256sum -c portable-sequential-executable.sha256

(
    cd inputs
    sha256sum -c ../historical-inputs.sha256
)

BENCH="benchmark-$SLURM_JOB_ID"

mkdir "$BENCH"

CSV="$BENCH/benchmark_measurements.csv"

echo "backend,repetition,warmup,setup_seconds,snapshot_seconds,propagation_seconds,simulation_seconds,audit_seconds,output_seconds,wall_seconds" \
    > "$CSV"

STATE_HASH="bc501812b40a24ed5ec8c32124080f02cd2f7fe0beecd3cf9251ab46e1da9de7"

ARRIVAL_HASH="84fb62d664981fafb4817a31c832f62576e73d6333c9b9bbbde5a17c3169d5b0"

field()
{
    awk -v key="$1" '
        index($0, key ": ") == 1 {
            value = substr($0, length(key) + 3)
            n++
        }
        END {
            if (n != 1 ||
                value !~ /^[0-9]+([.][0-9]+)?$/)
                exit 1
            print value
        }
    ' "$2"
}

run_case()
{
    local BACKEND="$1"
    local REP="$2"

    local WARMUP=0
    local EXE
    local MARKER

    if [ "$REP" -eq 0 ]
    then
        WARMUP=1
    fi

    if [ "$BACKEND" = "sequential" ]
    then
        EXE="./build/wildfire_portable_sequential_sim"

        MARKER="SEQUENTIAL HISTORICAL ENVIRONMENTAL SIMULATION PASSED"
    else
        EXE="./build/wildfire_cuda_environmental_sim"

        MARKER="CUDA HISTORICAL ENVIRONMENTAL SIMULATION PASSED"
    fi

    local DIR="$BENCH/${BACKEND}_r${REP}"

    mkdir "$DIR"

    echo ""
    echo "========== $BACKEND REPETITION $REP =========="

    TIMEFORMAT='%R'

    {
        time "$EXE" \
            inputs/nainital_grid_v1.bin \
            inputs/nainital_weather_v1.bin \
            1714122000 \
            1800 \
            30 \
            "$DIR/result" \
            > "$DIR/simulation.log" 2>&1

    } 2> "$DIR/wall_seconds.txt"

    grep -Fx "$MARKER" "$DIR/simulation.log"

    grep -Fx "Total cells: 9288592" "$DIR/simulation.log"

    grep -Fx "Completed updates: 60" "$DIR/simulation.log"

    grep -Fx "Final burning cells: 26880" "$DIR/simulation.log"

    (
        cd "$DIR"

        printf '%s  %s\n' \
            "$STATE_HASH" result_state.bin \
            "$ARRIVAL_HASH" result_arrival.bin \
            > expected_outputs.sha256

        sha256sum -c expected_outputs.sha256 \
            | tee output-verification.log

        # Remove only these two temporary benchmark outputs
        # after verifying their exact reference checksums.
        rm -- result_state.bin result_arrival.bin
    )

    local SETUP SNAPSHOT PROPAGATION SIMULATION
    local AUDIT OUTPUT WALL

    SETUP="$(field "Setup seconds" "$DIR/simulation.log")"

    SNAPSHOT="$(field "Weather snapshot seconds" "$DIR/simulation.log")"

    PROPAGATION="$(field "Propagation seconds" "$DIR/simulation.log")"

    SIMULATION="$(field "Simulation loop seconds" "$DIR/simulation.log")"

    AUDIT="$(field "Final audit seconds" "$DIR/simulation.log")"

    OUTPUT="$(field "Output seconds" "$DIR/simulation.log")"

    WALL="$(cat "$DIR/wall_seconds.txt")"

    awk -v p="$PROPAGATION" -v w="$WALL" \
        'BEGIN {exit !(p > 0 && w > 0)}'

    printf '%s,%s,%s,%s,%s,%s,%s,%s,%s,%s\n' \
        "$BACKEND" \
        "$REP" \
        "$WARMUP" \
        "$SETUP" \
        "$SNAPSHOT" \
        "$PROPAGATION" \
        "$SIMULATION" \
        "$AUDIT" \
        "$OUTPUT" \
        "$WALL" \
        >> "$CSV"

    echo "Propagation seconds: $PROPAGATION"
    echo "Application wall seconds: $WALL"
    echo "[PASS] Exact reference output checksums"
}

echo ""
echo "========== START REPEATED BENCHMARK EXECUTIONS =========="

for REP in 0 1 2 3 4 5
do
    if [ $((REP % 2)) -eq 0 ]
    then
        run_case sequential "$REP"
        run_case cuda "$REP"
    else
        run_case cuda "$REP"
        run_case sequential "$REP"
    fi
done

echo ""
echo "========== VERIFY COMPLETE BENCHMARK COVERAGE =========="

test "$(wc -l < "$CSV")" -eq 13

awk -F, '
    NR > 1 {
        if ($3 == 1) warmup++
        else measured++
        backend[$1]++
    }
    END {
        exit !(warmup == 2 && measured == 10 &&
               backend["sequential"] == 6 &&
               backend["cuda"] == 6)
    }
' "$CSV"

cat "$CSV"

echo ""
echo "========== PRESERVE BENCHMARK CHECKSUMS =========="

(
    cd "$BENCH"

    find . -type f -print0 \
        | sort -z \
        | xargs -0 sha256sum \
        > ../benchmark-files-$SLURM_JOB_ID.sha256

    sha256sum -c ../benchmark-files-$SLURM_JOB_ID.sha256
)

echo ""
echo "FORMAL CPU-CUDA BENCHMARK PASSED"

date

