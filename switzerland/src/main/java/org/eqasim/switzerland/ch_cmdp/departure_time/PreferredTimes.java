package org.eqasim.switzerland.ch_cmdp.departure_time;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.population.Activity;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.population.Plan;
import org.matsim.api.core.v01.population.Population;
import org.matsim.core.population.PopulationUtils;
import org.matsim.core.router.TripStructureUtils;
import org.matsim.core.router.TripStructureUtils.StageActivityHandling;

/**
 * The activity end times of the input population, per person and main activity (without stage activities), taken
 * once before the first replanning. Shifts and schedule delay are always measured against these times, so they cannot
 * drift step by step (Project_Plan.md D22). NaN marks activities without an end time.
 * Only persons of the main population (no subpopulation) are included, freight and cross-border traffic keep their
 * times.
 */
public class PreferredTimes {
	private final Map<Id<Person>, double[]> endTimes = new HashMap<>();

	public PreferredTimes(Population population) {
		for (Person person : population.getPersons().values()) {
			if (PopulationUtils.getSubpopulation(person) == null && person.getSelectedPlan() != null) {
				endTimes.put(person.getId(), read(person.getSelectedPlan()));
			}
		}
	}

	static List<Activity> mainActivities(Plan plan) {
		return TripStructureUtils.getActivities(plan, StageActivityHandling.ExcludeStageActivities);
	}

	static double[] read(Plan plan) {
		List<Activity> activities = mainActivities(plan);
		double[] times = new double[activities.size()];

		for (int i = 0; i < times.length; i++) {
			times[i] = activities.get(i).getEndTime().orElse(Double.NaN);
		}

		return times;
	}

	/** Original end times of the person's main activities, or null if the person does not choose times. */
	public double[] get(Id<Person> personId) {
		return endTimes.get(personId);
	}

	public int size() {
		return endTimes.size();
	}
}
