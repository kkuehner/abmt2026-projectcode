package org.eqasim.switzerland.ch_cmdp.departure_time;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Random;
import java.util.Set;
import java.util.function.DoubleUnaryOperator;

import org.junit.Test;
import org.matsim.api.core.v01.Coord;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.population.Activity;
import org.matsim.api.core.v01.population.Leg;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.population.Plan;
import org.matsim.api.core.v01.population.Population;
import org.matsim.contribs.discrete_mode_choice.components.estimators.CumulativeTourEstimator;
import org.matsim.contribs.discrete_mode_choice.components.tour_finder.ActivityTourFinder;
import org.matsim.contribs.discrete_mode_choice.model.DiscreteModeChoiceTrip;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourCandidate;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourConstraint;
import org.matsim.contribs.discrete_mode_choice.model.trip_based.TripEstimator;
import org.matsim.contribs.discrete_mode_choice.model.trip_based.candidates.DefaultTripCandidate;
import org.matsim.contribs.discrete_mode_choice.replanning.TripListConverter;
import org.matsim.core.config.Config;
import org.matsim.core.config.ConfigUtils;
import org.matsim.core.population.PopulationUtils;
import org.matsim.core.router.TripStructureUtils;
import org.matsim.core.utils.timing.TimeInterpretation;

public class TestDepartureTimeChoice {
	private static final double DELTA = 1e-6;
	private static final double H = 3600.0;
	private static final double TRIP_DURATION = 600.0;

	/** Utility per hour early / late in the tests: large, so the logit choice is practically deterministic. */
	private static final double EARLY = 100.0;
	private static final double LATE = 1000.0;

	// ----- plans -----

	private static Activity activity(String type, double x, double endTime) {
		Activity activity = PopulationUtils.createActivityFromCoord(type, new Coord(x, 0));

		if (!Double.isNaN(endTime)) {
			activity.setEndTime(endTime);
		}

		return activity;
	}

	private static Leg car() {
		Leg leg = PopulationUtils.createLeg("car");
		TripStructureUtils.setRoutingMode(leg, "car");
		return leg;
	}

	/** home -> activities (type, end time) -> home; the last home has no end time. */
	private static Person person(Population population, String id, Object... chain) {
		Person person = population.getFactory().createPerson(Id.createPersonId(id));
		Plan plan = population.getFactory().createPlan();

		for (int i = 0; i < chain.length; i += 2) {
			if (i > 0) {
				plan.addLeg(car());
			}

			plan.addActivity(activity((String) chain[i], 1000.0 * i, (Double) chain[i + 1]));
		}

		person.addPlan(plan);
		person.setSelectedPlan(plan);
		population.addPerson(person);
		return person;
	}

	private static Population population() {
		return PopulationUtils.createPopulation(ConfigUtils.createConfig());
	}

	private static double endTime(Person person, int activity) {
		return PreferredTimes.mainActivities(person.getSelectedPlan()).get(activity).getEndTime().seconds();
	}

	// ----- algorithm -----

	private static final List<Double> SHIFTS = List.of(-3600.0, -1800.0, 0.0, 1800.0, 3600.0);

	private static TourConstraint acceptAll(boolean afterEstimation) {
		return new TourConstraint() {
			@Override
			public boolean validateBeforeEstimation(List<DiscreteModeChoiceTrip> tour, List<String> modes,
					List<List<String>> previousModes) {
				return true;
			}

			@Override
			public boolean validateAfterEstimation(List<DiscreteModeChoiceTrip> tour, TourCandidate candidate,
					List<TourCandidate> previousCandidates) {
				return afterEstimation;
			}
		};
	}

	/** Every trip costs utility(departure time) and takes 10 minutes. */
	private static DepartureTimeChoiceAlgorithm algorithm(Population population, DoubleUnaryOperator utility,
			boolean constraintAccepts, DepartureTimeChoiceStats stats, Set<DiscreteModeChoiceTrip> seen) {
		return algorithm(new PreferredTimes(population), utility, constraintAccepts, stats, seen);
	}

	private static DepartureTimeChoiceAlgorithm algorithm(PreferredTimes preferredTimes, DoubleUnaryOperator utility,
			boolean constraintAccepts, DepartureTimeChoiceStats stats, Set<DiscreteModeChoiceTrip> seen) {
		Config config = ConfigUtils.createConfig();
		TimeInterpretation timeInterpretation = TimeInterpretation.create(config);
		TripEstimator tripEstimator = (person, mode, trip, previous) -> {
			seen.add(trip);
			return new DefaultTripCandidate(utility.applyAsDouble(trip.getDepartureTime()), mode, TRIP_DURATION);
		};

		return new DepartureTimeChoiceAlgorithm(new Random(0),
				new CumulativeTourEstimator(tripEstimator, timeInterpretation),
				(person, trips, modes) -> acceptAll(constraintAccepts), (person, trips) -> List.of("car"),
				new ActivityTourFinder(List.of("home")), new TripListConverter(), preferredTimes, SHIFTS, EARLY, LATE,
				timeInterpretation, stats);
	}

	private static Set<DiscreteModeChoiceTrip> seen() {
		return Collections.newSetFromMap(new IdentityHashMap<>());
	}

	/** Peak 7:30-8:30 costs 10000 per trip. */
	private static final DoubleUnaryOperator PEAK = t -> (t >= 7.5 * H && t < 8.5 * H) ? -10000.0 : 0.0;

