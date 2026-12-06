"""Modelos del modulo de manejo de horas (articulacion con educacion media).

Flujo: Contrato -> Horario concertado (por mes) -> Reporte mensual, que reune
las horas de formacion (por resultado de aprendizaje), las de seguimiento (por
ficha) y las novedades u otras actividades.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from apps.core import catalogs
from apps.core.models import ActivatableModel, TimeStampedModel


class Contract(TimeStampedModel, ActivatableModel):
    """Vinculacion del instructor: vigencia y horas comprometidas."""

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="contracts",
        verbose_name="instructor",
    )
    start_date = models.DateField("fecha de inicio")
    end_date = models.DateField("fecha de fin", null=True, blank=True)
    total_hours = models.DecimalField(
        "horas comprometidas", max_digits=8, decimal_places=2, default=0
    )
    notes = models.TextField("observaciones", blank=True)

    class Meta:
        verbose_name = "contrato"
        verbose_name_plural = "contratos"
        ordering = ("-start_date",)

    def __str__(self):
        return f"{self.instructor} · {self.start_date:%d/%m/%Y}"


class MonthlyReport(TimeStampedModel):
    """Reporte mensual de horas de un instructor."""

    ESTADOS = [
        ("BORRADOR", "Borrador"),
        ("POR REVISAR", "Por revisar"),
        ("APROBADO", "Aprobado"),
        ("DEVUELTO", "Devuelto"),
    ]

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="monthly_reports",
        verbose_name="instructor",
    )
    contract = models.ForeignKey(
        Contract,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports",
        verbose_name="contrato",
    )
    period = models.CharField("periodo (AAAA-MM)", max_length=7)
    status = models.CharField(
        "estado", max_length=12, choices=ESTADOS, default="BORRADOR"
    )
    submitted_at = models.DateField("enviado el", null=True, blank=True)
    reviewed_at = models.DateTimeField("revisado el", null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="monthly_reports_reviewed",
        verbose_name="revisado por",
    )
    observations = models.TextField("observaciones", blank=True)

    class Meta:
        verbose_name = "reporte mensual de horas"
        verbose_name_plural = "reportes mensuales de horas"
        ordering = ("-period",)
        constraints = [
            models.UniqueConstraint(
                fields=["instructor", "period"], name="uniq_reporte_instructor_periodo"
            )
        ]

    def __str__(self):
        return f"{self.instructor} · {self.period}"

    @property
    def training_hours(self):
        return self.rows.aggregate(t=models.Sum("hours"))["t"] or 0

    @property
    def followup_hours(self):
        return self.followups.aggregate(t=models.Sum("hours"))["t"] or 0

    @property
    def activity_hours(self):
        return self.activities.aggregate(t=models.Sum("hours"))["t"] or 0

    @property
    def total_hours(self):
        return self.training_hours + self.followup_hours + self.activity_hours


class ReportRow(TimeStampedModel):
    """Linea de formacion: horas ejecutadas en un resultado de aprendizaje.

    Un mes puede cerrar un resultado de aprendizaje e iniciar el siguiente; la
    ejecucion sigue el orden del plan de trabajo y nunca supera las horas del RA.
    """

    report = models.ForeignKey(
        MonthlyReport,
        on_delete=models.CASCADE,
        related_name="rows",
        verbose_name="reporte",
    )
    promotion = models.ForeignKey(
        "catalog.Promotion", on_delete=models.PROTECT, verbose_name="ficha"
    )
    outcome = models.ForeignKey(
        "catalog.LearningOutcome",
        on_delete=models.PROTECT,
        verbose_name="resultado de aprendizaje",
    )
    hours = models.DecimalField("horas", max_digits=6, decimal_places=2, default=0)
    note = models.CharField("observacion", max_length=255, blank=True)

    class Meta:
        verbose_name = "linea de formacion"
        verbose_name_plural = "lineas de formacion"
        ordering = ("promotion", "outcome")
        constraints = [
            models.UniqueConstraint(
                fields=["report", "promotion", "outcome"],
                name="uniq_linea_reporte_ficha_ra",
            )
        ]

    def __str__(self):
        return f"{self.promotion.code} · {self.outcome.code} · {self.hours} h"


class FollowUpRow(TimeStampedModel):
    """Horas de seguimiento ejecutadas por ficha en el mes.

    Se registran manualmente; como referencia se sugieren 4 horas semanales por
    ficha (parametro configurable).
    """

    report = models.ForeignKey(
        MonthlyReport,
        on_delete=models.CASCADE,
        related_name="followups",
        verbose_name="reporte",
    )
    promotion = models.ForeignKey(
        "catalog.Promotion", on_delete=models.PROTECT, verbose_name="ficha"
    )
    hours = models.DecimalField("horas", max_digits=6, decimal_places=2, default=0)
    note = models.CharField("observacion", max_length=255, blank=True)

    class Meta:
        verbose_name = "linea de seguimiento"
        verbose_name_plural = "lineas de seguimiento"
        ordering = ("promotion",)
        constraints = [
            models.UniqueConstraint(
                fields=["report", "promotion"],
                name="uniq_seguimiento_reporte_ficha",
            )
        ]

    def __str__(self):
        return f"{self.promotion.code} · {self.hours} h seguimiento"


class ActivityEntry(TimeStampedModel):
    """Novedad u otra actividad del instructor en el mes.

    El tipo es configurable en el catalogo TIPO_NOVEDAD (preparacion de clases,
    incapacidad, festivo, licencia, actividades academicas, etc.).
    """

    report = models.ForeignKey(
        MonthlyReport,
        on_delete=models.CASCADE,
        related_name="activities",
        verbose_name="reporte",
    )
    activity_type = models.ForeignKey(
        "core.CatalogItem",
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="tipo de novedad",
        limit_choices_to={"catalog__code": catalogs.TIPO_NOVEDAD},
    )
    date = models.DateField("fecha", null=True, blank=True)
    hours = models.DecimalField("horas", max_digits=6, decimal_places=2, default=0)
    justification = models.TextField("justificacion", blank=True)

    class Meta:
        verbose_name = "novedad"
        verbose_name_plural = "novedades"
        ordering = ("date", "activity_type")

    def __str__(self):
        return f"{self.activity_type} · {self.hours} h"


class PriorExecution(TimeStampedModel):
    """Horas ya ejecutadas por fuera de la plataforma (control de sobre-ejecucion)."""

    promotion = models.ForeignKey(
        "catalog.Promotion",
        on_delete=models.CASCADE,
        related_name="prior_executions",
        verbose_name="ficha",
    )
    outcome = models.ForeignKey(
        "catalog.LearningOutcome",
        on_delete=models.CASCADE,
        related_name="prior_executions",
        verbose_name="resultado de aprendizaje",
    )
    hours = models.DecimalField("horas", max_digits=6, decimal_places=2, default=0)

    class Meta:
        verbose_name = "horas previas"
        verbose_name_plural = "horas previas"
        constraints = [
            models.UniqueConstraint(
                fields=["promotion", "outcome"], name="uniq_previas_ficha_ra"
            )
        ]

    def __str__(self):
        return f"{self.promotion.code} · {self.outcome.code} · {self.hours} h"


class ScheduleBlock(TimeStampedModel):
    """Horario concertado con la I.E para atender una ficha.

    Se ajusta por mes (periodo AAAA-MM). Solo se permiten dias habiles de lunes a
    sabado: no se agenda en domingo ni en festivos.
    """

    DIAS = [
        (0, "Lunes"),
        (1, "Martes"),
        (2, "Miercoles"),
        (3, "Jueves"),
        (4, "Viernes"),
        (5, "Sabado"),
    ]

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="schedule_blocks",
        verbose_name="instructor",
    )
    promotion = models.ForeignKey(
        "catalog.Promotion",
        on_delete=models.CASCADE,
        related_name="schedule_blocks",
        verbose_name="ficha",
    )
    period = models.CharField("periodo (AAAA-MM)", max_length=7)
    weekday = models.PositiveSmallIntegerField("dia", choices=DIAS)
    start_time = models.TimeField("hora de inicio")
    end_time = models.TimeField("hora de fin")
    place = models.CharField("lugar", max_length=200, blank=True)

    class Meta:
        verbose_name = "bloque de horario"
        verbose_name_plural = "bloques de horario"
        ordering = ("instructor", "period", "weekday", "start_time")
        constraints = [
            models.UniqueConstraint(
                fields=["instructor", "period", "weekday", "start_time"],
                name="uniq_horario_instructor_periodo_dia_hora",
            ),
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="chk_horario_fin_mayor_inicio",
            ),
        ]

    def clean(self):
        if self.weekday is not None and self.weekday > 5:
            raise ValidationError({"weekday": "Solo se permite de lunes a sabado (no domingo)."})
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "La hora de fin debe ser mayor que la de inicio."})

    @property
    def duration_hours(self):
        """Horas del bloque (fin - inicio)."""
        if not self.start_time or not self.end_time:
            return 0
        inicio = self.start_time.hour * 60 + self.start_time.minute
        fin = self.end_time.hour * 60 + self.end_time.minute
        return round((fin - inicio) / 60, 2)

    def __str__(self):
        return (
            f"{self.instructor} · {self.get_weekday_display()} "
            f"{self.start_time}-{self.end_time}"
        )


class Planilla(TimeStampedModel):
    """Planilla del instructor (documento firmable)."""

    ESTADOS = [("PENDIENTE", "Pendiente"), ("FIRMADO", "Firmado")]

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planillas",
        verbose_name="instructor",
    )
    period = models.CharField("periodo (AAAA-MM)", max_length=7)
    kind = models.ForeignKey(
        "core.CatalogItem",
        on_delete=models.PROTECT,
        related_name="+",
        verbose_name="tipo",
        limit_choices_to={"catalog__code": catalogs.TIPO_PLANILLA},
    )
    status = models.CharField(
        "estado", max_length=10, choices=ESTADOS, default="PENDIENTE"
    )
    signed_at = models.DateField("firmado el", null=True, blank=True)
    file = models.FileField("archivo", upload_to="planillas/%Y/%m/", null=True, blank=True)

    class Meta:
        verbose_name = "planilla"
        verbose_name_plural = "planillas"
        ordering = ("-period", "instructor", "kind")
        constraints = [
            models.UniqueConstraint(
                fields=["instructor", "period", "kind"],
                name="uniq_planilla_instructor_periodo_tipo",
            )
        ]

    def __str__(self):
        return f"{self.instructor} · {self.period} · {self.kind}"


class Suggestion(TimeStampedModel):
    """Sugerencia de continuidad para el proximo mes."""

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="suggestions",
        verbose_name="instructor",
    )
    period = models.CharField("periodo (AAAA-MM)", max_length=7)
    promotion = models.ForeignKey(
        "catalog.Promotion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="suggestions",
        verbose_name="ficha",
    )
    competency = models.ForeignKey(
        "catalog.Competency",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="suggestions",
        verbose_name="competencia",
    )
    ends = models.BooleanField("finaliza", default=False)
    hours = models.DecimalField("horas estimadas", max_digits=6, decimal_places=2, default=0)
    text = models.TextField("observacion", blank=True)

    class Meta:
        verbose_name = "sugerencia"
        verbose_name_plural = "sugerencias"
        ordering = ("-period",)

    def __str__(self):
        return f"{self.instructor} · {self.period}"
