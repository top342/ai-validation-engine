from django.contrib import admin

from .models import ScoreResult


@admin.register(ScoreResult)
class ScoreResultAdmin(admin.ModelAdmin):
    list_display = ["sme", "total_score", "recommendation", "created_at"]
    list_filter = ["recommendation"]
    readonly_fields = [f.name for f in ScoreResult._meta.fields]
