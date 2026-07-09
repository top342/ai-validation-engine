"""
Unit tests for the pure-Python scoring engine. These do NOT touch the
database -- see smes/tests.py for the API-level integration tests.
"""

from datetime import date, timedelta

from django.test import TestCase

from scoring.engine import (
    WEIGHTS,
    compute_cashflow_score,
    compute_demand_score,
    compute_identity_score,
    compute_ops_score,
    compute_risk_score,
    compute_total_score,
    generate_recommendation,
    score_sme_data,
)


def make_records(monthly_amounts, start=date(2026, 1, 1), repeat_every=3):
    """
    Helper: build a list of revenue-record dicts, one per month, with the
    given amounts. Every `repeat_every`-th record is a repeat customer.
    """
    records = []
    for i, amount in enumerate(monthly_amounts):
        month = start.month - 1 + i
        year = start.year + month // 12
        month = month % 12 + 1
        records.append({
            "date": date(year, month, 1),
            "amount": amount,
            "is_repeat_customer": (i % repeat_every == 0),
        })
    return records


class IdentityScoreTests(TestCase):
    def test_full_identity_scores_100(self):
        score = compute_identity_score(
            cac_status=True, business_name="Ada's Store",
            owner_identity="Ada Obi", address="12 Allen Ave, Lagos",
        )
        self.assertEqual(score, 100.0)

    def test_missing_cac_is_the_biggest_penalty(self):
        with_cac = compute_identity_score(
            cac_status=True, business_name="", owner_identity="", address="",
        )
        without_cac = compute_identity_score(
            cac_status=False, business_name="Store", owner_identity="Owner", address="Addr",
        )
        self.assertGreater(with_cac, 0)
        self.assertLess(with_cac, without_cac)  # CAC alone (40) < other three fields (60)

    def test_nothing_present_scores_zero(self):
        score = compute_identity_score(
            cac_status=False, business_name="", owner_identity="", address="",
        )
        self.assertEqual(score, 0.0)


class DemandScoreTests(TestCase):
    def test_no_records_scores_zero(self):
        self.assertEqual(compute_demand_score([]), 0.0)

    def test_more_repeat_customers_scores_higher(self):
        low_repeat = make_records([1000] * 6, repeat_every=6)
        high_repeat = make_records([1000] * 6, repeat_every=1)
        self.assertGreater(compute_demand_score(high_repeat), compute_demand_score(low_repeat))


class CashflowScoreTests(TestCase):
    def test_single_month_returns_neutral_score(self):
        records = make_records([50000])
        self.assertEqual(compute_cashflow_score(records), 50.0)

    def test_steady_revenue_scores_higher_than_volatile(self):
        steady = make_records([50000, 51000, 49500, 50500, 50000])
        volatile = make_records([10000, 90000, 5000, 95000, 8000])
        self.assertGreater(compute_cashflow_score(steady), compute_cashflow_score(volatile))

    def test_no_records_scores_zero(self):
        self.assertEqual(compute_cashflow_score([]), 0.0)


class OpsScoreTests(TestCase):
    def test_low_complaints_fast_fulfillment_scores_high(self):
        score = compute_ops_score(complaint_rate_pct=1.0, fulfillment_speed_days=1)
        self.assertGreater(score, 80)

    def test_high_complaints_slow_fulfillment_scores_low(self):
        score = compute_ops_score(complaint_rate_pct=20.0, fulfillment_speed_days=7)
        self.assertLess(score, 40)


class RiskScoreTests(TestCase):
    def test_declining_revenue_scores_lower_than_growing(self):
        declining = make_records([100000, 40000])
        growing = make_records([40000, 100000])
        self.assertLess(compute_risk_score(declining), compute_risk_score(growing))

    def test_no_records_scores_zero(self):
        self.assertEqual(compute_risk_score([]), 0.0)


class TotalScoreAndRecommendationTests(TestCase):
    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(WEIGHTS.values()), 1.0)

    def test_all_perfect_subscores_gives_100_and_approve(self):
        sub_scores = {"identity": 100, "demand": 100, "cashflow": 100, "ops": 100, "risk": 100}
        total = compute_total_score(sub_scores)
        self.assertEqual(total, 100.0)
        recommendation, explanation = generate_recommendation(total, sub_scores)
        self.assertEqual(recommendation, "approve")

    def test_all_zero_subscores_gives_decline(self):
        sub_scores = {"identity": 0, "demand": 0, "cashflow": 0, "ops": 0, "risk": 0}
        total = compute_total_score(sub_scores)
        recommendation, _ = generate_recommendation(total, sub_scores)
        self.assertEqual(recommendation, "decline")

    def test_cashflow_has_the_largest_weight(self):
        self.assertEqual(max(WEIGHTS, key=WEIGHTS.get), "cashflow")


class ScoreSmeDataIntegrationTests(TestCase):
    def test_end_to_end_scoring_returns_all_expected_keys(self):
        sme_fields = {
            "cac_status": True, "business_name": "Ada's Store",
            "owner_identity": "Ada Obi", "address": "Lagos",
            "complaint_rate_pct": 2.0, "fulfillment_speed_days": 2,
        }
        records = make_records([50000, 52000, 48000, 51000])
        result = score_sme_data(sme_fields=sme_fields, revenue_records=records)

        expected_keys = {
            "identity_score", "demand_score", "cashflow_score", "ops_score",
            "risk_score", "total_score", "recommendation", "explanation",
        }
        self.assertEqual(set(result.keys()), expected_keys)
        self.assertTrue(0 <= result["total_score"] <= 100)
        self.assertIn(result["recommendation"], {"approve", "monitor", "pivot", "decline"})
