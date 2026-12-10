package org.eqasim.switzerland.ch_cmdp.departure_time;

import java.util.Arrays;
import java.util.List;
import java.util.Map;

import org.matsim.core.config.Config;
import org.matsim.core.config.ReflectiveConfigGroup;

/**
 * Departure-time choice (Phase 3B, Project_Plan.md D20-D24). Independent of the mobility credits, so that a control
 * run "baseline + departure-time choice" is possible. Off by default; then nothing changes.
 * <p>
 * Agents may shift a whole tour (home to home) by one of {@code shifts_min} relative to its time in the input
 * population. A shift costs a schedule-delay penalty per hour early or late (Small 1982), converted into utility with
 * the cost coefficient of the mode choice model.
 */
public final class DepartureTimeChoiceConfigGroup extends ReflectiveConfigGroup {
	public static final String GROUP_NAME = "departureTimeChoice";

	private boolean enabled = false;
	private String shifts_min = "-60,-30,0,30,60";
	private double earlyPenalty_CHF_h = 18.0;
	private double latePenalty_CHF_h = 36.0;
	private double strategyWeight = 0.05;

	public DepartureTimeChoiceConfigGroup() {
		super(GROUP_NAME);
	}

	public static DepartureTimeChoiceConfigGroup get(Config config) {
		return (DepartureTimeChoiceConfigGroup) config.getModules().get(GROUP_NAME);
	}

	@StringGetter("enabled")
	public boolean isEnabled() {
		return enabled;
	}

	@StringSetter("enabled")
	public void setEnabled(boolean enabled) {
		this.enabled = enabled;
	}

	@StringGetter("shifts_min")
	public String getShiftsAsString() {
		return shifts_min;
	}

	@StringSetter("shifts_min")
	public void setShiftsAsString(String shifts_min) {
		this.shifts_min = shifts_min;
	}

	/** Shifts in seconds, sorted, always including 0. */
	public List<Double> getShifts_s() {
		List<Double> shifts = Arrays.stream(shifts_min.split(",")).map(String::trim).filter(s -> !s.isEmpty())
				.map(s -> Double.parseDouble(s) * 60.0).distinct().sorted().toList();

		if (!shifts.contains(0.0)) {
			throw new IllegalStateException("departureTimeChoice.shifts_min must contain 0, got " + shifts_min);
		}

		return shifts;
	}

	@StringGetter("earlyPenalty_CHF_h")
	public double getEarlyPenalty_CHF_h() {
		return earlyPenalty_CHF_h;
	}

	@StringSetter("earlyPenalty_CHF_h")
	public void setEarlyPenalty_CHF_h(double earlyPenalty_CHF_h) {
		this.earlyPenalty_CHF_h = earlyPenalty_CHF_h;
	}

	@StringGetter("latePenalty_CHF_h")
	public double getLatePenalty_CHF_h() {
		return latePenalty_CHF_h;
	}

	@StringSetter("latePenalty_CHF_h")
	public void setLatePenalty_CHF_h(double latePenalty_CHF_h) {
		this.latePenalty_CHF_h = latePenalty_CHF_h;
	}

	@StringGetter("strategyWeight")
	public double getStrategyWeight() {
		return strategyWeight;
	}

	@StringSetter("strategyWeight")
	public void setStrategyWeight(double strategyWeight) {
		this.strategyWeight = strategyWeight;
	}

	/** Throws if the settings are inconsistent. */
	public void validate() {
		getShifts_s();

		if (!(earlyPenalty_CHF_h >= 0.0) || !(latePenalty_CHF_h >= 0.0)) {
			throw new IllegalStateException("departureTimeChoice penalties must be non-negative");
		}

		if (!(strategyWeight > 0.0)) {
			throw new IllegalStateException("departureTimeChoice.strategyWeight must be positive");
		}
	}

	@Override
	public Map<String, String> getComments() {
		Map<String, String> comments = super.getComments();
		comments.put("enabled", ": agents may shift whole tours in time. Default: false. Works with and "
				+ "without mobility credits (control run: credits off, this on).");
		comments.put("shifts_min", "Possible tour shifts in minutes relative to the input population, must include 0.");
		comments.put("earlyPenalty_CHF_h", "Schedule-delay penalty per hour earlier than in the input "
				+ "(1.2 x value of time = 1.2 x 15 CHF/h; raised from Small's 0.6 x after the 3B runs moved "
				+ "too many trips earlier, D23).");
		comments.put("latePenalty_CHF_h", "Schedule-delay penalty per hour later than in the input "
				+ "(Small 1982: 2.4 x value of time; 2.4 x 15 CHF/h).");
		comments.put("strategyWeight", "Replanning weight of the DepartureTimeChoice strategy for the main "
				+ "population (same as DiscreteModeChoice: 0.05).");
		return comments;
	}
}
