"""Formularios del modulo de horas."""
from django import forms
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.forms import SisamFormMixin
from apps.catalog.models import Assignment, LearningOutcome, Promotion
from apps.core import catalogs
from apps.core.models import CatalogItem

from .models import ActivityEntry, Contract, FollowUpRow, ReportRow, ScheduleBlock
from .services import horas_disponibles


class ScheduleBlockForm(SisamFormMixin, forms.ModelForm):
    """Registro de un bloque del horario concertado con la I.E.

    Solo admite dias habiles (lunes a sabado). Los festivos no se validan aqui
    porque son fechas puntuales: se excluyen al generar el reporte de horas.
    """

    class Meta:
        model = ScheduleBlock
        fields = ("promotion", "weekday", "start_time", "end_time", "place", "period")
        widgets = {
            "period": forms.HiddenInput(),
            "start_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "end_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }

    def __init__(self, *args, instructor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.instructor = instructor
        promotions = Promotion.objects.filter(is_active=True)
        if instructor is not None:
            propias = promotions.filter(assignments__instructor=instructor).distinct()
            if propias.exists():
                promotions = propias
        self.fields["promotion"].queryset = promotions
        self.fields["promotion"].empty_label = "Seleccione una ficha"
        self.aplicar_estilos()

    def clean(self):
        cleaned = super().clean()
        weekday = cleaned.get("weekday")
        start_time = cleaned.get("start_time")
        period = cleaned.get("period")
        if self.instructor and weekday is not None and start_time and period:
            repetido = ScheduleBlock.objects.filter(
                instructor=self.instructor,
                period=period,
                weekday=weekday,
                start_time=start_time,
            )
            if self.instance.pk:
                repetido = repetido.exclude(pk=self.instance.pk)
            if repetido.exists():
                raise ValidationError(
                    {"start_time": "Ya hay un bloque con esa hora de inicio ese dia."}
                )
        return cleaned


class ContractForm(SisamFormMixin, forms.ModelForm):
    """Contrato (vigencia y horas comprometidas) del instructor."""

    class Meta:
        model = Contract
        fields = ("start_date", "end_date", "total_hours", "notes", "is_active")
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_estilos()


class AssignmentForm(SisamFormMixin, forms.ModelForm):
    """Asignacion del plan de trabajo: ficha + resultado de aprendizaje.

    El select de resultados se carga de forma dependiente (HTMX) segun la ficha
    elegida, de modo que solo se ofrezcan los RA del programa de esa ficha.
    """

    class Meta:
        model = Assignment
        fields = (
            "promotion",
            "outcome",
            "year",
            "grade",
            "sort_order",
            "hours",
            "is_active",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        promotions = Promotion.objects.filter(is_active=True).select_related("program")
        self.fields["promotion"].queryset = promotions
        self.fields["promotion"].empty_label = "Seleccione una ficha"

        promotion = None
        if self.is_bound:
            promotion_id = self.data.get("promotion")
            if promotion_id:
                promotion = promotions.filter(pk=promotion_id).first()
        elif self.instance and self.instance.pk:
            promotion = self.instance.promotion

        if promotion:
            self.fields["outcome"].queryset = LearningOutcome.objects.filter(
                competency__program=promotion.program
            ).select_related("competency")
        else:
            self.fields["outcome"].queryset = LearningOutcome.objects.none()
        self.fields["outcome"].empty_label = "Seleccione un resultado"

        self.fields["promotion"].widget.attrs.update(
            {
                "hx-get": reverse("hours:assignment_outcomes"),
                "hx-target": "#id_outcome",
                "hx-swap": "innerHTML",
                "hx-trigger": "change",
            }
        )
        self.aplicar_estilos()

    def clean(self):
        cleaned = super().clean()
        promotion = cleaned.get("promotion")
        outcome = cleaned.get("outcome")
        if promotion and outcome and outcome.competency.program_id != promotion.program_id:
            raise ValidationError(
                {"outcome": "El resultado no pertenece al programa de la ficha."}
            )
        return cleaned


class ReportRowForm(SisamFormMixin, forms.ModelForm):
    """Linea de formacion del reporte: ficha + resultado + horas ejecutadas.

    El select de resultados se carga segun la ficha elegida (HTMX) y las horas
    se limitan a las disponibles para no sobre-ejecutar el resultado.
    """

    class Meta:
        model = ReportRow
        fields = ("promotion", "outcome", "hours", "note")

    def __init__(self, *args, instructor=None, report=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.instructor = instructor
        self.report = report
        promotions = Promotion.objects.filter(is_active=True).select_related("program")
        if instructor is not None:
            propias = promotions.filter(assignments__instructor=instructor).distinct()
            if propias.exists():
                promotions = propias
        self.fields["promotion"].queryset = promotions
        self.fields["promotion"].empty_label = "Seleccione una ficha"

        promotion = None
        if self.is_bound:
            promotion_id = self.data.get("promotion")
            if promotion_id:
                promotion = promotions.filter(pk=promotion_id).first()
        elif self.instance and self.instance.pk:
            promotion = self.instance.promotion

        if promotion:
            self.fields["outcome"].queryset = LearningOutcome.objects.filter(
                competency__program=promotion.program
            ).select_related("competency")
        else:
            self.fields["outcome"].queryset = LearningOutcome.objects.none()
        self.fields["outcome"].empty_label = "Seleccione un resultado"

        self.fields["promotion"].widget.attrs.update(
            {
                "hx-get": reverse("hours:assignment_outcomes"),
                "hx-target": "#id_outcome",
                "hx-swap": "innerHTML",
                "hx-trigger": "change",
            }
        )
        self.aplicar_estilos()

    def clean(self):
        cleaned = super().clean()
        promotion = cleaned.get("promotion")
        outcome = cleaned.get("outcome")
        hours = cleaned.get("hours") or 0
        if promotion and outcome:
            if outcome.competency.program_id != promotion.program_id:
                raise ValidationError(
                    {"outcome": "El resultado no pertenece al programa de la ficha."}
                )
            disponible = horas_disponibles(promotion, outcome, exclude_report=self.report)
            if hours > disponible:
                raise ValidationError(
                    {
                        "hours": (
                            f"Solo quedan {disponible} h disponibles de este resultado; "
                            "no se puede sobre-ejecutar."
                        )
                    }
                )
        return cleaned


class FollowUpRowForm(SisamFormMixin, forms.ModelForm):
    """Horas de seguimiento de una ficha (una linea por ficha)."""

    class Meta:
        model = FollowUpRow
        fields = ("promotion", "hours", "note")
        widgets = {"promotion": forms.HiddenInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["promotion"].queryset = Promotion.objects.all()
        self.aplicar_estilos()


class ActivityEntryForm(SisamFormMixin, forms.ModelForm):
    """Novedad u otra actividad del instructor (tipo configurable)."""

    class Meta:
        model = ActivityEntry
        fields = ("activity_type", "date", "hours", "justification")
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "justification": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["activity_type"].queryset = CatalogItem.objects.filter(
            catalog__code=catalogs.TIPO_NOVEDAD, is_active=True
        )
        self.fields["activity_type"].empty_label = "Seleccione un tipo"
        self.aplicar_estilos()
