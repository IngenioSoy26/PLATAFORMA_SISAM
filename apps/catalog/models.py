"""Modelos academicos configurables (articulacion con la educacion media).

Todo es editable: centros, instituciones educativas, programas, competencias,
resultados de aprendizaje, fichas, asignaciones y aprendices.
"""
from django.conf import settings
from django.db import models

from apps.core import catalogs
from apps.core.models import ActivatableModel, TimeStampedModel


class TrainingCenter(TimeStampedModel, ActivatableModel):
    """Centro de formacion (SENA) configurable."""

    code = models.SlugField("codigo", max_length=60, unique=True)
    name = models.CharField("nombre", max_length=200)
    regional = models.CharField("regional", max_length=150, blank=True)
    city = models.CharField("ciudad", max_length=120, blank=True)
    address = models.CharField("direccion", max_length=200, blank=True)

    class Meta:
        verbose_name = "centro de formacion"
        verbose_name_plural = "centros de formacion"
        ordering = ("name",)

    def __str__(self):
        return self.name


class EducationalInstitution(TimeStampedModel, ActivatableModel):
    """Institucion Educativa (IE) con la que se articula la formacion."""

    code = models.SlugField("codigo", max_length=80, unique=True)
    name = models.CharField("nombre", max_length=220)
    city = models.CharField("ciudad", max_length=120, blank=True)
    address = models.CharField("direccion", max_length=200, blank=True)
    secretaria = models.ForeignKey(
        "core.CatalogItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="institutions",
        verbose_name="secretaria de educacion",
        limit_choices_to={"catalog__code": catalogs.SECRETARIA_EDUCACION},
    )

    class Meta:
        verbose_name = "institucion educativa"
        verbose_name_plural = "instituciones educativas"
        ordering = ("name",)

    def __str__(self):
        return self.name


class TrainingProgram(TimeStampedModel, ActivatableModel):
    """Programa de formacion (totalmente editable)."""

    code = models.SlugField("codigo", max_length=60, unique=True)
    name = models.CharField("nombre", max_length=220)
    version = models.CharField("version", max_length=20, blank=True, default="1")
    description = models.TextField("descripcion", blank=True)
    total_hours = models.PositiveIntegerField("horas totales", null=True, blank=True)

    class Meta:
        verbose_name = "programa de formacion"
        verbose_name_plural = "programas de formacion"
        ordering = ("name",)

    def __str__(self):
        return self.name


class Competency(TimeStampedModel, ActivatableModel):
    """Competencia de un programa con horas asociadas."""
    program = models.ForeignKey(
        TrainingProgram,
        on_delete=models.CASCADE,
        related_name="competencies",
        verbose_name="programa",
    )
    code = models.CharField("codigo", max_length=40)
    name = models.CharField("nombre", max_length=300)
    hours = models.PositiveIntegerField("horas", default=0)
    competency_type = models.ForeignKey(
        "core.CatalogItem",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="tipo de competencia",
        limit_choices_to={"catalog__code": catalogs.TIPO_COMPETENCIA},
    )
    counts_instructor_hours = models.BooleanField(
        "cuenta horas del instructor", default=True
    )
    sort_order = models.PositiveIntegerField("orden", default=0)

    class Meta:
        verbose_name = "competencia"
        verbose_name_plural = "competencias"
        ordering = ("program", "sort_order", "code")
        constraints = [
            models.UniqueConstraint(
                fields=["program", "code"], name="uniq_competencia_programa_codigo"
            )
        ]

    def __str__(self):
        return f"{self.code} · {self.name}"


class LearningOutcome(TimeStampedModel, ActivatableModel):
    """Resultado de aprendizaje (RA) de una competencia."""

    competency = models.ForeignKey(
        Competency,
        on_delete=models.CASCADE,
        related_name="outcomes",
        verbose_name="competencia",
    )
    code = models.CharField("codigo", max_length=40)
    name = models.CharField("nombre", max_length=300)
    hours = models.PositiveIntegerField("horas", default=0)
    sort_order = models.PositiveIntegerField("orden", default=0)

    class Meta:
        verbose_name = "resultado de aprendizaje"
        verbose_name_plural = "resultados de aprendizaje"
        ordering = ("competency", "sort_order", "code")
        constraints = [
            models.UniqueConstraint(
                fields=["competency", "code"], name="uniq_ra_competencia_codigo"
            )
        ]

    def __str__(self):
        return f"{self.code} · {self.name}"


