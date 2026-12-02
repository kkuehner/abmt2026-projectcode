"""Prepare and summarize one-at-a-time Fribourg sensitivity runs."""

from collections import defaultdict
import csv
import gzip
import json
import math
from pathlib import Path
import re
import sys

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evaluate_matsim_fribourg import (  # noqa: E402
    extract_link_congestion_from_events,
    load_persons_and_trips,
    parse_network_xml,
)


SEED = 518745
SUFFIX = "occupancy_1.0_tti_excl_bikes_qsim1s"
BASE_BUDGET = 2 * (1 + 2 * math.log1p(10))
VARIATIONS = {
    # Parameter: (control value, two test values)
    "creditValue_CHF": (1, (0.5, 1.5)),
    "car.constant_credits": (1, (0.5, 1.5)),
    "car.distanceFactor_credits": (2, (1, 3)),
    "car.mediumCongestion_credits_km": (0.5, (0.25, 0.75)),
    "car.highCongestion_credits_km": (1, (0.75, 1.5)),
    "pt.constant_credits": (0.5, (0.25, 0.75)),
    "pt.peakFactor": (1.5, (1, 2)),
    "bike.constant_credits": (0.1, (0.05, 0.2)),
    "budget.ptTrips": (6, (3, 30)),
    "budget.carRoundTripOneWay_km": (10, (5, 20)),
    "scarcity.weight": (1, (0, 2)),
    "scarcity.exponent": (2, (1, 3)),
    "dynamic.smoothing": (0.3, (0.1, 0.6)),
}
MANIFEST_FIELDS = ("name", "parameter", "value", "control_value", "control", "dynamic", "fixed_budget")


def measure(output, congestion=None):
    persons, trips = load_persons_and_trips(output)
    legs = pd.read_csv(
        output / "output_legs.csv.gz", sep=";", dtype={"person": str},
        usecols=["person", "mode", "distance"],
    )
    driver_legs = legs["mode"].eq("car") & legs["person"].isin(persons["person_id"])
    if congestion is None:
        congestion, _ = extract_link_congestion_from_events(
            str(output / "output_events.xml.gz"),
            parse_network_xml(str(output / "output_network.xml.gz")),
        )
    peak = congestion["time_bin_15min"].between(28, 35) | congestion["time_bin_15min"].between(64, 75)
    mode_stats = pd.read_csv(output / "modestats.csv", sep=";")
    car_share = mode_stats.loc[mode_stats["iteration"].between(51, 60), "car"]
    if len(car_share) != 10:
        raise ValueError(f"Expected 10 late iterations in {output / 'modestats.csv'}")
    peak_trips = trips["departure_hour"].between(7, 8) | trips["departure_hour"].between(16, 18)
    short_trips = trips["crowfly_distance_km"] < 2
    long_trips = trips["crowfly_distance_km"] >= 20
    driver_trips = trips["mode"].eq("car")
    pt_trips = trips["mode_clean"].eq("Public Transport")
    metrics = {
        "driver_km": float(legs.loc[driver_legs, "distance"].sum() / 100),
        "driver_pct": float(driver_trips.mean() * 100),
        "driver_under_2km_pct": float(driver_trips[short_trips].mean() * 100),
        "driver_20km_plus_pct": float(driver_trips[long_trips].mean() * 100),
        "passenger_pct": float(trips["mode"].isin(["car_passenger", "ride"]).mean() * 100),
        "pt_pct": float(pt_trips.mean() * 100),
        "pt_peak_pct": float(pt_trips[peak_trips].mean() * 100),
        "pt_offpeak_pct": float(pt_trips[~peak_trips].mean() * 100),
        "bike_pct": float(trips["mode_clean"].eq("Bike").mean() * 100),
        "walk_pct": float(trips["mode_clean"].eq("Walk").mean() * 100),
        "daily_delay_veh_h": float(congestion["total_delay_veh_h"].sum()),
        "peak_delay_veh_h": float(congestion.loc[peak, "total_delay_veh_h"].sum()),
        "late_network_car_share_range_pp": float((car_share.max() - car_share.min()) * 100),
    }
    credit_file = output / "ITERS/it.60/60.mobility_credits_persons.csv.gz"
    if credit_file.exists():
        credits = pd.read_csv(credit_file, sep=";")
        if len(credits) != len(persons):
            raise ValueError(f"Expected one credit row per Fribourg resident in {credit_file}")
        metrics.update(
            raised_pct=float(credits["budget_raised"].mean() * 100),
            over_budget_pct=float(credits["over_budget"].mean() * 100),
            mean_credits=float(credits["credits_used"].mean()),
        )
    return metrics


