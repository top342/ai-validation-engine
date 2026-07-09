"""
Glue layer between Django models and the pure-Python scoring engine
in scoring/engine.py. Keeping this separate means engine.py has zero
Django dependencies and stays trivially unit-testable.
"""

from scoring.engine import score_sme_data
from scoring.models import ScoreResult


def score_sme(sme):
    """
    Runs the scoring engine against an SME's current data and persists
    a new ScoreResult row (each run is kept, giving a score history for
    the "continuous monitoring" workflow step).
    """
    revenue_records = list(
        sme.revenue_records.values("date", "amount", "is_repeat_customer")
    )

    sme_fields = {
        "cac_status": sme.cac_status,
        "business_name": sme.business_name,
        "owner_identity": sme.owner_identity,
        "address": sme.address,
        "complaint_rate_pct": sme.complaint_rate_pct,
        "fulfillment_speed_days": sme.fulfillment_speed_days,
    }

    result = score_sme_data(sme_fields=sme_fields, revenue_records=revenue_records)

    return ScoreResult.objects.create(
        sme=sme,
        identity_score=result["identity_score"],
        demand_score=result["demand_score"],
        cashflow_score=result["cashflow_score"],
        ops_score=result["ops_score"],
        risk_score=result["risk_score"],
        total_score=result["total_score"],
        recommendation=result["recommendation"],
        explanation=result["explanation"],
    )
