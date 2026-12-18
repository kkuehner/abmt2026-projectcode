"""Render Phase 3B sweep figures using the Fribourg evaluation plot styles."""

import argparse
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evaluate_matsim_fribourg import (  # noqa: E402
    COLOR_BASELINE,
    COLOR_POLICY,
    despine,
    extract_link_congestion_from_events,
    parse_network_xml,
)


GROUPS = {
    "all": ("All residents", ["All residents"]),
    "income": ("Household income per person", [
        "<2,500 CHF", "2,500–<5,000 CHF", "5,000–<7,500 CHF", "7,500–<10,000 CHF", "10,000+ CHF",
    ]),
    "residential_area": ("Residential area", ["rural", "suburban", "urban", "Urban core"]),
    "commute_distance": ("Commute distance", [
        "<2 km", "2–<5 km", "5–<10 km", "10–<20 km", "20+ km", "No work location observed",
    ]),
    "household_type": ("Household type", [
        "Household with children", "Multi-person household without children", "Single-person household",
    ]),
    "pt_access": ("Public transport accessibility", ["A", "B", "C", "D", "No class recorded"]),
    "car_availability": ("Car availability", ["always", "never"]),
}
SHORT_GROUP_LABELS = {
    "rural": "Rural", "suburban": "Suburban", "urban": "Urban", "always": "Always", "never": "Never",
    "Household with children": "With children",
    "Multi-person household without children": "Multi-person without children",
    "Single-person household": "Single person",
}
REFERENCE_LABELS = {"baseline": "Phase 0 baseline", "credits_1000": "1,000 credits"}
PALETTE = [COLOR_BASELINE, COLOR_POLICY, "#459565", "#BD5458", "#9870A8", "#8B715F", "#707B89"]
GROUP_METRICS = [
    ("residents_with_mode_change_pct", "Mode change\nResidents (%)", (0, 100)),
    ("residents_with_departure_shift_30min_pct", "Departure shift ≥30 min\nResidents (%)", (0, 100)),
    ("driver_share_change_pp", "Car-driver share\nChange (pp)", (-70, 5)),
    ("mean_travel_time_change_min_per_matched_resident", "Daily travel time\nChange (min/person)", (0, 120)),
]
BUDGET_METRICS = [
    ("residents_over_budget_pct", "Exceeded allowance\nResidents (%)", (0, 20)),
    ("residents_with_balance_below_10pct_pct", "<10% of allowance left\nResidents (%)", (0, 30)),
]
MODE_SHARES = {
    "driver_share_pct": "Car Driver", "passenger_share_pct": "Car Passenger",
    "pt_share_pct": "Public Transport", "bike_share_pct": "Bike", "walk_share_pct": "Walk",
}
TIME_BIN = "time_bin_15min"
DELAY = "total_delay_veh_h"


def render_group_plots(report, reference_labels=None):
    data = pd.read_csv(report / "who_changes_by_budget.csv")
    if reference_labels is None:
        reference_labels = REFERENCE_LABELS
    first, second = reference_labels
    destination = report / "group_plots"
    destination.mkdir(exist_ok=True)
    budgets = sorted(data["budget"].unique())
    for dimension, (title, groups) in GROUPS.items():
        subset = data.loc[data["dimension"].eq(dimension)]
        if set(subset["group"]) != set(groups):
            raise ValueError(f"Group definitions differ from the CSV for {dimension}")
        pressure = subset.pivot(index=["group", "budget"], columns="reference",
                                values=[metric for metric, _, _ in BUDGET_METRICS])
        for metric, _, _ in BUDGET_METRICS:
            np.testing.assert_allclose(pressure[metric][first], pressure[metric][second])
        fig, axes = plt.subplots(5, 2, figsize=(11, 12.3), sharex=True)
        fig.suptitle(title, fontsize=13, y=.98)
        for column, (reference, label) in enumerate(reference_labels.items()):
            comparison = subset.loc[subset["reference"].eq(reference)]
            axes[0, column].set_title(f"vs. {label}", pad=10)
            for row, (metric, axis_label, limits) in enumerate(GROUP_METRICS):
                plot_group_metric(axes[row, column], comparison, groups, budgets, metric, limits)
                if column == 0:
                    axes[row, column].set_ylabel(axis_label)
            metric, axis_label, limits = BUDGET_METRICS[column]
            plot_group_metric(axes[-1, column], subset.loc[subset["reference"].eq(first)],
                              groups, budgets, metric, limits)
            axes[-1, column].set_ylabel(axis_label)
            axes[-1, column].set_xlabel("Daily credit allowance")
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, .956),
                   ncols=min(3, len(groups)))
        fig.text(.5, .013, "Behavioural comparisons use matched trips. Budget pressure uses all residents.",
                 ha="center", fontsize=9)
        fig.tight_layout(rect=(0, .027, 1, .914), h_pad=1.25)
        fig.savefig(destination / f"{dimension}.png")
        plt.close(fig)


