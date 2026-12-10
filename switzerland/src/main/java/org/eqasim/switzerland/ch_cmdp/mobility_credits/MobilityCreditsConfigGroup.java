package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import java.util.Map;

import org.matsim.core.config.Config;
import org.matsim.core.config.ReflectiveConfigGroup;

/**
 * Structural settings of the mobility-credit scheme. Tunable numbers live in
 * {@link MobilityCreditsParameters}.
 * <p>
 * The group is always present in the config with {@code enabled = false}, so a
 * run without changes is identical
 * to the baseline. Enable from the command line with
 * {@code --config:mobilityCredits.enabled true}.
 */
public final class MobilityCreditsConfigGroup extends ReflectiveConfigGroup {
	public static final String GROUP_NAME = "mobilityCredits";

	private boolean enabled = false;
	private String parametersPath = null;
	private String congestionPath = null;
	private String residentAttribute = "cantonName";
	private String residentValue = "fribourg";
	private boolean budgetEnabled = false;
	private boolean dynamicPricing = false;
	private boolean metricBudget = false;
	private int outputInterval = 10;

	public MobilityCreditsConfigGroup() {
		super(GROUP_NAME);
	}

	public static MobilityCreditsConfigGroup get(Config config) {
		return (MobilityCreditsConfigGroup) config.getModules().get(GROUP_NAME);
	}

	@StringGetter("enabled")
	public boolean isEnabled() {
		return enabled;
	}

	@StringSetter("enabled")
	public void setEnabled(boolean enabled) {
		this.enabled = enabled;
	}

	@StringGetter("budgetEnabled")
	public boolean isBudgetEnabled() {
		return budgetEnabled;
	}

	@StringSetter("budgetEnabled")
	public void setBudgetEnabled(boolean budgetEnabled) {
		this.budgetEnabled = budgetEnabled;
	}

	@StringGetter("dynamicPricing")
	public boolean isDynamicPricing() {
		return dynamicPricing;
	}

	@StringSetter("dynamicPricing")
	public void setDynamicPricing(boolean dynamicPricing) {
		this.dynamicPricing = dynamicPricing;
	}

	@StringGetter("metricBudget")
	public boolean isMetricBudget() {
		return metricBudget;
	}

	@StringSetter("metricBudget")
	public void setMetricBudget(boolean metricBudget) {
		this.metricBudget = metricBudget;
	}

	@StringGetter("outputInterval")
	public int getOutputInterval() {
		return outputInterval;
	}

	@StringSetter("outputInterval")
	public void setOutputInterval(int outputInterval) {
		this.outputInterval = outputInterval;
	}

	@StringGetter("parametersPath")
	public String getParametersPath() {
		return parametersPath;
	}

	@StringSetter("parametersPath")
	public void setParametersPath(String parametersPath) {
		this.parametersPath = emptyToNull(parametersPath);
	}

	@StringGetter("congestionPath")
	public String getCongestionPath() {
		return congestionPath;
	}

	@StringSetter("congestionPath")
	public void setCongestionPath(String congestionPath) {
		this.congestionPath = emptyToNull(congestionPath);
	}

	@StringGetter("residentAttribute")
	public String getResidentAttribute() {
		return residentAttribute;
	}

	@StringSetter("residentAttribute")
	public void setResidentAttribute(String residentAttribute) {
		this.residentAttribute = residentAttribute;
	}

	@StringGetter("residentValue")
	public String getResidentValue() {
		return residentValue;
	}

	@StringSetter("residentValue")
	public void setResidentValue(String residentValue) {
		this.residentValue = residentValue;
	}

	private static String emptyToNull(String value) {
		return value == null || value.isBlank() || value.equals("null") ? null : value;
	}

	@Override
	public Map<String, String> getComments() {
		Map<String, String> comments = super.getComments();
		comments.put("enabled", "Activates the mobility-credit scheme. Default: false (baseline behaviour).");
		comments.put("parametersPath",
				"Optional yml file with credit parameters (e.g. 'car.constant_credits: 1.5'), relative to the config. "
						+ "Single values can also be set with --credit-parameter:<name> <value>.");
		comments.put("congestionPath",
				"CSV with link_id,time_bin_start_s,time_bin_end_s,congestion_ratio_per_link (may be gzipped), "
						+ "relative to the config. Empty: no congestion pricing.");
		comments.put("residentAttribute", "Person attribute that identifies participants of the scheme.");
		comments.put("residentValue",
				"Value of residentAttribute for participants. Everyone else is exempt (unlimited credits).");
		comments.put("budgetEnabled", "Adds the daily budget, look-ahead constraint and scarcity penalty (Phase 1b). "
				+ "Default: false (pricing only). Requires DiscreteModeChoice modelType 'Tour' and tourEstimator "
				+ "'Cumulative'; the run scripts then switch the DMC settings automatically.");
		comments.put("dynamicPricing", "Phase 3A: congestion prices follow the congestion measured in the previous "
				+ "iterations (option C), starting from congestionPath. Default: false (fixed prices, option B). "
				+ "Works with and without the budget.");
		comments.put("metricBudget", "Phase 4: residents with poor PT access or a long longest trip get "
				+ "budget.bonusShare more credits, the others slightly less; the mean stays at the equal budget. "
				+ "Default: false (equal budget).");
		comments.put("outputInterval",
				"Write mobility_credits_persons.csv.gz (and with dynamic pricing mobility_credits_congestion.csv.gz) "
						+ "every n iterations (and in the last one). 0: last only.");
		return comments;
	}
}
