"""Modelos de gestion documental y evaluacion automatica.

La estructura espeja el arbol de carpetas oficial:
    Vigencia -> Secretaria -> IE -> Programa -> Grado -> Fase -> Actividad
Cada actividad (carpeta) espera un documento estandarizado (DocumentSpec) con
una nomenclatura unica y reglas de validacion configurables.
"""
from django.conf import settings
from django.db import models

from apps.core.models import ActivatableModel, TimeStampedModel


class Phase(TimeStampedModel, ActivatableModel):
    """Fase del proceso de articulacion (F0_IE, F1_Sensibilizacion, ...)."""

    code = models.SlugField("codigo", max_length=60, unique=True)
    abbreviation = models.CharField("abreviatura", max_length=10, blank=True)
    name = models.CharField("nombre", max_length=150)
    description = models.TextField("descripcion", blank=True)
    sort_order = models.PositiveIntegerField("orden", default=0)
    grades = models.CharField(
        "grados (coma; vacio = todos)", max_length=40, blank=True
    )

    class Meta:
        verbose_name = "fase"
        verbose_name_plural = "fases"
        ordering = ("sort_order", "code")

    def __str__(self):
        return f"{self.code} · {self.name}"

    def grados(self):
        """Lista de grados a los que aplica; vacia significa todos."""
        return [g.strip() for g in self.grades.split(",") if g.strip()]

    def aplica_a_grado(self, grado):
        grados = self.grados()
        return not grados or str(grado) in grados


class Activity(TimeStampedModel, ActivatableModel):
    """Actividad/carpeta dentro de una fase. Aloja un documento estandarizado."""

    phase = models.ForeignKey(
        Phase,
        on_delete=models.CASCADE,
        related_name="activities",
        verbose_name="fase",
    )
    code = models.SlugField("codigo", max_length=80)
    abbreviation = models.CharField("abreviatura", max_length=12, blank=True)
    name = models.CharField("nombre", max_length=180)
    description = models.TextField("descripcion", blank=True)
    sort_order = models.PositiveIntegerField("orden", default=0)
    grades = models.CharField(
        "grados (coma; vacio = hereda de la fase)", max_length=40, blank=True
    )

    class Meta:
        verbose_name = "actividad"
        verbose_name_plural = "actividades"
        ordering = ("phase__sort_order", "sort_order", "code")
        constraints = [
            models.UniqueConstraint(
                fields=["phase", "code"], name="uniq_actividad_fase_codigo"
            )
        ]

    def __str__(self):
        return f"{self.phase.code}/{self.code}"

    def grados(self):
        if self.grades.strip():
            return [g.strip() for g in self.grades.split(",") if g.strip()]
        return self.phase.grados()

    def aplica_a_grado(self, grado):
        grados = self.grados()
        return not grados or str(grado) in grados


class DocumentSpec(TimeStampedModel, ActivatableModel):
    """Documento estandarizado que se espera en una actividad (carpeta).

    Define la nomenclatura del archivo y parametros generales; las reglas
    concretas de validacion viven en ValidationRule.
    """

    activity = models.ForeignKey(
        Activity,
        on_delete=models.CASCADE,
        related_name="specs",
        verbose_name="actividad",
    )
    code = models.SlugField("codigo", max_length=80, unique=True)
    name = models.CharField("nombre del documento", max_length=180)
    description = models.TextField("descripcion", blank=True)
    implementation_code = models.CharField(
        "codigo del formato", max_length=40, blank=True
    )
    document_code = models.CharField(
        "codigo del documento",
        max_length=12,
        blank=True,
        help_text="Sigla corta del documento para la nomenclatura (ej. CIE).",
    )
    nomenclature = models.CharField(
        "patron de nomenclatura",
        max_length=255,
        default="V{AA}-{FASE}-{ACTIVIDAD}-{CODIGO}-{GRADO}-FIC-{FICHA}",
        help_text=(
            "Tokens: {VIGENCIA} {AA} {FASE} {ACTIVIDAD} {CODIGO} {GRADO} {FICHA} "
            "{IE} {PROGRAMA} {SECRETARIA} {CONSECUTIVO}"
        ),
    )
    extension = models.CharField("extension esperada", max_length=10, default="pdf")
    requires_ocr = models.BooleanField("permite OCR si es escaneado", default=True)
    is_required = models.BooleanField("obligatorio", default=True)
    template_file = models.FileField(
        "documento modelo", upload_to="plantillas/", blank=True, null=True
    )
    sort_order = models.PositiveIntegerField("orden", default=0)

    class Meta:
        verbose_name = "documento estandarizado"
        verbose_name_plural = "documentos estandarizados"
        ordering = ("activity__phase__sort_order", "activity__sort_order", "sort_order")

    def __str__(self):
        return f"{self.code} · {self.name}"


