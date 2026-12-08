#!/bin/bash -l
#SBATCH --job-name=abmt-3b-tti
#SBATCH --mem-per-cpu=8G
#SBATCH --time=00:45:00
#SBATCH --output=phase3b-tti-%j.log
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
module load stack/2024-06 python/3.12.8
export MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1
python="$HOME/abmt-phase2-tendencies-20261201-203437/.venv/bin/python"
"$python" -u scripts/phase3b_plots.py euler-profiles "${1:?Sweep batch path required}" "${2:?Output CSV required}"
