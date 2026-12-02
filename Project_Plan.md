# Project Plan – Mobility Credits & Congestion Pricing, Fribourg (eqasim / MATSim)

## Goal
Reduce car use (trips, km) and congestion, and shift demand to PT, bike and walk, using a
daily mobility-credit budget with congestion-dependent credit prices. Then check who carries the burden.

## Status (2026-12-01)

| Phase | Status |
|---|---|
| **0. Baseline** | ✅ Baseline run, evaluation script (`evaluate_matsim_fribourg.py`), congestion per link and 15-min bin (TTI) |
| **1a. Pricing** | ✅ Credit cost per trip, credit utility term (residents only, no income factor), credit-aware car routing |
| **1b. Budget** | ✅ Implemented and unit-tested (budget B, look-ahead constraint, scarcity penalty f, credit output CSV). The Fribourg run completed 60 iterations. |
| **2. Testing & tuning** | 🔄 Initial 1a and 1b runs evaluated, at occupancy 2 and 1.0 (D5). |
| **3A. Dynamic pricing** | ✅ Implemented and unit-tested (switch `dynamicPricing`, D15–D19); not yet run on the scenario |
| 3B.–5. | Not started |

### First results: baseline vs. pricing without budget (residents)

| Indicator | Baseline | Pricing (1a) | Change |
|---|---|---|---|
| Car mode share (incl. car passenger) | 66.1 % | 61.3 % | −4.9 pp |
| PT / bike / walk share | 10.4 / 2.4 / 21.1 % | 13.1 / 3.1 / 22.6 % | +2.7 / +0.7 / +1.5 pp |
| Car km (scaled) | 12.69 M | 12.41 M | −2.2 % |
| Network delay, all traffic (veh·h) | 55,663 | 47,420 | −14.8 % |

The shift is strongest for 2–20 km trips (car −5 to −6 pp, mostly to PT); trips above 50 km don't change.
Source: `evaluation_base_vs_phase1/`.

### 1a (occupancy 2)

The pricing-only rerun used the regenerated baseline TTI table with a minimum of five simulated traversals per link per 15-minute bin. Person and trip metrics use the simulation's Fribourg resident filter (`cantonName = fribourg`). Network delay includes all traffic.

| Indicator | Baseline | Pricing (1a) | Change |
|---|---:|---:|---:|
| Resident driver vehicle-km | 5.55 M | 5.18 M | −6.7 % |
| Car driver share | 51.17 % | 46.95 % | −4.22 pp |
| Car passenger share | 12.80 % | 13.25 % | +0.45 pp |
| Public transport share | 11.19 % | 13.03 % | +1.84 pp |
| Walking share | 22.48 % | 23.87 % | +1.40 pp |
| Cycling share | 2.36 % | 2.90 % | +0.53 pp |
| All-day network delay (veh·h) | 55,663 | 50,243 | −9.7 % |
| Peak network delay (veh·h), 07:00–09:00 and 16:00–19:00 | 24,648 | 21,378 | −13.3 % |

Driver vehicle-km uses resident `car` legs scaled from the 10 % sample. Changes use unrounded values.

In 1a, **34.9 % of residents** used more than the proposed **11.59-credit** daily allowance. This gives a reference for how much demand the default 1b budget might affect. Actual budget pressure will depend on how residents adapt and whose allowance is raised.

[Mode share by driver and passenger](evaluation_baseline_vs_phase1a_updated/plots/09_mode_share_car_driver_passenger.png) · [Network delay and TTI](evaluation_baseline_vs_phase1a_updated/plots/08_network_congestion_15min.png)

### 1b (occupancy 2)

The budget run completed 60 iterations with an **11.59-credit** daily allowance and used the same baseline TTI table as the pricing-only run. Trip metrics cover Fribourg residents (`cantonName = fribourg`), and network delay includes all traffic.

| Indicator | Pricing (1a) | Pricing + budget (1b) | Change |
|---|---:|---:|---:|
| Resident driver vehicle-km | 5.18 M | 2.21 M | −57.3 % |
| Car driver share | 46.95 % | 19.61 % | −27.34 pp |
| Car passenger share | 13.25 % | 22.58 % | +9.34 pp |
| Public transport share | 13.03 % | 22.74 % | +9.71 pp |
| Walking share | 23.87 % | 28.39 % | +4.52 pp |
| Cycling share | 2.90 % | 6.68 % | +3.78 pp |
| All-day network delay (veh·h) | 50,243 | 37,422 | −25.5 % |
| Peak network delay (veh·h), 07:00–09:00 and 16:00–19:00 | 21,378 | 14,416 | −32.6 % |

Driver vehicle-km uses resident `car` legs scaled from the 10 % sample. Changes use unrounded values.

