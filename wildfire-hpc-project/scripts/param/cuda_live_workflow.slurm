#!/bin/bash -l

#SBATCH --job-name=wildfire-cuda-live
#SBATCH --partition=gpu
#SBATCH --nodelist=rdgpu01
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gres=gpu:1
#SBATCH --mem=8G
#SBATCH --time=00:10:00
#SBATCH --output=cuda-live-%j.log

set -eo pipefail

cd "$SLURM_SUBMIT_DIR"

module load compiler/gcc/12.3
module load cuda/12.3

export OMP_NUM_THREADS=1
export OMP_DYNAMIC=FALSE

echo "========== LIVE UNIVERSAL CUDA WORKFLOW =========="

hostname
date

python3 --version

nvidia-smi

OUTPUT="$PWD/live-run-$SLURM_JOB_ID"

python3 -u source/scripts/run_project.py cuda-live \
    --build-dir "$PWD/build" \
    --grid "$PWD/../inputs/nainital_grid_v1.bin" \
    --weather "$PWD/../inputs/nainital_weather_v1.bin" \
    --output "$OUTPUT"

echo ""
echo "========== LIVE WORKFLOW REPORT =========="

cat "$OUTPUT/workflow_report.json"

echo ""
echo "========== PRESERVE LIVE WORKFLOW EVIDENCE =========="

(
    cd "$OUTPUT"

    find . -type f ! -name SHA256SUMS -print0 \
        | sort -z \
        | xargs -0 sha256sum \
        > SHA256SUMS

    sha256sum -c SHA256SUMS
)

echo ""
echo "LIVE CUDA UNIVERSAL WORKFLOW PASSED"

date

