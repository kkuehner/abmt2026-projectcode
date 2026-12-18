#!/bin/bash -l
set -euo pipefail

command="${1:-}"
case "$command" in
    calibrate|prepare|simulate|measure|report|collect)
        bundle="${2:?Bundle path required}"
        batch="${3:?Batch path required}"
        ;;
    *)
        bundle="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
        ;;
esac
script="$bundle/scripts/recalibrated_euler.sh"
iterations=60
files=(output_persons.csv.gz output_trips.csv.gz output_network.xml.gz output_events.xml.gz)
reports=(baseline policy_components sensitivity budget_sweep metric_budget)

require_file() {
    if [[ ! -s "$1" ]]; then
        printf 'Missing or empty file: %s\n' "$1" >&2
        exit 1
    fi
}

record_job() {
    printf '%s %s\n' "$1" "$2" | tee -a "$batch/jobs.txt"
}

job_id() {
    printf '%s' "${1%%;*}"
}

task_index() {
    awk -F '\t' -v scenario="$2" '$1 == scenario { print NR-2; found=1 } END { if (!found) exit 1 }' \
        "$batch/$1.tsv"
}

archive_path() {
    printf '%s/recalibrated-results-%s.tar.gz\n' "$bundle" "${batch##*.}"
}

load_python() {
    module load stack/2024-06 python/3.12.8
    export MPLBACKEND=Agg PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR="$batch/matplotlib"
    python="$(cat "$batch/python-path.txt")"
}

queue_report() {
    local name="$1" dependency="$2"
    sbatch --parsable --job-name="abmt-$name" --mem-per-cpu=12G --time=03:00:00 \
        --dependency="afterok:$dependency" --kill-on-invalid-dep=yes \
        --output="$batch/logs/$name-%j.log" "$script" report "$bundle" "$batch" "$name"
}