At iteration 60, residents used an average of **5.80 credits per day** and **11.3 %** exceeded their allowance. In 1a, **34.9 %** used more than the same allowance. The comparison reflects both the budget and the loop-pricing fix. The 1a run charged 445 loop trips, and 1b charged zero.

[Mode share by driver and passenger](evaluation_phase1a_vs_phase1b/plots/09_mode_share_car_driver_passenger.png) · [Network delay and TTI](evaluation_phase1a_vs_phase1b/plots/08_network_congestion_15min.png)

### 1a and 1b with occupancy 1.0 (current default, D5)

With occupancy 2, the 1b budget pushed about 9 pp of trips into the passenger seat. Both runs were repeated with `carPassenger.occupancy = 1.0`, so that a passenger pays the same as a driver. Same baseline, TTI table and budget (11.59 credits) as above.

| Indicator | Baseline | 1a occ 1 | 1b occ 1 | Change 1a / 1b vs. baseline |
|---|---:|---:|---:|---:|
| Car driver share | 51.2 % | ~48.1 % | ~19.9 % | ~−3 / ~−31 pp |
| Car passenger share | 12.8 % | ~11.5 % | ~13.4 % | ~−1 / ~+1 pp |
| Car share (driver + passenger) | 63.97 % | 59.60 % | 33.29 % | −4.37 / −30.68 pp |
| Public transport share | 11.19 % | 13.35 % | 27.98 % | +2.16 / +16.79 pp |
| Walking share | 22.48 % | 23.94 % | 29.41 % | +1.46 / +6.93 pp |
| Cycling share | 2.36 % | 3.12 % | 9.32 % | +0.75 / +6.95 pp |
| Resident car-km, driver + passenger (scaled) | 7.11 M | 6.78 M | 3.87 M | −4.6 / −45.5 % |
| All-day network delay (veh·h) | 55,663 | 52,068 | 45,040 | −6.5 / −19.1 % |

`~` values are read from the driver/passenger plots; the committed CSVs only hold the combined car share. Driver vehicle-km and peak delay still need to be extracted from the run outputs.

Compared with 1b at occupancy 2, the driver share stays at about 20 %, but the passenger loophole closes (~13 % instead of 22.6 %); the trips go to PT (+5.2 pp) and bike (+2.6 pp) instead.

**To check:** 1b at occupancy 1 has fewer car trips but **20 % more network delay** than 1b at occupancy 2 (45,040 vs. 37,422 veh·h). Possible causes: more network-simulated bikes (9.3 % vs. 6.7 %), more traffic from non-residents, or run-to-run noise.

Plots: [baseline vs. 1a](evaluation_baseline_vs_phase1a_occupancy_1.0/plots/09_mode_share_car_driver_passenger.png) · [baseline vs. 1b](evaluation_baseline_vs_phase1b_occupancy_1.0/plots/09_mode_share_car_driver_passenger.png) · [1a vs. 1b](evaluation_phase1a_vs_phase1b_occupancy_1.0/plots/09_mode_share_car_driver_passenger.png) · [network delay, baseline vs. 1b](evaluation_baseline_vs_phase1b_occupancy_1.0/plots/08_network_congestion_15min.png)

## Decisions & parameters (single source of truth)

### Design decisions

