from django.contrib import admin

from .models import (
    ActivityEntry,
    Contract,
    FollowUpRow,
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


class FollowUpRowInline(admin.TabularInline):
    model = FollowUpRow
    extra = 0


class ActivityEntryInline(admin.TabularInline):
    model = ActivityEntry
    extra = 0


@admin.register(Contract)
class ContractAdmin(admin.ModelAdmin):
    list_display = ("instructor", "start_date", "end_date", "total_hours", "is_active")
    list_filter = ("is_active",)
    search_fields = ("instructor__username", "instructor__person__first_name")


@admin.register(MonthlyReport)
class MonthlyReportAdmin(admin.ModelAdmin):
    list_display = ("instructor", "period", "contract", "status", "submitted_at", "reviewed_by")
    list_filter = ("status", "period")
    search_fields = ("instructor__username", "instructor__person__first_name")
    inlines = [ReportRowInline, FollowUpRowInline, ActivityEntryInline]


@admin.register(ReportRow)
class ReportRowAdmin(admin.ModelAdmin):
    list_display = ("report", "promotion", "outcome", "hours")
    list_filter = ("report__period", "promotion")
    search_fields = ("promotion__code", "outcome__code")


@admin.register(FollowUpRow)
class FollowUpRowAdmin(admin.ModelAdmin):
    list_display = ("report", "promotion", "hours")
    list_filter = ("report__period", "promotion")
    search_fields = ("promotion__code",)


@admin.register(ActivityEntry)
class ActivityEntryAdmin(admin.ModelAdmin):
    list_display = ("report", "activity_type", "date", "hours")
    list_filter = ("report__period", "activity_type")
    search_fields = ("activity_type__name",)


@admin.register(PriorExecution)
class PriorExecutionAdmin(admin.ModelAdmin):
    list_display = ("promotion", "outcome", "hours")
    list_filter = ("promotion",)
    search_fields = ("outcome__code",)


@admin.register(ScheduleBlock)
class ScheduleBlockAdmin(admin.ModelAdmin):
    list_display = (
        "instructor",
        "period",
        "weekday",
        "start_time",
        "end_time",
        "promotion",
        "place",
    )
    list_filter = ("period", "weekday", "instructor")
    search_fields = ("place", "promotion__code")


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
