# Phase 3B budget sweep

Five full Fribourg runs vary only the daily allowance. The bundled references
are Phase 0 and completed Euler job 23936449 with a 1,000-credit allowance.
Comparisons with 1,000 credits measure responses under tighter allowances
with the other Phase 3B settings held fixed. Comparisons with Phase 0 include
the changes associated with pricing, scheduling and the budget.

## Reading the report

- `summary.csv` gives resident car-driver share and distance, public transport
  share, and daily and peak network delay. Driver distance and network delay
  are scaled from the 10% sample. Peak periods are 07:00–09:00 and 16:00–19:00.
- `who_changes_by_budget.csv` gives counts, denominators, and outcomes for each
  group and reference. The per-budget directories contain mode-to-mode
  transitions, match coverage and 15-minute network delay profiles.
- `budget_response.png` shows the outcomes across allowances with both
  references as horizontal lines. `home_grid_changes.png` shows the share
  changing mode or time versus the 1,000-credit run in home cells with at
  least 20 matched residents. All cells are in the CSV.
- [Group plots](group_plots/) compare behaviour and budget pressure across
  the five allowances by resident group.
- [Plot 09](plots/09_mode_share_car_driver_passenger.png) compares the two
  references and five budgets with separate shares for car drivers and
  passengers. [Plot 08](plots/08_network_congestion_15min.png) shows
  15-minute network delay and volume-weighted travel time index for the
  scenarios with link-volume data in `plots/network_congestion_15min.csv`.
- Each case records final credit use and the percentages of residents whose
  assigned budget was raised, whose use exceeded it, or who had less than
  10% of it left. These are outcomes for the policy case in both comparisons.

Group membership comes from Phase 0. Income is the scenario's monthly
household income per capita. Location uses the resident's recorded home,
with municipality type and a 2 km Swiss LV95 grid. A grid label contains
the lower-left easting and northing in metres. Commute distance is the
straight-line distance from home to the first observed primary work
location, with a secondary work location as fallback. The household types
use MATSim's household membership and ages. A household with children
has at least one member under 18. The other typed households are single
person or multi-person without children. OVGK is the recorded public
transport accessibility class. Missing values are reported explicitly.

Trips in the five evaluated mode classes are matched by person and trip
number, with the same start and end locations and activity types required.
Resident change rates use people with at least one matched trip. A resident
counts as changing mode or departure when at least one matched trip has
the corresponding change. The departure threshold is an absolute
difference of 30 minutes. The same-mode indicator shows departure shifts
among trips that kept their mode. Earlier and later shares can overlap
when a resident makes several trips. Travel time is the change in total
recorded time on matched trips, averaged over residents. The share with a
travel-time increase of at least 15 minutes uses residents with recorded
travel times on matched trips. The paired
changes are observed differences between runs. Rerouting and differences
in journey duration can also shift a recorded departure.

Each budget has one run at seed 518745. Reports include change magnitudes
and match coverage for descriptive comparison. Budget, population and
group findings apply to this simulation sample.
