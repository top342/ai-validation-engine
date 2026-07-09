from django.contrib import admin

from .models import SME, RevenueRecord


class RevenueRecordInline(admin.TabularInline):
    model = RevenueRecord
    extra = 1


@admin.register(SME)
class SMEAdmin(admin.ModelAdmin):
    list_display = ["business_name", "owner", "sector", "cac_status", "created_at"]
    list_filter = ["sector", "cac_status"]
    search_fields = ["business_name", "owner_identity"]
    inlines = [RevenueRecordInline]


@admin.register(RevenueRecord)
class RevenueRecordAdmin(admin.ModelAdmin):
    list_display = ["sme", "date", "amount", "source", "is_repeat_customer"]
    list_filter = ["source", "is_repeat_customer"]
