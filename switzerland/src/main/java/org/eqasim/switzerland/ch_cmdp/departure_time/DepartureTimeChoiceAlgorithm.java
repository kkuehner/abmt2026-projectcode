package org.eqasim.switzerland.ch_cmdp.departure_time;

import java.util.ArrayList;
import java.util.Collection;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeSet;

import org.matsim.api.core.v01.population.Activity;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.population.Plan;
import org.matsim.contribs.discrete_mode_choice.components.tour_finder.TourFinder;
import org.matsim.contribs.discrete_mode_choice.model.DiscreteModeChoiceTrip;
import org.matsim.contribs.discrete_mode_choice.model.mode_availability.ModeAvailability;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourCandidate;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourConstraint;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourConstraintFactory;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourEstimator;
import org.matsim.contribs.discrete_mode_choice.model.trip_based.candidates.RoutedTripCandidate;
import org.matsim.contribs.discrete_mode_choice.model.trip_based.candidates.TripCandidate;
import org.matsim.contribs.discrete_mode_choice.replanning.TripListConverter;
import org.matsim.core.population.algorithms.PlanAlgorithm;
import org.matsim.core.router.TripRouter;
import org.matsim.core.utils.timing.TimeInterpretation;
import org.matsim.core.utils.timing.TimeTracker;

/**
 * Departure-time choice for one plan. Modes stay as they are, tours are handled
 * in order, as in the DMC tour model.
 * For each tour and each shift s (relative to the input population): all activity end times inside the tour are set
 * to their original value + s, the tour is estimated with the mode choice model's tour estimator (so travel times and
 * credits follow the new times), and the schedule-delay penalty is subtracted. One shift is drawn by multinomial
 * logit. A shift is only possible if
 * - the tour still starts after the previous tour has ended and ends before the next tour starts (or the day
 * ends),
 * - all tour constraints accept it, including the credit budget if it is enabled.
 * The current timing is always possible. Each shift is estimated on fresh copies of the trips, because DMC caches
 * estimates per trip object.
 */
public class DepartureTimeChoiceAlgorithm implements PlanAlgorithm {
	static final double END_OF_DAY_S = 30.0 * 3600.0;
	private static final double TOLERANCE_S = 1.0;

	private final Random random;
	private final TourEstimator estimator;
	private final TourConstraintFactory constraintFactory;
	private final ModeAvailability modeAvailability;
	private final TourFinder tourFinder;
	private final TripListConverter converter;
	private final PreferredTimes preferredTimes;
	private final List<Double> shifts_s;
	private final double earlyPenalty_u_h;
	private final double latePenalty_u_h;
	private final TimeInterpretation timeInterpretation;
	private final DepartureTimeChoiceStats stats;

	public DepartureTimeChoiceAlgorithm(Random random, TourEstimator estimator, TourConstraintFactory constraintFactory,
			ModeAvailability modeAvailability, TourFinder tourFinder, TripListConverter converter,
			PreferredTimes preferredTimes, List<Double> shifts_s, double earlyPenalty_u_h, double latePenalty_u_h,
			TimeInterpretation timeInterpretation, DepartureTimeChoiceStats stats) {
		this.random = random;
		this.estimator = estimator;
		this.constraintFactory = constraintFactory;
		this.modeAvailability = modeAvailability;
		this.tourFinder = tourFinder;
		this.converter = converter;
		this.preferredTimes = preferredTimes;
		this.shifts_s = shifts_s;
		this.earlyPenalty_u_h = earlyPenalty_u_h;
		this.latePenalty_u_h = latePenalty_u_h;
		this.timeInterpretation = timeInterpretation;
		this.stats = stats;
	}

	/** Schedule-delay penalty in utility for a shift (positive number, subtracted). */
	double penalty(double shift_s) {
		double hours = Math.abs(shift_s) / 3600.0;
		return (shift_s < 0.0 ? earlyPenalty_u_h : latePenalty_u_h) * hours;
	}

	record Option(double shift_s, TourCandidate candidate, double utility, double arrival_s) {
	}

	/** Activities of one tour whose end times move with the tour, with their index among the main activities. */
	private record Shiftable(Activity activity, int index) {
	}

