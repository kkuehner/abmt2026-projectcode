package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.util.List;
import java.util.Map;
import java.util.Random;

import org.junit.Before;
import org.junit.Test;
import org.matsim.api.core.v01.Coord;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.population.Plan;
import org.matsim.contribs.discrete_mode_choice.model.DiscreteModeChoiceTrip;
import org.matsim.contribs.discrete_mode_choice.model.DiscreteModeChoiceModel.FallbackBehaviour;
import org.matsim.contribs.discrete_mode_choice.model.DiscreteModeChoiceModel.NoFeasibleChoiceException;
import org.matsim.contribs.discrete_mode_choice.model.constraints.CompositeTourConstraintFactory;
import org.matsim.contribs.discrete_mode_choice.model.mode_chain.DefaultModeChainGenerator;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.DefaultTourCandidate;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourBasedModel;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourCandidate;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourConstraint;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourEstimator;
import org.matsim.contribs.discrete_mode_choice.model.trip_based.candidates.DefaultRoutedTripCandidate;
import org.matsim.contribs.discrete_mode_choice.model.trip_based.candidates.TripCandidate;
import org.matsim.contribs.discrete_mode_choice.model.utilities.MaximumSelector;
import org.matsim.contribs.discrete_mode_choice.modules.ModelModule;
import org.matsim.contribs.discrete_mode_choice.modules.config.DiscreteModeChoiceConfigGroup;
import org.matsim.core.config.Config;
import org.matsim.core.config.ConfigUtils;
import org.matsim.core.network.NetworkUtils;
import org.matsim.core.population.PopulationUtils;
import org.matsim.core.trafficmonitoring.FreeSpeedTravelTime;
import org.matsim.core.utils.timing.TimeInterpretation;

/** Budget, day profile, look-ahead constraint, scarcity penalty and DMC config switch (Phase 1b). */
public class TestCreditBudget {
	private static final double DELTA = 1e-9;
	private static final double H = 3600.0;

	private MobilityCreditsParameters parameters;

	@Before
	public void setUp() {
		parameters = MobilityCreditsParameters.buildDefault();
		parameters.car.constant_credits = 1.0;
		parameters.car.distanceFactor_credits = 2.0;
		parameters.pt.constant_credits = 0.5;
		parameters.pt.peakFactor = 1.5;
		parameters.bike.constant_credits = 0.1;
		parameters.budget.credits = 0.0; // these tests check the D6 rule; the default is a fixed 25.4405
		parameters.budget.ptTrips = 6.0;
		parameters.budget.carRoundTripOneWay_km = 10.0;
		parameters.budget.walkMax_km = 2.0;
		parameters.budget.bikeMax_km = 8.0;
		parameters.budget.beelineFactor = 1.3;
	}

	private CreditCalculator calculator() {
		return new CreditCalculator(parameters, LinkCongestionTable.empty(), NetworkUtils.createNetwork(),
				new FreeSpeedTravelTime());
	}

	private DayProfiles profiles() {
		var calculator = calculator();
		return new DayProfiles(calculator, CreditBudget.equal(calculator, parameters),
				AcceptableDistances.fixed(parameters), parameters.budget.beelineFactor);
	}

	/** Person whose plan visits the given x coordinates (m) in order, leaving each activity at the given hour. */
	private static Person person(String id, double[] x_m, double[] endTime_h) {
		Person person = PopulationUtils.getFactory().createPerson(Id.createPersonId(id));
		Plan plan = PopulationUtils.createPlan(person);

		for (int i = 0; i < x_m.length; i++) {
			var activity = PopulationUtils.createAndAddActivityFromCoord(plan, i == 0 ? "home" : "other",
					new Coord(x_m[i], 0.0));

			if (i < x_m.length - 1) {
				activity.setEndTime(endTime_h[i] * H);
				PopulationUtils.createAndAddLeg(plan, "walk");
			}
		}

		person.addPlan(plan);
		person.setSelectedPlan(plan);
		return person;
	}

