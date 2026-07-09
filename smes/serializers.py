from rest_framework import serializers

from .models import SME, RevenueRecord


class RevenueRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = RevenueRecord
        fields = ["id", "date", "amount", "source", "is_repeat_customer", "notes", "created_at"]
        read_only_fields = ["id", "created_at"]


class SMESerializer(serializers.ModelSerializer):
    latest_score = serializers.SerializerMethodField()

    class Meta:
        model = SME
        fields = [
            "id", "business_name", "owner_identity", "sector", "address",
            "cac_status", "tax_id", "staff_count", "complaint_rate_pct",
            "fulfillment_speed_days", "created_at", "updated_at", "latest_score",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_latest_score(self, obj):
        latest = obj.scores.first()  # ScoreResult.Meta.ordering = ["-created_at"]
        if not latest:
            return None
        return {
            "total_score": round(latest.total_score, 1),
            "recommendation": latest.recommendation,
            "created_at": latest.created_at,
        }
