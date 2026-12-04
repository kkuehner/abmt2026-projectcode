package org.eqasim.switzerland.ch_cmdp.departure_time;

import java.util.List;
import java.util.concurrent.atomic.AtomicLongArray;

/** Chosen shifts of the tours replanned in one iteration (replanning runs in parallel, hence atomic). */
public class DepartureTimeChoiceStats {
	private final List<Double> shifts_s;
	private final AtomicLongArray chosen;

	public DepartureTimeChoiceStats(List<Double> shifts_s) {
		this.shifts_s = shifts_s;
		this.chosen = new AtomicLongArray(shifts_s.size());
	}

	void countChoice(double shift_s) {
		int index = shifts_s.indexOf(shift_s);

		if (index >= 0) {
			chosen.incrementAndGet(index);
		}
	}

	/** Counts per shift since the last call, and resets them. */
	long[] getAndReset() {
		long[] counts = new long[shifts_s.size()];

		for (int i = 0; i < counts.length; i++) {
			counts[i] = chosen.getAndSet(i, 0);
		}

		return counts;
	}

	List<Double> getShifts_s() {
		return shifts_s;
	}
}
