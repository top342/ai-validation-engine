from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import SME, RevenueRecord
from .serializers import SMESerializer, RevenueRecordSerializer
from scoring.services import score_sme
from scoring.serializers import ScoreResultSerializer


class SMEViewSet(viewsets.ModelViewSet):
    """
    CRUD for SMEs, scoped to the requesting user.

    Extra actions:
      POST /api/smes/{id}/score/        -> run the scoring engine now
      GET  /api/smes/{id}/score_history/ -> list past scoring runs
      GET/POST /api/smes/{id}/revenue/  -> list/add revenue records
    """

    serializer_class = SMESerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return SME.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"], url_path="score")
    def run_score(self, request, pk=None):
        sme = self.get_object()
        result = score_sme(sme)
        return Response(ScoreResultSerializer(result).data, status=201)

    @action(detail=True, methods=["get"], url_path="score_history")
    def score_history(self, request, pk=None):
        sme = self.get_object()
        results = sme.scores.all()
        return Response(ScoreResultSerializer(results, many=True).data)

    @action(detail=True, methods=["get", "post"], url_path="revenue")
    def revenue(self, request, pk=None):
        sme = self.get_object()
        if request.method == "GET":
            records = sme.revenue_records.all()
            return Response(RevenueRecordSerializer(records, many=True).data)

        serializer = RevenueRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(sme=sme)
        return Response(serializer.data, status=201)
