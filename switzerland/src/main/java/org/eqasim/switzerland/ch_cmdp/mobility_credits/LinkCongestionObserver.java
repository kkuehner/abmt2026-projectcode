package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;

import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.TransportMode;
import org.matsim.api.core.v01.events.LinkEnterEvent;
import org.matsim.api.core.v01.events.LinkLeaveEvent;
import org.matsim.api.core.v01.events.VehicleEntersTrafficEvent;
import org.matsim.api.core.v01.events.VehicleLeavesTrafficEvent;
import org.matsim.api.core.v01.events.handler.LinkEnterEventHandler;
import org.matsim.api.core.v01.events.handler.LinkLeaveEventHandler;
import org.matsim.api.core.v01.events.handler.VehicleEntersTrafficEventHandler;
import org.matsim.api.core.v01.events.handler.VehicleLeavesTrafficEventHandler;
import org.matsim.api.core.v01.network.Link;
import org.matsim.vehicles.Vehicle;

/**
 * Measures the travel time of cars and trucks per link and time bin during one iteration (Project_Plan.md D15).
 * Bikes are simulated on the same links, but much slower; counting them would make every link with bikes look
 * congested, so only vehicles whose network mode is car or truck are observed.
 * <p>
 * A traversal is counted in the bin in which the vehicle entered the link. The departure link (no link-enter event)
 * and the arrival link (vehicle leaves traffic before leaving the link) are not counted, as in the input file.
 */
public class LinkCongestionObserver implements LinkEnterEventHandler, LinkLeaveEventHandler,
		VehicleEntersTrafficEventHandler, VehicleLeavesTrafficEventHandler {
	static final Set<String> OBSERVED_MODES = Set.of(TransportMode.car, TransportMode.truck);

	/** Observed time span; later traversals are ignored (the simulation ends at 30:00). */
	static final double MAX_TIME_S = 30.0 * 3600.0;

	private final double binSize_s;
	private final int numberOfBins;

	private final Map<Id<Vehicle>, Boolean> observed = new HashMap<>();
	private final Map<Id<Vehicle>, Entry> onLink = new HashMap<>();
	private final Map<Id<Link>, LinkStats> stats = new HashMap<>();

	private record Entry(Id<Link> linkId, double time) {
	}

	/** Traversals and summed travel time per bin of one link. */
	public static class LinkStats {
		final int[] counts;
		final double[] travelTimes;

		LinkStats(int numberOfBins) {
			counts = new int[numberOfBins];
			travelTimes = new double[numberOfBins];
		}

		public int getCount(int bin) {
			return counts[bin];
		}

		public double getMeanTravelTime(int bin) {
			return counts[bin] == 0 ? Double.NaN : travelTimes[bin] / counts[bin];
		}
	}

	public LinkCongestionObserver(double binSize_s) {
		this.binSize_s = binSize_s;
		this.numberOfBins = (int) Math.ceil(MAX_TIME_S / binSize_s);
	}

	public double getBinSize() {
		return binSize_s;
	}

	public int getNumberOfBins() {
		return numberOfBins;
	}

	/** Measurements of the last iteration, per link that was traversed by at least one car or truck. */
	public Map<Id<Link>, LinkStats> getStats() {
		return stats;
	}

	@Override
	public void handleEvent(VehicleEntersTrafficEvent event) {
		observed.put(event.getVehicleId(), OBSERVED_MODES.contains(event.getNetworkMode()));
	}

	@Override
	public void handleEvent(LinkEnterEvent event) {
		if (Boolean.TRUE.equals(observed.get(event.getVehicleId()))) {
			onLink.put(event.getVehicleId(), new Entry(event.getLinkId(), event.getTime()));
		}
	}

	@Override
	public void handleEvent(LinkLeaveEvent event) {
		Entry entry = onLink.remove(event.getVehicleId());

		if (entry == null || !entry.linkId().equals(event.getLinkId())) {
			return;
		}

		int bin = (int) Math.floor(entry.time() / binSize_s);

		if (bin < 0 || bin >= numberOfBins) {
			return;
		}

		LinkStats linkStats = stats.computeIfAbsent(event.getLinkId(), id -> new LinkStats(numberOfBins));
		linkStats.counts[bin]++;
		linkStats.travelTimes[bin] += Math.max(0.0, event.getTime() - entry.time());
	}

	@Override
	public void handleEvent(VehicleLeavesTrafficEvent event) {
		onLink.remove(event.getVehicleId());
		observed.remove(event.getVehicleId());
	}

	@Override
	public void reset(int iteration) {
		observed.clear();
		onLink.clear();
		stats.clear();
	}
}
