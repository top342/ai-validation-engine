"""
Scoring engine for the AI Validation Engine (v0).

This is deliberately a *rule-based* scorer, not a trained ML model --
see the project README for why v0 starts here. The functions below take
plain Python values (not Django querysets) wherever possible so they can
be unit-tested without a database, and so the logic is easy to swap out
for a trained model later without touching the API layer.

Sub-scores are all on a 0-100 scale, where higher is always "better"
(including risk_score, which represents *low risk* -> high score).

Weights match the AI Validation Engine PRD:
    Identity & legitimacy   15%
    Demand strength         20%
    Cash-flow quality       25%
    Operational discipline  20%
    Risk exposure           20%
"""

from collections import defaultdict
from datetime import date
from statistics import mean, pstdev

WEIGHTS = {
    "identity": 0.15,
    "demand": 0.20,
    "cashflow": 0.25,
    "ops": 0.20,
    "risk": 0.20,
}

RECOMMENDATION_THRESHOLDS = [
    (75, "approve"),
    (60, "monitor"),
    (40, "pivot"),
    (0, "decline"),
]


def _clamp(value, low=0.0, high=100.0):
    return max(low, min(high, value))


# ---------------------------------------------------------------------
# Identity & legitimacy (15%)
# ---------------------------------------------------------------------
def compute_identity_score(*, cac_status, business_name, owner_identity, address):
    """
    Simple presence/verification checklist. Each verified field
    contributes points; CAC registration carries the most weight
    because it is the strongest legitimacy signal available in v0.
    """
    score = 0.0
    score += 40.0 if cac_status else 0.0
    score += 20.0 if business_name else 0.0
    score += 20.0 if owner_identity else 0.0
    score += 20.0 if address else 0.0
    return _clamp(score)


# ---------------------------------------------------------------------
# Demand strength (20%)
# ---------------------------------------------------------------------
def compute_demand_score(revenue_records, *, expected_monthly_transactions=20):
    """
    revenue_records: list of dicts with keys 'date' (date) and
    'is_repeat_customer' (bool). Demand is approximated from
    transaction frequency and repeat-customer rate -- both proxies
    for real market pull, until richer demand signals (foot traffic,
    booking data, etc.) are connected in a later version.
    """
    if not revenue_records:
        return 0.0

    months = {(r["date"].year, r["date"].month) for r in revenue_records}
    num_months = max(len(months), 1)
    avg_monthly_txns = len(revenue_records) / num_months

    frequency_component = _clamp((avg_monthly_txns / expected_monthly_transactions) * 60, 0, 60)

    repeat_count = sum(1 for r in revenue_records if r.get("is_repeat_customer"))
    repeat_rate = repeat_count / len(revenue_records)
    repeat_component = repeat_rate * 40

    return _clamp(frequency_component + repeat_component)


# ---------------------------------------------------------------------
# Cash-flow quality (25%) -- the highest-weighted sub-score
# ---------------------------------------------------------------------
def compute_cashflow_score(revenue_records):
    """
    Rewards consistent monthly revenue over raw volume. Volatility is
    measured as the coefficient of variation (stdev / mean) of monthly
    revenue totals -- a lower CV means steadier, more bankable cash flow.
    """
    if not revenue_records:
        return 0.0

    monthly_totals = defaultdict(float)
    for r in revenue_records:
        key = (r["date"].year, r["date"].month)
        monthly_totals[key] += float(r["amount"])

    totals = list(monthly_totals.values())

    if len(totals) < 2:
        # Not enough history to judge consistency yet -- neutral score
        # rather than penalizing a brand-new SME.
        return 50.0

    avg = mean(totals)
    if avg == 0:
        return 0.0

    cv = pstdev(totals) / avg  # coefficient of variation
    consistency_score = _clamp((1 - min(cv, 1.0)) * 100)
    return consistency_score


# ---------------------------------------------------------------------
# Operational discipline (20%)
# ---------------------------------------------------------------------
def compute_ops_score(*, complaint_rate_pct=0.0, fulfillment_speed_days=None):
    """
    v0 only tracks two optional operational fields (complaint rate and
    fulfillment speed). If an SME hasn't supplied them yet, this returns
    a neutral score rather than an unfairly low one -- richer operational
    signals (inventory turnover, staffing, etc.) are a v1 data-connection
    task, not a v0 scoring problem.
    """
    has_data = complaint_rate_pct not in (None,) or fulfillment_speed_days is not None
    if not has_data:
        return 60.0

    complaint_component = _clamp(100 - (complaint_rate_pct or 0) * 4, 0, 100)  # 25% complaints -> 0

    if fulfillment_speed_days is None:
        fulfillment_component = complaint_component
    else:
        # 0 days -> 100, 7+ days -> 0, linear between
        fulfillment_component = _clamp(100 - (fulfillment_speed_days / 7) * 100, 0, 100)

    return _clamp((complaint_component + fulfillment_component) / 2)