	@Test
	public void equalBudgetIsMaxOfPtTripsAndCarRoundTrip() {
		var calculator = calculator();
		double carRoundTrip = 2.0 * (1.0 + 2.0 * Math.log1p(10.0)); // ~11.59
		assertEquals(carRoundTrip, CreditBudget.equal(calculator, parameters).getBudget(null), DELTA);

		parameters.budget.ptTrips = 30.0; // 30 * 0.5 = 15 > 11.59
		assertEquals(15.0, CreditBudget.equal(calculator, parameters).getBudget(null), DELTA);
	}

	@Test
	public void dayProfileUsesCheapestAcceptableModePerRemainingTrip() {
		// home -> 1 km (walk, 0) -> 6 km away (bike, 0.1) -> 26 km away at 8h (PT peak, 0.75) -> home (PT, 0.5)
		// straight-line distances x 1.3: 1.3 km, 6.5 km, 26 km, 33.8 km
		Person person = person("p", new double[] { 0, 1000, 6000, 26000, 0 }, new double[] { 6, 7, 8, 12 });
		var day = profiles().get(person);

		assertEquals(4, day.getNumberOfTrips());
		assertEquals(0.0 + 0.1 + 0.75 + 0.5, day.getNeedFrom(0), DELTA);
		assertEquals(0.75 + 0.5, day.getNeedFrom(2), DELTA);
		assertEquals(0.0, day.getNeedFrom(4), DELTA);
		assertEquals(0.0, day.getNeedFrom(10), DELTA);
		assertFalse(day.isRaised());
		assertEquals(2.0 * (1.0 + 2.0 * Math.log1p(10.0)), day.getBudget(), DELTA);
	}

	@Test
	public void budgetIsRaisedToMinimumNeedOfTheDay() {
		parameters.pt.constant_credits = 5.0; // 3 long PT trips need 15 credits
		parameters.budget.ptTrips = 0.0;
		parameters.budget.carRoundTripOneWay_km = 0.0; // base budget = 2 * car constant = 2
		Person person = person("p", new double[] { 0, 20000, 40000, 0 }, new double[] { 12, 13, 14 });
		var day = profiles().get(person);

		assertTrue(day.isRaised());
		assertEquals(15.0, day.getBudget(), DELTA);
	}

	@Test
	public void fixedBudgetOverridesDefaultAndStillAllowsMinimumNeed() {
		parameters.budget.credits = 4.0;
		parameters.pt.constant_credits = 5.0;
		assertEquals(4.0, CreditBudget.equal(calculator(), parameters).getBudget(null), DELTA);

		Person person = person("p", new double[] { 0, 20000, 0 }, new double[] { 12, 13 });
		var day = profiles().get(person);
		assertTrue(day.isRaised());
		assertEquals(10.0, day.getBudget(), DELTA);
	}

	// ----- default and metric-based budget (Phase 4) -----

	@Test
	public void defaultBudgetIsTheFixedAllowanceFromThePhase3bSweep() {
		var defaults = MobilityCreditsParameters.buildDefault();
		var calculator = new CreditCalculator(defaults, LinkCongestionTable.empty(), NetworkUtils.createNetwork(),
				new FreeSpeedTravelTime());
		assertEquals(25.4405, CreditBudget.equalAmount(calculator, defaults), DELTA);
	}

	private static Person resident(org.matsim.api.core.v01.population.Population population, String id,
			String ovgk, double farthest_m) {
		Person person = person(id, new double[] { 0, farthest_m, 0 }, new double[] { 8, 17 });
		person.getAttributes().putAttribute("cantonName", "fribourg");

		if (ovgk != null) {
			person.getAttributes().putAttribute("ovgk", ovgk);
		}

		population.addPerson(person);
		return person;
	}