case "$command" in
    stage)
        target="${2:?Usage: bash scripts/recalibrated_euler.sh stage BUNDLE [MICROCENSUS_DIR] [SCENARIO_DIR]}"
        microcensus="${3:-$bundle/../download/microcensus}"
        scenario="${4:-$bundle/runs/phase4-euler-bundle/scenario}"
        jar="$bundle/switzerland/target/switzerland-2.0.0.jar"
        old="$bundle/simulation_output_baseline"
        seed_table="$bundle/evaluation_baseline_tti_excl_bikes_qsim1s/csv_baseline/link_congestion_15min_bins.csv"
        for input in "$microcensus/wege.csv" "$microcensus/etappen.csv" "$microcensus/zielpersonen.csv" \
            "$scenario/fribourg_config_fixed.xml" "$scenario/Boundary/fribourg_convexhull.shp" \
            "$scenario/fribourg_households.xml.gz" "$jar" "$seed_table"; do
            require_file "$input"
        done
        for file in "${files[@]}"; do
            require_file "$old/$file"
        done
        mkdir "$target"
        mkdir -p "$target/scripts" "$target/scenario" "$target/references/old_baseline"
        rsync -a --exclude=/simulation_output/ --exclude=.DS_Store "$scenario/" "$target/scenario/"
        for file in "${files[@]}"; do
            cp "$old/$file" "$target/references/old_baseline/"
        done
        for file in recalibrated_euler.sh recalibrated_setup.py recalibrated_report.py \
            phase2_report.py phase3b_report.py phase3b_plots.py phase4_report.py; do
            cp "$bundle/scripts/$file" "$target/scripts/"
        done
        cp "$bundle/evaluate_matsim_fribourg.py" "$target/"
        cp "$jar" "$target/simulator.jar"
        cp "$seed_table" "$target/seed_congestion.csv"
        git -C "$bundle" rev-parse HEAD > "$target/source-commit.txt"
        python3 "$target/scripts/recalibrated_setup.py" "$target" "$microcensus"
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
        sha256sum --check --quiet SHA256SUMS
        python="${RECALIBRATION_PYTHON:-$HOME/abmt-phase2-tendencies-20261201-203437/.venv/bin/python}"
        if [[ ! -x "$python" ]]; then
            printf 'Set RECALIBRATION_PYTHON to your Euler evaluator interpreter. Missing: %s\n' "$python" >&2
            exit 1
        fi
        batch="$(mktemp -d "${SCRATCH:?Euler scratch path is required}/abmt-recalibrated.XXXXXX")"
        mkdir "$batch"/{logs,runs,metrics,reports,work,matplotlib}
        cp "$bundle"/{controls,sensitivity,budgets,metric}.tsv "$batch/"
        printf '%s\n' "$python" > "$batch/python-path.txt"
        printf 'Batch directory: %s\nResults archive: %s\n' "$batch" "$(archive_path)" | tee "$batch/jobs.txt"

        simulation_resources=(--ntasks=1 --cpus-per-task=8 --mem-per-cpu=4G --time=04:00:00)
        alpha="$(sbatch --parsable --job-name=abmt-alpha "${simulation_resources[@]}" \
            --output="$batch/logs/calibration-%j.log" "$script" calibrate "$bundle" "$batch")"
        record_job "Alpha calibration" "$alpha"
        tti="$(sbatch --parsable --job-name=abmt-baseline-tti --mem-per-cpu=12G --time=01:30:00 \
            --dependency="afterok:$(job_id "$alpha")" --kill-on-invalid-dep=yes \
            --output="$batch/logs/prepare-%j.log" "$script" prepare "$bundle" "$batch")"
        record_job "Calibration congestion" "$tti"
        validation="$(queue_report baseline "$(job_id "$alpha")")"
        record_job "Baseline validation" "$validation"

        for group in controls sensitivity budgets metric; do
            last="$(awk 'END { print NR-2 }' "$batch/$group.tsv")"
            limit="${RECALIBRATION_SWEEP_CONCURRENCY:-8}"
            if [[ "$group" != sensitivity ]]; then limit=$((last + 1)); fi
            sim="$(sbatch --parsable --job-name="abmt-$group" "${simulation_resources[@]}" \
                --array="0-$last%$limit" --dependency="afterok:$(job_id "$tti")" --kill-on-invalid-dep=yes \
                --output="$batch/logs/$group-%A_%a.log" "$script" simulate "$bundle" "$batch" "$group")"
            record_job "$group simulation array" "$sim"
            evaluation="$(sbatch --parsable --job-name="abmt-$group-metrics" --mem-per-cpu=12G --time=01:30:00 \
                --array="0-$last%${RECALIBRATION_EVAL_CONCURRENCY:-5}" \
                --dependency="aftercorr:$(job_id "$sim")" --kill-on-invalid-dep=yes \
                --output="$batch/logs/$group-metrics-%A_%a.log" "$script" measure "$bundle" "$batch" "$group")"
            record_job "$group evaluation array" "$evaluation"
            printf -v "${group}_sim" '%s' "$(job_id "$sim")"
            printf -v "${group}_eval" '%s' "$(job_id "$evaluation")"
        done

        fixed_task="$(task_index controls fixed_10000)"
        combined_task="$(task_index controls dynamic_departure_10000)"
        equal_task="$(task_index budgets budget_25.4405)"
        components="$(queue_report policy_components "${controls_sim}_$fixed_task:${controls_sim}_$combined_task")"
        record_job "Phase 1 policy comparison" "$components"
        tendencies="$(queue_report sensitivity "$controls_eval:$sensitivity_eval:$budgets_eval")"
        record_job "Phase 2 tendencies" "$tendencies"
        sweep="$(queue_report budget_sweep "${controls_eval}_$fixed_task:${controls_eval}_$combined_task:$budgets_eval")"
        record_job "Phase 3B budget report" "$sweep"
        distribution="$(queue_report metric_budget "${controls_eval}_$combined_task:${budgets_eval}_$equal_task:$metric_eval")"
        record_job "Phase 4 distribution report" "$distribution"

        finished="$(job_id "$validation"):$(job_id "$components"):$(job_id "$tendencies"):$(job_id "$sweep"):$(job_id "$distribution")"
        collect="$(sbatch --parsable --job-name=abmt-results --mem-per-cpu=2G --time=01:00:00 \
            --dependency="afterany:$finished" --output="$batch/logs/collect-%j.log" \
            "$script" collect "$bundle" "$batch")"
        record_job "Archive job" "$collect"
        exit 0
        ;;
