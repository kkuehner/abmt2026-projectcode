"""Compare a Phase 3B budget sweep with the baseline and the 1,000-credit run."""

import argparse
import gzip
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evaluate_matsim_fribourg import (  # noqa: E402
    extract_link_congestion_from_events,
    load_persons_and_trips,
    parse_network_xml,
)


TRIP_KEYS = ["person_id", "trip_number"]
ACTIVITIES = ["start_activity_type", "following_purpose"]
COORDINATES = ["start_x", "start_y", "end_x", "end_y"]
REFERENCES = ("baseline", "credits_1000")
GROUPS = ["income", "residential_area", "home_grid", "commute_distance",
          "household_type", "pt_access", "car_availability"]
GRID_SIZE_M = 2000
SHIFT_THRESHOLD_S = 30 * 60
SAMPLE_FACTOR = 10
NETWORK_FILE = "output_network.xml.gz"
EVENTS_FILE = "output_events.xml.gz"


def unique_index(frame, column, source):
    frame = frame.set_index(column)
    if not frame.index.is_unique:
        raise ValueError(f"Duplicate {column} values in {source}")
    return frame


def read_trips(directory):
    persons, trips = load_persons_and_trips(directory)
    persons = unique_index(persons, "person_id", directory)
    columns = TRIP_KEYS + ACTIVITIES + COORDINATES + [
        "mode", "mode_clean", "routed_distance_km", "departure_time_sec", "travel_time",
    ]
    trips = trips[columns].copy()
    car = trips["mode_clean"].eq("Car")
    passenger = trips["mode"].str.lower().isin(["car_passenger", "ride"])
    trips["mode"] = trips["mode_clean"].mask(car, "Car driver").mask(passenger, "Car passenger")
    trips["travel_time_s"] = pd.to_timedelta(trips["travel_time"], errors="coerce").dt.total_seconds()
    if trips.duplicated(TRIP_KEYS).any() or not len(trips):
        raise ValueError(f"Expected nonempty trips with unique person and trip numbers in {directory}")
    return persons, trips.drop(columns=["mode_clean", "travel_time"])


def classify_households(households_file, persons_file):
    # Use every exported person's age, including household members outside the resident filter.
    ages = pd.read_csv(persons_file, sep=";", dtype={"person": str}, usecols=["person", "age"])
    ages = pd.to_numeric(unique_index(ages, "person", persons_file)["age"], errors="coerce")
    categories = {}
    with gzip.open(households_file, "rb") as source:
        for household in ET.parse(source).getroot().findall("{*}household"):
            members = [member.attrib["refId"] for member in household.findall("{*}members/{*}personId")]
            member_ages = ages.reindex(members)
            if member_ages.between(0, 17).any():
                category = "Household with children"
            elif member_ages.isna().any() or member_ages.lt(0).any():
                category = "Unknown"
            elif len(members) == 1:
                category = "Single-person household"
            else:
                category = "Multi-person household without children"
            for member in members:
                if member in categories:
                    raise ValueError(f"Person {member} belongs to multiple households in {households_file}")
                categories[member] = category
    if not categories:
        raise ValueError(f"No household members found in {households_file}")
    return pd.Series(categories, name="household_type", dtype="string")


def commute_distance(trips_file, home):
    # A work activity can appear on a trip with a mode excluded from the mode-share evaluation.
    trips = pd.read_csv(
        trips_file, sep=";", dtype={"person": str},
        usecols=["person", "trip_number", "start_activity_type", "end_activity_type"] + COORDINATES,
    ).rename(columns={"person": "person_id", "end_activity_type": "following_purpose"})
    trips = trips.loc[trips["person_id"].isin(home.index)]
    origins = trips[TRIP_KEYS + ["start_activity_type", "start_x", "start_y"]]
    destinations = trips[TRIP_KEYS + ["following_purpose", "end_x", "end_y"]]
    stops = pd.concat([
        origins.rename(columns={"start_activity_type": "activity", "start_x": "x", "start_y": "y"}),
        destinations.rename(columns={"following_purpose": "activity", "end_x": "x", "end_y": "y"}),
    ], ignore_index=True)
    stops["work_priority"] = stops["activity"].map({"work": 0, "work_secondary": 1})
    workplaces = (
        stops.dropna(subset=["work_priority", "x", "y"])
        .sort_values(["work_priority", "trip_number"], kind="stable")
        .drop_duplicates("person_id").set_index("person_id")
        .reindex(home.index)
    )
    return np.hypot(workplaces["x"] - home["x"], workplaces["y"] - home["y"]) / 1000