	@Test
	public void metricBudgetGivesOneBonusAndKeepsTheMeanEqual() {
		var population = PopulationUtils.createPopulation(ConfigUtils.createConfig());
		Person plain = resident(population, "plain", "A", 5000);
		Person classD = resident(population, "classD", "D", 5000);
		Person noClass = resident(population, "noClass", null, 5000);
		Person far = resident(population, "far", "B", 25000);
		Person both = resident(population, "both", "D", 25000);
		far.getAttributes().putAttribute("home_coordinate_x", "0.0"); // attributes may be text
		far.getAttributes().putAttribute("home_coordinate_y", "0.0");

		Person visitor = person("visitor", new double[] { 0, 50000, 0 }, new double[] { 8, 17 });
		population.addPerson(visitor); // not a resident: not counted

		var filter = ResidentFilter.create(population, "cantonName", "fribourg");
		var budget = new MetricCreditBudget(25.4405, parameters, population, filter);

		for (Person person : List.of(classD, noClass, far, both)) {
			assertTrue(person.getId().toString(), budget.hasBonus(person));
		}

		assertFalse(budget.hasBonus(plain));
		assertFalse(budget.hasBonus(visitor));
		assertEquals(1.15, budget.getBonus() / budget.getBase(), DELTA); // "both" gets the bonus once

		double mean = List.of(plain, classD, noClass, far, both).stream().mapToDouble(budget::getBudget).sum() / 5.0;
		assertEquals(25.4405, mean, DELTA); // same total credits as the equal budget
		assertEquals(25.4405 / (1.0 + 0.15 * 0.8), budget.getBase(), DELTA);
	}

	@Test
	public void longestTripAndPtClassHelpers() {
		Person person = person("p", new double[] { 0, 3000, 21000, 0 }, new double[] { 8, 12, 17 });
		assertEquals(21.0, MetricCreditBudget.longestDistance_km(person), DELTA);
		assertEquals(MetricCreditBudget.NO_CLASS, MetricCreditBudget.ptClass(person, "ovgk"));
		person.getAttributes().putAttribute("ovgk", "nan");
		assertEquals(MetricCreditBudget.NO_CLASS, MetricCreditBudget.ptClass(person, "ovgk"));
	}

	// ----- look-ahead constraint -----

	private static TripCandidate trip(String mode) {
		return new DefaultRoutedTripCandidate(0.0, mode, List.of(), 0.0);
	}

	private static CreditTourCandidate tour(double credits, String... modes) {
		return new CreditTourCandidate(0.0, java.util.Arrays.stream(modes).map(TestCreditBudget::trip).toList(),
				credits);
	}

	private static List<DiscreteModeChoiceTrip> trips(int n) {
		return java.util.stream.IntStream.range(0, n).mapToObj(i -> mock(DiscreteModeChoiceTrip.class)).toList();
	}

	/** Two tours of two trips; every trip needs at least 0.5 credits (PT); budget 6. */
	private static DayProfiles.DayProfile twoTourDay() {
		return new DayProfiles.DayProfile(6.0, 6.0, new double[] { 2.0, 1.5, 1.0, 0.5, 0.0 });
	}

	@Test
	public void morningCarMustLeaveEnoughForTheEvening() {
		var stats = new CreditStats();
		var constraint = new CreditBudgetConstraint(twoTourDay(), calculator(), stats);

		// morning: 5.0 + evening minimum 1.0 = 6.0 <= 6 -> ok
		assertTrue(constraint.validateAfterEstimation(trips(2), tour(5.0, "car", "car"), List.of()));
		// morning: 5.5 + 1.0 > 6 -> the evening could not be covered -> rejected
		assertFalse(constraint.validateAfterEstimation(trips(2), tour(5.5, "car", "car"), List.of()));

		// evening after a 5.0 morning: 1.0 left
		List<TourCandidate> morning = List.of(tour(5.0, "car", "car"));
		assertTrue(constraint.validateAfterEstimation(trips(2), tour(1.0, "car", "car"), morning));
		assertFalse(constraint.validateAfterEstimation(trips(2), tour(1.5, "car_passenger", "walk"), morning));

		assertEquals(2L, stats.getAndReset()[0]);
	}