class ValidationRule(TimeStampedModel, ActivatableModel):
    """Regla configurable de validacion para un documento estandarizado."""

    TIPOS = [
        ("extension", "Extensiones permitidas"),
        ("max_size", "Tamaño maximo (MB)"),
        ("min_pages", "Paginas minimas"),
        ("filename_pattern", "Nomenclatura del archivo"),
        ("required_keywords", "Textos requeridos"),
        ("forbidden_blanks", "Sin campos en blanco"),
        ("date_range", "Rango de fecha permitido"),
        ("context_match", "Coincidencia con la ubicacion"),
        ("min_text_length", "Longitud minima de texto detectado"),
    ]

    document_spec = models.ForeignKey(
        DocumentSpec,
        on_delete=models.CASCADE,
        related_name="rules",
        verbose_name="documento estandarizado",
    )
    kind = models.CharField("tipo de regla", max_length=30, choices=TIPOS)
    parameter = models.JSONField("parametro", default=dict, blank=True)
    message = models.CharField("mensaje", max_length=255, blank=True)
    is_blocking = models.BooleanField("bloqueante", default=True)

    class Meta:
        verbose_name = "regla de validacion"
        verbose_name_plural = "reglas de validacion"
        ordering = ("document_spec", "kind")

    def __str__(self):
        return f"{self.document_spec} · {self.get_kind_display()}"


class Document(TimeStampedModel):
    """Documento cargado por un usuario para una carpeta (ubicacion) concreta."""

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
    spec = models.ForeignKey(
        DocumentSpec,
        on_delete=models.PROTECT,
        related_name="documents",
        verbose_name="documento estandarizado",
    )

    # Ubicacion (carpeta destino)
    vigencia = models.CharField("vigencia", max_length=4)
    secretaria = models.CharField("secretaria de educacion", max_length=120, blank=True)
    institution = models.ForeignKey(
        "catalog.EducationalInstitution",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
        verbose_name="institucion educativa",
    )
    program = models.ForeignKey(
        "catalog.TrainingProgram",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
        verbose_name="programa",
    )
    grade = models.CharField("grado", max_length=40, blank=True)
    promotion = models.ForeignKey(
        "catalog.Promotion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
        verbose_name="ficha",
    )

    # Archivo
    file = models.FileField("archivo", upload_to="documentos/%Y/%m/")
    nomenclature = models.CharField("nomenclatura", max_length=255, blank=True)
    original_name = models.CharField("nombre original", max_length=255, blank=True)
    size = models.BigIntegerField("tamaño en bytes", default=0)
    mime_type = models.CharField("tipo MIME", max_length=120, blank=True)

    status = models.CharField(
        "estado", max_length=12, choices=ESTADOS, default="PENDIENTE"
    )
    is_scanned = models.BooleanField("detectado como escaneado", default=False)
    ocr_text = models.TextField("texto detectado", blank=True)
    evaluation_summary = models.JSONField("resumen de evaluacion", default=dict, blank=True)

    class Meta:
        verbose_name = "documento"
        verbose_name_plural = "documentos"
        ordering = ("-created_at",)

    def __str__(self):
        return self.nomenclature or self.original_name or f"Documento {self.pk}"

    @property
    def aprobado(self):
        return self.status == "APROBADO"

    @property
    def aprobado_con_advertencias(self):
        """Aprobado pero con reglas no bloqueantes incumplidas."""
        if self.status != "APROBADO":
            return False
        return any(
            not r.get("cumple", True) and not r.get("bloqueante", True)
            for r in (self.evaluation_summary or {}).get("reglas", [])
        )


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