def prepare(bundle, repo):
    baseline_eval = repo / "evaluation_baseline_tti_excl_bikes_qsim1s/csv_baseline"
    old_a = repo / f"runs/phase1a_{SUFFIX}/output"
    old_b = repo / f"runs/phase1b_{SUFFIX}/output"
    comparisons = (
        ("baseline", repo / "simulation_output_baseline", baseline_eval),
        ("reference_1a", old_a, repo / f"evaluation_baseline_vs_phase1a_{SUFFIX}/csv_policy"),
        ("reference_1b_D6", old_b, repo / f"evaluation_baseline_vs_phase1b_{SUFFIX}/csv_policy"),
    )
    references = []
    for name, output, evaluation in comparisons:
        metrics = measure(output, pd.read_csv(evaluation / "link_congestion_15min_bins.csv"))
        references.append(dict(name=name, status="reference", seed=SEED, **metrics))
    references[2]["base_budget"] = BASE_BUDGET
    (bundle / "references.json").write_text(json.dumps(references, indent=2) + "\n")

    with gzip.open(old_a / "ITERS/it.60/60.mobility_credits_persons.csv.gz", "rt") as source:
        credits = sorted(float(row["credits_used"]) for row in csv.DictReader(source, delimiter=";"))
    if not credits:
        raise ValueError("The 1a credit export contains no residents")
    with (bundle / "sweep.tsv").open("w", newline="") as manifest:
        writer = csv.writer(manifest, delimiter="\t", lineterminator="\n")
        writer.writerow(MANIFEST_FIELDS)
        writer.writerows([
            ("control_fixed", "control", "-", "-", "-", "false", BASE_BUDGET),
            ("control_dynamic", "control", "-", "-", "-", "true", BASE_BUDGET),
        ])
        for parameter, (control_value, levels) in VARIATIONS.items():
            dynamic = parameter == "dynamic.smoothing"
            control = "control_dynamic" if dynamic else "control_fixed"
            fixed_budget = 0 if parameter.startswith("budget.") else BASE_BUDGET
            for side, value in zip(("low", "high"), levels):
                writer.writerow((f"{parameter}_{side}", parameter, value, control_value,
                                 control, str(dynamic).lower(), fixed_budget))
        for percentile in (75, 95):
            budget = credits[math.ceil(percentile / 100 * len(credits)) - 1]
            writer.writerow((f"budget.credits_p{percentile}", "budget.credits", budget, BASE_BUDGET,
                             "control_fixed", "false", budget))


def run_metrics(output, log_path):
    metrics = measure(output)
    if "mean_credits" not in metrics:
        raise ValueError("Final credit output is missing")
    log = log_path.read_text()
    budget = re.search(r"(?:Fixed credit budget: |Equal credit budget: [^\n]*\) = )([\d.]+) credits/day", log)
    if budget is None:
        raise ValueError(f"Missing budget in {log_path}")
    metrics["base_budget"] = float(budget[1])
    updates = [float(u) for u in re.findall(r"Dynamic pricing it\.\d+: [^\n]*mean change ([\d.]+) TTI", log)]
    if updates:
        metrics["mean_tti_update"] = sum(updates) / len(updates)
        metrics["mean_last5_tti_update"] = sum(updates[-5:]) / min(len(updates), 5)
    return metrics


