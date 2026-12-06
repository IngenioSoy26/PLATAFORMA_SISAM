"""Reglas de negocio del reporte mensual de horas.

Centraliza el calculo de dias habiles, las horas programadas segun el horario
concertado y la distribucion por resultado de aprendizaje, para que el
formulario y las vistas apliquen exactamente las mismas reglas.
"""
from calendar import monthrange
from datetime import date

from django.db.models import Sum

from apps.catalog.models import Assignment
from apps.core.models import Holiday, SystemSetting

from .models import PriorExecution, ReportRow, ScheduleBlock

SEGUIMIENTO_KEY = "SEGUIMIENTO_HORAS_SEMANA"


def dias_habiles(periodo):
    """Dias habiles del periodo: lunes a sabado, sin festivos."""
    anio, mes = (int(p) for p in periodo.split("-"))
    festivos = set(
        Holiday.objects.filter(date__year=anio, date__month=mes).values_list(
            "date", flat=True
        )
    )
    dias = []
    for dia in range(1, monthrange(anio, mes)[1] + 1):
        fecha = date(anio, mes, dia)
        if fecha.weekday() <= 5 and fecha not in festivos:
            dias.append(fecha)
    return dias


def horas_programadas(instructor, periodo):
    """Horas por ficha segun el horario del periodo (excluye domingos y festivos)."""
    conteo = {}
    for fecha in dias_habiles(periodo):
        conteo[fecha.weekday()] = conteo.get(fecha.weekday(), 0) + 1
    resultado = {}
    bloques = ScheduleBlock.objects.filter(instructor=instructor, period=periodo)
    for bloque in bloques:
        horas = bloque.duration_hours * conteo.get(bloque.weekday, 0)
        resultado[bloque.promotion_id] = resultado.get(bloque.promotion_id, 0) + horas
    return resultado


def horas_ejecutadas(promotion_id, outcome_id, exclude_report=None):
    """Horas ya ejecutadas de un RA: previas + reportes (opcionalmente excluye uno)."""
    previas = (
        PriorExecution.objects.filter(
            promotion_id=promotion_id, outcome_id=outcome_id
        ).aggregate(t=Sum("hours"))["t"]
        or 0
    )
    filas = ReportRow.objects.filter(promotion_id=promotion_id, outcome_id=outcome_id)
    if exclude_report is not None:
        filas = filas.exclude(report=exclude_report)
    reportadas = filas.aggregate(t=Sum("hours"))["t"] or 0
    return previas + reportadas


def horas_disponibles(promotion, outcome, exclude_report=None):
    """Horas que aun se pueden ejecutar de un RA sin sobrepasarlo."""
    cap = outcome.hours
    asignacion = Assignment.objects.filter(promotion=promotion, outcome=outcome).first()
    if asignacion and asignacion.hours:
        cap = min(cap, asignacion.hours) if cap else asignacion.hours
    return max(0, cap - horas_ejecutadas(promotion.pk, outcome.pk, exclude_report))


def asignaciones_de_ficha(promotion_id, instructor):
    """Asignaciones de la ficha para el instructor; si no tiene, todas las de la ficha."""
    asignaciones = Assignment.objects.filter(
        promotion_id=promotion_id, instructor=instructor, is_active=True
    ).select_related("outcome")
    if not asignaciones.exists():
        asignaciones = Assignment.objects.filter(
            promotion_id=promotion_id, is_active=True
        ).select_related("outcome")
    return asignaciones.order_by("sort_order", "outcome__code")


def sugerir_formacion(instructor, periodo, exclude_report=None):
    """Distribuye las horas del horario por RA, en orden y sin sobrepasar el RA."""
    sugerencias = []
    for promotion_id, horas_ficha in horas_programadas(instructor, periodo).items():
        restante = horas_ficha
        for asignacion in asignaciones_de_ficha(promotion_id, instructor):
            if restante <= 0:
                break
            disponible = horas_disponibles(
                asignacion.promotion, asignacion.outcome, exclude_report
            )
            tomar = min(restante, disponible)
            if tomar > 0:
                sugerencias.append(
                    {
                        "promotion": asignacion.promotion,
                        "outcome": asignacion.outcome,
                        "hours": round(tomar, 2),
                    }
                )
                restante -= tomar
    return sugerencias


def factor_seguimiento():
    """Horas de seguimiento sugeridas por semana y ficha (parametro configurable)."""
    valor = SystemSetting.get(SEGUIMIENTO_KEY, "4") or "4"
    try:
        return int(valor)
    except (TypeError, ValueError):
        return 4


def sugerir_seguimiento(instructor, periodo):
    """Horas de seguimiento sugeridas por ficha: factor * semanas del mes con clase."""
    factor = factor_seguimiento()
    dias = dias_habiles(periodo)
    bloques = ScheduleBlock.objects.filter(instructor=instructor, period=periodo)
    sugerencias = {}
    for promotion_id in set(bloques.values_list("promotion_id", flat=True)):
        dias_bloque = set(
            bloques.filter(promotion_id=promotion_id).values_list("weekday", flat=True)
        )
        semanas = {
            fecha.isocalendar()[:2] for fecha in dias if fecha.weekday() in dias_bloque
        }
        sugerencias[promotion_id] = factor * len(semanas)
    return sugerencias
