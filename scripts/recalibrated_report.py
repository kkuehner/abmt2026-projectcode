"""Build the Phase 1, 2, 3B and 4 reports for the recalibrated experiment."""

import argparse
import json
from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from phase2_report import delta, measure, observed_direction, plot_tendencies
from phase3b_plots import (
    DELAY, TIME_BIN, aggregate_congestion, plot_mode_share, plot_network_profiles, render_group_plots,
)
from phase3b_report import (
    EVENTS_FILE, NETWORK_FILE, plot_home_grid, plot_sweep, read_credits, read_trips,
    resident_groups, scenario_summary, summarize_credits, write_comparison,
)
from phase4_report import OUTCOMES, write_pair
from recalibrated_setup import DEFAULT_BUDGET, MODES, inside, read_boundary
from evaluate_matsim_fribourg import extract_link_congestion_from_events, parse_network_xml


FIXED = "fixed_10000"
HIGH = "dynamic_departure_10000"
EQUAL = f"budget_{DEFAULT_BUDGET}"
METRIC = "metric_budget"
REFERENCE_LABELS = {FIXED: "Fixed pricing, 10,000 credits", HIGH: "Dynamic pricing + time choice, 10,000"}


def output_path(batch, scenario):
    return batch / "runs" / scenario / "output"


def congestion_from(output):
    bins, _ = extract_link_congestion_from_events(
        str(output / EVENTS_FILE), parse_network_xml(str(output / NETWORK_FILE)),
    )
    if bins.empty:
        raise ValueError(f"No network congestion observations in {output}")
    return bins


def prepare(batch):
    bins = congestion_from(output_path(batch, "calibration_10000"))
    # Use a real 900-second step. The display-oriented bin_start_hour column
    # may be rounded in exported charts.
    prices = bins[["link_id", "tti"]].assign(time_bin_start_s=bins[TIME_BIN] * 900)
    prices[["link_id", "time_bin_start_s", "tti"]].to_csv(batch / "congestion.csv", index=False)


def manifest(batch, group):
    return pd.read_csv(batch / f"{group}.tsv", sep="\t", dtype=str).to_dict("records")


def measure_case(batch, scenario, budget):
    output = output_path(batch, scenario)
    run = output.parent
    bins = congestion_from(output)
    profile = aggregate_congestion(bins)
    peak = profile[TIME_BIN].between(28, 35) | profile[TIME_BIN].between(64, 75)
    delay = {
        "daily_delay_veh_h": profile[DELAY].sum(),
        "peak_delay_veh_h": profile.loc[peak, DELAY].sum(),
    }
    persons, trips = read_trips(output)
    credits = read_credits(output / "ITERS/it.60/60.mobility_credits_persons.csv.gz", persons)
    log = (run / "simulation.log").read_text()
    budget_used = re.search(r"(?:Fixed credit budget: |Equal credit budget: [^\n]*\) = )([\d.]+) credits/day", log)
    if budget == 0:
        if budget_used is None:
            raise ValueError(f"No calculated budget in {run / 'simulation.log'}")
        budget = float(budget_used[1])

    phase2 = measure(output, bins)
    phase2["base_budget"] = budget
    updates = [float(value) for value in re.findall(
        r"Dynamic pricing it\.\d+: [^\n]*mean change ([\d.]+) TTI", log,
    )]
    if updates:
        phase2["mean_tti_update"] = np.mean(updates)
        phase2["mean_last5_tti_update"] = np.mean(updates[-5:])
    results = batch / "metrics" / scenario
    results.mkdir(parents=True, exist_ok=True)
    profile.assign(scenario=scenario).to_csv(results / "network_profile.csv", index=False)
    (results / "summary.json").write_text(json.dumps(
        {"scenario": scenario, **scenario_summary(trips, delay, budget), **summarize_credits(credits)},
    ))
    (results / "sensitivity.json").write_text(json.dumps(phase2))


def load_metrics(batch, names):
    paths = [batch / "metrics" / name for name in names]
    rows = [json.loads((path / "summary.json").read_text()) for path in paths]
    summary = pd.DataFrame(rows).set_index("scenario")
    profiles = pd.concat([pd.read_csv(path / "network_profile.csv") for path in paths], ignore_index=True)
    return summary, profiles


def load_samples(bundle, batch, names):
    calibration = output_path(batch, "calibration_10000")
    residents, _ = read_trips(calibration)
    groups = resident_groups(residents, calibration, bundle / "scenario/fribourg_households.xml.gz")
    samples, credits = {}, {}
    for name in names:
        output = output_path(batch, name)
        persons, samples[name] = read_trips(output)
        if not persons.index.sort_values().equals(groups.index.sort_values()):
            raise ValueError(f"Resident sample changed in {output}")
        credits[name] = read_credits(
            output / "ITERS/it.60/60.mobility_credits_persons.csv.gz", persons,
            extra_columns=("budget_bonus",),
        )
    return groups, samples, credits


