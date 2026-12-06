from django.contrib import admin

from .models import (
    MonthlyReport,
    Planilla,
    PriorExecution,
    ReportRow,
    ScheduleBlock,
    Suggestion,
)


class ReportRowInline(admin.TabularInline):
    model = ReportRow
    extra = 0


@admin.register(MonthlyReport)
class MonthlyReportAdmin(admin.ModelAdmin):
    list_display = ("instructor", "period", "status", "submitted_at", "reviewed_by")
    list_filter = ("status", "period")
    search_fields = ("instructor__username", "instructor__person__first_name")
    inlines = [ReportRowInline]


@admin.register(ReportRow)
class ReportRowAdmin(admin.ModelAdmin):
    list_display = ("report", "promotion", "competency", "outcome", "hours")
    list_filter = ("report__period", "promotion")
    search_fields = ("promotion__code", "outcome__code")


@admin.register(PriorExecution)
class PriorExecutionAdmin(admin.ModelAdmin):
    list_display = ("promotion", "outcome", "hours")
    list_filter = ("promotion",)
    search_fields = ("outcome__code",)


@admin.register(ScheduleBlock)
class ScheduleBlockAdmin(admin.ModelAdmin):
    list_display = ("instructor", "period", "weekday", "start_time", "end_time", "promotion", "place")
    list_filter = ("period", "weekday", "instructor")
    search_fields = ("place",)


@admin.register(Planilla)
class PlanillaAdmin(admin.ModelAdmin):
    list_display = ("instructor", "period", "kind", "status", "signed_at")
    list_filter = ("kind", "status", "period")
    search_fields = ("instructor__username",)


@admin.register(Suggestion)
class SuggestionAdmin(admin.ModelAdmin):
    list_display = ("instructor", "period", "promotion", "competency", "ends", "hours")
    list_filter = ("period", "ends")
    search_fields = ("text",)
