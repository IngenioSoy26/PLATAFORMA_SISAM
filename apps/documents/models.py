"""Modelos de gestion documental y evaluacion automatica."""
from django.conf import settings
from django.db import models

from apps.core.models import ActivatableModel, TimeStampedModel


class DocumentType(TimeStampedModel, ActivatableModel):
    """Tipo de documento configurable (con o sin OCR)."""

    code = models.SlugField("codigo", max_length=60, unique=True)
    name = models.CharField("nombre", max_length=150)
    description = models.TextField("descripcion", blank=True)
    requires_ocr = models.BooleanField("requiere OCR", default=True)

    class Meta:
        verbose_name = "tipo de documento"
        verbose_name_plural = "tipos de documento"
        ordering = ("name",)

    def __str__(self):
        return self.name


class ValidationRule(TimeStampedModel, ActivatableModel):
    """Regla configurable de validacion para un tipo de documento."""

    TIPOS = [
        ("extension", "Extensiones permitidas"),
        ("max_size", "Tamaño maximo (MB)"),
        ("required_keywords", "Palabras clave requeridas"),
        ("min_pages", "Paginas minimas"),
        ("min_text_length", "Longitud minima de texto detectado"),
    ]

    document_type = models.ForeignKey(
        DocumentType,
        on_delete=models.CASCADE,
        related_name="rules",
        verbose_name="tipo de documento",
    )
    kind = models.CharField("tipo de regla", max_length=30, choices=TIPOS)
    parameter = models.JSONField("parametro", default=dict, blank=True)
    message = models.CharField("mensaje", max_length=255, blank=True)
    is_blocking = models.BooleanField("bloqueante", default=True)

    class Meta:
        verbose_name = "regla de validacion"
        verbose_name_plural = "reglas de validacion"
        ordering = ("document_type", "kind")

    def __str__(self):
        return f"{self.document_type} · {self.get_kind_display()}"


class Document(TimeStampedModel):
    """Documento cargado por un usuario, sujeto a evaluacion automatica."""

    ESTADOS = [
        ("PENDIENTE", "Pendiente"),
        ("EVALUANDO", "Evaluando"),
        ("APROBADO", "Aprobado"),
        ("REVISION", "Requiere revision manual"),
        ("RECHAZADO", "Rechazado"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="documents",
        verbose_name="propietario",
    )
    document_type = models.ForeignKey(
        DocumentType,
        on_delete=models.PROTECT,
        related_name="documents",
        verbose_name="tipo de documento",
    )
    promotion = models.ForeignKey(
        "catalog.Promotion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
        verbose_name="ficha",
    )
    file = models.FileField("archivo", upload_to="documentos/%Y/%m/")
    original_name = models.CharField("nombre original", max_length=255, blank=True)
    size = models.BigIntegerField("tamaño en bytes", default=0)
    mime_type = models.CharField("tipo MIME", max_length=120, blank=True)
    status = models.CharField(
        "estado", max_length=12, choices=ESTADOS, default="PENDIENTE"
    )
    ocr_text = models.TextField("texto detectado (OCR)", blank=True)
    evaluation_summary = models.JSONField("resumen de evaluacion", default=dict, blank=True)

    class Meta:
        verbose_name = "documento"
        verbose_name_plural = "documentos"
        ordering = ("-created_at",)

    def __str__(self):
        return self.original_name or (self.file.name if self.file else f"Documento {self.pk}")


class DocumentEvaluation(models.Model):
    """Resultado de la evaluacion automatica de un documento."""

    document = models.OneToOneField(
        Document,
        on_delete=models.CASCADE,
        related_name="evaluation",
        verbose_name="documento",
    )
    passed = models.BooleanField("aprobado", default=False)
    details = models.JSONField("detalle", default=dict, blank=True)
    created_at = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        verbose_name = "evaluacion de documento"
        verbose_name_plural = "evaluaciones de documento"
        ordering = ("-created_at",)

    def __str__(self):
        return f"Evaluacion de {self.document} ({'aprobado' if self.passed else 'rechazado'})"
