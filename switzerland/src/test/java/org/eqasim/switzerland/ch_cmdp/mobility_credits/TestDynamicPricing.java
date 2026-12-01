package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.nio.file.Files;
import java.util.Map;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import org.matsim.api.core.v01.Coord;
import org.matsim.api.core.v01.Id;
import org.matsim.api.core.v01.events.LinkEnterEvent;
import org.matsim.api.core.v01.events.LinkLeaveEvent;
import org.matsim.api.core.v01.events.VehicleEntersTrafficEvent;
import org.matsim.api.core.v01.events.VehicleLeavesTrafficEvent;
import org.matsim.api.core.v01.network.Link;
import org.matsim.api.core.v01.network.Network;
import org.matsim.api.core.v01.network.Node;
import org.matsim.core.config.Config;
import org.matsim.core.config.ConfigUtils;
import org.matsim.core.controler.OutputDirectoryHierarchy;
import org.matsim.core.controler.events.IterationEndsEvent;
import org.matsim.core.controler.events.IterationStartsEvent;
import org.matsim.core.network.NetworkUtils;
import org.matsim.vehicles.Vehicle;

public class TestDynamicPricing {
	private static final double DELTA = 1e-9;
	private static final double H = 3600.0;
	private static final double BIN = 900.0;
	private static final int BIN_8AM = 32;

	/** 100 m at 10 m/s: free-flow 10 s, simulated without congestion 11 s (whole seconds + 1). */
	private static final Id<Link> A = Id.createLinkId("a");
	private static final Id<Link> B = Id.createLinkId("b");
	private static final Id<Link> C = Id.createLinkId("c");

	@Rule
	public TemporaryFolder folder = new TemporaryFolder();

	private static Network network() {
		Network network = NetworkUtils.createNetwork();
		Node n1 = NetworkUtils.createAndAddNode(network, Id.createNodeId("1"), new Coord(0, 0));
		Node n2 = NetworkUtils.createAndAddNode(network, Id.createNodeId("2"), new Coord(100, 0));
		Node n3 = NetworkUtils.createAndAddNode(network, Id.createNodeId("3"), new Coord(200, 0));
		Node n4 = NetworkUtils.createAndAddNode(network, Id.createNodeId("4"), new Coord(300, 0));
		NetworkUtils.createAndAddLink(network, A, n1, n2, 100.0, 10.0, 1000.0, 1.0);
		NetworkUtils.createAndAddLink(network, B, n2, n3, 100.0, 10.0, 1000.0, 1.0);
		NetworkUtils.createAndAddLink(network, C, n3, n4, 100.0, 10.0, 1000.0, 1.0);
		return network;
	}

	/** Drives n vehicles of the given mode over link B, entering at 'time', each taking 'travelTime'. */
	private static void traverse(LinkCongestionObserver observer, String mode, int n, double time, double travelTime,
			Id<Link> link) {
		for (int i = 0; i < n; i++) {
			Id<Vehicle> vehicle = Id.createVehicleId(mode + "_" + link + "_" + time + "_" + i);
			observer.handleEvent(new VehicleEntersTrafficEvent(time - 5, null, A, vehicle, mode, 1.0));
			observer.handleEvent(new LinkEnterEvent(time, vehicle, link));
			observer.handleEvent(new LinkLeaveEvent(time + travelTime, vehicle, link));
			observer.handleEvent(new VehicleLeavesTrafficEvent(time + travelTime + 5, null, C, vehicle, mode, 1.0));
		}
	}

	// ----- observer -----

	@Test
	public void observerCountsCarsAndTrucksButNotBikes() {
		var observer = new LinkCongestionObserver(BIN);
		traverse(observer, "car", 2, 8 * H, 22.0, B);
		traverse(observer, "truck", 1, 8 * H + 60, 33.0, B);
		traverse(observer, "bike", 10, 8 * H, 400.0, B);

		var stats = observer.getStats().get(B);
		assertEquals(3, stats.getCount(BIN_8AM));
		assertEquals((22.0 + 22.0 + 33.0) / 3.0, stats.getMeanTravelTime(BIN_8AM), DELTA);
		assertEquals(0, stats.getCount(BIN_8AM + 1));
	}

