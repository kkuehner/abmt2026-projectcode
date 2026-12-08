#!/bin/bash -l
set -euo pipefail

command="${1:-}"
case "$command" in
    references|simulate|evaluate|collect)
        bundle="${2:?Bundle path required}"
        batch="${3:?Batch path required}"
        ;;
    *)
        bundle="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
        ;;
esac
script="$bundle/scripts/phase3b_euler.sh"
files=(output_persons.csv.gz output_trips.csv.gz output_network.xml.gz output_events.xml.gz)
iterations=60

require_file() {
    if [[ ! -s "$1" ]]; then
        printf 'Missing or empty file: %s\n' "$1" >&2
        exit 1
    fi
}

stage_reference() {
    local source="$1" target="$2" filename
    mkdir -p "$target"
    for filename in "${files[@]}"; do
        require_file "$source/$filename"
        cp "$source/$filename" "$target/"
    done
}

archive_path() {
    printf '%s/phase3b-results-%s.tar.gz\n' "$bundle" "${batch##*.}"
}

submit_report() {
    local evaluation="$1"
    sbatch --parsable --job-name=abmt-3b-report --mem-per-cpu=8G --time=00:30:00 \
        --dependency="afterany:${evaluation%%;*}" --output="$batch/logs/report-%j.log" \
        "$script" collect "$bundle" "$batch"
}

case "$command" in
    stage)
        target="${2:?Usage: bash scripts/phase3b_euler.sh stage DIRECTORY}"
        scenario="$bundle/runs/phase2_euler_tendencies_bundle/scenario"
        jar="$bundle/switzerland/target/switzerland-2.0.0.jar"
        congestion="$bundle/evaluation_baseline_tti_excl_bikes_qsim1s/csv_baseline/link_congestion_15min_bins.csv"
        require_file "$scenario/fribourg_config_fixed.xml"
        require_file "$scenario/fribourg_households.xml.gz"
        require_file "$jar"
        require_file "$congestion"
        if ! unzip -Z1 "$jar" | awk '
            $0 == "org/eqasim/switzerland/ch_cmdp/RunSimulation.class" { main = 1 }
            $0 == "org/eqasim/switzerland/ch_cmdp/departure_time/DepartureTimeChoiceModule.class" { phase3b = 1 }
            $0 == "org/matsim/core/controler/Controler.class" { matsim = 1 }
            END { exit !(main && phase3b && matsim) }
        '; then
            printf '%s\n' 'Build the standalone Phase 3B JAR before staging.' >&2
            exit 1
        fi
        mkdir "$target"
        mkdir "$target/scripts" "$target/scenario"
        rsync -a "$scenario/" "$target/scenario/"
        cp "$script" "$bundle/scripts/phase3b_report.py" "$bundle/scripts/phase3b_evaluation.md" "$target/scripts/"
        cp "$bundle/evaluate_matsim_fribourg.py" "$target/"
        cp "$jar" "$target/simulator.jar"
        cp "$congestion" "$target/congestion.csv"
        stage_reference "$bundle/simulation_output_baseline" "$target/references/baseline"
        stage_reference "$bundle/runs/phase3b_euler_23936449" "$target/references/credits_1000"
        printf '%s\t%s\n' scenario budget \
            budget_11.5916 11.5916 budget_17.0425 17.0425 budget_25.4405 25.4405 \
            budget_31.4738 31.4738 budget_42.7872 42.7872 > "$target/budgets.tsv"
        (
            cd "$target"
            export LC_ALL=C
            find . -type f ! -name SHA256SUMS -exec shasum -a 256 {} + > SHA256SUMS
        )
        printf 'Ready to upload: %s\n' "$target"
        exit 0
        ;;
    submit)
        cd "$bundle"
        require_file SHA256SUMS
        printf '%s\n' 'Verifying staged simulator, scenario, scripts and both references...'
        sha256sum --check --quiet SHA256SUMS
        python="${PHASE3B_PYTHON:-$HOME/abmt-phase2-tendencies-20261201-203437/.venv/bin/python}"
        if [[ ! -x "$python" ]]; then
            printf 'Evaluator Python is missing: %s\nSet PHASE3B_PYTHON to your Euler virtual environment interpreter.\n' "$python" >&2
            exit 1
        fi
        batch="$(mktemp -d "${SCRATCH:?Euler scratch path is required}/abmt-phase3b-budgets.XXXXXX")"
        mkdir "$batch/logs" "$batch/runs" "$batch/reports"
        cp budgets.tsv "$batch/"
        printf '%s\n' "$python" > "$batch/python-path.txt"
        printf 'Batch directory: %s\nResults archive: %s\n' "$batch" "$(archive_path)" | tee "$batch/jobs.txt"
        array="0-$(awk 'END { print NR-2 }' "$batch/budgets.tsv")%2"

        refs="$(sbatch --parsable --job-name=abmt-3b-refs --mem-per-cpu=8G --time=00:30:00 \
            --output="$batch/logs/references-%j.log" "$script" references "$bundle" "$batch")"
        printf 'Reference job %s\n' "$refs" | tee -a "$batch/jobs.txt"
        sims="$(sbatch --parsable --job-name=abmt-3b-budget --ntasks=1 --cpus-per-task=8 \
            --mem-per-cpu=4G --time=04:00:00 --array="$array" --dependency="afterok:${refs%%;*}" \
            --kill-on-invalid-dep=yes --output="$batch/logs/simulation-%A_%a.log" \
            "$script" simulate "$bundle" "$batch")"
        printf 'Simulation array %s\n' "$sims" | tee -a "$batch/jobs.txt"
        evals="$(sbatch --parsable --job-name=abmt-3b-eval --mem-per-cpu=8G --time=00:30:00 \
            --array="$array" --dependency="aftercorr:${sims%%;*}" --kill-on-invalid-dep=yes \
            --output="$batch/logs/evaluation-%A_%a.log" "$script" evaluate "$bundle" "$batch")"
        printf 'Evaluation array %s\n' "$evals" | tee -a "$batch/jobs.txt"
        report_job="$(submit_report "$evals")"
        printf 'Report job %s\n' "$report_job" | tee -a "$batch/jobs.txt"
        exit 0
        ;;
    retry-evaluation)
        batch="$(cd "${2:?Usage: bash scripts/phase3b_euler.sh retry-evaluation BATCH_DIRECTORY}" && pwd -P)"
        retry_tasks=()
        task=0
        while IFS=$'\t' read -r name _; do
            if [[ -f "$batch/runs/$name/simulation.ok" && ! -f "$batch/reports/$name/evaluation.ok" ]]; then
                retry_tasks+=("$task")
            fi
            task=$((task + 1))
        done < <(tail -n +2 "$batch/budgets.tsv")
        if [[ "${#retry_tasks[@]}" == 0 ]]; then
            printf '%s\n' 'No completed simulation has an evaluation to retry.'
            exit 0
        fi
        array="$(IFS=,; printf '%s' "${retry_tasks[*]}")%2"
        evals="$(sbatch --parsable --job-name=abmt-3b-eval --mem-per-cpu=8G --time=00:30:00 \
            --array="$array" --output="$batch/logs/evaluation-%A_%a.log" "$script" evaluate "$bundle" "$batch")"
        printf 'Evaluation retry array %s\n' "$evals" | tee -a "$batch/jobs.txt"
        report_job="$(submit_report "$evals")"
        printf 'Report job %s\n' "$report_job" | tee -a "$batch/jobs.txt"
        exit 0
        ;;
