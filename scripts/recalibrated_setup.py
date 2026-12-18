"""Prepare Fribourg calibration targets, configurations and Euler run manifests."""

import argparse
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
import struct
import xml.etree.ElementTree as ET


MODES = {
    "car": "carModeShare", "car_passenger": "carPassengerModeShare",
    "pt": "ptModeShare", "bike": "bikeModeShare", "walk": "walkModeShare",
}
BUDGETS = (11.5916, 17.0425, 25.4405, 31.4738, 42.7872)
REFERENCE_BUDGET = 10000
DEFAULT_BUDGET = BUDGETS[2]
CALIBRATION_GROUPS = (
    "agentAscsCalibration", "costCalibration", "freespeedCalibration", "subpopulationsCalibration",
)
MANIFEST_COLUMNS = ("scenario", "budget", "dynamic", "departure", "metric", "control",
                    "parameter", "value", "control_value")


def read_boundary(path):
    # The scenario supplies one single-part LV95 convex-hull polygon (ESRI shape type 5).
    data = path.read_bytes()
    record_number, length = struct.unpack_from(">ii", data, 100)
    shape, parts, points, start = struct.unpack_from("<i32xiii", data, 108)
    if (record_number, shape, parts, start) != (1, 5, 1, 0) or len(data) != 108 + 2 * length:
        raise ValueError(f"Expected a single-part Fribourg boundary polygon in {path}")
    return list(struct.iter_unpack("<dd", data[156:156 + 16 * points]))


def inside(polygon, x, y):
    within = False
    for (x0, y0), (x1, y1) in zip(polygon, polygon[1:]):
        if (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0):
            within = not within
    return within


def survey_rows(path):
    with path.open(encoding="latin1", newline="") as source:
        reader = csv.DictReader(source)
        reader.fieldnames = [field.strip().upper() for field in reader.fieldnames]
        yield from reader


def survey_point(row, prefix):
    x = float(row[f"{prefix}_X_CH1903"] or 0)
    y = float(row[f"{prefix}_Y_CH1903"] or 0)
    if x <= 0 or y <= 0:
        return None
    if x < y:
        x, y = y, x
    return x + 2_000_000, y + 1_000_000


def mode_targets(survey, boundary):
    polygon = read_boundary(boundary)
    min_x, max_x = min(x for x, _ in polygon), max(x for x, _ in polygon)
    min_y, max_y = min(y for _, y in polygon), max(y for _, y in polygon)

    def internal(point):
        if point is None:
            return False
        x, y = point
        return min_x <= x <= max_x and min_y <= y <= max_y and inside(polygon, x, y)

    weights = {row["HHNR"]: float(row["WP"]) for row in survey_rows(survey / "zielpersonen.csv")
               if row["TAG"] in {"1", "2", "3", "4", "5"} and float(row["WP"] or 0) > 0}
    mode_codes = {**dict.fromkeys(map(str, range(2, 9)), "pt"), "9": "car", "14": "bike", "15": "walk"}
    excluded = set()
    candidates = []
    for row in survey_rows(survey / "wege.csv"):
        person = row["HHNR"]
        if person not in weights or person in excluded:
            continue
        home, start, end = (survey_point(row, place) for place in ("W", "S", "Z"))
        if not all(map(internal, (home, start, end))):
            excluded.add(person)
            continue
        mode = mode_codes.get(row["WMITTEL"])
        if mode and start != end and float(row["W_DIST_OBJ2"] or -1) != 0:
            candidates.append(((person, row["WEGNR"]), mode))

    trips = [(key, mode) for key, mode in candidates if key[0] not in excluded]
    cars = {key for key, mode in trips if mode == "car"}
    # The microcensus trip main mode combines driver/passenger. Use the longest
    # car stage by routed distance (first stage on ties), as coded in F51300.
    roles = {}
    for row in survey_rows(survey / "etappen.csv"):
        key = (row["HHNR"], row["WEGNR"])
        role = row["F51300"]
        if key in cars and role in {"7", "8"}:
            rank = (float(row["RDIST"] or -1), -int(row["ETNR"]))
            if key not in roles or rank > roles[key][0]:
                roles[key] = (rank, "car" if role == "7" else "car_passenger")
    if missing := cars - roles.keys():
        raise ValueError(f"No driver/passenger stage found for {len(missing)} main-mode car trips")

    counts, weighted = Counter(), defaultdict(float)
    for key, mode in trips:
        if mode == "car":
            mode = roles[key][1]
        counts[mode] += 1
        weighted[mode] += weights[key[0]]
    if set(counts) != MODES.keys():
        raise ValueError(f"Survey target is missing modes: {MODES.keys() - counts.keys()}")
    total = sum(weighted.values())
    return [(mode, counts[mode], weighted[mode], weighted[mode] / total) for mode in MODES]


