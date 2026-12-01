package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import java.util.Locale;

import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.matsim.api.core.v01.network.Network;
import org.matsim.core.config.Config;
import org.matsim.core.controler.OutputDirectoryHierarchy;
import org.matsim.core.controler.events.IterationEndsEvent;
import org.matsim.core.controler.events.IterationStartsEvent;
import org.matsim.core.controler.listener.IterationEndsListener;
import org.matsim.core.controler.listener.IterationStartsListener;

import com.google.inject.Inject;
import com.google.inject.Singleton;

/**
 * Dynamic congestion pricing (Phase 3A, option C; Project_Plan.md D15-D19).
 * <ul>
 * <li>Iteration 0 uses the fixed table from {@code mobilityCredits.congestionPath} (option B).</li>
 * <li>At the end of each iteration the measured car/truck congestion is blended into {@link DynamicCongestion}.</li>
 * <li>At the start of the next iteration, before mode choice, the shared {@link LinkCongestionTable} is replaced, so
 * credit calculation, routing and look-ahead all use the new prices.</li>
 * <li>From the freeze iteration on (last {@code dynamic.freezeFraction} of the iterations) prices stay fixed.</li>
 * </ul>
 * Every {@code outputInterval} iterations and in the last one, the table used in that iteration is written to
 * {@code mobility_credits_congestion.csv.gz} (input format, can be reused as {@code congestionPath}).
 */
@Singleton
public class DynamicPricingListener implements IterationStartsListener, IterationEndsListener {
	private static final Logger logger = LogManager.getLogger(DynamicPricingListener.class);

	static final String CONGESTION_FILE = "mobility_credits_congestion.csv.gz";

	private final LinkCongestionTable table;
	private final LinkCongestionObserver observer;
	private final DynamicCongestion congestion;
	private final OutputDirectoryHierarchy outputHierarchy;
	private final int outputInterval;
	private final int freezeIteration;

	private boolean pending = false;

	@Inject
	public DynamicPricingListener(LinkCongestionTable table, LinkCongestionObserver observer, Network network,
			MobilityCreditsParameters parameters, OutputDirectoryHierarchy outputHierarchy, Config config) {
		this.table = table;
		this.observer = observer;
		this.congestion = new DynamicCongestion(network, parameters, table);
		this.outputHierarchy = outputHierarchy;
		this.outputInterval = MobilityCreditsConfigGroup.get(config).getOutputInterval();
		this.freezeIteration = freezeIteration(config.controller().getFirstIteration(),
				config.controller().getLastIteration(), parameters.dynamic.freezeFraction);

		logger.info("Dynamic congestion pricing: smoothing {}, prices fixed from iteration {} on, min. {} vehicles "
				+ "per link and {} s bin", parameters.dynamic.smoothing, freezeIteration,
				parameters.dynamic.minVehicles, parameters.dynamic.binSize_s);
	}

	/** The last iteration whose prices are updated; all later iterations keep them. */
	static int freezeIteration(int firstIteration, int lastIteration, double freezeFraction) {
		return firstIteration + (int) Math.round((1.0 - freezeFraction) * (lastIteration - firstIteration));
	}

	@Override
	public void notifyIterationEnds(IterationEndsEvent event) {
		int iteration = event.getIteration();

		if (event.isLastIteration() || (outputInterval > 0 && iteration % outputInterval == 0)) {
			table.write(outputHierarchy.getIterationFilename(iteration, CONGESTION_FILE));
		}

		if (!event.isLastIteration() && iteration + 1 <= freezeIteration) {
			DynamicCongestion.Summary summary = congestion.update(observer.getStats());
			pending = true;

			logger.info(String.format(Locale.US,
					"Dynamic pricing it.%d: %d links congested, %d medium and %d high link-bins, "
							+ "mean change %.4f TTI (applied from it.%d)",
					iteration, summary.links(), summary.mediumBins(), summary.highBins(),
					summary.meanAbsoluteChange(), iteration + 1));
		}
	}

	@Override
	public void notifyIterationStarts(IterationStartsEvent event) {
		if (pending) {
			table.replaceWith(congestion.toTable());
			pending = false;

			if (event.getIteration() == freezeIteration) {
				logger.info("Dynamic pricing: last update, prices fixed from iteration {} on", freezeIteration);
			}
		}
	}
}