# ---------------------------------------------------------------------
# Risk exposure (20%) -- higher score means LOWER risk
# ---------------------------------------------------------------------
def compute_risk_score(revenue_records, *, reference_date=None):
    """
    Flags two risk patterns from the available data: revenue volatility
    (reuses the cash-flow consistency calculation) and a declining trend
    in the most recent months. Customer-concentration and founder-
    dependency risk require data sources not yet connected in v0.
    """
    if not revenue_records:
        return 0.0

    consistency = compute_cashflow_score(revenue_records)  # reuse as a volatility proxy

    monthly_totals = defaultdict(float)
    for r in revenue_records:
        key = (r["date"].year, r["date"].month)
        monthly_totals[key] += float(r["amount"])

    ordered_months = sorted(monthly_totals.keys())
    if len(ordered_months) >= 2:
        recent = monthly_totals[ordered_months[-1]]
        previous = monthly_totals[ordered_months[-2]]
        if previous > 0:
            trend_change = (recent - previous) / previous
        else:
            trend_change = 0.0
        # Sharp decline (>25%) is penalized; growth or stability is not rewarded twice
        trend_component = _clamp(100 + min(trend_change, 0) * 200, 0, 100)
    else:
        trend_component = 70.0  # not enough history to assess trend

    return _clamp((consistency * 0.6) + (trend_component * 0.4))


# ---------------------------------------------------------------------
# Combine sub-scores -> total score + recommendation
# ---------------------------------------------------------------------
def compute_total_score(sub_scores):
    """sub_scores: dict with keys identity, demand, cashflow, ops, risk."""
    return sum(sub_scores[k] * WEIGHTS[k] for k in WEIGHTS)


def _weakest_component(sub_scores):
    return min(sub_scores, key=sub_scores.get)

LABELS = {
    "identity": "identity verification",
    "demand": "market demand",
    "cashflow": "cash-flow consistency",
    "ops": "operational discipline",
    "risk": "risk exposure",
}


def generate_recommendation(total_score, sub_scores):
    """
    Returns (recommendation, explanation). Thresholds are a v0 starting
    point -- recalibrate against real pilot outcomes per the roadmap's
    "Refinement" phase before treating them as final.
    """
    recommendation = "decline"
    for threshold, label in RECOMMENDATION_THRESHOLDS:
        if total_score >= threshold:
            recommendation = label
            break

    weakest = _weakest_component(sub_scores)
    weakest_label = LABELS[weakest]

    if recommendation == "approve":
        explanation = (
            f"Strong overall score ({total_score:.0f}/100) with no critical weaknesses. "
            f"Lowest-performing area is {weakest_label} ({sub_scores[weakest]:.0f}/100) -- "
            "worth monitoring but not currently a blocker."
        )
    elif recommendation == "monitor":
        explanation = (
            f"Moderate score ({total_score:.0f}/100). {weakest_label.capitalize()} "
            f"({sub_scores[weakest]:.0f}/100) is the main drag -- recommend monitoring "
            "over the next scoring cycle before increasing exposure."
        )
    elif recommendation == "pivot":
        explanation = (
            f"Below-average score ({total_score:.0f}/100), driven primarily by weak "
            f"{weakest_label} ({sub_scores[weakest]:.0f}/100). Recommend the business "
            "address this specific area before seeking funding."
        )
    else:
        explanation = (
            f"Low score ({total_score:.0f}/100) across multiple areas, most critically "
            f"{weakest_label} ({sub_scores[weakest]:.0f}/100). Not currently recommended "
            "for lending or investment."
        )

    return recommendation, explanation


def score_sme_data(*, sme_fields, revenue_records):
    """
    Top-level entry point used by both the API layer and the tests.

    sme_fields: dict with keys cac_status, business_name, owner_identity,
        address, complaint_rate_pct, fulfillment_speed_days
    revenue_records: list of dicts with keys date, amount, is_repeat_customer

    Returns a dict ready to be saved as a ScoreResult.
    """
    sub_scores = {
        "identity": compute_identity_score(
            cac_status=sme_fields["cac_status"],
            business_name=sme_fields["business_name"],
            owner_identity=sme_fields["owner_identity"],
            address=sme_fields["address"],
        ),
        "demand": compute_demand_score(revenue_records),
        "cashflow": compute_cashflow_score(revenue_records),
        "ops": compute_ops_score(
            complaint_rate_pct=sme_fields.get("complaint_rate_pct", 0.0),
            fulfillment_speed_days=sme_fields.get("fulfillment_speed_days"),
        ),
        "risk": compute_risk_score(revenue_records),
    }
    total = compute_total_score(sub_scores)
    recommendation, explanation = generate_recommendation(total, sub_scores)

    return {
        "identity_score": sub_scores["identity"],
        "demand_score": sub_scores["demand"],
        "cashflow_score": sub_scores["cashflow"],
        "ops_score": sub_scores["ops"],
        "risk_score": sub_scores["risk"],
        "total_score": total,
        "recommendation": recommendation,
        "explanation": explanation,
    }