	@Test
	public void leavesThePeakEarlyBecauseLateCostsMore() {
		Population population = population();
		Person person = person(population, "p", "home", 8 * H, "work", 17 * H, "home", Double.NaN);
		var stats = new DepartureTimeChoiceStats(SHIFTS);
		var seen = seen();

		algorithm(population, PEAK, true, stats, seen).run(person.getSelectedPlan());

		// -60: penalty 100; +30: penalty 500; -30 and 0 are in the peak
		assertEquals(7 * H, endTime(person, 0), DELTA);
		assertEquals(16 * H, endTime(person, 1), DELTA); // the whole tour moves
		assertEquals(1L, stats.getAndReset()[0]);
		// every shift was estimated on its own trip copies (DMC caches estimates per trip object)
		assertEquals(2 * SHIFTS.size(), seen.size());
	}

	@Test
	public void staysAtInputTimeWithoutReasonToShift() {
		Population population = population();
		Person person = person(population, "p", "home", 8 * H, "work", 17 * H, "home", Double.NaN);

		algorithm(population, t -> 0.0, true, new DepartureTimeChoiceStats(SHIFTS), seen())
				.run(person.getSelectedPlan());

		assertEquals(8 * H, endTime(person, 0), DELTA);
	}

	@Test
	public void shiftsAreMeasuredAgainstTheInputSoTheyCanGoBack() {
		Population population = population();
		Person person = person(population, "p", "home", 8 * H, "work", 17 * H, "home", Double.NaN);
		var stats = new DepartureTimeChoiceStats(SHIFTS);
		var input = new PreferredTimes(population); // taken once, before any replanning

		algorithm(input, PEAK, true, stats, seen()).run(person.getSelectedPlan());
		assertEquals(7 * H, endTime(person, 0), DELTA);

		// the peak disappears: being 60 min early now only costs, so the agent returns to 8:00
		algorithm(input, t -> 0.0, true, stats, seen()).run(person.getSelectedPlan());
		assertEquals(8 * H, endTime(person, 0), DELTA);
	}

	@Test
	public void tourMayNotRunIntoTheNextTour() {
		Population population = population();
		// tour 1: home 8:00 -> shop 8:40 -> home 9:00; tour 2: home 9:00 -> leisure 12:00 -> home
		Person person = person(population, "p", "home", 8 * H, "shop", 8 * H + 2400, "home", 9 * H, "leisure",
				12 * H, "home", Double.NaN);

		// later is better: +30 and +60 would end tour 1 after 9:00, so 0 is the latest feasible shift
		DoubleUnaryOperator later = t -> t < 9 * H ? 1000.0 * t / H : 0.0;
		algorithm(population, later, true, new DepartureTimeChoiceStats(SHIFTS), seen())
				.run(person.getSelectedPlan());

		assertEquals(8 * H, endTime(person, 0), DELTA);
	}

	@Test
	public void rejectedShiftsAreNotChosenButTheCurrentTimeAlwaysIs() {
		Population population = population();
		Person person = person(population, "p", "home", 8 * H, "work", 17 * H, "home", Double.NaN);

		// e.g. the credit budget rejects every option: the agent keeps its time
		algorithm(population, PEAK, false, new DepartureTimeChoiceStats(SHIFTS), seen())
				.run(person.getSelectedPlan());

		assertEquals(8 * H, endTime(person, 0), DELTA);
	}

	@Test
	public void penaltyIsAsymmetricAndLinear() {
		var algorithm = algorithm(population(), t -> 0.0, true, new DepartureTimeChoiceStats(SHIFTS), seen());
		assertEquals(0.0, algorithm.penalty(0.0), DELTA);
		assertEquals(50.0, algorithm.penalty(-1800.0), DELTA);
		assertEquals(1000.0, algorithm.penalty(3600.0), DELTA);
		// D23: CHF per hour times |beta_cost|
		assertEquals(9.0 * 0.0951, DepartureTimeChoiceStrategyProvider.toUtility_h(9.0, -0.0951), DELTA);
		assertEquals(36.0 * 0.0951, DepartureTimeChoiceStrategyProvider.toUtility_h(36.0, -0.0951), DELTA);
	}

	// ----- input times -----

	@Test
	public void preferredTimesOnlyForMainPopulation() {
		Population population = population();
		Person resident = person(population, "p", "home", 8 * H, "work", 17 * H, "home", Double.NaN);
		Person truck = person(population, "t", "start", 6 * H, "end", Double.NaN);
		PopulationUtils.putSubpopulation(truck, "freight");

		var times = new PreferredTimes(population);
		double[] residentTimes = times.get(resident.getId());
		assertEquals(3, residentTimes.length);
		assertEquals(8 * H, residentTimes[0], DELTA);
		assertTrue(Double.isNaN(residentTimes[2]));
		assertNull(times.get(truck.getId()));
	}

	// ----- config -----

	@Test
	public void configParsesShiftsAndAddsStrategyOnce() {
		var group = new DepartureTimeChoiceConfigGroup();
		assertEquals(List.of(-3600.0, -1800.0, 0.0, 1800.0, 3600.0), group.getShifts_s());

		group.setShiftsAsString("30, -15");
		assertThrows(IllegalStateException.class, group::getShifts_s); // 0 is required

		Config config = ConfigUtils.createConfig(new DepartureTimeChoiceConfigGroup());
		int before = config.replanning().getStrategySettings().size();
		DepartureTimeChoiceModule.adaptConfig(config); // disabled: nothing
		assertEquals(before, config.replanning().getStrategySettings().size());

		DepartureTimeChoiceConfigGroup.get(config).setEnabled(true);
		DepartureTimeChoiceModule.adaptConfig(config);
		DepartureTimeChoiceModule.adaptConfig(config);
		assertEquals(before + 1, config.replanning().getStrategySettings().size());
		assertTrue(config.replanning().getStrategySettings().stream()
				.anyMatch(s -> s.getStrategyName().equals(DepartureTimeChoiceModule.STRATEGY_NAME)
						&& s.getWeight() == 0.05));
	}
}
