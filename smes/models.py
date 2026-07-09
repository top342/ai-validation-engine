from django.conf import settings
from django.db import models


class SME(models.Model):
    """
    A small/medium enterprise being validated.

    Fields map to the 'Identity' data layer from the AI Validation Engine
    PRD (v0 covers the tertiary/retail slice manually or via CSV upload).
    """

    SECTOR_CHOICES = [
        ("retail", "Retail"),
        ("logistics", "Logistics"),
        ("hospitality", "Hospitality & Services"),
        ("other", "Other"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="smes",
        help_text="The platform user (SME owner, analyst, or lender) who added this record.",
    )
    business_name = models.CharField(max_length=200)
    owner_identity = models.CharField(max_length=200, help_text="Name of the business owner/founder.")
    sector = models.CharField(max_length=20, choices=SECTOR_CHOICES, default="retail")
    address = models.CharField(max_length=255, blank=True)

    cac_status = models.BooleanField(
        default=False, help_text="Is the business registered with the CAC (Corporate Affairs Commission)?"
    )
    tax_id = models.CharField(max_length=100, blank=True)

    staff_count = models.PositiveIntegerField(default=0)
    complaint_rate_pct = models.FloatField(
        default=0.0, help_text="Percentage of orders/customers resulting in a complaint. Optional operational signal."
    )
    fulfillment_speed_days = models.FloatField(
        null=True, blank=True, help_text="Average days to fulfil an order. Optional operational signal."
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.business_name


class RevenueRecord(models.Model):
    """
    A single revenue/transaction data point for an SME.

    v0 data entry is manual or CSV-uploaded (POS/bank inflow proxy).
    This is the primary input the scoring engine currently reads from.
    """

    SOURCE_CHOICES = [
        ("pos", "POS"),
        ("bank_transfer", "Bank Transfer"),
        ("invoice", "Invoice"),
        ("other", "Other"),
    ]

    sme = models.ForeignKey(SME, on_delete=models.CASCADE, related_name="revenue_records")
    date = models.DateField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    source = models.CharField(max_length=20, choices=SOURCE_CHOICES, default="pos")
    is_repeat_customer = models.BooleanField(
        default=False, help_text="Was this transaction from a returning customer?"
    )
    notes = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.sme.business_name} — {self.date} — {self.amount}"