def collect(batch):
    results = batch / "results"
    historical = json.loads((batch.parent / "references.json").read_text())
    with (results / "sweep.tsv").open(newline="") as manifest:
        cases = {case["name"]: read_result(results, case) for case in csv.DictReader(manifest, delimiter="\t")}
    groups = defaultdict(list)
    for case in cases.values():
        if case["parameter"] != "control":
            groups[case["parameter"]].append(case)
    metrics = [k for k in historical[2] if k not in ("name", "status", "seed")]
    metrics += ["mean_tti_update", "mean_last5_tti_update"]
    rows = []
    for parameter, variants in groups.items():
        control = cases[variants[0]["control"]]
        control_value = float(variants[0]["control_value"])
        level_a, level_b = sorted(variants, key=lambda row: float(row["value"]))
        for key in metrics:
            if key.endswith("tti_update") and control["dynamic"] == "false":
                continue
            values = (control.get(key), level_a.get(key), level_b.get(key))
            levels = (control_value, float(level_a["value"]), float(level_b["value"]))
            direction = "incomplete"
            if all(v is not None and math.isfinite(v) for v in values):
                ordered = [v for _, v in sorted(zip(levels, values))]
                direction = observed_direction(ordered)
            rows.append(dict(
                parameter=parameter, metric=key, control_value=levels[0], control_result=values[0],
                test_a_value=levels[1], test_a_result=values[1], test_a_delta=delta(values[1], values[0]),
                test_b_value=levels[2], test_b_result=values[2], test_b_delta=delta(values[2], values[0]),
                direction=direction,
            ))

    completed = sum(case["status"] == "completed" for case in cases.values())
    complete_groups = sum(
        all(row["status"] == "completed" for row in [cases[variants[0]["control"]], *variants])
        for variants in groups.values()
    )
    summary = (f"{completed}/{len(cases)} simulations completed.\n"
               f"{complete_groups}/{len(groups)} parameters have a control and both test results.\n"
               "Tendencies describe one-at-a-time comparisons at seed 518745.\n"
               "For percentage-valued metrics, deltas are in percentage points.\n")
    (results / "summary.txt").write_text(summary)
    pd.DataFrame([*historical, *cases.values()]).to_csv(results / "summary.csv", index=False)
    pd.DataFrame(rows).to_csv(results / "tendencies.csv", index=False)
    plot_tendencies(results, groups, cases)
    print(summary, end="")


def delta(value, control):
    return value - control if value is not None and control is not None else None


def observed_direction(values):
    changes = [b - a for a, b in zip(values, values[1:]) if not math.isclose(a, b, abs_tol=1e-9)]
    if not changes:
        return "flat"
    if all(change > 0 for change in changes):
        return "increases"
    if all(change < 0 for change in changes):
        return "decreases"
    return "mixed"


def read_result(results, case):
    source = results / "metrics" / f"{case['name']}.json"
    if source.is_file():
        return dict(**case, status="completed", seed=SEED, **json.loads(source.read_text()))
    mode = "dynamic" if case["dynamic"] == "true" else "fixed"
    status = "missing or failed" if (results / "metrics" / f"smoke_{mode}.ok").exists() else "smoke failed"
    return dict(**case, status=status, seed=SEED)


def plot_tendencies(results, groups, cases):
    fig, axes = plt.subplots(math.ceil(len(groups) / 3), 3, figsize=(13, 14))
    for ax, (parameter, variants) in zip(axes.flat, groups.items()):
        control = cases[variants[0]["control"]]
        points = sorted([(float(variants[0]["control_value"]), control),
                         *((float(row["value"]), row) for row in variants)])
        for key, label in (("driver_km", "Driver km"), ("peak_delay_veh_h", "Peak delay")):
            if control.get(key, 0) > 0:
                ax.plot([value for value, _ in points],
                        [100 * (row.get(key, math.nan) / control[key] - 1) for _, row in points],
                        marker="o", label=label)
        ax.axhline(0, color="gray", linewidth=0.7)
        ax.set(title=parameter, ylabel="Change vs. control (%)", xticks=[x for x, _ in points])
    for ax in list(axes.flat)[len(groups):]:
        ax.set_visible(False)
    fig.legend(handles=[plt.Line2D([], [], color="C0", marker="o", label="Driver km"),
                        plt.Line2D([], [], color="C1", marker="o", label="Peak delay")], loc="upper center", ncol=2)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(results / "parameter_tendencies.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    command, *args = sys.argv[1:]
    if command == "prepare":
        prepare(*map(Path, args))
    elif command == "measure":
        run, log, output = map(Path, args)
        metrics = run_metrics(run, log)
        pending = output.with_suffix(".tmp")
        pending.write_text(json.dumps(metrics, indent=2) + "\n")
        pending.replace(output)
    elif command == "collect":
        collect(Path(args[0]))
    else:
        raise ValueError(f"Unknown command: {command}")
