package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.stream.Collectors;

import org.matsim.api.core.v01.Coord;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.population.Activity;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.population.Plan;
import org.matsim.api.core.v01.population.Population;
import org.matsim.core.router.TripStructureUtils;
import org.matsim.core.router.TripStructureUtils.StageActivityHandling;
import org.matsim.core.utils.geometry.CoordUtils;

/**
 * Metric-based budget. A resident is in the bonus group if
 * their PT access class is one of {@code budget.bonusPtClasses} ("none" = no class recorded), or
 * the longest straight-line distance from home to any activity of their day is at least
 * {@code budget.bonusDistance_km}.</li>
 * 
 * Meeting both criteria gives the bonus once. Bonus residents get {@code (1 + bonusShare)} times the base, and the
 * base is set so that the mean over all residents equals the equal allowance B:
 * {@code base = B / (1 + bonusShare * f)}, with f the share of residents in the bonus group. The total number of
 * credits is therefore the same as with the equal budget, only distributed differently.
 */
public class MetricCreditBudget implements CreditBudget {
	public static final String NO_CLASS = "none";

	private final Set<Id<Person>> bonusResidents = new HashSet<>();
	private final double base;
	private final double bonus;

	private final int residents;
	private final int byPtClass;
	private final int byDistance;
	private final int byBoth;

	public MetricCreditBudget(double equalBudget, MobilityCreditsParameters parameters, Population population,
			ResidentFilter residentFilter) {
		Set<String> classes = Arrays.stream(parameters.budget.bonusPtClasses.split(",")).map(String::trim)
				.filter(s -> !s.isEmpty()).collect(Collectors.toSet());

		int residents = 0;
		int byPtClass = 0;
		int byDistance = 0;
		int byBoth = 0;

		for (Person person : population.getPersons().values()) {
			if (!residentFilter.isResident(person)) {
				continue;
			}

			residents++;
			boolean ptClass = classes.contains(ptClass(person, parameters.budget.ptClassAttribute));
			boolean distance = longestDistance_km(person) >= parameters.budget.bonusDistance_km;

			byPtClass += ptClass ? 1 : 0;
			byDistance += distance ? 1 : 0;
			byBoth += ptClass && distance ? 1 : 0;

			if (ptClass || distance) {
				bonusResidents.add(person.getId());
			}
		}

		double share = residents == 0 ? 0.0 : (double) bonusResidents.size() / residents;
		this.base = equalBudget / (1.0 + parameters.budget.bonusShare * share);
		this.bonus = base * (1.0 + parameters.budget.bonusShare);
		this.residents = residents;
		this.byPtClass = byPtClass;
		this.byDistance = byDistance;
		this.byBoth = byBoth;
	}

	/** PT access class of the person, or {@link #NO_CLASS} if none is recorded. */
	static String ptClass(Person person, String attribute) {
		Object value = person.getAttributes().getAttribute(attribute);
		String text = value == null ? "" : value.toString().trim();
		return text.isEmpty() || text.equalsIgnoreCase("nan") ? NO_CLASS : text;
	}

	/** Longest straight-line distance from home to any main activity of the selected plan, in km (0 if unknown). */
	static double longestDistance_km(Person person) {
		Plan plan = person.getSelectedPlan();

		if (plan == null) {
			return 0.0;
		}

		Coord home = home(person, plan);

		if (home == null) {
			return 0.0;
		}

		double longest = 0.0;

		for (Activity activity : TripStructureUtils.getActivities(plan, StageActivityHandling.ExcludeStageActivities)) {
			if (activity.getCoord() != null) {
				longest = Math.max(longest, CoordUtils.calcEuclideanDistance(home, activity.getCoord()));
			}
		}

		return longest / 1000.0;
	}

	private static Coord home(Person person, Plan plan) {
		Double x = number(person.getAttributes().getAttribute("home_coordinate_x"));
		Double y = number(person.getAttributes().getAttribute("home_coordinate_y"));

		if (x == null || y == null) {
			x = number(person.getAttributes().getAttribute("home_x"));
			y = number(person.getAttributes().getAttribute("home_y"));
		}

		if (x != null && y != null) {
			return new Coord(x, y);
		}

		for (Activity activity : TripStructureUtils.getActivities(plan, StageActivityHandling.ExcludeStageActivities)) {
			if (activity.getType().equals("home") && activity.getCoord() != null) {
				return activity.getCoord();
			}
		}

		return null;
	}

	private static Double number(Object value) {
		if (value instanceof Number number) {
			return number.doubleValue();
		}

		if (value != null) {
			try {
				return Double.parseDouble(value.toString());
			} catch (NumberFormatException e) {
				return null;
			}
		}

		return null;
	}

	@Override
	public double getBudget(Person person) {
		return bonusResidents.contains(person.getId()) ? bonus : base;
	}

	@Override
	public boolean hasBonus(Person person) {
		return bonusResidents.contains(person.getId());
	}

	public double getBase() {
		return base;
	}

	public double getBonus() {
		return bonus;
	}

	@Override
	public String toString() {
		return String.format(java.util.Locale.US,
				"%d of %d residents (%.1f%%) in the bonus group (PT class: %d, longest trip: %d, both: %d); "
						+ "base %.4f, bonus %.4f credits/day",
				bonusResidents.size(), residents, residents == 0 ? 0.0 : 100.0 * bonusResidents.size() / residents,
				byPtClass, byDistance, byBoth, base, bonus);
	}
}
