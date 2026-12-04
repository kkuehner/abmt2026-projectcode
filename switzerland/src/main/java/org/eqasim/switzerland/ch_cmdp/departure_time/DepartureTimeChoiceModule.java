package org.eqasim.switzerland.ch_cmdp.departure_time;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.matsim.api.core.v01.population.Population;
import org.matsim.core.config.Config;
import org.matsim.core.config.groups.ReplanningConfigGroup;
import org.matsim.core.config.groups.ReplanningConfigGroup.StrategySettings;
import org.matsim.core.controler.AbstractModule;

import com.google.inject.Provides;
import com.google.inject.Singleton;

/**
 * Wires departure-time choice into the simulation. Does nothing unless {@code departureTimeChoice.enabled}
 * is true. The strategy must also be in the replanning config, see {@link #adaptConfig(Config)}.
 */
public class DepartureTimeChoiceModule extends AbstractModule {
	private static final Logger logger = LogManager.getLogger(DepartureTimeChoiceModule.class);

	public static final String STRATEGY_NAME = "DepartureTimeChoice";

	@Override
	public void install() {
		DepartureTimeChoiceConfigGroup timeConfig = DepartureTimeChoiceConfigGroup.get(getConfig());

		if (timeConfig == null || !timeConfig.isEnabled()) {
			return;
		}

		timeConfig.validate();
		logger.info("Departure time choice enabled: shifts {} min, penalty {} CHF/h early and {} CHF/h late",
				timeConfig.getShiftsAsString(), timeConfig.getEarlyPenalty_CHF_h(), timeConfig.getLatePenalty_CHF_h());

		addPlanStrategyBinding(STRATEGY_NAME).toProvider(DepartureTimeChoiceStrategyProvider.class);
		addControllerListenerBinding().to(DepartureTimeChoiceListener.class);
	}

	@Provides
	@Singleton
	PreferredTimes providePreferredTimes(Population population) {
		PreferredTimes times = new PreferredTimes(population);
		logger.info("Departure time choice: input times stored for {} persons of the main population", times.size());
		return times;
	}

	@Provides
	@Singleton
	DepartureTimeChoiceStats provideStats(Config config) {
		return new DepartureTimeChoiceStats(DepartureTimeChoiceConfigGroup.get(config).getShifts_s());
	}

	/**
	 * Adds the DepartureTimeChoice strategy for the main population to the replanning config. Call after the command
	 * line has been applied and before the controller is created. Does nothing unless enabled.
	 */
	public static void adaptConfig(Config config) {
		DepartureTimeChoiceConfigGroup timeConfig = DepartureTimeChoiceConfigGroup.get(config);

		if (timeConfig == null || !timeConfig.isEnabled()) {
			return;
		}

		ReplanningConfigGroup replanning = config.replanning();
		boolean present = replanning.getStrategySettings().stream()
				.anyMatch(s -> STRATEGY_NAME.equals(s.getStrategyName()) && s.getSubpopulation() == null);

		if (!present) {
			StrategySettings settings = new StrategySettings();
			settings.setStrategyName(STRATEGY_NAME);
			settings.setWeight(timeConfig.getStrategyWeight());
			replanning.addStrategySettings(settings);
		}

		logger.info("Departure time choice: strategy {} with weight {} for the main population", STRATEGY_NAME,
				timeConfig.getStrategyWeight());
	}
}
