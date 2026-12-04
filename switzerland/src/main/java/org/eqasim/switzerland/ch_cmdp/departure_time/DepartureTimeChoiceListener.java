package org.eqasim.switzerland.ch_cmdp.departure_time;

import java.util.List;
import java.util.Locale;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.matsim.api.core.v01.population.Activity;
import org.matsim.api.core.v01.population.Person;
import org.matsim.api.core.v01.population.Population;
import org.matsim.core.controler.events.IterationEndsEvent;
import org.matsim.core.controler.listener.IterationEndsListener;

import com.google.inject.Inject;
import com.google.inject.Singleton;

/**
 * Logs after each iteration which shifts were chosen in replanning, and how all activity end times of the main
 * population are currently shifted against the input (the state the evaluation sees).
 */
@Singleton
public class DepartureTimeChoiceListener implements IterationEndsListener {
	private static final Logger logger = LogManager.getLogger(DepartureTimeChoiceListener.class);

	private final Population population;
	private final PreferredTimes preferredTimes;
	private final DepartureTimeChoiceStats stats;

	@Inject
	public DepartureTimeChoiceListener(Population population, PreferredTimes preferredTimes,
			DepartureTimeChoiceStats stats) {
		this.population = population;
		this.preferredTimes = preferredTimes;
		this.stats = stats;
	}

	/** Counts activity end times per shift (index of the closest shift); the last entry counts other values. */
	long[] currentShifts() {
		List<Double> shifts = stats.getShifts_s();
		long[] counts = new long[shifts.size() + 1];

		for (Person person : population.getPersons().values()) {
			double[] preferred = preferredTimes.get(person.getId());

			if (preferred == null) {
				continue;
			}

			List<Activity> activities = PreferredTimes.mainActivities(person.getSelectedPlan());

			if (activities.size() != preferred.length) {
				continue;
			}

			for (int i = 0; i < preferred.length; i++) {
				if (Double.isNaN(preferred[i]) || activities.get(i).getEndTime().isUndefined()) {
					continue;
				}

				double shift = activities.get(i).getEndTime().seconds() - preferred[i];
				int index = shifts.indexOf((double) Math.round(shift));
				counts[index >= 0 ? index : shifts.size()]++;
			}
		}

		return counts;
	}

	@Override
	public void notifyIterationEnds(IterationEndsEvent event) {
		List<Double> shifts = stats.getShifts_s();
		long[] chosen = stats.getAndReset();
		long[] current = currentShifts();
		long total = 0;

		for (long count : current) {
			total += count;
		}

		StringBuilder chosenText = new StringBuilder();
		StringBuilder currentText = new StringBuilder();

		for (int i = 0; i < shifts.size(); i++) {
			String label = String.format(Locale.US, "%+.0f", shifts.get(i) / 60.0);
			chosenText.append(String.format(Locale.US, " %s: %d", label, chosen[i]));
			currentText.append(String.format(Locale.US, " %s: %.1f%%", label,
					total == 0 ? 0.0 : 100.0 * current[i] / total));
		}

		logger.info("Departure time choice it.{}: tours replanned by shift (min){}; activity end times now shifted{}",
				event.getIteration(), chosenText, currentText);
	}
}