	@Test
	public void optionsWithoutCarAreNeverRejected() {
		var stats = new CreditStats();
		var constraint = new CreditBudgetConstraint(twoTourDay(), calculator(), stats);
		List<TourCandidate> morning = List.of(tour(6.0, "car", "car"));

		assertTrue(constraint.validateAfterEstimation(trips(2), tour(1.0, "pt", "bike"), morning));
		long[] counters = stats.getAndReset();
		assertEquals(0L, counters[0]);
		assertEquals(1L, counters[1]);
	}

	@Test
	public void exemptAgentsAreNeverRestricted() {
		var constraint = new CreditBudgetConstraint(null, calculator(), new CreditStats());
		assertTrue(constraint.validateAfterEstimation(trips(2), tour(100.0, "car", "car"), List.of()));
	}

	@Test
	public void forcedOverflowChoosesLeastOverrunWhenWalkingIsUnavailable() throws NoFeasibleChoiceException {
		var stats = new CreditStats();
		var choices = Map.of("car", tour(8.0, "car"), "car_passenger", tour(7.0, "car_passenger"));
		assertEquals("car_passenger", chooseTour(choices, choices.keySet().stream().toList(), stats).get(0).getMode());
		assertEquals(1L, stats.getAndReset()[2]);
	}

	@Test
	public void feasibleWalkPreventsCarOverflow() throws NoFeasibleChoiceException {
		var stats = new CreditStats();
		var choices = Map.of("car", tour(8.0, "car"), "walk", tour(0.0, "walk"));
		assertEquals("walk", chooseTour(choices, List.of("car", "walk"), stats).get(0).getMode());
		assertEquals(0L, stats.getAndReset()[2]);
	}

	@Test
	public void overflowCannotBypassOtherConstraints() {
		var stats = new CreditStats();
		var choices = Map.of("car", tour(8.0, "car"));
		assertThrows(NoFeasibleChoiceException.class, () -> chooseTour(choices, List.of(), stats));
		assertEquals(0L, stats.getAndReset()[2]);
	}

	private List<TripCandidate> chooseTour(Map<String, CreditTourCandidate> choices, List<String> feasibleModes,
			CreditStats stats) throws NoFeasibleChoiceException {
		var budgetConstraint = new CreditBudgetConstraint(twoTourDay(), calculator(), stats);
		var hardConstraint = new TourConstraint() {
			@Override
			public boolean validateBeforeEstimation(List<DiscreteModeChoiceTrip> tour, List<String> modes,
					List<List<String>> previousModes) {
				return true;
			}

			@Override
			public boolean validateAfterEstimation(List<DiscreteModeChoiceTrip> tour, TourCandidate candidate,
					List<TourCandidate> previousCandidates) {
				return feasibleModes.contains(candidate.getTripCandidates().get(0).getMode());
			}
		};
		var constraints = new CompositeTourConstraintFactory(List.of(
				(person, trips, modes) -> budgetConstraint, (person, trips, modes) -> hardConstraint));
		var model = new TourBasedModel((person, modes, trips, previous) -> choices.get(modes.get(0)),
				(person, trips) -> choices.keySet(), constraints, List::of, (person, trips) -> true,
				(person, trips) -> new MaximumSelector(),
				(modes, person, trips) -> new DefaultModeChainGenerator(modes, trips.size()),
				FallbackBehaviour.EXCEPTION, TimeInterpretation.create(ConfigUtils.createConfig()));
		var person = person("resident", new double[] { 0.0, 0.0 }, new double[] { 8 });
		var trip = mock(DiscreteModeChoiceTrip.class);
		when(trip.getOriginActivity()).thenReturn(PopulationUtils.getFirstActivity(person.getSelectedPlan()));
		return model.chooseModes(person, List.of(trip), new Random(0));
	}

	// ----- scarcity penalty f -----

	private CreditTourEstimator estimator(TourEstimator delegate, ResidentFilter filter) {
		return new CreditTourEstimator(delegate, calculator(), filter, profiles(), 0.1, 1.0, 2.0);
	}

