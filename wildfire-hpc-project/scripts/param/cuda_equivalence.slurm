#!/bin/bash -l

#SBATCH --job-name=wildfire-cuda-equivalence
#SBATCH --partition=gpu
#SBATCH --nodelist=rdgpu01
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gres=gpu:1
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=cuda-equivalence-%j.log

set -eo pipefail

cd "$SLURM_SUBMIT_DIR"

echo "========== CUDA EQUIVALENCE VALIDATION =========="

hostname
date

echo "Job ID: $SLURM_JOB_ID"
echo "CUDA visible devices: ${CUDA_VISIBLE_DEVICES:-Unset}"

module load compiler/gcc/12.3
module load cuda/12.3

echo ""
echo "========== EXECUTABLE INTEGRITY =========="

sha256sum -c cuda-executables.sha256

echo ""
echo "========== RUNTIME LIBRARY VALIDATION =========="

LIBRARIES="$(ldd build/test_environmental_cuda)"

printf '%s\n' "$LIBRARIES"

if grep -q 'not found' <<< "$LIBRARIES"
then
    echo "[FAIL] Missing runtime library"
    exit 1
fi

echo ""
echo "========== EXECUTE CPU-GPU EQUIVALENCE TESTS =========="

./build/test_environmental_cuda

echo ""
echo "CUDA SYNTHETIC VALIDATION JOB PASSED"

date

