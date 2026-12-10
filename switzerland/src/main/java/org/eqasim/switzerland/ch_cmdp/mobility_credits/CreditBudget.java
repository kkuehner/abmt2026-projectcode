package org.eqasim.switzerland.ch_cmdp.mobility_credits;

import org.matsim.api.core.v01.population.Person;

// Daily credit budget of a participant before the minimum-need guarantee
public interface CreditBudget {
	double getBudget(Person person);

	/** True if the person gets the Phase 4 bonus (D25). */
	default boolean hasBonus(Person person) {
		return false;
	}

	/**
	 * Equal budget for everyone. A positive fixed allowance overrides the default
	 * of {@code max(ptTrips PT trips, car round trip of 2 x carRoundTripOneWay_km)}.
	 */
	static CreditBudget equal(CreditCalculator calculator, MobilityCreditsParameters parameters) {
		double budget = equalAmount(calculator, parameters);
		return person -> budget;
	}

	/** The equal allowance: {@code budget.credits} if positive, otherwise the D6 rule. */
	static double equalAmount(CreditCalculator calculator, MobilityCreditsParameters parameters) {
		if (parameters.budget.credits > 0.0) {
			return parameters.budget.credits;
		}

		double ptAllowance = parameters.budget.ptTrips * calculator.getOffPeakPtTripCredits();
		double carAllowance = 2.0
				* calculator.getUncongestedCarTripCredits(parameters.budget.carRoundTripOneWay_km);
		return Math.max(ptAllowance, carAllowance);
	}
}
