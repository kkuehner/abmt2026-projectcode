# Project Plan – Mobility Credits & Congestion Pricing, Fribourg (eqasim / MATSim)

## Goal
Reduce car use (trips, km) and congestion, and shift demand to PT, bike and walk, using a
daily mobility-credit budget with congestion-dependent credit prices. Then check who carries the burden.

## Status (2026-12-10)

| Phase | Status |
|---|---|
| **0. Baseline** | ✅ Baseline run, evaluation script (`evaluate_matsim_fribourg.py`), congestion per link and 15-min bin (TTI) |
| **1a. Pricing** | ✅ Credit cost per trip, credit utility term (residents only, no income factor), credit-aware car routing |
| **1b. Budget** | ✅ Implemented and unit-tested (budget B, look-ahead constraint, scarcity penalty f, credit output CSV). The Fribourg run completed 60 iterations. |
| **2. Testing & tuning** | 🔄 1a and 1b rerun with the corrected price table and evaluation; 30-run one-at-a-time sweep done (tendencies below). |
| **3A. Dynamic pricing** | ✅ Implemented and unit-tested (switch `dynamicPricing`, D15–D19); not yet run on the scenario |
| **3B. Departure-time choice** | ✅ Implemented (D20–D24); budget sweep run with 5 allowances + a 1,000-credit reference (results below). Early penalty raised afterwards (D23), not yet rerun |
| **4. Distribution by metrics** | ✅ Implemented and unit-tested (switch `metricBudget`, D25–D27); not yet run on the scenario |
| 3C., 5. | Not started |

### Current results (corrected evaluation, occupancy 1.0)

1a and 1b rerun with the corrected baseline price table (bikes excluded, QSim reference time, D15/D16) and
evaluated with the corrected script. Budget 11.59 credits (D6), 60 iterations, seed 518745. Trip metrics cover
Fribourg residents (`cantonName = fribourg`); network delay covers all road traffic except bikes.

| Indicator | Baseline | 1a (pricing) | 1b (pricing + budget) | Change 1a / 1b vs. baseline |
|---|---:|---:|---:|---:|
| Car driver share | 51.2 % | ~48.2 % | ~20.1 % | ~−3 / ~−31 pp |
| Car passenger share | 12.8 % | ~11.5 % | ~13.5 % | ~−1 / ~+1 pp |
| Car share (driver + passenger) | 63.97 % | 59.71 % | 33.63 % | −4.27 / −30.34 pp |
| Public transport share | 11.19 % | 13.30 % | 27.77 % | +2.11 / +16.58 pp |
| Walking share | 22.48 % | 23.92 % | 29.36 % | +1.44 / +6.88 pp |
| Cycling share | 2.36 % | 3.08 % | 9.25 % | +0.71 / +6.88 pp |
| Resident car-km, driver + passenger (scaled) | 7.11 M | 6.79 M | 3.91 M | −4.5 / −45.0 % |
| All-day network delay (veh·h) | 46,678 | 42,482 | 22,640 | −9.0 / −51.5 % |

`~` values are read from the driver/passenger plots; the CSVs only hold the combined car share. Changes use
unrounded values. In 1b, delay falls in both peaks (morning peak ~1,360 → ~590 veh·h per 15 min, evening
~1,670 → ~560) and the volume-weighted TTI stays below ~1.5 all day.

Plots: [baseline vs. 1a](evaluation_baseline_vs_phase1a_occupancy_1.0_tti_excl_bikes_qsim1s/plots/09_mode_share_car_driver_passenger.png) · [baseline vs. 1b](evaluation_baseline_vs_phase1b_occupancy_1.0_tti_excl_bikes_qsim1s/plots/09_mode_share_car_driver_passenger.png) · [1a vs. 1b](evaluation_phase1a_vs_phase1b_occupancy_1.0_tti_excl_bikes_qsim1s/plots/09_mode_share_car_driver_passenger.png) · [network delay, baseline vs. 1b](evaluation_baseline_vs_phase1b_occupancy_1.0_tti_excl_bikes_qsim1s/plots/08_network_congestion_15min.png)

### 3B budget sweep (departure-time choice + dynamic pricing, early penalty 9 CHF/h)

