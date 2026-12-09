from django.contrib import admin

from .models import (
    Activity,
    Document,
    DocumentEvaluation,
    DocumentSpec,
    Phase,
    ValidationRule,
)


class ActivityInline(admin.TabularInline):
    model = Activity
    extra = 0
    fields = ("code", "abbreviation", "name", "sort_order", "grades", "is_active")


@admin.register(Phase)
class PhaseAdmin(admin.ModelAdmin):
    list_display = ("code", "abbreviation", "name", "sort_order", "grades", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name")
    inlines = [ActivityInline]


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("code", "abbreviation", "name", "phase", "sort_order", "is_active")
    list_filter = ("phase", "is_active")
    search_fields = ("code", "name")


class ValidationRuleInline(admin.TabularInline):
    model = ValidationRule
    extra = 0
    fields = ("kind", "parameter", "message", "is_blocking", "is_active")


@admin.register(DocumentSpec)
class DocumentSpecAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "activity", "document_code", "nomenclature", "extension", "is_active")
    list_filter = ("is_active", "extension")
    search_fields = ("code", "name")
    inlines = [ValidationRuleInline]


@admin.register(ValidationRule)
class ValidationRuleAdmin(admin.ModelAdmin):
    list_display = ("document_spec", "kind", "is_blocking", "is_active")
    list_filter = ("document_spec", "kind", "is_active")


class DocumentEvaluationInline(admin.StackedInline):
    model = DocumentEvaluation
    extra = 0
    can_delete = False
    readonly_fields = ("passed", "details", "created_at")


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("nomenclature", "spec", "owner", "status", "size", "created_at")
    list_filter = ("status", "spec")
    search_fields = ("nomenclature", "original_name", "owner__username")
    readonly_fields = (
        "ocr_text", "evaluation_summary", "size", "mime_type", "nomenclature",
    )
    inlines = [DocumentEvaluationInline]
