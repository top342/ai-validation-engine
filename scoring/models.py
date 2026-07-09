from django.db import models

from smes.models import SME


class ScoreResult(models.Model):
    """
    A single scoring run for an SME. Every time the scoring engine runs,
    a new ScoreResult row is created -- this is what gives the platform
    its "continuous monitoring" history (Step 7 of the operating workflow).
    """

    RECOMMENDATION_CHOICES = [
        ("approve", "Approve"),
        ("monitor", "Monitor"),
        ("pivot", "Pivot"),
        ("decline", "Decline"),
    ]

    sme = models.ForeignKey(SME, on_delete=models.CASCADE, related_name="scores")

    identity_score = models.FloatField()
    demand_score = models.FloatField()
    cashflow_score = models.FloatField()
    ops_score = models.FloatField()
    risk_score = models.FloatField()

    total_score = models.FloatField()
    recommendation = models.CharField(max_length=20, choices=RECOMMENDATION_CHOICES)
    explanation = models.TextField(help_text="Plain-language reason for the score/recommendation.")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.sme.business_name} — {self.total_score:.1f} ({self.recommendation})"
