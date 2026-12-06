from django.contrib import admin

from .models import Document, DocumentEvaluation, DocumentType, ValidationRule


class ValidationRuleInline(admin.TabularInline):
    model = ValidationRule
    extra = 0


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "requires_ocr", "is_active")
    list_filter = ("is_active", "requires_ocr")
    search_fields = ("name", "code")
    inlines = [ValidationRuleInline]


@admin.register(ValidationRule)
class ValidationRuleAdmin(admin.ModelAdmin):
    list_display = ("document_type", "kind", "is_blocking", "is_active")
    list_filter = ("document_type", "kind", "is_active")


class DocumentEvaluationInline(admin.StackedInline):
    model = DocumentEvaluation
    extra = 0
    can_delete = False
    readonly_fields = ("passed", "details", "created_at")


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ("original_name", "owner", "document_type", "status", "size", "created_at")
    list_filter = ("status", "document_type")
    search_fields = ("original_name", "owner__username")
    readonly_fields = ("ocr_text", "evaluation_summary", "size", "mime_type")
    inlines = [DocumentEvaluationInline]