	@Override
	public void run(Plan plan) {
		Person person = plan.getPerson();
		double[] preferred = preferredTimes.get(person.getId());

		if (preferred == null) {
			return;
		}

		List<Activity> activities = PreferredTimes.mainActivities(plan);

		if (activities.size() != preferred.length) {
			return; // activity chain differs from the input: leave the plan as it is
		}

		Map<Activity, Integer> indices = new IdentityHashMap<>();

		for (int i = 0; i < activities.size(); i++) {
			indices.put(activities.get(i), i);
		}

		List<DiscreteModeChoiceTrip> trips = converter.convert(plan);

		if (trips.isEmpty()) {
			return;
		}

		Collection<String> modes = modeAvailability.getAvailableModes(person, trips);
		TourConstraint constraint = constraintFactory.createConstraint(person, trips, modes);

		List<TourCandidate> previous = new ArrayList<>();
		List<List<String>> previousModes = new ArrayList<>();
		double now = 0.0;

		for (List<DiscreteModeChoiceTrip> tour : tourFinder.findTours(trips)) {
			List<String> tourModes = tour.stream().map(DiscreteModeChoiceTrip::getInitialMode).toList();
			List<Shiftable> shiftable = new ArrayList<>();

			for (DiscreteModeChoiceTrip trip : tour) {
				Activity origin = trip.getOriginActivity();
				Integer index = indices.get(origin);

				if (index != null && origin.getEndTime().isDefined() && !Double.isNaN(preferred[index])) {
					shiftable.add(new Shiftable(origin, index));
				}
			}

			Activity start = tour.get(0).getOriginActivity();
			boolean canShift = !shiftable.isEmpty() && shiftable.get(0).activity() == start;
			double current = canShift ? start.getEndTime().seconds() - preferred[shiftable.get(0).index()] : 0.0;
			double nextStart = tour.get(tour.size() - 1).getDestinationActivity().getEndTime().orElse(END_OF_DAY_S);

			TreeSet<Double> candidates = new TreeSet<>();
			candidates.add(current);

			if (canShift) {
				candidates.addAll(shifts_s);
			}

			List<Option> options = new ArrayList<>();

			for (double shift : candidates) {
				boolean isCurrent = Math.abs(shift - current) < 1e-6;
				apply(shiftable, preferred, shift);

				if (!isCurrent) {
					double startEnd = preferred[shiftable.get(0).index()] + shift;

					if (startEnd < 0.0 || startEnd < now - TOLERANCE_S
							|| !constraint.validateBeforeEstimation(tour, tourModes, previousModes)) {
						continue;
					}
				}

				TimeTracker tracker = new TimeTracker(timeInterpretation);
				tracker.setTime(now);
				tracker.addActivity(start);
				double departure = tracker.getTime().seconds();

				List<DiscreteModeChoiceTrip> copies = copy(tour, person);
				copies.get(0).setDepartureTime(departure);
				TourCandidate candidate = estimator.estimateTour(person, tourModes, copies, previous);
				double arrival = arrival(departure, tour, candidate);

				if (!isCurrent && (arrival > nextStart + TOLERANCE_S
						|| !constraint.validateAfterEstimation(tour, candidate, previous)
						|| !Double.isFinite(candidate.getUtility()))) {
					continue;
				}

				options.add(new Option(shift, candidate, candidate.getUtility() - penalty(shift), arrival));
			}

			Option chosen = select(options);
			apply(shiftable, preferred, chosen.shift_s());
			insertRoutes(plan, tour, chosen.candidate());

			if (canShift) {
				stats.countChoice(chosen.shift_s());
			}

			previous.add(chosen.candidate());
			previousModes.add(tourModes);
			now = chosen.arrival_s();
		}
	}

	private static void apply(List<Shiftable> shiftable, double[] preferred, double shift_s) {
		for (Shiftable entry : shiftable) {
			entry.activity().setEndTime(preferred[entry.index()] + shift_s);
		}
	}

	private static List<DiscreteModeChoiceTrip> copy(List<DiscreteModeChoiceTrip> tour, Person person) {
		List<DiscreteModeChoiceTrip> copies = new ArrayList<>(tour.size());

		for (DiscreteModeChoiceTrip trip : tour) {
			copies.add(new DiscreteModeChoiceTrip(trip.getOriginActivity(), trip.getDestinationActivity(),
					trip.getInitialMode(), trip.getInitialElements(), person.hashCode(), trip.getIndex(),
					trip.getIndex(), trip.getTripAttributes()));
		}

		return copies;
	}

	/** Time at which the tour ends, as the DMC tour model computes it. */
	private double arrival(double departure, List<DiscreteModeChoiceTrip> tour, TourCandidate candidate) {
		TimeTracker tracker = new TimeTracker(timeInterpretation);
		tracker.setTime(departure);
		List<TripCandidate> tripCandidates = candidate.getTripCandidates();

		for (int i = 0; i < tour.size(); i++) {
			if (i > 0) {
				tracker.addActivity(tour.get(i).getOriginActivity());
			}

			tracker.addDuration(tripCandidates.get(i).getDuration());
		}

		return tracker.getTime().seconds();
	}

	/** Multinomial logit over the options. */
	Option select(List<Option> options) {
		if (options.size() == 1) {
			return options.get(0);
		}

		double max = options.stream().mapToDouble(Option::utility).max().orElseThrow();
		double[] weights = new double[options.size()];
		double sum = 0.0;

		for (int i = 0; i < weights.length; i++) {
			weights[i] = Math.exp(options.get(i).utility() - max);
			sum += weights[i];
		}

		double draw = random.nextDouble() * sum;

		for (int i = 0; i < weights.length; i++) {
			draw -= weights[i];

			if (draw <= 0.0) {
				return options.get(i);
			}
		}

		return options.get(options.size() - 1);
	}

	private static void insertRoutes(Plan plan, List<DiscreteModeChoiceTrip> tour, TourCandidate candidate) {
		List<TripCandidate> tripCandidates = candidate.getTripCandidates();

		for (int i = 0; i < tour.size(); i++) {
			if (tripCandidates.get(i) instanceof RoutedTripCandidate routed) {
				TripRouter.insertTrip(plan, tour.get(i).getOriginActivity(), routed.getRoutedPlanElements(),
						tour.get(i).getDestinationActivity());
			}
		}
	}
}