class Promotion(TimeStampedModel, ActivatableModel):
    """Ficha o grupo de aprendices."""

    code = models.CharField("codigo de ficha", max_length=40, unique=True)
    program = models.ForeignKey(
        TrainingProgram,
        on_delete=models.PROTECT,
        related_name="promotions",
        verbose_name="programa",
    )
    institution = models.ForeignKey(
        EducationalInstitution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="promotions",
        verbose_name="institucion educativa",
    )
    center = models.ForeignKey(
        TrainingCenter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="promotions",
        verbose_name="centro de formacion",
    )
    sede = models.CharField("sede", max_length=120, blank=True)
    grade = models.CharField("grado", max_length=40, blank=True)
    journey = models.CharField("jornada", max_length=40, blank=True)
    start_date = models.DateField("fecha de inicio", null=True, blank=True)
    end_date = models.DateField("fecha de fin", null=True, blank=True)

    class Meta:
        verbose_name = "ficha"
        verbose_name_plural = "fichas"
        ordering = ("code",)

    def __str__(self):
        return f"{self.code} - {self.program.name if self.program_id else ''}"


class Assignment(TimeStampedModel, ActivatableModel):
    """Asignacion del plan de trabajo.

    Vincula un resultado de aprendizaje (RA) de una ficha con el instructor que
    lo desarrolla, indicando el ano, el orden de ejecucion y las horas. Varias
    asignaciones de una misma ficha pueden corresponder a instructores distintos.
    """

    promotion = models.ForeignKey(
        Promotion,
        on_delete=models.CASCADE,
        related_name="assignments",
        verbose_name="ficha",
    )
    outcome = models.ForeignKey(
        LearningOutcome,
        on_delete=models.CASCADE,
        related_name="assignments",
        verbose_name="resultado de aprendizaje",
    )
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="assignments",
        verbose_name="instructor responsable",
    )
    year = models.PositiveSmallIntegerField("ano", null=True, blank=True)
    grade = models.CharField("grado", max_length=40, blank=True)
    sort_order = models.PositiveIntegerField("orden de ejecucion", default=0)
    hours = models.DecimalField("horas", max_digits=6, decimal_places=2, default=0)

    class Meta:
        verbose_name = "asignacion del plan de trabajo"
        verbose_name_plural = "asignaciones del plan de trabajo"
        ordering = ("promotion", "sort_order", "outcome")
        constraints = [
            models.UniqueConstraint(
                fields=["promotion", "outcome"],
                name="uniq_asignacion_ficha_ra",
            )
        ]

    def __str__(self):
        instructor = self.instructor or "POR DEFINIR"
        return f"{self.promotion.code} · {self.outcome.code} · {instructor}"


class Learner(TimeStampedModel):
    """Aprendiz matriculado en una ficha."""

    ESTADOS = [
        ("EN FORMACION", "En formacion"),
        ("CONDICIONADO", "Condicionado"),
        ("APLAZADO", "Aplazado"),
        ("CANCELADO", "Cancelado"),
        ("RETIRO VOLUNTARIO", "Retiro voluntario"),
        ("TRASLADADO", "Trasladado"),
    ]

    promotion = models.ForeignKey(
        Promotion,
        on_delete=models.CASCADE,
        related_name="learners",
        verbose_name="ficha",
    )
    person = models.ForeignKey(
        "accounts.Person",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learners",
        verbose_name="persona",
    )
    full_name = models.CharField("nombre completo", max_length=200)
    document_number = models.CharField("numero de documento", max_length=30)
    state = models.CharField(
        "estado", max_length=30, choices=ESTADOS, default="EN FORMACION"
    )

    class Meta:
        verbose_name = "aprendiz"
        verbose_name_plural = "aprendices"
        ordering = ("full_name",)

    def __str__(self):
        return self.full_name


class EvaluationJudgment(TimeStampedModel):
    """Juicio de evaluacion de un aprendiz sobre un resultado de aprendizaje."""

    learner = models.ForeignKey(
        Learner,
        on_delete=models.CASCADE,
        related_name="judgments",
        verbose_name="aprendiz",
    )
    outcome = models.ForeignKey(
        LearningOutcome,
        on_delete=models.CASCADE,
        related_name="judgments",
        verbose_name="resultado de aprendizaje",
    )
    judgment = models.CharField("juicio", max_length=10)
    period = models.CharField("periodo (AAAA-MM)", max_length=7, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="judgments_recorded",
        verbose_name="registrado por",
    )

    class Meta:
        verbose_name = "juicio de evaluacion"
        verbose_name_plural = "juicios de evaluacion"
        ordering = ("learner", "outcome")
        constraints = [
            models.UniqueConstraint(
                fields=["learner", "outcome"], name="uniq_juicio_aprendiz_ra"
            )
        ]

    def __str__(self):
        return f"{self.learner} · {self.outcome.code} · {self.judgment}"
