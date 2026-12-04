package org.eqasim.switzerland.ch_cmdp.departure_time;

import org.eqasim.core.simulation.mode_choice.parameters.ModeParameters;
import org.matsim.contribs.discrete_mode_choice.components.tour_finder.TourFinder;
import org.matsim.contribs.discrete_mode_choice.model.mode_availability.ModeAvailability;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourConstraintFactory;
import org.matsim.contribs.discrete_mode_choice.model.tour_based.TourEstimator;
import org.matsim.contribs.discrete_mode_choice.replanning.TripListConverter;
import org.matsim.core.config.Config;
import org.matsim.core.config.groups.GlobalConfigGroup;
import org.matsim.core.gbl.MatsimRandom;
import org.matsim.core.population.algorithms.PlanAlgorithm;
import org.matsim.core.replanning.PlanStrategy;
import org.matsim.core.replanning.PlanStrategyImpl;
import org.matsim.core.replanning.modules.AbstractMultithreadedModule;
import org.matsim.core.replanning.selectors.RandomPlanSelector;
import org.matsim.core.utils.timing.TimeInterpretation;

import com.google.inject.Inject;
import com.google.inject.Provider;

/**
 * The "DepartureTimeChoice" replanning strategy, built like DMC's own strategy: the selected plan is copied and one
 * {@link DepartureTimeChoiceAlgorithm} per replanning thread changes the copy.
 */
public class DepartureTimeChoiceStrategyProvider implements Provider<PlanStrategy> {
	private final GlobalConfigGroup globalConfig;
	private final Provider<TourEstimator> estimatorProvider;
	private final Provider<TourConstraintFactory> constraintFactoryProvider;
	private final Provider<ModeAvailability> modeAvailabilityProvider;
	private final TourFinder tourFinder;
	private final PreferredTimes preferredTimes;
	private final DepartureTimeChoiceStats stats;
	private final DepartureTimeChoiceConfigGroup timeConfig;
	private final double betaCost_u_MU;
	private final TimeInterpretation timeInterpretation;

	@Inject
	public DepartureTimeChoiceStrategyProvider(GlobalConfigGroup globalConfig,
			Provider<TourEstimator> estimatorProvider, Provider<TourConstraintFactory> constraintFactoryProvider,
			Provider<ModeAvailability> modeAvailabilityProvider, TourFinder tourFinder, PreferredTimes preferredTimes,
			DepartureTimeChoiceStats stats, ModeParameters modeParameters, Config config,
			TimeInterpretation timeInterpretation) {
		this.globalConfig = globalConfig;
		this.estimatorProvider = estimatorProvider;
		this.constraintFactoryProvider = constraintFactoryProvider;
		this.modeAvailabilityProvider = modeAvailabilityProvider;
		this.tourFinder = tourFinder;
		this.preferredTimes = preferredTimes;
		this.stats = stats;
		this.timeConfig = DepartureTimeChoiceConfigGroup.get(config);
		this.betaCost_u_MU = modeParameters.betaCost_u_MU;
		this.timeInterpretation = timeInterpretation;
	}

	/** Penalty in utility per hour, from CHF per hour and the cost coefficient (D23). */
	static double toUtility_h(double penalty_CHF_h, double betaCost_u_MU) {
		return Math.abs(betaCost_u_MU) * penalty_CHF_h;
	}

	@Override
	public PlanStrategy get() {
		PlanStrategyImpl.Builder builder = new PlanStrategyImpl.Builder(new RandomPlanSelector<>());
		builder.addStrategyModule(new AbstractMultithreadedModule(globalConfig) {
			@Override
			public PlanAlgorithm getPlanAlgoInstance() {
				return new DepartureTimeChoiceAlgorithm(MatsimRandom.getLocalInstance(), estimatorProvider.get(),
						constraintFactoryProvider.get(), modeAvailabilityProvider.get(), tourFinder,
						new TripListConverter(), preferredTimes, timeConfig.getShifts_s(),
						toUtility_h(timeConfig.getEarlyPenalty_CHF_h(), betaCost_u_MU),
						toUtility_h(timeConfig.getLatePenalty_CHF_h(), betaCost_u_MU), timeInterpretation, stats);
			}
		});
		return builder.build();
	}
}
