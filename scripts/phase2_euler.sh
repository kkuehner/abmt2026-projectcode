#!/bin/bash -l
set -euo pipefail

case "${1:-}" in
  run|report)
    # Slurm executes a copy from its spool, so use the submitted batch path.
    root="$(cd "${2:?Batch directory required}/.." && pwd -P)"
    ;;
  *)
    root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
    ;;
esac
script="$root/scripts/phase2_euler.sh"
seed=518745
iterations=60

case "${1:-}" in
  stage)
    bundle="${2:?Usage: bash scripts/phase2_euler.sh stage BUNDLE [SCENARIO_DIR]}"
    scenario="${3:-$root/../download/Fribourg_10pct}"
    test -s "$scenario/fribourg_config_fixed.xml"
    tti="$root/evaluation_baseline_tti_excl_bikes_qsim1s/csv_baseline/link_congestion_15min_bins.csv"
    jar="$root/switzerland/target/switzerland-2.0.0.jar"
    test -s "$tti" && test -s "$jar" || { echo "Build the JAR and generate the corrected TTI table first." >&2; exit 1; }
    mkdir "$bundle"
    mkdir "$bundle/scripts" "$bundle/scenario"
    rsync -a --exclude=/simulation_output/ --exclude='*Zone.Identifier' --exclude=.DS_Store \
      "$scenario/" "$bundle/scenario/"
    cp "$script" "$root/scripts/phase2_report.py" "$bundle/scripts/"
    cp "$root/evaluate_matsim_fribourg.py" "$bundle/"
    cp "$jar" "$bundle/simulator.jar"
    cp "$tti" "$bundle/congestion.csv"
    MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1 python "$root/scripts/phase2_report.py" prepare "$bundle" "$root"
    printf 'Ready to upload: %s\n' "$bundle"
    exit 0
    ;;
  submit)
    test -x "$root/.venv/bin/python" || { echo "Set up the Euler Python environment first." >&2; exit 1; }
    test -s "$root/sweep.tsv" && test -s "$root/simulator.jar" && test -s "$root/congestion.csv"
    batch="$(mktemp -d "$root/tendencies.XXXXXX")"
    mkdir -p "$batch/runs" "$batch/results/metrics" "$batch/results/logs"
    cp "$root/sweep.tsv" "$batch/results/sweep.tsv"
    last_task="$(awk 'END { print NR - 2 }' "$batch/results/sweep.tsv")"
    limit="${PHASE2_CONCURRENCY:-2}"
    resources=(--ntasks=1 --cpus-per-task=16 --mem-per-cpu=2G)
    logs="$batch/results/logs"
    smoke="$(sbatch --parsable "${resources[@]}" --time=00:20:00 --array="0-1%$limit" \
      --job-name=abmt-smoke --output="$logs/slurm-%A_%a.log" "$script" run "$batch" smoke)"
    printf 'Batch %s\nSmoke %s\n' "$batch" "$smoke"
    sweep="$(sbatch --parsable "${resources[@]}" --time=02:00:00 \
      --dependency="afterany:${smoke%%;*}" --array="0-$last_task%$limit" \
      --job-name=abmt-sweep --output="$logs/slurm-%A_%a.log" "$script" run "$batch" sweep)"
    printf 'Parameter sweep %s\n' "$sweep"
    final="$(sbatch --parsable --mem-per-cpu=2G --time=00:15:00 \
      --dependency="afterany:${sweep%%;*}" --job-name=abmt-report --output="$batch/report.slurm.log" \
      "$script" report "$batch")"
    printf 'Report job %s\nResults archive %s/results.tar.gz\n' "$final" "$batch"
    exit 0
    ;;
esac

command="${1:?Use stage or submit}"
batch="${2:?Batch directory required}"
module load stack/2024-06 openjdk/21.0.3_9 python/3.12.8
export MPLBACKEND=Agg
python="$root/.venv/bin/python"

if [[ "$command" == report ]]; then
  "$python" "$root/scripts/phase2_report.py" collect "$batch"
  tar -czf "$batch/results.tar.gz" -C "$batch" results
  exit 0
fi

phase="${3:?Phase required}"
task="${SLURM_ARRAY_TASK_ID:?Array task ID required}"
IFS=$'\t' read -r name parameter value _ _ dynamic budget < <(sed -n "$((task + 2))p" "$batch/results/sweep.tsv")
mode=fixed
if [[ "$dynamic" == true ]]; then mode=dynamic; fi
smoke_result="$batch/results/metrics/smoke_$mode.ok"
if [[ "$phase" == smoke ]]; then
  name="smoke_$mode"
  iterations=1
elif [[ ! -f "$smoke_result" ]]; then
  printf 'Skipping %s because the %s pricing smoke test did not pass.\n' "$name" "$mode" >&2
  exit 1
fi

credit_options=(--credit-parameter:carPassenger.occupancy 1.0 --credit-parameter:budget.credits "$budget")
if [[ "$parameter" != control && "$parameter" != budget.credits ]]; then
  credit_options+=("--credit-parameter:$parameter" "$value")
fi

run_dir="$batch/runs/$name"
mkdir "$run_dir"
cd "$run_dir"
log="$batch/results/logs/$name.log"
java -Djava.awt.headless=true -Xmx18g -cp "$root/simulator.jar" \
  org.eqasim.switzerland.ch_cmdp.RunSimulation \
  --config-path "$root/scenario/fribourg_config_fixed.xml" \
  --config:controller.outputDirectory "$run_dir/output" \
  --config:controller.lastIteration "$iterations" \
  --config:global.numberOfThreads "${SLURM_CPUS_PER_TASK:-16}" \
  --config:global.randomSeed "$seed" \
  --config:mobilityCredits.enabled true \
  --config:mobilityCredits.budgetEnabled true \
  --config:mobilityCredits.dynamicPricing "$dynamic" \
  --config:mobilityCredits.congestionPath "$root/congestion.csv" \
  "${credit_options[@]}" 2>&1 | tee "$log"
grep -Fq "Mobility credits it.$iterations:" "$log"
grep -Fq "shutdown completed" "$log"
if [[ "$dynamic" == true ]]; then grep -Fq "Dynamic pricing it.0:" "$log"; fi
if [[ "$phase" == smoke ]]; then
  touch "$smoke_result"
else
  "$python" "$root/scripts/phase2_report.py" measure "$run_dir/output" "$log" "$batch/results/metrics/$name.json"
fi