def plot_group_metric(axis, data, groups, budgets, metric, limits):
    low, high = limits
    for number, group in enumerate(groups):
        series = data.loc[data["group"].eq(group)].set_index("budget")[metric]
        if not series.index.is_unique or sorted(series.index) != budgets:
            raise ValueError(f"Missing or duplicate budgets for {group}, {metric}")
        series = series.reindex(budgets)
        if series.notna().any():
            low = min(low, series.min())
            high = max(high, series.max())
        axis.plot(budgets, series, color=PALETTE[number], marker=["o", "s", "^", "D", "v", "P"][number],
                  markersize=3.5, linewidth=1.5, label=SHORT_GROUP_LABELS.get(group, group))
    if low < 0 < high:
        axis.axhline(0, color="#777777", linewidth=.7, zorder=0)
    axis.set_ylim(low, high)
    axis.set_xticks(budgets, [f"{budget:.2f}" for budget in budgets])
    despine(axis)


def ordered_scenarios(report):
    summary = pd.read_csv(report / "summary.csv").set_index("scenario")
    cases = summary.loc[summary["status"].eq("complete")].sort_values("budget")
    summary = pd.concat([summary.loc[list(REFERENCE_LABELS)], cases])
    labels = {**REFERENCE_LABELS, **{case: f"{row.budget:.2f} credits" for case, row in cases.iterrows()}}
    return summary, labels


def plot_mode_share(summary, labels, destination):
    modes = summary[list(MODE_SHARES)]
    np.testing.assert_allclose(modes.sum(axis=1), 100)
    positions = np.arange(modes.shape[1])
    width = .82 / len(modes)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for i, (scenario, shares) in enumerate(modes.iterrows()):
        offset = (i - (len(modes) - 1) / 2) * width
        ax.bar(positions + offset, shares, width=width, color=PALETTE[i], label=labels[scenario])
    ax.set_xticks(positions, list(MODE_SHARES.values()))
    ax.set_ylim(0, modes.max().max() * 1.12)
    ax.set_ylabel("Mode share (%)")
    fig.suptitle("Resident Trip Mode Share", y=.98)
    despine(ax)
    handles, legend_labels = ax.get_legend_handles_labels()
    fig.legend(handles, legend_labels, loc="upper center", bbox_to_anchor=(.5, .92), ncols=4)
    fig.tight_layout(rect=(0, 0, 1, .80))
    fig.savefig(destination / "09_mode_share_car_driver_passenger.png")
    plt.close(fig)


def aggregate_congestion(link_bins):
    weighted = link_bins["tti"] * link_bins["scaled_volume_15min"]
    groups = link_bins.assign(weighted_tti=weighted).groupby(TIME_BIN)
    totals = groups[[DELAY, "weighted_tti", "scaled_volume_15min"]].sum()
    totals["mean_tti"] = (totals["weighted_tti"] / totals["scaled_volume_15min"].replace(0, np.nan)).fillna(1)
    return totals[[DELAY, "mean_tti"]].reset_index()


def read_profiles(report, scenarios, reference_evaluation, budget_profiles):
    results = []
    for scenario in scenarios:
        if scenario in REFERENCE_LABELS:
            saved = report / "references" / f"{scenario}_network_delay.csv"
        else:
            saved = report / scenario / "network_delay_15min.csv"
        results.append(pd.read_csv(saved).assign(scenario=scenario))
    expected = pd.concat(results, ignore_index=True)
    keys = ["scenario", TIME_BIN]
    additions = []
    if reference_evaluation is not None:
        for scenario, directory in {"baseline": "csv_baseline", "credits_1000": "csv_policy"}.items():
            link_bins = pd.read_csv(reference_evaluation / directory / "link_congestion_15min_bins.csv",
                                    usecols=[TIME_BIN, DELAY, "tti", "scaled_volume_15min"])
            additions.append(aggregate_congestion(link_bins).assign(scenario=scenario))
    if budget_profiles is not None:
        computed_budgets = pd.read_csv(budget_profiles)
        archived_budgets = expected.loc[~expected["scenario"].isin(REFERENCE_LABELS), keys]
        computed_keys = pd.MultiIndex.from_frame(computed_budgets[keys])
        archived_keys = pd.MultiIndex.from_frame(archived_budgets)
        if not computed_keys.is_unique or not computed_keys.sort_values().equals(archived_keys.sort_values()):
            raise ValueError("The TTI export does not cover the same budgets and time bins as the archived sweep")
        if not computed_budgets["mean_tti"].notna().all():
            raise ValueError("The TTI export has missing values")
        additions.append(computed_budgets)
    if not additions:
        return expected
    computed = pd.concat(additions, ignore_index=True)
    provenance = computed.merge(expected, on=keys, suffixes=("_computed", "_saved"),
                                how="left", validate="one_to_one")
    np.testing.assert_allclose(provenance[f"{DELAY}_computed"], provenance[f"{DELAY}_saved"],
                               err_msg="The recomputed delay profile differs from the archived sweep")
    return expected.merge(computed[keys + ["mean_tti"]], on=keys, how="left", validate="one_to_one")