def report_sensitivity(batch, destination):
    entries = [
        *manifest(batch, "controls"), *manifest(batch, "sensitivity"), *manifest(batch, "budgets"),
    ]
    cases = {}
    for entry in entries:
        name = entry["scenario"]
        results = batch / "metrics" / name / "sensitivity.json"
        cases[name] = {"name": name, **entry, **json.loads(results.read_text())}
    groups = {}
    for case in cases.values():
        if case["parameter"] != "-":
            groups.setdefault(case["parameter"], []).append(case)
    groups["budget.credits"] = [
        dict(cases[f"budget_{budget}"], value=str(budget), control=EQUAL, control_value=str(DEFAULT_BUDGET))
        for budget in (17.0425, 31.4738)
    ]
    metrics = list(json.loads((batch / "metrics" / HIGH / "sensitivity.json").read_text()))
    rows = []
    for parameter, variants in groups.items():
        low, high = sorted(variants, key=lambda item: float(item["value"]))
        control = cases[low["control"]]
        for key in metrics:
            before, after_low, after_high = (item.get(key) for item in (control, low, high))
            if before is None or after_low is None or after_high is None:
                continue
            rows.append(dict(
                parameter=parameter, metric=key, control=control["name"],
                control_value=float(low["control_value"]), control_result=before,
                test_a_value=float(low["value"]), test_a_result=after_low, test_a_delta=delta(after_low, before),
                test_b_value=float(high["value"]), test_b_result=after_high, test_b_delta=delta(after_high, before),
                direction=observed_direction([after_low, before, after_high]),
            ))
    pd.DataFrame(cases.values()).to_csv(destination / "summary.csv", index=False)
    pd.DataFrame(rows).to_csv(destination / "tendencies.csv", index=False)
    plot_tendencies(destination, groups, cases)

    controls = [cases[entry["scenario"]] for entry in manifest(batch, "controls")]
    effects = pd.DataFrame(controls).set_index("scenario")
    for key in metrics:
        effects[f"{key}_delta_vs_fixed"] = effects[key] - effects.loc[FIXED, key]
    effects.to_csv(destination / "policy_components.csv")


def report_budgets(bundle, batch, destination):
    names = [entry["scenario"] for entry in manifest(batch, "budgets")]
    scenarios = [*REFERENCE_LABELS, *names]
    summary, profiles = load_metrics(batch, scenarios)
    groups, samples, credits = load_samples(bundle, batch, scenarios)
    summary["status"] = ["reference", "reference", *["complete"] * len(names)]
    comparisons = []
    for name in names:
        case = destination / name
        case.mkdir()
        summary.loc[[name]].to_csv(case / "summary.csv")
        profiles.loc[profiles["scenario"].eq(name)].to_csv(case / "network_delay_15min.csv", index=False)
        for reference in REFERENCE_LABELS:
            outcomes = write_comparison(samples[reference], samples[name], credits[name], groups, case, reference)
            comparisons.append(outcomes.assign(scenario=name, budget=summary.loc[name, "budget"], reference=reference))
    references = destination / "references"
    references.mkdir()
    summary.loc[list(REFERENCE_LABELS)].to_csv(references / "summary.csv")
    for reference in REFERENCE_LABELS:
        profiles.loc[profiles["scenario"].eq(reference)].to_csv(
            references / f"{reference}_network_delay.csv", index=False,
        )
        for key in OUTCOMES:
            before = summary.loc[reference, key]
            after = summary.loc[names, key]
            if key.endswith("share_pct"):
                unit, change = "pp", after - before
            else:
                unit, change = "pct", 100 * (after / before - 1) if before else np.nan
            summary.loc[names, f"{key}_change_{unit}_vs_{reference}"] = change

    summary.to_csv(destination / "summary.csv")
    combined = pd.concat(comparisons, ignore_index=True)
    combined.to_csv(destination / "who_changes_by_budget.csv", index=False)
    plot_sweep(summary.reset_index(), destination, REFERENCE_LABELS, "Recalibrated budget sweep")
    plot_home_grid(combined, destination, HIGH, "Changes by home area vs. 10,000 credits", single=False)
    render_group_plots(destination, REFERENCE_LABELS)
    plots = destination / "plots"
    plots.mkdir()
    profiles.to_csv(plots / "network_congestion_15min.csv", index=False)
    labels = {**REFERENCE_LABELS, **{name: f"{summary.loc[name, 'budget']:g} credits" for name in names}}
    plot_network_profiles(profiles, scenarios, labels, plots)
    plot_mode_share(summary, labels, plots)


