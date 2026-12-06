"""Modelos del modulo de manejo de horas (articulacion con educacion media)."""
from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel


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


class ReportRow(TimeStampedModel):
    """Linea de un reporte: horas por ficha, competencia y resultado de aprendizaje."""

    report = models.ForeignKey(
        MonthlyReport,
        on_delete=models.CASCADE,
        related_name="rows",
        verbose_name="reporte",
    )
    promotion = models.ForeignKey(
        "catalog.Promotion", on_delete=models.PROTECT, verbose_name="ficha"
    )
    competency = models.ForeignKey(
        "catalog.Competency", on_delete=models.PROTECT, verbose_name="competencia"
    )
    outcome = models.ForeignKey(
        "catalog.LearningOutcome",
        on_delete=models.PROTECT,
        verbose_name="resultado de aprendizaje",
    )
    hours = models.DecimalField("horas", max_digits=6, decimal_places=2)

    class Meta:
        verbose_name = "linea de reporte"
        verbose_name_plural = "lineas de reporte"
        ordering = ("promotion", "outcome")

    def __str__(self):
        return f"{self.promotion.code} · {self.outcome.code} · {self.hours} h"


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
    """Bloque de horario de un instructor."""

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
    period = models.CharField("periodo (AAAA-MM)", max_length=7)
    weekday = models.PositiveSmallIntegerField("dia", choices=DIAS)
    start_time = models.TimeField("hora de inicio")
    end_time = models.TimeField("hora de fin")
    promotion = models.ForeignKey(
        "catalog.Promotion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="schedule_blocks",
        verbose_name="ficha",
    )
    place = models.CharField("lugar", max_length=200, blank=True)

    class Meta:
        verbose_name = "bloque de horario"
        verbose_name_plural = "bloques de horario"
        ordering = ("instructor", "period", "weekday", "start_time")

    def __str__(self):
        return f"{self.instructor} · {self.get_weekday_display()} {self.start_time}-{self.end_time}"


class Planilla(TimeStampedModel):
    """Planilla GF/GC del instructor (documento firmable)."""

    TIPOS = [("GF", "GF"), ("GC", "GC")]
    ESTADOS = [("PENDIENTE", "Pendiente"), ("FIRMADO", "Firmado")]

    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="planillas",
        verbose_name="instructor",
    )
    period = models.CharField("periodo (AAAA-MM)", max_length=7)
    kind = models.CharField("tipo", max_length=4, choices=TIPOS)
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