def resident_groups(persons, baseline_dir, households_file):
    groups = pd.DataFrame(index=persons.index)
    income = pd.to_numeric(persons["incomePerCapita"], errors="coerce")
    groups["income"] = pd.cut(
        income, [0, 2500, 5000, 7500, 10000, np.inf],
        labels=["<2,500 CHF", "2,500–<5,000 CHF", "5,000–<7,500 CHF",
                "7,500–<10,000 CHF", "10,000+ CHF"], right=False,
    )
    groups["residential_area"] = persons["municipalityType"].replace({"urbancore": "Urban core"})
    groups["pt_access"] = persons["ovgk"].fillna("No class recorded")
    groups["car_availability"] = persons["carAvail"]
    groups["household_type"] = classify_households(households_file, baseline_dir / "output_persons.csv.gz")

    home = pd.DataFrame({
        axis: pd.to_numeric(persons[f"home_coordinate_{axis}"], errors="coerce").fillna(
            pd.to_numeric(persons[f"home_{axis}"], errors="coerce")
        )
        for axis in ("x", "y")
    })
    cell = (np.floor(home / GRID_SIZE_M) * GRID_SIZE_M).astype("Int64")
    groups["home_grid"] = cell["x"].astype("string") + "," + cell["y"].astype("string")
    commute_km = commute_distance(baseline_dir / "output_trips.csv.gz", home)
    groups["commute_distance"] = pd.cut(
        commute_km, [0, 2, 5, 10, 20, np.inf],
        labels=["<2 km", "2–<5 km", "5–<10 km", "10–<20 km", "20+ km"], right=False,
    ).astype("string")
    groups.loc[commute_km.isna() & home.notna().all(axis=1), "commute_distance"] = "No work location observed"
    return groups.astype("string").fillna("Unknown")


def network_summary(directory):
    bins, _ = extract_link_congestion_from_events(
        str(directory / EVENTS_FILE), parse_network_xml(str(directory / NETWORK_FILE)),
        sample_factor=SAMPLE_FACTOR,
    )
    if bins.empty:
        raise ValueError(f"No link congestion observations in {directory}")
    profile = bins.groupby("time_bin_15min", as_index=False)["total_delay_veh_h"].sum()
    index = profile["time_bin_15min"]
    peak = index.between(28, 35) | index.between(64, 75)
    return profile, {
        "daily_delay_veh_h": profile["total_delay_veh_h"].sum(),
        "peak_delay_veh_h": profile.loc[peak, "total_delay_veh_h"].sum(),
    }


def scenario_summary(trips, delay, budget):
    driver = trips["mode"].eq("Car driver")
    return {
        "budget": budget,
        "resident_trips": len(trips),
        "driver_share_pct": 100 * driver.mean(),
        "passenger_share_pct": 100 * trips["mode"].eq("Car passenger").mean(),
        "pt_share_pct": 100 * trips["mode"].eq("Public Transport").mean(),
        "bike_share_pct": 100 * trips["mode"].eq("Bike").mean(),
        "walk_share_pct": 100 * trips["mode"].eq("Walk").mean(),
        "driver_km": SAMPLE_FACTOR * trips.loc[driver, "routed_distance_km"].sum(),
        **delay,
    }


def match_trips(reference, policy):
    paired = reference.merge(policy, on=TRIP_KEYS, suffixes=("_ref", "_run"), validate="one_to_one")
    same_trip = np.ones(len(paired), dtype=bool)
    for name in COORDINATES:
        same_trip &= np.isclose(paired[f"{name}_ref"], paired[f"{name}_run"], atol=0.01, rtol=0)
    for name in ACTIVITIES:
        same_trip &= paired[f"{name}_ref"].eq(paired[f"{name}_run"]).fillna(False)
    paired = paired.loc[same_trip].copy()
    if paired.empty:
        raise ValueError("No resident trips matched by person, trip number, locations and activity types")
    return paired


def read_credits(credit_file, persons, extra_columns=()):
    credits = unique_index(
        pd.read_csv(credit_file, sep=";", dtype={"person_id": str}), "person_id", credit_file,
    )
    if len(credits) != len(persons) or not credits.index.isin(persons.index).all():
        raise ValueError(f"Credit export does not contain the same residents as {credit_file.parent}")
    credits["balance_below_10pct"] = credits["balance"] < 0.1 * credits["budget"]
    return credits[["credits_used", "balance_below_10pct", "over_budget", "budget_raised", *extra_columns]]