def report_metric(bundle, batch, destination):
    names = [HIGH, EQUAL, METRIC]
    summary, profiles = load_metrics(batch, names)
    groups, samples, credits = load_samples(bundle, batch, names)
    bonus = credits[METRIC]["budget_bonus"].reindex(groups.index)
    poor_pt = groups["pt_access"].isin(["D", "No class recorded"])
    if not bonus.loc[poor_pt].all() or credits[EQUAL]["budget_bonus"].any() or credits[HIGH]["budget_bonus"].any():
        raise ValueError("Unexpected bonus eligibility")
    groups["bonus_eligibility"] = bonus.map({True: "Eligible", False: "Ineligible"})
    labels = {HIGH: "10,000 credits", EQUAL: "Equal budget", METRIC: "Metric budget"}
    summary.to_csv(destination / "summary.csv")
    profiles.to_csv(destination / "phase4_tti.csv", index=False)
    outcomes = []
    for policy, reference in ((METRIC, HIGH), (METRIC, EQUAL), (EQUAL, HIGH)):
        outcomes.append(write_pair(
            destination / f"{policy}_vs_{reference}", policy, reference, labels, summary, profiles, groups,
            samples[policy], samples[reference], credits[policy],
        ))
    pd.concat(outcomes, ignore_index=True).to_csv(destination / "who_changes_by_budget.csv", index=False)


def comparable_shares(output, polygon):
    home_columns = ["person", "home_coordinate_x", "home_coordinate_y", "home_x", "home_y"]
    persons = pd.read_csv(output / "output_persons.csv.gz", sep=";", dtype={"person": str}, usecols=home_columns)
    for axis in ("x", "y"):
        persons[f"home_{axis}"] = pd.to_numeric(persons[f"home_coordinate_{axis}"], errors="coerce").fillna(
            pd.to_numeric(persons[f"home_{axis}"], errors="coerce")
        )
    residents = persons.loc[
        [inside(polygon, x, y) for x, y in zip(persons["home_x"], persons["home_y"])], "person",
    ]
    trip_columns = ["person", "start_x", "start_y", "end_x", "end_y", "main_mode"]
    trips = pd.read_csv(output / "output_trips.csv.gz", sep=";", dtype={"person": str}, usecols=trip_columns)
    trips = trips.loc[trips["person"].isin(residents)].copy()
    start = [inside(polygon, x, y) for x, y in zip(trips["start_x"], trips["start_y"])]
    end = [inside(polygon, x, y) for x, y in zip(trips["end_x"], trips["end_y"])]
    external = trips.loc[~(np.array(start) & np.array(end)), "person"]
    positive = trips["start_x"].ne(trips["end_x"]) | trips["start_y"].ne(trips["end_y"])
    mode = trips.loc[~trips["person"].isin(external) & positive, "main_mode"].replace(
        {"ride": "car_passenger", "bicycle": "bike", "transit_walk": "walk"},
    )
    return mode.loc[mode.isin(MODES)].value_counts().reindex(MODES, fill_value=0)


def report_validation(bundle, batch, destination):
    targets = pd.read_csv(bundle / "microcensus_targets.csv").set_index("mode")
    polygon = read_boundary(bundle / "scenario/Boundary/fribourg_convexhull.shp")
    comparison = pd.DataFrame({"mikrozensus_pct": 100 * targets["share"]})
    for label, folder in (("old_baseline", bundle / "references/old_baseline"),
                          ("calibrated_10000", output_path(batch, "calibration_10000"))):
        counts = comparable_shares(folder, polygon)
        if not counts.sum():
            raise ValueError(f"No comparable trips in {folder}")
        comparison[f"{label}_trips"] = counts
        comparison[f"{label}_pct"] = 100 * counts / counts.sum()
        comparison[f"{label}_minus_mikrozensus_pp"] = comparison[f"{label}_pct"] - comparison["mikrozensus_pct"]
    comparison.to_csv(destination / "mode_shares_vs_mikrozensus.csv")
    columns = ["mikrozensus_pct", "old_baseline_pct", "calibrated_10000_pct"]
    axis = comparison[columns].rename(columns=dict(zip(columns, (
        "Mikrozensus", "Old baseline", "Recalibrated 10,000",
    )))).plot.bar(figsize=(9, 4), ylabel="Trips (%)", rot=0)
    axis.set_xlabel("")
    axis.figure.tight_layout()
    axis.figure.savefig(destination / "mode_shares_vs_mikrozensus.png", dpi=160)
    plt.close(axis.figure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "measure", "validation", "sensitivity", "budgets", "metric"))
    parser.add_argument("bundle", type=Path)
    parser.add_argument("batch", type=Path)
    parser.add_argument("args", nargs="*")
    options = parser.parse_args()
    command, bundle, batch = options.command, options.bundle, options.batch
    if command == "prepare":
        prepare(batch)
    elif command == "measure":
        name, budget = options.args
        measure_case(batch, name, float(budget))
    else:
        destination = Path(options.args[0])
        if command == "sensitivity":
            report_sensitivity(batch, destination)
        else:
            {"validation": report_validation, "budgets": report_budgets, "metric": report_metric}[
                command
            ](bundle, batch, destination)


if __name__ == "__main__":
    main()
