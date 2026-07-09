from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from rest_framework import generics, permissions
from rest_framework.authtoken.models import Token
from rest_framework.response import Response

from .serializers import RegisterSerializer
from smes.models import SME


class RegisterView(generics.CreateAPIView):
    """POST /api/auth/register/  {username, email, password} -> {token}"""

    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "username": user.username}, status=201)


@login_required
def dashboard(request):
    """
    Simple server-rendered dashboard (not the API) so you can see scores
    in a browser without a frontend app. Shows each SME with its latest
    score, colour-coded by recommendation.
    """
    smes = request.user.smes.prefetch_related("scores").all()
    rows = []
    for sme in smes:
        latest = sme.scores.first()
        rows.append({"sme": sme, "latest": latest})
    return render(request, "accounts/dashboard.html", {"rows": rows})