def summarize_credits(credits):
    return {
        "residents_over_budget_pct": 100 * credits["over_budget"].mean(),
        "residents_with_budget_raised_pct": 100 * credits["budget_raised"].mean(),
        "mean_credits_used": credits["credits_used"].mean(),
    }


def resident_outcomes(paired, credits):
    change = paired["mode_ref"].ne(paired["mode_run"])
    shift_s = paired["departure_time_sec_run"] - paired["departure_time_sec_ref"]
    shift = shift_s.abs().ge(SHIFT_THRESHOLD_S)
    driver_ref = paired["mode_ref"].eq("Car driver")
    driver_run = paired["mode_run"].eq("Car driver")
    outcomes = pd.DataFrame({
        "person_id": paired["person_id"],
        "mode_changed": change,
        "departure_shifted": shift,
        "departure_earlier": shift_s.le(-SHIFT_THRESHOLD_S),
        "departure_later": shift_s.ge(SHIFT_THRESHOLD_S),
        "same_mode_departure_shifted": shift & ~change,
        "mode_or_departure_changed": change | shift,
        "driver_ref": driver_ref,
        "driver_run": driver_run,
        "stopped_driving": driver_ref & ~driver_run,
        "started_driving": driver_run & ~driver_ref,
        "travel_time_change_min": (paired["travel_time_s_run"] - paired["travel_time_s_ref"]) / 60,
    })
    by_person = outcomes.groupby("person_id")
    resident = by_person.sum(min_count=1)
    resident["matched_trips"] = by_person.size()
    return credits.join(resident)


def group_outcomes(resident, groups):
    frame = groups.join(resident)
    rows = []
    for dimension, labels in [("all", pd.Series("All residents", index=groups.index)), *groups.items()]:
        for category, group in frame.groupby(labels, dropna=False, sort=True):
            matched = group.loc[group["matched_trips"].gt(0)]
            n_trips = matched["matched_trips"].sum()
            driver_ref = matched["driver_ref"].sum()
            driver_run = matched["driver_run"].sum()
            travel_time = matched["travel_time_change_min"].dropna()
            rows.append({
                "dimension": dimension,
                "group": category,
                "residents": len(group),
                "residents_with_matched_trips": len(matched),
                "matched_trips": int(n_trips),
                "residents_with_mode_change_pct": 100 * matched["mode_changed"].gt(0).mean(),
                "residents_with_departure_shift_30min_pct": 100 * matched["departure_shifted"].gt(0).mean(),
                "residents_with_departure_earlier_30min_pct": 100 * matched["departure_earlier"].gt(0).mean(),
                "residents_with_departure_later_30min_pct": 100 * matched["departure_later"].gt(0).mean(),
                "residents_with_same_mode_departure_shift_30min_pct":
                    100 * matched["same_mode_departure_shifted"].gt(0).mean(),
                "residents_with_mode_or_departure_change_pct":
                    100 * matched["mode_or_departure_changed"].gt(0).mean(),
                "driver_share_reference_pct": 100 * driver_ref / n_trips if n_trips else np.nan,
                "driver_share_policy_pct": 100 * driver_run / n_trips if n_trips else np.nan,
                "driver_share_change_pp": 100 * (driver_run - driver_ref) / n_trips if n_trips else np.nan,
                "trips_out_of_driving": int(matched["stopped_driving"].sum()),
                "trips_into_driving": int(matched["started_driving"].sum()),
                "mean_travel_time_change_min_per_matched_resident": travel_time.mean(),
                "residents_with_travel_time_increase_15min_pct": 100 * travel_time.ge(15).mean(),
                "mean_credits_used": group["credits_used"].mean(),
                "residents_with_balance_below_10pct_pct": 100 * group["balance_below_10pct"].mean(),
                "residents_over_budget_pct": 100 * group["over_budget"].mean(),
                "residents_with_budget_raised_pct": 100 * group["budget_raised"].mean(),
            })
    return pd.DataFrame(rows)


def mode_transitions(paired, groups):
    paired = paired[["person_id", "mode_ref", "mode_run"]].join(groups, on="person_id")
    results = []
    dimensions = [*GROUPS, *groups.columns.difference(GROUPS, sort=False)]
    for dimension, labels in [("all", pd.Series("All residents", index=paired.index)),
                              *((column, paired[column]) for column in dimensions)]:
        counts = (
            paired.groupby([labels.rename("group"), "mode_ref", "mode_run"], dropna=False)
            .size().rename("trips").reset_index()
        )
        results.append(counts.assign(dimension=dimension))
    return pd.concat(results, ignore_index=True)[["dimension", "group", "mode_ref", "mode_run", "trips"]]


