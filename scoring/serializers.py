from rest_framework import serializers

from .models import ScoreResult


class ScoreResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScoreResult
        fields = [
            "id", "sme", "identity_score", "demand_score", "cashflow_score",
            "ops_score", "risk_score", "total_score", "recommendation",
            "explanation", "created_at",
        ]
        read_only_fields = fields