	@Test
	public void observerUsesEntryBinAndSkipsDepartureAndArrivalLinks() {
		var observer = new LinkCongestionObserver(BIN);
		Id<Vehicle> vehicle = Id.createVehicleId("v");

		// departs on A (no link-enter), drives B across a bin boundary, arrives on C (leaves traffic, no link-leave)
		observer.handleEvent(new VehicleEntersTrafficEvent(8 * H + 880, null, A, vehicle, "car", 1.0));
		observer.handleEvent(new LinkLeaveEvent(8 * H + 890, vehicle, A));
		observer.handleEvent(new LinkEnterEvent(8 * H + 890, vehicle, B));
		observer.handleEvent(new LinkLeaveEvent(8 * H + 920, vehicle, B));
		observer.handleEvent(new LinkEnterEvent(8 * H + 920, vehicle, C));
		observer.handleEvent(new VehicleLeavesTrafficEvent(8 * H + 925, null, C, vehicle, "car", 1.0));

		assertEquals(Map.of(B, observer.getStats().get(B)), observer.getStats());
		assertEquals(1, observer.getStats().get(B).getCount(BIN_8AM)); // entered 8:14:50
		assertEquals(30.0, observer.getStats().get(B).getMeanTravelTime(BIN_8AM), DELTA);

		observer.reset(1);
		assertTrue(observer.getStats().isEmpty());
	}

	// ----- measured TTI -----

	@Test
	public void measuredRatioUsesRoundedFreeFlowTimeAndMinimumVehicles() {
		Link link = network().getLinks().get(B);
		var observer = new LinkCongestionObserver(BIN);
		traverse(observer, "car", 5, 8 * H, 11.0, B); // no congestion as simulated
		traverse(observer, "car", 5, 9 * H, 22.0, B); // twice the uncongested time
		traverse(observer, "car", 4, 10 * H, 44.0, B); // too few vehicles
		var stats = observer.getStats().get(B);

		assertEquals(1.0, DynamicCongestion.measuredRatio(link, stats, BIN_8AM, 5), DELTA);
		assertEquals(2.0, DynamicCongestion.measuredRatio(link, stats, BIN_8AM + 4, 5), DELTA);
		assertEquals(1.0, DynamicCongestion.measuredRatio(link, stats, BIN_8AM + 8, 5), DELTA);
		assertEquals(1.0, DynamicCongestion.measuredRatio(null, stats, BIN_8AM + 4, 5), DELTA);
	}

	// ----- smoothing -----

	private static MobilityCreditsParameters parameters() {
		return MobilityCreditsParameters.buildDefault(); // smoothing 0.3, 5 vehicles, 900 s
	}

	@Test
	public void startsFromFixedTableAndBlendsMeasurements() {
		var initial = new LinkCongestionTable.Builder() //
				.add(A, 8 * H, 9 * H, 2.0) // four bins of 2.0
				.add(B, 8 * H, 8 * H + BIN, 1.5) //
				.build();
		var congestion = new DynamicCongestion(network(), parameters(), initial);
		assertEquals(2.0, congestion.getRatio(A, BIN_8AM + 3), DELTA);
		assertEquals(1.0, congestion.getRatio(A, BIN_8AM + 4), DELTA);

		var observer = new LinkCongestionObserver(BIN);
		traverse(observer, "car", 5, 8 * H, 22.0, A); // A still at TTI 2 in the first bin
		traverse(observer, "car", 5, 8 * H, 33.0, C); // C newly congested, TTI 3

		var summary = congestion.update(observer.getStats());

		assertEquals(2.0, congestion.getRatio(A, BIN_8AM), DELTA); // 0.7 * 2 + 0.3 * 2
		assertEquals(1.7, congestion.getRatio(A, BIN_8AM + 1), DELTA); // no traffic measured: 0.7 * 2 + 0.3 * 1
		assertEquals(1.35, congestion.getRatio(B, BIN_8AM), DELTA); // 0.7 * 1.5 + 0.3 * 1
		assertEquals(1.6, congestion.getRatio(C, BIN_8AM), DELTA); // 0.7 * 1 + 0.3 * 3
		assertEquals(3, summary.links());
		assertEquals(1, summary.highBins()); // A at 8:00 (>= 2.0)
		assertEquals(4, summary.mediumBins()); // A 3 bins at 1.7, C at 1.6

		LinkCongestionTable table = congestion.toTable();
		assertEquals(1.7, table.getCongestionRatio(A, 8 * H + BIN + 1), DELTA);
		assertEquals(1.6, table.getCongestionRatio(C, 8 * H + 1), DELTA);
		assertEquals(1.0, table.getCongestionRatio(C, 9 * H), DELTA);
	}