def write_comparison(reference_trips, policy_trips, credits, groups, destination, reference):
    paired = match_trips(reference_trips, policy_trips)
    counts = {"reference_trips": len(reference_trips), "policy_trips": len(policy_trips),
              "matched_trips": len(paired)}
    outcomes = group_outcomes(resident_outcomes(paired, credits), groups)
    outcomes.to_csv(destination / f"groups_vs_{reference}.csv", index=False)
    mode_transitions(paired, groups).to_csv(destination / f"mode_transitions_vs_{reference}.csv", index=False)
    pd.DataFrame([counts]).to_csv(destination / f"matching_vs_{reference}.csv", index=False)
    print(f"{destination.name} vs {reference}: {len(paired):,} matched of "
          f"{len(reference_trips):,} reference and {len(policy_trips):,} policy trips", flush=True)
    return outcomes


def prepare_references(bundle, batch):
    references = batch / "references"
    references.mkdir(parents=True, exist_ok=True)
    results = []
    for label in REFERENCES:
        source = bundle / "references" / label
        persons, trips = read_trips(source)
        profile, delay = network_summary(source)
        profile.to_csv(references / f"{label}_network_delay.csv", index=False)
        results.append({"scenario": label, **scenario_summary(trips, delay, 1000 if label == "credits_1000" else None)})
        if label == "baseline":
            groups = resident_groups(persons, source, bundle / "scenario/fribourg_households.xml.gz")
            groups.reset_index().to_csv(references / "resident_groups.csv.gz", index=False)
    pd.DataFrame(results).to_csv(references / "summary.csv", index=False)


def evaluate_budget(bundle, batch, label, budget, output, credit_file):
    destination = batch / "reports" / label
    destination.mkdir(parents=True, exist_ok=True)
    groups_file = batch / "references/resident_groups.csv.gz"
    groups = unique_index(pd.read_csv(groups_file, dtype=str, keep_default_na=False), "person_id", groups_file)
    persons, trips = read_trips(output)
    if len(persons) != len(groups) or not persons.index.isin(groups.index).all():
        raise ValueError(f"Resident population differs from baseline in {output}")
    credits = read_credits(credit_file, persons)
    profile, delay = network_summary(output)
    profile.to_csv(destination / "network_delay_15min.csv", index=False)
    for reference in REFERENCES:
        _, ref_trips = read_trips(bundle / "references" / reference)
        write_comparison(ref_trips, trips, credits, groups, destination, reference)

    summary = {"scenario": label, **scenario_summary(trips, delay, budget), **summarize_credits(credits)}
    pd.DataFrame([summary]).to_csv(destination / "summary.csv", index=False)


def plot_sweep(summary, destination, reference_labels=None, policy_label="Phase 3B"):
    finite = summary.loc[summary["status"].eq("complete")].sort_values("budget")
    if finite.empty:
        return
    fig, axes = plt.subplots(2, 2, figsize=(11, 7), constrained_layout=True)
    metrics = {
        "driver_share_pct": "Resident driver share (%)",
        "driver_km": "Resident driver distance (km)",
        "daily_delay_veh_h": "Daily network delay (veh·h)",
        "peak_delay_veh_h": "Peak network delay (veh·h)",
    }
    ref = summary.set_index("scenario")
    if reference_labels is None:
        reference_labels = {"baseline": "Phase 0 baseline", "credits_1000": "1,000 credits"}
    for axis, (metric, title) in zip(axes.flat, metrics.items()):
        axis.plot(finite["budget"], finite[metric], marker="o", label=policy_label)
        for (reference, label), color, style in zip(reference_labels.items(), ("0.5", "#c76c26"), ("--", ":")):
            axis.axhline(ref.loc[reference, metric], color=color, linestyle=style, label=label)
        axis.set(xlabel="Daily allowance (credits)", ylabel=title)
        axis.grid(alpha=0.25)
    axes[0, 0].legend(fontsize=8)
    fig.savefig(destination / "budget_response.png", dpi=160)
    plt.close(fig)