Five allowances and a 1,000-credit reference (no binding budget), one seed each. Changes vs. baseline:

| Budget (credits/day) | Driver share | Driver km | Peak delay | Residents over budget |
|---|---:|---:|---:|---:|
| 1,000 | −2.8 pp | −3.6 % | −19.2 % | – |
| 42.8 | −4.2 pp | −6.7 % | −22.3 % | 0.3 % |
| 31.5 | −7.3 pp | −13.7 % | −29.2 % | 1.3 % |
| **25.4 (new default, D6)** | −11.1 pp | **−21.2 %** | **−34.9 %** | 2.7 % |
| 17.0 | −20.7 pp | −41.3 % | −48.7 % | 7.3 % |
| 11.6 | −30.2 pp | −58.7 % | −58.4 % | 13.2 % |

Who carries the burden at B = 25.4 (vs. 1,000 credits): longest commutes (5–20+ km) −18 to −21 pp driver share and
+25–35 min travel time per day; PT access D / no class +12–17 min vs. +6 min in class A; rural / suburban +12–13 min
vs. +6 min in the urban core. Income matters less (low income +9 min, 10,000+ CHF +13 min). Basis for D25–D27.

Departure-time choice moved trips a lot individually but little in aggregate: ~65 % of residents had a trip ≥ 30 min
earlier or later than in the baseline, mostly earlier, while the 07:00 hour fell only from 7.8 % to 6.8 % of trips.
The schedule-delay penalties were small against the logit noise, so this is largely random shifting (→ D23).
No control run (baseline + time choice) yet. Source: `evaluation_phase3b_budget_sweep/`.

### Earlier runs (superseded, kept for the lessons)

Delay and prices in these runs counted bikes as delayed cars, so their delay figures are too high
(baseline 55,663 instead of 46,678 veh·h) and their prices too high on links with bikes.
- **Occupancy 2 (D5):** in 1b the passenger share rose from 12.8 % to 22.6 % (passenger loophole); with
  occupancy 1.0 it stays near baseline. Folders `evaluation_baseline_vs_phase1a_updated/`, `evaluation_phase1a_vs_phase1b/`.
- **Loop trips (D13):** the first 1b attempt crashed on a forced `car_loop`; 1a charged 445 loop trips before the fix.
- **Bike counting:** 1b at occupancy 1 showed only −19 % delay with the old evaluation; corrected it is −51.5 %.
  Folders `evaluation_*_occupancy_1.0/`, `evaluation_base_vs_phase1/`.

## Decisions & parameters (single source of truth)

### Design decisions