esac

case "$command" in
    calibrate)
        name=calibration_10000
        budget=10000 dynamic=false departure=false metric=false parameter=- value=-
        config="$bundle/scenario/fribourg_calibration.xml"
        congestion="$bundle/seed_congestion.csv"
        extra=()
        ;;
    simulate|measure)
        group="${4:?Run group required}"
        task="${SLURM_ARRAY_TASK_ID:?Array task required}"
        IFS=$'\t' read -r name budget dynamic departure metric _ parameter value _ \
            < <(sed -n "$((task + 2))p" "$batch/$group.tsv")
        config="$bundle/scenario/fribourg_policy.xml"
        congestion="$batch/congestion.csv"
        calibrated="$batch/runs/calibration_10000/output"
        mode_parameters="$calibrated/ITERS/it.$iterations/$iterations.mode_parameters.yml"
        extra=(
            --config:eqasim.modeParametersPath "$mode_parameters"
            --config:plans.inputPlansFile "$calibrated/output_plans.xml.gz"
            --config:network.inputNetworkFile "$calibrated/output_network.xml.gz"
        )
        ;;
esac

case "$command" in
    calibrate|simulate)
        module load stack/2024-06 openjdk/21.0.3_9
        run="$batch/runs/$name"
        output="$run/output"
        require_file "$congestion"
        if [[ "$command" == simulate ]]; then require_file "$mode_parameters"; fi
        case "$parameter" in
            -|budget.credits) ;;
            departureTimeChoice.shiftWindow_min)
                shifts=0
                for ((shift=30; shift<=value; shift+=30)); do shifts="$shifts,-$shift,$shift"; done
                extra+=(--config:departureTimeChoice.shifts_min "$shifts")
                ;;
            departureTimeChoice.*) extra+=(--config:"$parameter" "$value") ;;
            *) extra+=(--credit-parameter:"$parameter" "$value") ;;
        esac
        mkdir "$run"
        cd "$run"
        log="$run/simulation.log"
        java -Djava.awt.headless=true -Xmx18g -cp "$bundle/simulator.jar" \
            org.eqasim.switzerland.ch_cmdp.RunSimulation \
            --config-path "$config" \
            --config:controller.outputDirectory "$output" \
            --config:controller.lastIteration "$iterations" \
            --config:global.randomSeed 518745 \
            --config:global.numberOfThreads 8 \
            --config:qsim.numberOfThreads 8 \
            --config:DiscreteModeChoice.enforceSinglePlan false \
            --config:mobilityCredits.enabled true \
            --config:mobilityCredits.budgetEnabled true \
            --config:mobilityCredits.dynamicPricing "$dynamic" \
            --config:mobilityCredits.metricBudget "$metric" \
            --config:mobilityCredits.congestionPath "$congestion" \
            --config:departureTimeChoice.enabled "$departure" \
            --credit-parameter:budget.credits "$budget" \
            --credit-parameter:budget.bonusShare 0.15 \
            --credit-parameter:budget.bonusDistance_km 20.0 \
            --credit-parameter:budget.bonusPtClasses D,none,None \
            --credit-parameter:carPassenger.occupancy 1.0 \
            "${extra[@]}" 2>&1 | tee "$log"
        grep -Fq 'Network calibration is disabled' "$log"
        grep -Fq "Mobility credits it.$iterations:" "$log"
        grep -Fq 'shutdown completed' "$log"
        if [[ "$departure" == true ]]; then grep -Fq "Departure time choice it.$iterations:" "$log"; fi
        if [[ "$dynamic" == true ]]; then grep -Fq 'Dynamic pricing it.0:' "$log"; fi
        if [[ "$metric" == true ]]; then grep -Fq 'Metric-based credit budget' "$log"; fi
        for file in "${files[@]}"; do require_file "$output/$file"; done
        require_file "$output/ITERS/it.$iterations/$iterations.mobility_credits_persons.csv.gz"
        if [[ "$command" == calibrate ]]; then
            require_file "$output/ITERS/it.$iterations/$iterations.mode_parameters.yml"
            require_file "$output/output_plans.xml.gz"
        else
            require_file "$output/output_legs.csv.gz"
            require_file "$output/modestats.csv"
            if [[ -e "$output/ITERS/it.$iterations/$iterations.mode_parameters.yml" ]]; then
                printf 'Unexpected alpha calibration output in policy run: %s\n' "$name" >&2
                exit 1
            fi
        fi
        touch "$run/simulation.ok"
        ;;
    prepare)
        load_python
        "$python" -u "$bundle/scripts/recalibrated_report.py" prepare "$bundle" "$batch"
        require_file "$batch/congestion.csv"
        ;;
    measure)
        load_python
        [[ -f "$batch/runs/$name/simulation.ok" ]]
        "$python" -u "$bundle/scripts/recalibrated_report.py" measure "$bundle" "$batch" "$name" "$budget"
        ;;
    report)
        name="${4:?Report name required}"
        load_python
        destination="$(mktemp -d "$batch/work/$name.XXXXXX")"
        evaluator="$bundle/evaluate_matsim_fribourg.py"
        report="$bundle/scripts/recalibrated_report.py"
        case "$name" in
            baseline)
                "$python" -u "$evaluator" --sim_dir "$bundle/references/old_baseline" \
                    --compare_dir "$batch/runs/calibration_10000/output" \
                    --label_base 'Old baseline' --label_comp 'Recalibrated 10,000' --out_dir "$destination"
                "$python" -u "$report" validation "$bundle" "$batch" "$destination"
                cp "$batch/runs/calibration_10000/output/ITERS/it.$iterations/$iterations."{mode_parameters.yml,alphas.csv,shares.csv} \
                    "$destination/"
                ;;
            policy_components)
                "$python" -u "$evaluator" --sim_dir "$batch/runs/fixed_10000/output" \
                    --compare_dir "$batch/runs/dynamic_departure_10000/output" \
                    --label_base 'Fixed pricing, 10,000' --label_comp 'Dynamic pricing + time choice, 10,000' \
                    --out_dir "$destination"
                ;;
            sensitivity) "$python" -u "$report" sensitivity "$bundle" "$batch" "$destination" ;;
            budget_sweep) "$python" -u "$report" budgets "$bundle" "$batch" "$destination" ;;
            metric_budget) "$python" -u "$report" metric "$bundle" "$batch" "$destination" ;;
            *) printf 'Unknown report: %s\n' "$name" >&2; exit 1 ;;
        esac
        touch "$destination/report.ok"
        mv "$destination" "$batch/reports/$name"
        ;;
    collect)
        cp "$bundle"/{microcensus_targets.csv,source-commit.txt} "$batch/reports/"
        cp "$batch"/{jobs.txt,controls.tsv,sensitivity.tsv,budgets.tsv,metric.tsv} "$batch/reports/"
        mkdir -p "$batch/reports/configs"
        for config in "$batch"/runs/*/run_config.xml; do
            [[ -f "$config" ]] || continue
            run_dir="${config%/run_config.xml}"
            cp "$config" "$batch/reports/configs/${run_dir##*/}.xml"
        done
        if [[ -s "$batch/congestion.csv" ]]; then
            gzip -c "$batch/congestion.csv" > "$batch/reports/calibrated_congestion.csv.gz"
        fi
        incomplete=0
        for name in "${reports[@]}"; do
            if [[ ! -f "$batch/reports/$name/report.ok" ]]; then
                printf 'Report incomplete: %s\n' "$name" >&2
                incomplete=1
            fi
        done
        archive="$(archive_path)"
        pending="$(mktemp "$bundle/.recalibrated-results.XXXXXX")"
        tar -czf "$pending" -C "$batch" reports
        mv "$pending" "$archive"
        printf 'Results archive: %s\n' "$archive"
        exit "$incomplete"
        ;;
    *)
        printf '%s\n' 'Use stage BUNDLE [MICROCENSUS_DIR] [SCENARIO_DIR], then submit from the staged bundle on Euler.' >&2
        exit 1
        ;;
esac
