package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.network.Link;
import org.matsim.api.core.v01.network.Network;

/**
 * Congestion ratios for dynamic pricing (option C, Project_Plan.md D15-D19), per link and time bin.
 * <p>
 * Starts from the fixed table (option B). After each iteration:
 * {@code next = (1 - smoothing) * current + smoothing * measured}, where measured is the car/truck TTI of that
 * iteration: mean travel time / (free-flow time rounded as the simulation does: whole seconds + 1), at least 1.
 * Bins with fewer than {@code minVehicles} traversals count as uncongested. Only links with some congestion are kept.
 */
public class DynamicCongestion {
	private static final double EPSILON = 1e-4;

	private final Network network;
	private final MobilityCreditsParameters parameters;
	private final double binSize_s;
	private final int numberOfBins;
	private final Map<Id<Link>, double[]> ratios = new HashMap<>();

	/** Counts of the last update, for the log. */
	public record Summary(int links, int mediumBins, int highBins, double meanAbsoluteChange) {
	}

	public DynamicCongestion(Network network, MobilityCreditsParameters parameters, LinkCongestionTable initial) {
		this.network = network;
		this.parameters = parameters;
		this.binSize_s = parameters.dynamic.binSize_s;
		this.numberOfBins = (int) Math.ceil(LinkCongestionObserver.MAX_TIME_S / binSize_s);

		Set<Id<Link>> linkIds = new HashSet<>();
		initial.forEach((linkId, start, end, ratio) -> linkIds.add(linkId));

		for (Id<Link> linkId : linkIds) {
			double[] values = new double[numberOfBins];

			for (int bin = 0; bin < numberOfBins; bin++) {
				values[bin] = initial.getCongestionRatio(linkId, (bin + 0.5) * binSize_s);
			}

			if (!isUncongested(values)) {
				ratios.put(linkId, values);
			}
		}
	}

	/** TTI of one link and bin as measured in the last iteration. */
	static double measuredRatio(Link link, LinkCongestionObserver.LinkStats stats, int bin, int minVehicles) {
		if (link == null || stats == null || stats.getCount(bin) < minVehicles) {
			return LinkCongestionTable.UNCONGESTED;
		}

		double reference_s = Math.floor(link.getLength() / link.getFreespeed()) + 1.0;
		return Math.max(LinkCongestionTable.UNCONGESTED, stats.getMeanTravelTime(bin) / reference_s);
	}

	/** Blends the measurements of the last iteration into the ratios. */
	public Summary update(Map<Id<Link>, LinkCongestionObserver.LinkStats> measurements) {
		double smoothing = parameters.dynamic.smoothing;
		int minVehicles = parameters.dynamic.minVehicles;

		Set<Id<Link>> linkIds = new HashSet<>(ratios.keySet());
		linkIds.addAll(measurements.keySet());

		double changeSum = 0.0;
		int changeCount = 0;

		for (Id<Link> linkId : linkIds) {
			double[] current = ratios.get(linkId);
			LinkCongestionObserver.LinkStats stats = measurements.get(linkId);
			Link link = network.getLinks().get(linkId);
			double[] next = new double[numberOfBins];

			for (int bin = 0; bin < numberOfBins; bin++) {
				double before = current == null ? LinkCongestionTable.UNCONGESTED : current[bin];
				double measured = measuredRatio(link, stats, bin, minVehicles);
				next[bin] = (1.0 - smoothing) * before + smoothing * measured;

				if (before > LinkCongestionTable.UNCONGESTED + EPSILON
						|| next[bin] > LinkCongestionTable.UNCONGESTED + EPSILON) {
					changeSum += Math.abs(next[bin] - before);
					changeCount++;
				}
			}

			if (isUncongested(next)) {
				ratios.remove(linkId);
			} else {
				ratios.put(linkId, next);
			}
		}

		int medium = 0;
		int high = 0;

		for (double[] values : ratios.values()) {
			for (double value : values) {
				if (value >= parameters.car.congestionThresholdHigh) {
					high++;
				} else if (value >= parameters.car.congestionThresholdMedium) {
					medium++;
				}
			}
		}

		return new Summary(ratios.size(), medium, high, changeCount == 0 ? 0.0 : changeSum / changeCount);
	}

	/** The current ratios as a table (only bins above 1). */
	public LinkCongestionTable toTable() {
		LinkCongestionTable.Builder builder = new LinkCongestionTable.Builder();

		for (var entry : ratios.entrySet()) {
			double[] values = entry.getValue();

			for (int bin = 0; bin < numberOfBins; bin++) {
				if (values[bin] > LinkCongestionTable.UNCONGESTED + EPSILON) {
					builder.add(entry.getKey(), bin * binSize_s, (bin + 1) * binSize_s, values[bin]);
				}
			}
		}

		return builder.build();
	}

	double getRatio(Id<Link> linkId, int bin) {
		double[] values = ratios.get(linkId);
		return values == null ? LinkCongestionTable.UNCONGESTED : values[bin];
	}

	private static boolean isUncongested(double[] values) {
		for (double value : values) {
			if (value > LinkCongestionTable.UNCONGESTED + EPSILON) {
				return false;
			}
		}

		return true;
	}
}
