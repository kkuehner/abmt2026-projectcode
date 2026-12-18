"""Produce the three Phase 4 comparisons using the Phase 3B evaluation metrics."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from phase3b_plots import (
    BUDGET_METRICS,
    DELAY,
    GROUP_METRICS,
    GROUPS,
    PALETTE,
    SHORT_GROUP_LABELS,
    TIME_BIN,
    aggregate_congestion,
    despine,
    plot_mode_share,
    plot_network_profiles,
)
from phase3b_report import (
    EVENTS_FILE,
    NETWORK_FILE,
    SAMPLE_FACTOR,
    plot_home_grid,
    read_credits,
    read_trips,
    resident_groups,
    scenario_summary,
    summarize_credits,
    write_comparison,
)
from evaluate_matsim_fribourg import extract_link_congestion_from_events, parse_network_xml


COMPARISONS = (
    ("metric_budget", "credits_1000"),
    ("metric_budget", "equal_budget"),
    ("equal_budget", "credits_1000"),
)
OUTCOMES = {
    "driver_share_pct": "Resident driver share (%)",
    "driver_km": "Resident driver distance (km)",
    "daily_delay_veh_h": "Daily network delay (veh·h)",
    "peak_delay_veh_h": "Peak network delay (veh·h)",
}
GROUP_LABELS = {**GROUPS, "bonus_eligibility": ("Phase 4 bonus eligibility", ["Eligible", "Ineligible"])}


def plot_budget_response(summary, labels, destination):
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), constrained_layout=True)
    names = [labels[scenario] for scenario in summary.index]
    for axis, (metric, title) in zip(axes.flat, OUTCOMES.items()):
        axis.bar(names, summary[metric], color=PALETTE[:2])
        axis.set_ylabel(title)
        despine(axis)
    fig.savefig(destination / "budget_response.png", dpi=160)
    plt.close(fig)


def plot_groups(outcomes, title, destination):
    destination.mkdir()
    for dimension, (label, order) in GROUP_LABELS.items():
        values = outcomes.loc[outcomes["dimension"].eq(dimension)].set_index("group")
        ordered = [group for group in order if group in values.index]
        values = values.reindex(ordered + sorted(set(values.index) - set(ordered)))
        names = [SHORT_GROUP_LABELS.get(group, group) for group in values.index]
        fig, axes = plt.subplots(3, 2, figsize=(12, 8.5), constrained_layout=True)
        fig.suptitle(f"{label}\n{title}")
        for axis, (metric, axis_label, _) in zip(axes.flat, GROUP_METRICS + BUDGET_METRICS):
            numbers = values[metric].dropna()
            positions = values.index.get_indexer(numbers.index)
            axis.barh(positions, numbers, color=PALETTE[1])
            axis.set_yticks(np.arange(len(names)), names)
            axis.invert_yaxis()
            axis.set_xlabel(axis_label.replace("\n", " · "))
            despine(axis)
        fig.savefig(destination / f"{dimension}.png", dpi=160)
        plt.close(fig)


def write_pair(pair, policy, reference, labels, summary, profiles, groups,
               policy_trips, reference_trips, credits):
    title = f"{labels[policy]} vs. {labels[reference]}"
    plots = pair / "plots"
    plots.mkdir(parents=True)
    outcomes = write_comparison(reference_trips, policy_trips, credits, groups, pair, reference).assign(
        scenario=policy, budget=summary.loc[policy, "budget"], reference=reference,
    )
    outcomes.to_csv(pair / "who_changes_by_budget.csv", index=False)

    scenarios = [reference, policy]
    pair_summary = summary.loc[scenarios].copy()
    pair_summary["status"] = ["reference", "complete"]
    for metric in OUTCOMES:
        before, after = pair_summary[metric]
        if metric.endswith("share_pct"):
            unit, change = "pp", after - before
        else:
            unit, change = "pct", 100 * (after / before - 1) if before else np.nan
        pair_summary.loc[policy, f"{metric}_change_{unit}_vs_{reference}"] = change
    pair_summary.to_csv(pair / "summary.csv")
    pair_profile = profiles.loc[profiles["scenario"].isin(scenarios)]
    pair_profile.to_csv(plots / "network_congestion_15min.csv", index=False)
    for scenario in scenarios:
        pair_profile.loc[pair_profile["scenario"].eq(scenario), [TIME_BIN, DELAY]].to_csv(
            pair / f"{scenario}_network_delay_15min.csv", index=False,
        )

    plot_budget_response(pair_summary, labels, pair)
    plot_home_grid(outcomes, pair, reference, comparison_title=f"Changes by home area\n{title}")
    plot_groups(outcomes, title, pair / "group_plots")
    plot_network_profiles(pair_profile, scenarios, labels, plots)
    plot_mode_share(pair_summary, labels, plots)
    return outcomes


def evaluate(bundle, batch, destination, iteration):
    cases = pd.read_csv(batch / "cases.tsv", sep="\t")
    labels = dict(zip(cases["scenario"], cases["label"]))
    baseline = bundle / "references/baseline"
    groups = resident_groups(read_trips(baseline)[0], baseline, bundle / "scenario/fribourg_households.xml.gz")
    trips_by_case, credits_by_case, summaries, profiles = {}, {}, [], []
    for case in cases.itertuples(index=False):
        print(f"Evaluating {case.label}", flush=True)
        run = batch / "runs" / case.scenario
        if not (run / "simulation.ok").is_file():
            raise FileNotFoundError(f"Simulation did not finish: {run}")
        output = run / "output"
        persons, trips = read_trips(output)
        if len(persons) != len(groups) or not persons.index.isin(groups.index).all():
            raise ValueError(f"Resident population differs from the Phase 0 population in {output}")
        credits = read_credits(
            output / f"ITERS/it.{iteration}/{iteration}.mobility_credits_persons.csv.gz",
            persons, extra_columns=("budget_bonus",),
        )
        if credits["budget_bonus"].any() != (case.scenario == "metric_budget"):
            raise ValueError(f"Unexpected Phase 4 bonus eligibility in {case.scenario}")
        bins, _ = extract_link_congestion_from_events(
            str(output / EVENTS_FILE), parse_network_xml(str(output / NETWORK_FILE)), sample_factor=SAMPLE_FACTOR,
        )
        if bins.empty:
            raise ValueError(f"No link congestion observations in {output}")
        profile = aggregate_congestion(bins)
        peak = profile[TIME_BIN].between(28, 35) | profile[TIME_BIN].between(64, 75)
        delay = {
            "daily_delay_veh_h": profile[DELAY].sum(),
            "peak_delay_veh_h": profile.loc[peak, DELAY].sum(),
        }
        summaries.append({"scenario": case.scenario, **scenario_summary(trips, delay, case.budget),
                          **summarize_credits(credits)})
        profiles.append(profile.assign(scenario=case.scenario))
        trips_by_case[case.scenario] = trips
        credits_by_case[case.scenario] = credits

    summary = pd.DataFrame(summaries).set_index("scenario")
    profiles = pd.concat(profiles, ignore_index=True)
    summary.to_csv(destination / "summary.csv")
    profiles.to_csv(destination / "phase4_tti.csv", index=False)
    bonus = credits_by_case["metric_budget"]["budget_bonus"].reindex(groups.index)
    poor_pt_access = groups["pt_access"].isin(["D", "No class recorded"])
    if not bonus.loc[poor_pt_access].all():
        raise ValueError("The metric-budget run missed residents with class D or missing public transport access")
    groups["bonus_eligibility"] = bonus.map({True: "Eligible", False: "Ineligible"})

    all_outcomes = []
    for policy, reference in COMPARISONS:
        pair = destination / f"{policy}_vs_{reference}"
        all_outcomes.append(write_pair(
            pair, policy, reference, labels, summary, profiles, groups,
            trips_by_case[policy], trips_by_case[reference], credits_by_case[policy],
        ))
    pd.concat(all_outcomes, ignore_index=True).to_csv(destination / "who_changes_by_budget.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("batch", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("iteration", type=int)
    args = parser.parse_args()
    evaluate(args.bundle, args.batch, args.destination, args.iteration)


if __name__ == "__main__":
    main()
