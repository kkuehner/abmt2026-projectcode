#!/bin/bash -l
set -euo pipefail

command="${1:-}"
case "$command" in
    simulate|evaluate)
        bundle="${2:?Bundle path required}"
        batch="${3:?Batch path required}"
        ;;
    *)
        bundle="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
        ;;
esac
script="$bundle/scripts/phase4_euler.sh"
iterations=60
files=(output_persons.csv.gz output_trips.csv.gz output_network.xml.gz output_events.xml.gz)

require_file() {
    if [[ ! -s "$1" ]]; then
        printf 'Missing or empty file: %s\n' "$1" >&2
        exit 1
    fi
}

submit_evaluation() {
    sbatch --parsable --job-name=abmt-4-eval --cpus-per-task=1 --mem-per-cpu=12G --time=02:00:00 \
        --output="$batch/logs/evaluation-%j.log" "$@" "$script" evaluate "$bundle" "$batch"
}

archive_path() {
    printf '%s/phase4-results-%s.tar.gz\n' "$bundle" "${batch##*.}"
}

case "$command" in
    stage)
        target="${2:?Usage: bash scripts/phase4_euler.sh stage BUNDLE [SCENARIO_DIR]}"
        scenario="${3:-$bundle/runs/phase3b-budget-bundle/scenario}"
        baseline="$bundle/simulation_output_baseline"
        jar="$bundle/switzerland/target/switzerland-2.0.0.jar"
        congestion="$bundle/evaluation_baseline_tti_excl_bikes_qsim1s/csv_baseline/link_congestion_15min_bins.csv"
        for file in "$scenario/fribourg_config_fixed.xml" "$scenario/fribourg_households.xml.gz" \
            "$baseline/output_persons.csv.gz" "$baseline/output_trips.csv.gz" "$jar" "$congestion"; do
            require_file "$file"
        done
        if ! unzip -Z1 "$jar" | awk '
            $0 == "org/eqasim/switzerland/ch_cmdp/RunSimulation.class" { main = 1 }
            $0 == "org/eqasim/switzerland/ch_cmdp/mobility_credits/MetricCreditBudget.class" { phase4 = 1 }
            $0 == "org/matsim/core/controler/Controler.class" { matsim = 1 }
            END { exit !(main && phase4 && matsim) }
        '; then
            printf '%s\n' 'Build the standalone JAR with mvn -Pstandalone -pl switzerland -am package -DskipTests.' >&2
            exit 1
        fi
        mkdir "$target"
        mkdir -p "$target/scripts" "$target/scenario" "$target/references/baseline"
        rsync -a --exclude=/simulation_output/ --exclude=.DS_Store "$scenario/" "$target/scenario/"
        cp "$script" "$bundle/scripts/phase4_report.py" "$bundle/scripts/phase3b_report.py" \
            "$bundle/scripts/phase3b_plots.py" "$target/scripts/"
        cp "$bundle/evaluate_matsim_fribourg.py" "$target/"
        cp "$baseline/output_persons.csv.gz" "$baseline/output_trips.csv.gz" "$target/references/baseline/"
        cp "$jar" "$target/simulator.jar"
        cp "$congestion" "$target/congestion.csv"
        printf '%s\t%s\t%s\t%s\n' scenario budget metric_budget label \
            credits_1000 1000 false '1,000 credits' \
            equal_budget 25.4405 false 'Equal budget' \
            metric_budget 25.4405 true 'Metric budget' > "$target/cases.tsv"
        git -C "$bundle" rev-parse HEAD > "$target/source-commit.txt"
        (
            cd "$target"
            export LC_ALL=C
            find . -type f ! -name SHA256SUMS -exec shasum -a 256 {} + > SHA256SUMS
        )
        printf 'Ready to upload: %s\n' "$target"
        ;;
    submit)
        cd "$bundle"
        require_file SHA256SUMS
        sha256sum --check --quiet SHA256SUMS
        python="${PHASE4_PYTHON:-$HOME/abmt-phase2-tendencies-20261201-203437/.venv/bin/python}"
        if [[ ! -x "$python" ]]; then
            printf 'Evaluator Python is missing: %s\nSet PHASE4_PYTHON to your Euler virtual environment interpreter.\n' "$python" >&2
            exit 1
        fi
        batch="$(mktemp -d "${SCRATCH:?Euler scratch path is required}/abmt-phase4.XXXXXX")"
        mkdir "$batch/runs" "$batch/logs"
        cp cases.tsv source-commit.txt "$batch/"
        printf '%s\n' "$python" > "$batch/python-path.txt"
        printf 'Batch directory: %s\nResults archive: %s\n' "$batch" "$(archive_path)" | tee "$batch/jobs.txt"
        sims="$(sbatch --parsable --job-name=abmt-4-sim --ntasks=1 --cpus-per-task=8 \
            --mem-per-cpu=4G --time=04:00:00 --array="0-2%${PHASE4_CONCURRENCY:-2}" \
            --output="$batch/logs/simulation-%A_%a.log" "$script" simulate "$bundle" "$batch")"
        printf 'Simulation array %s\n' "$sims" | tee -a "$batch/jobs.txt"
        evaluation="$(submit_evaluation --dependency="afterok:${sims%%;*}" --kill-on-invalid-dep=yes)"
        printf 'Evaluation job %s\n' "$evaluation" | tee -a "$batch/jobs.txt"
        ;;
    retry-evaluation)
        batch="$(cd "${2:?Usage: bash scripts/phase4_euler.sh retry-evaluation BATCH_DIRECTORY}" && pwd -P)"
        for name in credits_1000 equal_budget metric_budget; do
            if [[ ! -f "$batch/runs/$name/simulation.ok" ]]; then
                printf 'Simulation incomplete: %s\n' "$name" >&2
                exit 1
            fi
        done
        evaluation="$(submit_evaluation)"
        printf 'Evaluation retry %s\n' "$evaluation" | tee -a "$batch/jobs.txt"
        ;;
    simulate)
        module load stack/2024-06 openjdk/21.0.3_9
        task="${SLURM_ARRAY_TASK_ID:?Array task required}"
        IFS=$'\t' read -r name budget metric_budget _ < <(sed -n "$((task + 2))p" "$batch/cases.tsv")
        run="$batch/runs/$name"
        output="$run/output"
        mkdir "$run"
        cd "$run"
        log="$run/simulation.log"
        # Fribourg stores missing OVGK as the literal string "None".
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
            --config:mobilityCredits.metricBudget "$metric_budget" \
            --config:mobilityCredits.congestionPath "$bundle/congestion.csv" \
            --config:departureTimeChoice.enabled true \
            --config:departureTimeChoice.earlyPenalty_CHF_h 18.0 \
            --config:departureTimeChoice.latePenalty_CHF_h 36.0 \
            --credit-parameter:budget.credits "$budget" \
            --credit-parameter:budget.bonusShare 0.15 \
            --credit-parameter:budget.bonusDistance_km 20.0 \
            --credit-parameter:budget.bonusPtClasses D,none,None \
            --credit-parameter:budget.ptClassAttribute ovgk \
            --credit-parameter:scarcity.weight 1.0 \
            --credit-parameter:scarcity.exponent 2.0 \
            --credit-parameter:carPassenger.occupancy 1.0 2>&1 | tee "$log"
        grep -Fq "Mobility credits it.$iterations:" "$log"
        grep -Fq "Departure time choice it.$iterations:" "$log"
        grep -Fq 'Dynamic pricing it.0:' "$log"
        grep -Fq 'shutdown completed' "$log"
        if [[ "$metric_budget" == true ]]; then
            grep -Fq 'Metric-based credit budget' "$log"
        fi
        for file in "${files[@]}"; do
            require_file "$output/$file"
        done
        require_file "$output/ITERS/it.$iterations/$iterations.mobility_credits_persons.csv.gz"
        touch "$run/simulation.ok"
        ;;
    evaluate)
        module load stack/2024-06 python/3.12.8
        work="$(mktemp -d "$batch/evaluation.XXXXXX")"
        export MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR="$work/matplotlib"
        mkdir "$work/reports"
        python="$(cat "$batch/python-path.txt")"
        "$python" -u "$bundle/scripts/phase4_report.py" "$bundle" "$batch" "$work/reports" "$iterations"
        cp "$batch/cases.tsv" "$batch/jobs.txt" "$batch/source-commit.txt" "$work/reports/"
        for name in credits_1000 equal_budget metric_budget; do
            cp "$batch/runs/$name/run_config.xml" "$work/reports/$name.run_config.xml"
        done
        archive="$(archive_path)"
        staging_archive="$(mktemp "$bundle/.phase4-results.XXXXXX")"
        tar -czf "$staging_archive" -C "$work" reports
        mv "$staging_archive" "$archive"
        printf 'Results archive: %s\n' "$archive"
        ;;
    *)
        printf '%s\n' 'Use stage, submit, or retry-evaluation.' >&2
        exit 1
        ;;
esac