esac

case "$command" in
    references|evaluate|collect)
        module load stack/2024-06 python/3.12.8
        export MPLBACKEND=Agg
        export PYTHONDONTWRITEBYTECODE=1
        export MPLCONFIGDIR="$batch/matplotlib"
        python="$(cat "$batch/python-path.txt")"
        report="$bundle/scripts/phase3b_report.py"
        ;;
    simulate)
        module load stack/2024-06 openjdk/21.0.3_9
        ;;
    *)
        printf '%s\n' 'Use stage, submit, or retry-evaluation.' >&2
        exit 1
        ;;
esac

case "$command" in
    references)
        "$python" "$report" references "$bundle" "$batch"
        exit 0
        ;;
    collect)
        "$python" "$report" collect "$batch" "$batch/reports"
        cp "$batch/budgets.tsv" "$batch/jobs.txt" "$bundle/scripts/phase3b_evaluation.md" "$batch/reports/"
        if [[ -f "$batch/references/summary.csv" ]]; then
            mkdir -p "$batch/reports/references"
            cp "$batch/references/summary.csv" "$batch/references/"*_network_delay.csv "$batch/reports/references/"
        fi
        archive="$(archive_path)"
        staging_archive="$(mktemp "$bundle/.phase3b-results.XXXXXX")"
        tar -czf "$staging_archive" -C "$batch" reports
        mv "$staging_archive" "$archive"
        printf 'Results archive: %s\n' "$archive"
        exit 0
        ;;
esac

task="${SLURM_ARRAY_TASK_ID:?Array task required}"
IFS=$'\t' read -r name budget < <(sed -n "$((task + 2))p" "$batch/budgets.tsv")
run="$batch/runs/$name"
output="$run/output"
credits="$output/ITERS/it.$iterations/$iterations.mobility_credits_persons.csv.gz"

if [[ "$command" == simulate ]]; then
    mkdir "$run"
    cd "$run"
    log="$run/simulation.log"
    java -Djava.awt.headless=true -Xmx18g -cp "$bundle/simulator.jar" \
        org.eqasim.switzerland.ch_cmdp.RunSimulation \
        --config-path "$bundle/scenario/fribourg_config_fixed.xml" \
        --config:controller.outputDirectory "$output" \
        --config:controller.lastIteration "$iterations" \
        --config:global.randomSeed 518745 \
        --config:global.numberOfThreads 8 \
        --config:qsim.numberOfThreads 8 \
        --config:DiscreteModeChoice.enforceSinglePlan false \
        --config:mobilityCredits.enabled true \
        --config:mobilityCredits.budgetEnabled true \
        --config:mobilityCredits.dynamicPricing true \
        --config:mobilityCredits.congestionPath "$bundle/congestion.csv" \
        --config:departureTimeChoice.enabled true \
        --credit-parameter:budget.credits "$budget" \
        --credit-parameter:scarcity.weight 1.0 \
        --credit-parameter:scarcity.exponent 2.0 \
        --credit-parameter:carPassenger.occupancy 1.0 2>&1 | tee "$log"
    grep -Fq "Mobility credits it.$iterations:" "$log"
    grep -Fq "Departure time choice it.$iterations:" "$log"
    grep -Fq 'Dynamic pricing it.0:' "$log"
    grep -Fq 'shutdown completed' "$log"
    for file in "${files[@]}"; do
        require_file "$output/$file"
    done
    require_file "$credits"
    touch "$run/simulation.ok"
else
    [[ -f "$run/simulation.ok" ]]
    "$python" "$report" evaluate "$bundle" "$batch" "$name" "$budget" "$output" "$credits"
    touch "$batch/reports/$name/evaluation.ok"
fi