| # | Topic | Decision | Why |
|---|---|---|---|
| D1 | Who takes part | Residents of canton Fribourg (`cantonName = fribourg`); all others exempt | Study targets Fribourg; others still use the roads |
| D2 | Credits in utility | `β_cost · creditValue_CHF · credits`, plain cost coefficient, **no income factor** | A credit should hurt every agent equally |
| D3 | Congestion pricing | Fixed per link and 15-min bin from baseline TTI (option B); dynamic (C) later | Stable, explainable; no feedback oscillation |
| D4 | Routing | Residents' car routing adds the same link credits (as seconds) | Route and mode choice must see the same prices |
| D5 | Car passenger | Pays the **full car credits** of the same trip (occupancy 1.0); routed like before | Not linked to a driver in eqasim, so a cheaper passenger trip is a loophole: with occupancy 2, 1b moved ~9 pp of trips into the passenger seat (12.8 → 22.6 %); with 1.0 it stays near baseline (~13 %) |
| D6 | Budget B (equal) | `B = max(6 PT trips, one car round trip of 2 × 10 km)`, both at **off-peak / uncongested** prices | A car day has ≥ 2 trips: pricing the allowance as one 20 km trip would forbid almost every car commute |
| D7 | Budget too small for a day | `B_person = max(B, minimum credits the agent's day needs)` | Every agent must keep a feasible day |
| D8 | Unaffordable options | Excluded by a **look-ahead constraint** (never by utility 0 / −∞) | Tours are chosen one after another; without look-ahead the morning tour can strand the evening tour |
| D9 | Safety net | The budget admits feasible options without car or car passenger. If it blocks every otherwise feasible option, allow the smallest projected overrun and log it. | Keeps forced car tours feasible while preserving mode and routing constraints |
| D10 | Future need (look-ahead) | Per remaining trip: walk if ≤ 2 km, bike if ≤ 8 km, else PT; distance = straight line × 1.3 | No routing needed; PT credits don't depend on the route |
| D11 | Scarcity penalty f | `f = w · (credit term per credit) · c_tour · s^k`, `s = (c_tour + future need) / balance` (0..1) | Plenty left → s ≈ 0 → ~no penalty; tight → full penalty |
| D12 | Budget calibration check | Later: check B against the baseline's daily credits per resident ("B covers X %"), may replace D6 | Ties B to observed behaviour instead of a rule of thumb |
| D13 | Loop trips (`*_loop`) | **0 credits**, never blocked by the budget | Survey trips with the same start and end: teleported with 0 km, no road use, mode fixed by the input. A price can't change behaviour and only uses up budget (caused the 1b crash of resident `1176674`) |
| D14 | Running earlier phases | Every new feature gets its own `mobilityCredits.*` switch, **off by default**; one shared parameter file for all phases | Any earlier phase stays runnable with the current code (e.g. 1a = budget off); parameter changes apply to all phases |
| D15 | 3A: measuring congestion | In the simulation, per link and 15-min bin, **cars and trucks only**, ≥ 5 traversals (else uncongested) | Both the fixed table and dynamic observer exclude bike travel times. Bikes use 0.2 PCU in QSim, so their effect on car travel times still shows up in the measurements. |
| D16 | TTI and delay reference time | Use `floor(link length / free speed) + 1` seconds for the one-second QSim runs. | The fixed price table and dynamic pricing use the same free-flow reference. This avoids charging for QSim's time step on short links. |
| D17 | 3A: starting point | Iteration 0 uses the fixed baseline table (B) | Same start as 1a/1b; C only shows how prices move from there |
| D18 | 3A: smoothing | `next = 0.7 · current + 0.3 · measured` after every iteration | Damps oscillation (leave priced road → road free → come back) |
| D19 | 3A: freeze | No price updates in the last 20 % of iterations (from it. 48 of 60) | Agents settle under constant prices; the evaluation shows a stable state |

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
| `budget.credits` | 0 | lever | Sets the allowance directly when positive. Zero activates the D6 rule. |
| `budget.walkMax_km` / `bikeMax_km` | 2 / 8 | fixed | D10: matches the baseline mode-by-distance shares |
| `budget.beelineFactor` | 1.3 | fixed | Usual straight-line → network detour |
| `scarcity.weight` (w) | 1.0 | behavioural | At full scarcity a credit counts double |
| `scarcity.exponent` (k) | 2.0 | behavioural | Penalty only bites when credits get tight |
| `dynamic.smoothing` | 0.3 | behavioural | D18: damps price oscillation |
| `dynamic.freezeFraction` | 0.2 | fixed | D19: last 20 % of iterations at constant prices |
| `dynamic.minVehicles` | 5 | fixed | D15: same rule as the fixed table |
| `dynamic.binSize_s` | 900 | fixed | 15-min bins, same as the fixed table |

**Parameter groups.** Fixed settings come from data or design conventions. Policy levers vary in the sweep,
and behavioural settings get sensitivity checks. Each comparison uses a matching control.

## Open issues

**Earlier congestion reports and fixed price tables used bike travel times and the continuous free-flow reference.**
The evaluator now reads `networkMode` from `vehicle enters traffic` events, skips bike traversals, and uses the QSim
reference in D16. Re-evaluate existing runs from their event files to update reported delay. Regenerate the baseline
price table and rerun pricing scenarios to measure how corrected prices affect travel choices. The earlier results
above use the original table.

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
| **4. Distribution by metrics** | Model from 2–3 fixed; scale B by distance to work and PT availability (OVGK) | Similar effect, smaller burden for poorly served / long-commute groups |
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

| Phase | `mobilityCredits.enabled` | `mobilityCredits.budgetEnabled` | `mobilityCredits.dynamicPricing` |
|---|---|---|---|
| 0. Baseline | false (default) | – | – |
| 1a. Pricing | true | false (default) | false (default) |
| 1b. Budget | true | true | false (default) |
| 3A. Dynamic pricing | true | true or false (with / without budget) | true |

Later phases add their own switch here (e.g. metric-based budget), off by default.
Dynamic pricing still needs `congestionPath` as the starting table (D17).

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