def plot_home_grid(comparisons, destination, reference="credits_1000", comparison_title=None, single=None):
    home = comparisons.loc[
        comparisons["dimension"].eq("home_grid") & comparisons["reference"].eq(reference)
        & comparisons["residents_with_matched_trips"].ge(20) & comparisons["group"].ne("Unknown")
    ].copy()
    if home.empty:
        return
    home[["x", "y"]] = home["group"].str.split(",", expand=True).astype(float) / 1000 + GRID_SIZE_M / 2000
    values = "residents_with_mode_or_departure_change_pct"
    norm = Normalize(vmin=0, vmax=max(1, home[values].max()))
    if single is None:
        single = comparison_title is not None
    if not single:
        layout, figsize = (2, 3), (13, 8)
    else:
        layout, figsize = (1, 1), (7, 6)
    fig, axes = plt.subplots(*layout, figsize=figsize, sharex=True, sharey=True,
                             constrained_layout=True, squeeze=False)
    for axis in axes.flat:
        axis.set_visible(False)
    for axis, (budget, subset) in zip(axes.flat, home.groupby("budget", sort=True)):
        axis.set_visible(True)
        points = axis.scatter(subset["x"], subset["y"], c=subset[values], norm=norm, cmap="viridis",
                              marker="s", s=22)
        axis.set(aspect="equal")
        if not single:
            axis.set_title(f"{budget:g} credits")
    fig.supxlabel("LV95 easting (km)")
    fig.supylabel("LV95 northing (km)")
    fig.colorbar(points, ax=list(axes.flat), label="Residents with a mode or ≥30 min departure change (%)")
    fig.suptitle(comparison_title or "Changes by home area vs. the 1,000-credit run")
    fig.savefig(destination / "home_grid_changes.png", dpi=160)
    plt.close(fig)


def collect(batch, destination):
    budgets = pd.read_csv(batch / "budgets.tsv", sep="\t")
    reference_file = batch / "references/summary.csv"
    summaries = [pd.read_csv(reference_file).assign(status="reference")] if reference_file.is_file() else []
    comparisons = []
    for row in budgets.itertuples(index=False):
        case = batch / "reports" / row.scenario
        if (case / "summary.csv").is_file() and (case / "evaluation.ok").is_file():
            summaries.append(pd.read_csv(case / "summary.csv").assign(status="complete"))
            for reference in REFERENCES:
                groups = pd.read_csv(case / f"groups_vs_{reference}.csv")
                comparisons.append(groups.assign(scenario=row.scenario, budget=row.budget, reference=reference))
        else:
            status = ("evaluation incomplete" if (batch / "runs" / row.scenario / "simulation.ok").is_file()
                      else "simulation incomplete")
            summaries.append(pd.DataFrame([{"scenario": row.scenario, "budget": row.budget, "status": status}]))
    summary = pd.concat(summaries, ignore_index=True)
    if reference_file.is_file() and comparisons:
        refs = summary.set_index("scenario")
        complete = summary["status"].eq("complete")
        for reference in REFERENCES:
            for metric in ("driver_share_pct", "driver_km", "daily_delay_veh_h", "peak_delay_veh_h"):
                before = refs.loc[reference, metric]
                is_share = metric.endswith("share_pct")
                after = summary.loc[complete, metric]
                if is_share:
                    delta = after - before
                else:
                    delta = 100 * (after / before - 1) if before else np.nan
                unit = "pp" if is_share else "pct"
                summary.loc[complete, f"{metric}_change_{unit}_vs_{reference}"] = delta
        across_budgets = pd.concat(comparisons, ignore_index=True)
        across_budgets.to_csv(destination / "who_changes_by_budget.csv", index=False)
        plot_sweep(summary, destination)
        plot_home_grid(across_budgets, destination)
    summary.to_csv(destination / "summary.csv", index=False)
    print(summary[["scenario", "budget", "status"]].to_string(index=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    refs = commands.add_parser("references")
    refs.add_argument("bundle", type=Path)
    refs.add_argument("batch", type=Path)
    evaluation = commands.add_parser("evaluate")
    evaluation.add_argument("bundle", type=Path)
    evaluation.add_argument("batch", type=Path)
    evaluation.add_argument("scenario")
    evaluation.add_argument("budget", type=float)
    evaluation.add_argument("output", type=Path)
    evaluation.add_argument("credits", type=Path)
    report = commands.add_parser("collect")
    report.add_argument("batch", type=Path)
    report.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.command == "references":
        prepare_references(args.bundle, args.batch)
    elif args.command == "evaluate":
        evaluate_budget(args.bundle, args.batch, args.scenario, args.budget, args.output, args.credits)
    else:
        collect(args.batch, args.destination)


if __name__ == "__main__":
    main()
