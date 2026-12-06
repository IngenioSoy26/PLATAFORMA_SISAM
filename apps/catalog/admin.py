from django.contrib import admin

from .models import (
    Assignment,
    Competency,
    EducationalInstitution,
    EvaluationJudgment,
    Learner,
    LearningOutcome,
    Promotion,
    TrainingCenter,
    TrainingProgram,
)


class LearningOutcomeInline(admin.TabularInline):
    model = LearningOutcome
    extra = 0


class CompetencyInline(admin.TabularInline):
    model = Competency
    extra = 0


@admin.register(TrainingProgram)
class TrainingProgramAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "version", "total_hours", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    inlines = [CompetencyInline]


@admin.register(Competency)
class CompetencyAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "name",
        "program",
        "competency_type",
        "counts_instructor_hours",
        "hours",
        "sort_order",
        "is_active",
    )
    list_filter = ("program", "competency_type", "is_active")
    search_fields = ("name", "code")
    inlines = [LearningOutcomeInline]


@admin.register(LearningOutcome)
class LearningOutcomeAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "competency", "hours", "sort_order", "is_active")
    list_filter = ("competency__program", "is_active")
    search_fields = ("name", "code")


@admin.register(TrainingCenter)
class TrainingCenterAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "regional", "city", "is_active")
    list_filter = ("is_active", "regional")
    search_fields = ("name", "code")


@admin.register(EducationalInstitution)
class EducationalInstitutionAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "city", "is_active")
    list_filter = ("is_active",)
    search_fields = ("name", "code")


class LearnerInline(admin.TabularInline):
    model = Learner
    extra = 0


@admin.register(Promotion)
class PromotionAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "program",
        "institution",
        "sede",
        "grade",
        "journey",
        "start_date",
        "end_date",
        "is_active",
    )
    list_filter = ("is_active", "program", "institution")
    search_fields = ("code",)
    inlines = [LearnerInline]


@admin.register(Assignment)
class AssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "promotion",
        "outcome",
        "instructor",
        "year",
        "grade",
        "sort_order",
        "hours",
        "is_active",
    )
    list_filter = ("is_active", "promotion", "instructor", "year")
    search_fields = ("promotion__code", "outcome__code")


@admin.register(Learner)
class LearnerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "document_number", "promotion", "state")
    list_filter = ("state", "promotion")
    search_fields = ("full_name", "document_number")


@admin.register(EvaluationJudgment)
class EvaluationJudgmentAdmin(admin.ModelAdmin):
    list_display = ("learner", "outcome", "judgment", "period", "recorded_by")
    list_filter = ("judgment", "period")
    search_fields = ("learner__full_name", "outcome__code")