	@Test
	public void scarcityPenaltyGrowsAsCreditsGetTight() {
		var estimator = estimator(null, null);
		// f = 1 * 0.1 * credits * s^2, s = (credits + future) / balance
		assertEquals(0.1 * 2.0 * 0.25, estimator.calculatePenalty(2.0, 1.0, 6.0), DELTA); // s = 0.5
		assertEquals(0.1 * 2.0, estimator.calculatePenalty(2.0, 1.0, 3.0), DELTA); // s = 1
		assertEquals(0.1 * 2.0, estimator.calculatePenalty(2.0, 1.0, -1.0), DELTA); // nothing left: s = 1
		assertEquals(0.0, estimator.calculatePenalty(0.0, 1.0, 6.0), DELTA); // free tour
	}

	@Test
	public void estimatorSubtractsPenaltyForResidentsOnly() {
		Person resident = person("resident", new double[] { 0, 20000, 0 }, new double[] { 12, 13 });
		Person visitor = person("visitor", new double[] { 0, 20000, 0 }, new double[] { 12, 13 });
		resident.getAttributes().putAttribute("cantonName", "fribourg");

		var population = PopulationUtils.createPopulation(ConfigUtils.createConfig());
		population.addPerson(resident);
		population.addPerson(visitor);
		var filter = ResidentFilter.create(population, "cantonName", "fribourg");

		TourCandidate base = new DefaultTourCandidate(-1.0, List.of(trip("pt"), trip("pt")));
		TourEstimator delegate = (person, modes, tourTrips, previous) -> base;
		var estimator = estimator(delegate, filter);

		List<DiscreteModeChoiceTrip> tourTrips = trips(2);
		tourTrips.forEach(t -> when(t.getDepartureTime()).thenReturn(12 * H));

		assertSame(base, estimator.estimateTour(visitor, List.of("pt", "pt"), tourTrips, List.of()));

		var result = (CreditTourCandidate) estimator.estimateTour(resident, List.of("pt", "pt"), tourTrips,
				List.of());
		double budget = 2.0 * (1.0 + 2.0 * Math.log1p(10.0));
		double s = 1.0 / budget; // 2 off-peak PT trips = 1 credit, nothing needed afterwards
		assertEquals(1.0, result.getCredits(), DELTA);
		assertEquals(-1.0 - 0.1 * 1.0 * s * s, result.getUtility(), DELTA);
	}

	// ----- DMC config switch -----

	private static Config config(boolean enabled, boolean budget, String tourEstimator) {
		MobilityCreditsConfigGroup creditConfig = new MobilityCreditsConfigGroup();
		creditConfig.setEnabled(enabled);
		creditConfig.setBudgetEnabled(budget);
		Config config = ConfigUtils.createConfig(creditConfig);

		DiscreteModeChoiceConfigGroup dmc = DiscreteModeChoiceConfigGroup.getOrCreate(config);
		dmc.setModelType(ModelModule.ModelType.Tour);
		dmc.setTourEstimator(tourEstimator);
		dmc.setTourConstraintsAsString("FromTripBased, EqasimVehicleTourConstraint");
		return config;
	}

	@Test
	public void adaptConfigAddsConstraintAndEstimatorOnlyWithBudget() {
		Config pricingOnly = config(true, false, "Cumulative");
		MobilityCreditsModule.adaptConfig(pricingOnly);
		assertEquals("Cumulative", DiscreteModeChoiceConfigGroup.getOrCreate(pricingOnly).getTourEstimator());

		Config withBudget = config(true, true, "Cumulative");
		MobilityCreditsModule.adaptConfig(withBudget);
		MobilityCreditsModule.adaptConfig(withBudget); // idempotent
		var dmc = DiscreteModeChoiceConfigGroup.getOrCreate(withBudget);
		assertEquals(MobilityCreditsModule.TOUR_ESTIMATOR, dmc.getTourEstimator());
		assertEquals(List.of("FromTripBased", "EqasimVehicleTourConstraint", MobilityCreditsModule.BUDGET_CONSTRAINT),
				List.copyOf(dmc.getTourConstraints()));

		assertThrows(IllegalStateException.class,
				() -> MobilityCreditsModule.adaptConfig(config(true, true, "Uniform")));
	}
}
