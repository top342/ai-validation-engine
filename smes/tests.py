"""
API-level integration tests: registration, auth, SME CRUD ownership
scoping, revenue records, and the /score/ action end-to-end.
"""

from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from smes.models import SME
from scoring.models import ScoreResult


class RegistrationAndLoginTests(APITestCase):
    def test_register_creates_user_and_returns_token(self):
        response = self.client.post("/api/auth/register/", {
            "username": "ada", "email": "ada@example.com", "password": "verysecurepass123",
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", response.data)
        self.assertTrue(User.objects.filter(username="ada").exists())

    def test_login_returns_token_for_valid_credentials(self):
        User.objects.create_user(username="ada", password="verysecurepass123")
        response = self.client.post("/api/auth/login/", {
            "username": "ada", "password": "verysecurepass123",
        })
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("token", response.data)


class SMEApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ada", password="pass12345678")
        self.other_user = User.objects.create_user(username="bola", password="pass12345678")
        self.client.force_authenticate(user=self.user)

    def test_unauthenticated_request_is_rejected(self):
        self.client.force_authenticate(user=None)
        response = self.client.get("/api/smes/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_create_sme_assigns_current_user_as_owner(self):
        response = self.client.post("/api/smes/", {
            "business_name": "Ada's Store", "owner_identity": "Ada Obi",
            "sector": "retail", "address": "Lagos", "cac_status": True,
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        sme = SME.objects.get(id=response.data["id"])
        self.assertEqual(sme.owner, self.user)

    def test_user_cannot_see_another_users_smes(self):
        SME.objects.create(owner=self.other_user, business_name="Bola's Shop", owner_identity="Bola")
        response = self.client.get("/api/smes/")
        names = [row["business_name"] for row in response.data["results"]]
        self.assertNotIn("Bola's Shop", names)

    def test_add_revenue_record_via_action_endpoint(self):
        sme = SME.objects.create(owner=self.user, business_name="Ada's Store", owner_identity="Ada")
        response = self.client.post(f"/api/smes/{sme.id}/revenue/", {
            "date": "2026-06-01", "amount": "50000.00", "source": "pos", "is_repeat_customer": True,
        })
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(sme.revenue_records.count(), 1)

    def test_score_action_creates_score_result(self):
        sme = SME.objects.create(
            owner=self.user, business_name="Ada's Store", owner_identity="Ada",
            cac_status=True, address="Lagos",
        )
        for month, amount in enumerate(["50000.00", "52000.00", "48000.00"], start=1):
            self.client.post(f"/api/smes/{sme.id}/revenue/", {
                "date": f"2026-0{month}-15", "amount": amount, "source": "pos",
            })

        response = self.client.post(f"/api/smes/{sme.id}/score/")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("total_score", response.data)
        self.assertEqual(ScoreResult.objects.filter(sme=sme).count(), 1)

    def test_cannot_score_another_users_sme(self):
        sme = SME.objects.create(owner=self.other_user, business_name="Bola's Shop", owner_identity="Bola")
        response = self.client.post(f"/api/smes/{sme.id}/score/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