def write_configs(scenario, targets):
    # Some MATSim-generated comments contain XML-forbidden "--". Parameters
    # parse cleanly once comments are removed.
    original = (scenario / "fribourg_config_fixed.xml").read_text()
    root = ET.fromstring(re.sub(r"<!--.*?-->", "", original, flags=re.S))
    modules = {node.get("name"): node for node in root.findall("module")}

    def set_param(group, key, value):
        param = group.find(f"./param[@name='{key}']")
        if param is None:
            param = ET.SubElement(group, "param", {"name": key})
        param.set("value", value)

    alpha = modules["eqasim:alphaCalibration"]
    network = modules["eqasim:networkCalibration"]
    for key in ("activate", "correctCapacities"):
        set_param(network, key, "false")
    for key in ("objective", "calibrate"):
        set_param(network, key, "")
    for child in CALIBRATION_GROUPS:
        set_param(network.find(f"./parameterset[@type='{child}']"), "activate", "false")
    set_param(alpha, "level", "global")
    set_param(alpha, "calibratedModes", ",".join(MODES))
    for mode, _, _, share in targets:
        set_param(alpha, MODES[mode], f"{share:.12f}")
    ET.indent(root, space="  ")
    for name, active in (("calibration", "true"), ("policy", "false")):
        set_param(alpha, "activate", active)
        (scenario / f"fribourg_{name}.xml").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE config SYSTEM "http://www.matsim.org/files/dtd/config_v2.dtd">\n'
            + ET.tostring(root, encoding="unicode") + "\n"
        )


def case(name, budget, dynamic=True, departure=True, metric=False, control="-",
         parameter="-", value="-", control_value="-"):
    flags = [str(flag).lower() for flag in (dynamic, departure, metric)]
    return (name, budget, *flags, control, parameter, value, control_value)


def write_manifests(target):
    high = "dynamic_departure_10000"
    binding = f"budget_{DEFAULT_BUDGET}"
    controls = [
        case("fixed_10000", REFERENCE_BUDGET, dynamic=False, departure=False),
        case("dynamic_10000", REFERENCE_BUDGET, departure=False),
        case("departure_10000", REFERENCE_BUDGET, dynamic=False),
        case(high, REFERENCE_BUDGET),
    ]
    budgets = [case(f"budget_{budget}", budget) for budget in BUDGETS]
    metric = [case("metric_budget", DEFAULT_BUDGET, metric=True)]
    high_sweep = {
        "creditValue_CHF": (0.5, 1.0, 1.5),
        "car.constant_credits": (0.5, 1.0, 1.5),
        "car.distanceFactor_credits": (1, 2, 3),
        "car.mediumCongestion_credits_km": (0.25, 0.5, 0.75),
        "car.highCongestion_credits_km": (0.75, 1.0, 1.5),
        "pt.constant_credits": (0.25, 0.5, 0.75),
        "pt.peakFactor": (1.0, 1.5, 2.0),
        "bike.constant_credits": (0.05, 0.1, 0.2),
        "dynamic.smoothing": (0.1, 0.3, 0.6),
        "dynamic.freezeFraction": (0.1, 0.2, 0.4),
        "dynamic.minVehicles": (3, 5, 10),
        "dynamic.binSize_s": (450, 900, 1800),
        "departureTimeChoice.earlyPenalty_CHF_h": (9, 18, 27),
        "departureTimeChoice.latePenalty_CHF_h": (18, 36, 54),
        "departureTimeChoice.strategyWeight": (0.025, 0.05, 0.10),
        "departureTimeChoice.shiftWindow_min": (30, 60, 90),
    }
    sensitivity = [case("formula_budget", 0)]
    for variants, budget, control in (
        (high_sweep, REFERENCE_BUDGET, high),
        ({"scarcity.weight": (0, 1, 2), "scarcity.exponent": (1, 2, 3)}, DEFAULT_BUDGET, binding),
        ({"budget.ptTrips": (3, 6, 30), "budget.carRoundTripOneWay_km": (5, 10, 20)}, 0, "formula_budget"),
    ):
        for parameter, (low, default, high_value) in variants.items():
            for level, value in (("low", low), ("high", high_value)):
                sensitivity.append(case(f"{parameter}_{level}", budget, control=control,
                                        parameter=parameter, value=value, control_value=default))
    for group, cases in (("controls", controls), ("sensitivity", sensitivity),
                         ("budgets", budgets), ("metric", metric)):
        with (target / f"{group}.tsv").open("w", newline="") as file:
            writer = csv.writer(file, delimiter="\t", lineterminator="\n")
            writer.writerow(MANIFEST_COLUMNS)
            writer.writerows(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("microcensus", type=Path)
    args = parser.parse_args()
    scenario = args.bundle / "scenario"
    targets = mode_targets(args.microcensus, scenario / "Boundary/fribourg_convexhull.shp")
    with (args.bundle / "microcensus_targets.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("mode", "trips", "weighted_trips", "share"))
        writer.writerows(targets)
    write_configs(scenario, targets)
    write_manifests(args.bundle)
    print(f"Calibration targets from {sum(row[1] for row in targets):,} survey trips:")
    for mode, _, _, share in targets:
        print(f"  {mode}: {share:.2%}")


if __name__ == "__main__":
    main()