	@Test
	public void linksWithoutCongestionDecayAndAreDropped() {
		var initial = new LinkCongestionTable.Builder().add(B, 8 * H, 8 * H + BIN, 1.5).build();
		var congestion = new DynamicCongestion(network(), parameters(), initial);
		var empty = new LinkCongestionObserver(BIN).getStats();

		for (int i = 0; i < 40; i++) {
			congestion.update(empty);
		}

		assertEquals(0, congestion.update(empty).links());
		assertEquals(1.0, congestion.toTable().getCongestionRatio(B, 8 * H), DELTA);
	}

	// ----- table -----

	@Test
	public void tableWriteReadAndReplace() throws Exception {
		var table = new LinkCongestionTable.Builder().add(A, 8 * H, 8 * H + BIN, 1.75).build();
		String path = folder.getRoot().toPath().resolve("congestion.csv.gz").toString();
		table.write(path);

		var read = LinkCongestionTable.read(path);
		assertEquals(1.75, read.getCongestionRatio(A, 8 * H), DELTA);

		var shared = LinkCongestionTable.empty();
		shared.replaceWith(read);
		assertEquals(1.75, shared.getCongestionRatio(A, 8 * H), DELTA);
		assertEquals(1, shared.getNumberOfLinks());
	}

	// ----- listener -----

	@Test
	public void freezeIterationIsTheLastUpdatedIteration() {
		assertEquals(48, DynamicPricingListener.freezeIteration(0, 60, 0.2));
		assertEquals(60, DynamicPricingListener.freezeIteration(0, 60, 0.0));
		assertEquals(0, DynamicPricingListener.freezeIteration(0, 60, 1.0));
		assertEquals(18, DynamicPricingListener.freezeIteration(10, 20, 0.2));
	}

	@Test
	public void listenerUpdatesPricesBeforeNextIterationUntilFreeze() throws Exception {
		Config config = ConfigUtils.createConfig(new MobilityCreditsConfigGroup());
		config.controller().setFirstIteration(0);
		config.controller().setLastIteration(4);
		var parameters = parameters();
		parameters.dynamic.freezeFraction = 0.5; // freeze iteration 2

		String path = folder.getRoot().toPath().resolve("out.csv.gz").toString();
		var hierarchy = mock(OutputDirectoryHierarchy.class);
		when(hierarchy.getIterationFilename(anyInt(), anyString())).thenReturn(path);

		var table = LinkCongestionTable.empty();
		var observer = new LinkCongestionObserver(BIN);
		var listener = new DynamicPricingListener(table, observer, network(), parameters, hierarchy, config);

		// it.0: congestion on C, table written (it.0 is an output iteration) before the update
		traverse(observer, "car", 5, 8 * H, 33.0, C);
		listener.notifyIterationEnds(new IterationEndsEvent(null, 0, false));
		assertTrue(Files.exists(folder.getRoot().toPath().resolve("out.csv.gz")));
		assertEquals(1.0, table.getCongestionRatio(C, 8 * H), DELTA); // not before the next iteration starts

		listener.notifyIterationStarts(new IterationStartsEvent(null, 1, false));
		assertEquals(1.6, table.getCongestionRatio(C, 8 * H), DELTA);

		// it.1 -> it.2 still updated (freeze iteration)
		listener.notifyIterationEnds(new IterationEndsEvent(null, 1, false));
		listener.notifyIterationStarts(new IterationStartsEvent(null, 2, false));
		assertEquals(0.7 * 1.6 + 0.3 * 3.0, table.getCongestionRatio(C, 8 * H), DELTA);
		double frozen = table.getCongestionRatio(C, 8 * H);

		// it.2 -> it.3: frozen
		listener.notifyIterationEnds(new IterationEndsEvent(null, 2, false));
		listener.notifyIterationStarts(new IterationStartsEvent(null, 3, false));
		assertEquals(frozen, table.getCongestionRatio(C, 8 * H), DELTA);
		assertFalse(frozen == 1.0);
	}
}
