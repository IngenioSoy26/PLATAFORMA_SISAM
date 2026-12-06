"""Formularios del modulo de horas."""
from django import forms
from django.core.exceptions import ValidationError

from apps.accounts.forms import SisamFormMixin
from apps.catalog.models import Promotion

from .models import ScheduleBlock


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

