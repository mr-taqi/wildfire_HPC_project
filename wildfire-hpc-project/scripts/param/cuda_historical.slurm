#!/bin/bash -l

#SBATCH --job-name=wildfire-cuda-historical
#SBATCH --partition=gpu
#SBATCH --nodelist=rdgpu01
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gres=gpu:1
#SBATCH --mem=8G
#SBATCH --time=00:10:00
#SBATCH --output=cuda-historical-%j.log

set -eo pipefail

cd "$SLURM_SUBMIT_DIR"

echo "========== HISTORICAL CUDA SIMULATION =========="

hostname
date

echo "Job ID: $SLURM_JOB_ID"

module load compiler/gcc/12.3
module load cuda/12.3

echo ""
echo "========== GPU HARDWARE =========="

nvidia-smi

echo ""
echo "========== EXECUTABLE INTEGRITY =========="

sha256sum -c cuda-executables.sha256

echo ""
echo "========== HISTORICAL DATA INTEGRITY =========="

(
    cd inputs
    sha256sum -c ../historical-inputs.sha256
)

echo ""
echo "========== CREATE HISTORICAL OUTPUT DIRECTORY =========="

OUTPUT="historical-$SLURM_JOB_ID"

mkdir "$OUTPUT"

echo ""
echo "========== EXECUTE FULL NAINITAL CUDA SIMULATION =========="

./build/wildfire_cuda_environmental_sim \
    inputs/nainital_grid_v1.bin \
    inputs/nainital_weather_v1.bin \
    1714122000 \
    1800 \
    30 \
    "$OUTPUT/result" \
    2>&1 | tee "$OUTPUT/simulation.log"

echo ""
echo "========== VERIFY HISTORICAL CORRECTNESS =========="

grep -Fx \
    "CUDA HISTORICAL ENVIRONMENTAL SIMULATION PASSED" \
    "$OUTPUT/simulation.log"

grep -Fx \
    "Total cells: 9288592" \
    "$OUTPUT/simulation.log"

grep -Fx \
    "Completed updates: 60" \
    "$OUTPUT/simulation.log"

grep -Fx \
    "Final burning cells: 26880" \
    "$OUTPUT/simulation.log"

echo ""
echo "========== VERIFY OUTPUT ARRAY SIZES =========="

test "$(stat -c%s "$OUTPUT/result_state.bin")" = "9288592"

test "$(stat -c%s "$OUTPUT/result_arrival.bin")" = "37154368"

ls -lh "$OUTPUT/"

echo ""
echo "========== PRESERVE HISTORICAL OUTPUT CHECKSUMS =========="

(
    cd "$OUTPUT"

    sha256sum \
        result_state.bin \
        result_arrival.bin \
        simulation.log \
        > SHA256SUMS

    sha256sum -c SHA256SUMS
)

echo ""
echo "CUDA HISTORICAL VALIDATION JOB PASSED"

date