| # | Topic | Decision | Why |
|---|---|---|---|
| D1 | Who takes part | Residents of canton Fribourg (`cantonName = fribourg`); all others exempt | Study targets Fribourg; others still use the roads |
| D2 | Credits in utility | `β_cost · creditValue_CHF · credits`, plain cost coefficient, **no income factor** | A credit should hurt every agent equally |
| D3 | Congestion pricing | Fixed per link and 15-min bin from baseline TTI (option B); dynamic (C) later | Stable, explainable; no feedback oscillation |
| D4 | Routing | Residents' car routing adds the same link credits (as seconds) | Route and mode choice must see the same prices |
| D5 | Car passenger | Pays the **full car credits** of the same trip (occupancy 1.0); routed like before | Not linked to a driver in eqasim, so a cheaper passenger trip is a loophole: with occupancy 2, 1b moved ~9 pp of trips into the passenger seat (12.8 → 22.6 %); with 1.0 it stays near baseline (~13 %) |
| D6 | Budget B (equal) | **B = 25.4405 credits/day** (default `budget.credits`), chosen from the Phase 3B budget sweep. The original rule `max(6 PT trips, one car round trip of 2 × 10 km)` = 11.59 remains available with `budget.credits = 0` | 25.4 gives −21 % driver km and −35 % peak delay vs. baseline, within the intended range; 11.59 cut driver km by ~59 % |
| D7 | Budget too small for a day | `B_person = max(B, minimum credits the agent's day needs)` | Every agent must keep a feasible day |
| D8 | Unaffordable options | Excluded by a **look-ahead constraint** (never by utility 0 / −∞) | Tours are chosen one after another; without look-ahead the morning tour can strand the evening tour |
| D9 | Safety net | The budget admits feasible options without car or car passenger. If it blocks every otherwise feasible option, allow the smallest projected overrun and log it. | Keeps forced car tours feasible while preserving mode and routing constraints |
| D10 | Future need (look-ahead) | Per remaining trip: walk if ≤ 2 km, bike if ≤ 8 km, else PT; distance = straight line × 1.3 | No routing needed; PT credits don't depend on the route |
| D11 | Scarcity penalty f | `f = w · (credit term per credit) · c_tour · s^k`, `s = (c_tour + future need) / balance` (0..1) | Plenty left → s ≈ 0 → ~no penalty; tight → full penalty |
| D12 | Budget calibration check | ✅ Done: the Phase 2 and 3B sweeps tested B from 11.6 to 42.8 credits (75 % and 95 % of 1a credit use among them); result in D6 | Ties B to observed behaviour instead of a rule of thumb |
| D13 | Loop trips (`*_loop`) | **0 credits**, never blocked by the budget | Survey trips with the same start and end: teleported with 0 km, no road use, mode fixed by the input. A price can't change behaviour and only uses up budget (caused the 1b crash of resident `1176674`) |
| D14 | Running earlier phases | Every new feature gets its own `mobilityCredits.*` switch, **off by default**; one shared parameter file for all phases | Any earlier phase stays runnable with the current code (e.g. 1a = budget off); parameter changes apply to all phases |
| D15 | 3A: measuring congestion | In the simulation, per link and 15-min bin, **cars and trucks only**, ≥ 5 traversals (else uncongested) | Both the fixed table and dynamic observer exclude bike travel times. Bikes use 0.2 PCU in QSim, so their effect on car travel times still shows up in the measurements. |
| D16 | TTI and delay reference time | Use `floor(link length / free speed) + 1` seconds for the one-second QSim runs. | The fixed price table and dynamic pricing use the same free-flow reference. This avoids charging for QSim's time step on short links. |
| D17 | 3A: starting point | Iteration 0 uses the fixed baseline table (B) | Same start as 1a/1b; C only shows how prices move from there |
| D18 | 3A: smoothing | `next = 0.7 · current + 0.3 · measured` after every iteration | Damps oscillation (leave priced road → road free → come back) |
| D19 | 3A: freeze | No price updates in the last 20 % of iterations (from it. 48 of 60) | Agents settle under constant prices; the evaluation shows a stable state |
| D20 | 3B: approach | Own replanning strategy `DepartureTimeChoice` next to mode choice (weight 0.05 each); it keeps the modes and only moves times | Mode and time choice settle together over the iterations; the DMC library stays untouched (joint choice would need deep DMC changes and ~5× estimation per tour) |
| D21 | 3B: what moves | A whole tour (home → … → home) by one shift; activities inside keep their durations. Not allowed if the tour would start before the previous tour ends, end after the next tour starts, or leave the day (0–30 h) | Keeps activity chains and durations intact (chains are fixed, see limitations) |
| D22 | 3B: reference time | Shifts and schedule delay are measured against the **input population** times, stored once at startup | Otherwise times drift step by step and agents can never "go back" |
| D23 | 3B: schedule-delay penalty | Early **18 CHF/h** (1.2 × VOT), late **36 CHF/h** (2.4 × VOT; VOT 15 CHF/h as in routing), × \|β_cost\| into utility (no income factor). Started with Small (1982): early 9 CHF/h | In the 3B runs with 9 CHF/h, ~58 % of residents moved a trip ≥ 30 min earlier and only ~16 % later; doubling the early penalty halves the asymmetry (2:1 instead of 4:1) and reduces random shifting. 30 min early ≈ 9 CHF ≈ 0.86 utility |
| D24 | 3B: who and switch | All agents of the main population (residents and others); freight and cross-border keep their times. Own switch `departureTimeChoice.enabled`, **independent of the credits** | Time choice is behaviour, not policy. The independent switch allows the control run "baseline + time choice", which separates the policy effect from the effect of time choice itself |
| D25 | 4: bonus group | Residents with PT access class **D or no class recorded** (`ovgk`), **or** whose longest straight-line distance from home to an activity of the day is **≥ 20 km**. Either criterion counts once (no double bonus) | The 3B sweep shows the largest burden for long commutes (5–20+ km: +25–35 min/day at B = 25.4) and poor PT access (D / no class: +12–17 min vs. +6 min in class A). "No class" (24 % of residents) is the most affected group, so it must not fall back to the base. The longest trip also covers the 71 % without an observed work location |
| D26 | 4: bonus size | Bonus group gets **+15 %** over the others (about 28 instead of 24.3 credits, depending on the group's size) | Noticeable relief without exempting the group from the scheme |
| D27 | 4: equal total | `base = B / (1 + 0.15 · f)`, f = share of residents in the bonus group; bonus = 1.15 · base. Mean allowance stays **25.4405** | Phase 4 vs. equal budget then compares only the distribution of credits, not their amount |

### Parameters

`--credit-parameter:<name> <value>` or a yml file (`mobilityCredits.parametersPath`). Values are the current defaults.

| Parameter | Value | Group | Why |
|---|---|---|---|
| `creditValue_CHF` | 1.0 | lever | 1 credit ≈ 1 CHF, easy to interpret |
| `car.constant_credits` | 1.0 | lever | Per-trip charge, hits short (replaceable) car trips |
| `car.distanceFactor_credits` (× ln(1+km)) | 2.0 | lever | Grows with distance, but less per km for long, often necessary trips |
| `car.congestionThresholdMedium` / `High` (TTI) | 1.5 / 2.0 | fixed | Common TTI levels for moderate / heavy congestion; ignore minor delays |
| `car.mediumCongestion_credits_km` / `high…` | 0.5 / 1.0 | lever | Congestion adds up to +1 credit/km |
| `pt.constant_credits` | 0.5 | lever | Clearly cheaper than car, above bike/walk |
| `pt.peakFactor` | 1.5 | lever | Mild peak surcharge |
| `pt.morning/eveningPeak` (h) | 7–9 / 16–19 | fixed | To be checked against the baseline departure profile |
| `bike.constant_credits` | 0.1 | lever | Small, keeps bike above walk |
| `carPassenger.occupancy` | 1.0 | fixed | D5: passenger pays like a driver; 2.0 opened a loophole in 1b |
| `routingValueOfTime_CHF_h` | 15.0 | fixed | Same as the tolls value of time |
| `budget.ptTrips` | 6 | lever | D6: allowance for a PT-heavy day |
| `budget.carRoundTripOneWay_km` | 10.0 | lever | D6: allowance for a typical car commute (2 × 10 km) → B ≈ 11.6 credits |
| `budget.credits` | 25.4405 | lever | D6: the allowance. Zero activates the old rule (6 PT trips / 2 × 10 km car = 11.59) |
| `budget.bonusShare` | 0.15 | lever | D26: Phase 4 bonus (only with `metricBudget`) |
| `budget.bonusDistance_km` | 20 | lever | D25: longest trip from home that qualifies |
| `budget.bonusPtClasses` | `D,none` | lever | D25: PT access classes that qualify; `none` = no class recorded |
| `budget.ptClassAttribute` | `ovgk` | fixed | Person attribute holding the PT access class |
| `budget.walkMax_km` / `bikeMax_km` | 2 / 8 | fixed | D10: matches the baseline mode-by-distance shares |
| `budget.beelineFactor` | 1.3 | fixed | Usual straight-line → network detour |
| `scarcity.weight` (w) | 1.0 | behavioural | At full scarcity a credit counts double |
| `scarcity.exponent` (k) | 2.0 | behavioural | Penalty only bites when credits get tight |
| `dynamic.smoothing` | 0.3 | behavioural | D18: damps price oscillation |
| `dynamic.freezeFraction` | 0.2 | fixed | D19: last 20 % of iterations at constant prices |
| `dynamic.minVehicles` | 5 | fixed | D15: same rule as the fixed table |
| `dynamic.binSize_s` | 900 | fixed | 15-min bins, same as the fixed table |
| `departureTimeChoice.shifts_min` | −60, −30, 0, 30, 60 | tunable (resolution) | D21: half-hour steps match the hourly peak windows; must contain 0 |
| `departureTimeChoice.earlyPenalty_CHF_h` | 18.0 | behavioural | D23: 1.2 × VOT (raised from Small's 0.6 × after the 3B runs) |
| `departureTimeChoice.latePenalty_CHF_h` | 36.0 | behavioural | D23: 2.4 × VOT (Small 1982) |
| `departureTimeChoice.strategyWeight` | 0.05 | fixed | D20: same share of agents per iteration as mode choice |

The `departureTimeChoice.*` values are config settings (`--config:departureTimeChoice.<name> <value>`), not credit
parameters, because time choice also runs without credits (D24).

**Parameter groups.** Fixed settings come from data or design conventions. Policy levers vary in the sweep,
and behavioural settings get sensitivity checks. Each comparison uses a matching control.

## Open issues

**Earlier congestion reports and fixed price tables used bike travel times and the continuous free-flow reference.**
The evaluator now reads `networkMode` from `vehicle enters traffic` events, skips bike traversals, and uses the QSim
reference in D16. ✅ Resolved: the price table was regenerated and 1a / 1b rerun and re-evaluated ("Current
results"). Only the superseded runs still use the original table.

**Forced car tours can exceed the credit budget.** In 1b, resident `1176674` reached a zero-distance `car_loop` from the input with 0.7437 credits remaining. The loop cost 1 credit, and the mode rules offered no walking or other non-car option. The budget rejected the only option and replanning stopped.

The tour model now checks vehicle continuity, trip rules, routing and utility as usual. A feasible walking tour remains available through the non-car safety net. If the budget rules out every otherwise feasible tour, the model selects the one with the smallest projected credit overrun. Each exception logs the resident, trip number, modes and projected overrun, and the iteration credit summary reports the count. Root cause fixed by D13: loop trips are now free and never blocked, so this case can no longer occur. The fallback stays as a guard; any forced overflow logged from now on is a real budget problem and worth checking.

## Model

### Congestion reference time

QSim advances in one-second steps in the Fribourg runs. It floors the nominal link travel time to a whole second and
processes the exit at the next eligible node step. The fixed pricing table (B), the dynamic update (C), and the Python
delay calculation therefore use `t_ref = floor(link length / free speed) + 1 second`. TTI is `max(1, mean link travel
time / t_ref)`, and delay per vehicle is `max(0, mean link travel time − t_ref)`.

At 07:00 on baseline link `1186191`, 43 non-bike traversals averaged 2.00 s. The continuous free-flow time of 1.019 s
produced a TTI of 1.96 and a medium surcharge. The QSim reference is 2.00 s, giving a TTI of 1.00 for that bin.

### Cost per trip

| Mode | Credits |
|------|---------|
| Car  | constant + `distanceFactor` × ln(1 + km) + Σ congestion price of each link entered |
| PT   | constant × peak factor (in peak windows) |
| Bike | constant |
| Walk | 0 |
| Car passenger | car credits of the same trip ÷ occupancy (default 1.0 = same as car) |

Congestion price of a link = (credits/km of its TTI level when the car enters it) × link length.
TTI from the fixed baseline table (B), or with dynamic pricing (C) from the smoothed congestion of earlier
iterations (D15–D19).
Input file: `link_id`, bin start (`time_bin_start_s` or `bin_start_hour`), optional bin end, `tti` or `congestion_ratio_per_link`.

### Utility (per tour)
`U = Σ_trips (U_base − β_cost · creditValue_CHF · credits) − f`

### Budget and look-ahead (per replanning of one agent)
```
for each tour of the day, in order:
  for each mode combination:
     utility (incl. credit term) − f
     look-ahead: credits of earlier tours + this tour + minimum future need ≤ B_person ?
                 no → reject, unless the option uses neither car nor car passenger (D9)
  logit picks one admitted option
  if only budget-rejected options remain: choose the smallest overrun and log it
```

### Departure-time choice (3B, per replanning of one agent)
```
for each tour of the day, in order (modes unchanged):
  for each shift s in shifts_min (relative to the input times):
     move all activity end times of the tour to input + s
     feasible? starts after the previous tour, ends before the next one, all tour constraints
               (incl. credit budget) accept it — the current timing is always feasible
     utility = tour utility at the new times (travel times + credits) − schedule-delay penalty(s)
  logit picks one shift; routes are updated for the new times
```

**Phase-3 extension:** per-agent walk/bike distance limits, drawn once per agent (person id + seed) from a
log-normal fitted to the baseline trip distances per mode.

## Phases

| Phase | Content | Expected outcome |
|-------|---------|------------------|
| **0. Baseline** | Calibrated Fribourg 10% scenario unchanged; link × time congestion | Reference values; input for link prices |
| **1a. Pricing** | Credit costs, credit utility term, credit-aware routing | Runnable "pricing without budget" scenario |
| **1b. Budget** | Budget B, look-ahead constraint, f, credit output CSV | Credit balances visible; budget binds for some agents |
| **2. Testing & tuning** | One-at-a-time tests for policy levers and behavioural parameters | Direction and size of changes in travel choices, delay, and credit balances |
| **3A. Dynamic pricing** | Congestion prices updated from the previous iterations (option C) instead of the fixed baseline table (B) | Prices follow the congestion the policy leaves; comparison B vs. C |
| **3B. Departure-time choice** | Agents can shift departure times, so the peak surcharges (car congestion, PT peak factor) can cause peak spreading | Peak spreading |
| **3C. Fine tuning (optional)** | Per-agent acceptable distances in the look-ahead; more detailed scarcity penalty f | More realistic look-ahead and scarcity behaviour |
| **4. Distribution by metrics** | Model from 2–3 fixed; +15 % budget for residents with poor PT access (OVGK D / none) or a longest trip ≥ 20 km, same total credits (D25–D27) | Similar effect, smaller burden for poorly served / long-commute groups |
| **5. Analysis** | Baseline vs. pricing only vs. equal budget vs. metric-based budget | Mode shares, car km, delay, utility loss by group (income, OVGK, region), credit balances |

**Limitations:** activity chains are fixed (measure utility loss, not lost activities); no PT crowding; bikes pass
queued cars (seepage, 0.2 PCU); freight is exempt; "dynamic" means "based on the previous iteration".

### Phase 2: testing plan

The goal is to estimate how outcomes respond to each parameter. The Euler sweep tests **two values per
policy lever or behavioural parameter** and compares them with a control at the defaults. All full runs
use 60 iterations, seed 518745, occupancy 1.0, and the corrected baseline TTI table. Prices stay fixed
except for the dynamic smoothing comparison, which uses its own dynamic control at 0.3.

Price and scarcity comparisons use the default allowance of 11.5916 credits as a fixed amount. This
keeps a change to a trip price from also recalculating the daily allowance through D6. The two D6
inputs run with that rule active. In particular, testing 3 and 30 PT trips spans the point where the
PT calculation overtakes the car round-trip allowance. The direct allowance tests use 17.0425 and
31.4738 credits, covering 75 % and 95 % of credit use in the corrected 1a run.

The [Euler workflow](scripts/phase2_euler.sh) submits two smoke tests, **30 full runs** (28 variants
and two controls), and a report job. The archive contains the exact sweep settings, per-run outcomes,
and the direction and size of each change from its control. Outcomes include driver vehicle-km,
mode shares, peak and daily delay, credit use, and budget pressure. The smoothing comparison also
reports TTI changes across updates. With a single seed and one parameter varied at a time, these are
descriptive tendencies at the settings tested.

**First tendencies** (driver km vs. control, from [the tendency plot](evaluation_phase2/plots/parameter_tendencies.png)):

| Effect | Parameter (low / high value) |
|---|---|
| Large | `budget.credits` 17.04 / 31.47: **+39 / +111 %**; `car.distanceFactor_credits` 1 / 3: **+54 / −10 %**; `budget.carRoundTripOneWay_km` 5 / 20: −9 / +16 %; `budget.ptTrips` 30: +21 % (raises B to 15 credits; 3 has no effect) |
| Medium | `car.constant_credits` 0.5 / 1.5: +6 / −5 % |
| < 1 % | `creditValue_CHF`, both congestion surcharges, PT price and peak factor, bike price, scarcity `w` and `k`, `dynamic.smoothing` |

Peak delay moves in the same direction, at about half to two thirds of the size. With the budget on, **the size
of B decides the outcome**: prices matter mainly through how many car trips fit into B (distance factor,
constant), while the credit term in the utility and the congestion surcharges barely change behaviour. Effects
below ~1 % are within what a single seed can resolve.

## Running a scenario
```bash
mvn -Pstandalone -pl switzerland -am package -DskipTests        # in repo root
mkdir -p ~/AbMT/runs/<name> && cd ~/AbMT/runs/<name>             # never run inside the scenario folder
java -Xmx18g -cp <repo>/switzerland/target/switzerland-2.0.0.jar org.eqasim.switzerland.ch_cmdp.RunSimulation \
  --config-path ~/AbMT/abmt-2026/A2.1/Fribourg_10pct/fribourg_config.xml \
  --config:controller.outputDirectory ~/AbMT/runs/<name>/output --config:global.numberOfThreads 16
```
Keep the seed (518745) and the git commit fixed across compared runs.

**With mobility credits** (off by default, so the command above is the baseline), add:
```bash
  --config:mobilityCredits.enabled true \
  --config:mobilityCredits.congestionPath <path/to/link_congestion_15min_bins.csv> \
  --credit-parameter:creditValue_CHF 1.0          # any parameter from the table above
```
Optional: `mobilityCredits.parametersPath` (yml with parameters), `residentAttribute` / `residentValue`.
The log shows how many persons are residents and how many links have congestion data.

**With the budget (1b)**, also add `--config:mobilityCredits.budgetEnabled true`. Without it, the run is
"pricing without budget" (1a). The run scripts then switch the DMC settings themselves (tour estimator
`MobilityCreditsCumulative`, extra tour constraint `MobilityCreditsBudget`); the config needs modelType `Tour` and
tourEstimator `Cumulative`, which the Fribourg config has.

**Which phase to run (D14):** same code and parameters, only the switches differ.

| Phase | `mobilityCredits.enabled` | `mobilityCredits.budgetEnabled` | `mobilityCredits.dynamicPricing` | `departureTimeChoice.enabled` |
|---|---|---|---|---|
| 0. Baseline | false (default) | – | – | false (default) |
| 1a. Pricing | true | false (default) | false (default) | false (default) |
| 1b. Budget | true | true | false (default) | false (default) |
| 3A. Dynamic pricing | true | true or false (with / without budget) | true | false (default) |
| 3B. Departure-time choice | true | true or false | true or false | true |
| 3B control: baseline + time choice | false | – | – | true |
| 4. Metric-based budget | true | true | as in the reference | as in the reference |

Phase 4 additionally sets `mobilityCredits.metricBudget true` (default false). It is compared with the same settings
and `metricBudget false` (equal budget). The persons output then has a `budget_bonus` column.

Later phases add their own switch here (e.g. metric-based budget), off by default.
Dynamic pricing still needs `congestionPath` as the starting table (D17).
3B is judged against its control: policy + time choice vs. baseline + time choice (D24).
The time-choice switch sits outside `mobilityCredits.*` so the control can run without credits (exception to D14).

**Credit output** (whenever credits are enabled, also without budget):
- Log line per iteration: mean credits/day, % of residents with < 10 % budget left, % over budget, % budget raised,
  options rejected by the look-ahead, options accepted by the safety net, and forced budget overflows selected.
- `ITERS/it.N/N.mobility_credits_persons.csv.gz` every `mobilityCredits.outputInterval` iterations (default 10)
  and in the last: budget, credits used, balance, credits per mode per resident.
- `mobility_credits_trips.csv.gz` in the last iteration: credits per trip.
- A pricing-only run's persons file gives today's daily credits per resident: the input for D12.
- With dynamic pricing: `ITERS/it.N/N.mobility_credits_congestion.csv.gz` (same interval and last iteration) holds
  the TTI table used in that iteration, in the input format, so it can be reused as `congestionPath`. Log line per
  update: congested links, medium / high link-bins, mean TTI change (should shrink towards the freeze).
- With departure-time choice: log line per iteration with the shifts chosen in that replanning, and the share of
  all activity end times currently shifted by −60 … +60 min against the input (should settle over the iterations).
