"""Vistas del modulo de horas (manejo de horas de los instructores)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.core.models import Holiday

from .forms import ScheduleBlockForm
from .models import ScheduleBlock


def _periodo_actual():
    return timezone.localdate().strftime("%Y-%m")


def _periodo_valido(periodo):
    """Normaliza un periodo 'AAAA-MM'; si es invalido usa el mes actual."""
    if periodo:
        try:
            anio, mes = periodo.split("-")
            if len(anio) == 4 and 1 <= int(mes) <= 12:
                return f"{int(anio):04d}-{int(mes):02d}"
        except (ValueError, AttributeError):
            pass
    return _periodo_actual()


@login_required
def schedule(request):
    """Horario concertado con la I.E: consulta y registro por periodo."""
    periodo = _periodo_valido(request.GET.get("periodo"))

    if request.method == "POST":
        form = ScheduleBlockForm(request.POST, instructor=request.user)
        form.instance.instructor = request.user
        if form.is_valid():
            form.save()
            messages.success(request, "Bloque de horario registrado.")
            return redirect(f"{reverse('hours:schedule')}?periodo={form.instance.period}")
        messages.error(request, "No se pudo registrar el bloque. Revisa los datos.")
    else:
        form = ScheduleBlockForm(instructor=request.user, initial={"period": periodo})

    bloques = (
        ScheduleBlock.objects.filter(instructor=request.user, period=periodo)
        .select_related("promotion", "promotion__program")
        .order_by("promotion__code", "weekday", "start_time")
    )
    festivos = Holiday.objects.filter(date__startswith=f"{periodo}-")

    contexto = {
        "periodo": periodo,
        "form": form,
        "bloques": bloques,
        "festivos": festivos,
    }
    return render(request, "hours/schedule.html", contexto)


@login_required
def schedule_delete(request, pk):
    """Elimina un bloque del horario del instructor autenticado."""
    bloque = get_object_or_404(ScheduleBlock, pk=pk, instructor=request.user)
    periodo = bloque.period
    if request.method == "POST":
        bloque.delete()
        messages.success(request, "Bloque de horario eliminado.")
    return redirect(f"{reverse('hours:schedule')}?periodo={periodo}")