def plot_network_profiles(profiles, scenarios, labels, destination):
    tti_available = ("mean_tti" in profiles and profiles["mean_tti"].notna().any())
    fig, axes = plt.subplots(1, 2 if tti_available else 1, figsize=(12 if tti_available else 8, 4.6),
                            squeeze=False)
    delay_axis = axes[0, 0]
    delay_axis.set_title("Observed Network Delay by 15-min Bin")
    delay_axis.set_ylabel("Total Delay [Vehicle-Hours]")
    tti_axis = axes[0, 1] if tti_available else None
    if tti_axis is not None:
        tti_axis.set_title("Volume-Weighted TTI (15-min Bins)")
        tti_axis.set_ylabel("Travel Time Index (t_actual / t_free)")
    tti_scenarios = set()
    for i, scenario in enumerate(scenarios):
        profile = profiles.loc[profiles["scenario"].eq(scenario)].set_index(TIME_BIN).reindex(range(96))
        linestyle = "--" if scenario == "credits_1000" else "-"
        kwargs = {"color": PALETTE[i], "linestyle": linestyle, "linewidth": 1.5}
        hour = profile.index / 4
        delay_axis.plot(hour, profile[DELAY].fillna(0), label=labels[scenario], **kwargs)
        if tti_axis is not None and profile["mean_tti"].notna().any():
            tti_axis.plot(hour, profile["mean_tti"].fillna(1), **kwargs)
            tti_scenarios.add(scenario)
    for axis in axes.flat:
        axis.set_xlabel("Hour of Day")
        despine(axis)
    if tti_axis is not None and tti_scenarios == set(REFERENCE_LABELS):
        tti_axis.set_title("Volume-Weighted TTI (Reference Runs)")
    elif tti_axis is not None and len(tti_scenarios) < len(scenarios):
        tti_axis.set_title("Volume-Weighted TTI (Available Runs)")
    handles, legend_labels = delay_axis.get_legend_handles_labels()
    fig.legend(handles, legend_labels, loc="upper center", ncols=4)
    fig.tight_layout(rect=(0, 0, 1, .88))
    fig.savefig(destination / "08_network_congestion_15min.png")
    plt.close(fig)
    missing = [labels[scenario] for scenario in scenarios if scenario not in tti_scenarios]
    if missing:
        print(f"Volume-weighted TTI pending for {', '.join(missing)}")


def render(report, reference_evaluation, budget_profiles):
    destination = report / "plots"
    destination.mkdir(exist_ok=True)
    render_group_plots(report)
    summary, labels = ordered_scenarios(report)
    profiles = read_profiles(report, summary.index, reference_evaluation, budget_profiles)
    profiles.to_csv(destination / "network_congestion_15min.csv", index=False)
    plot_network_profiles(profiles, summary.index, labels, destination)
    plot_mode_share(summary, labels, destination)


def extract_euler_profiles(batch, destination):
    budgets = pd.read_csv(batch / "budgets.tsv", sep="\t")
    profiles = []
    for case in budgets.itertuples(index=False):
        output = batch / "runs" / case.scenario / "output"
        network = output / "output_network.xml.gz"
        events = output / "output_events.xml.gz"
        for path in (network, events):
            if not path.is_file():
                raise FileNotFoundError(f"Missing completed simulation output: {path}")
        print(f"Extracting 15-minute profiles for {case.scenario}", flush=True)
        bins, _ = extract_link_congestion_from_events(str(events), parse_network_xml(str(network)))
        profiles.append(aggregate_congestion(bins).assign(scenario=case.scenario))
    temporary = destination.with_suffix(".tmp")
    pd.concat(profiles, ignore_index=True).to_csv(temporary, index=False)
    temporary.replace(destination)
    print(f"Saved {destination}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    plots = commands.add_parser("render")
    plots.add_argument("report", type=Path)
    plots.add_argument("--reference-evaluation", type=Path)
    plots.add_argument("--budget-profiles", type=Path)
    extraction = commands.add_parser("euler-profiles")
    extraction.add_argument("batch", type=Path)
    extraction.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.command == "render":
        render(args.report, args.reference_evaluation, args.budget_profiles)
    else:
        extract_euler_profiles(args.batch, args.destination)


if __name__ == "__main__":
    main()
