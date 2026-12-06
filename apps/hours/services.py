"""Reglas de negocio del reporte mensual de horas.

Centraliza el calculo de dias habiles, las horas programadas segun el horario
concertado y la distribucion por resultado de aprendizaje, para que el
formulario y las vistas apliquen exactamente las mismas reglas.
"""
from calendar import monthrange
from datetime import date, timedelta

from django.db.models import Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.catalog.models import Assignment, Promotion
from apps.core.models import Holiday, SystemSetting

from .models import (
    ActivityEntry,
    Contract,
    FollowUpRow,
    MonthlyReport,
    PriorExecution,
    ReportRow,
    ScheduleBlock,
)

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


# ---------------------------------------------------------------------------
# Analitica del centro de mando (Dashboard del Coordinador)
# ---------------------------------------------------------------------------
_MESES_CORTOS = [
    "", "Ene", "Feb", "Mar", "Abr", "May", "Jun",
    "Jul", "Ago", "Sep", "Oct", "Nov", "Dic",
]


def instructores_objetivo():
    """Usuarios a gestionar como instructores.

    Si existe el rol INSTRUCTOR y hay usuarios con el, se listan solo esos. Si
    los roles aun no estan configurados, se listan todos los usuarios.
    """
    con_rol = User.objects.filter(roles__code="INSTRUCTOR").distinct()
    if con_rol.exists():
        return con_rol.order_by("person__first_lastname", "person__first_name")
    return User.objects.all().order_by("person__first_lastname", "person__first_name")


def _horas_reporte(report_qs):
    """Suma de horas (formacion + seguimiento + novedades) de un conjunto de reportes."""
    total = 0
    total += ReportRow.objects.filter(report__in=report_qs).aggregate(t=Sum("hours"))["t"] or 0
    total += FollowUpRow.objects.filter(report__in=report_qs).aggregate(t=Sum("hours"))["t"] or 0
    total += ActivityEntry.objects.filter(report__in=report_qs).aggregate(t=Sum("hours"))["t"] or 0
    return float(total)


def _mes_corto(periodo):
    anio, mes = (int(p) for p in periodo.split("-"))
    return f"{_MESES_CORTOS[mes]} {str(anio)[2:]}"


def horas_programadas_global(periodo):
    """Horas programadas en el periodo (todas las fichas) y su reparto por dia.

    Devuelve (total, {weekday: horas}). Usa los dias habiles reales del mes.
    """
    conteo = {}
    for fecha in dias_habiles(periodo):
        conteo[fecha.weekday()] = conteo.get(fecha.weekday(), 0) + 1
    total = 0
    por_dia = {}
    for bloque in ScheduleBlock.objects.filter(period=periodo):
        horas = bloque.duration_hours * conteo.get(bloque.weekday, 0)
        total += horas
        por_dia[bloque.weekday] = por_dia.get(bloque.weekday, 0) + horas
    por_dia = {k: round(v, 1) for k, v in por_dia.items()}
    return total, por_dia


def resumen_periodo(periodo):
    """Indicadores globales del periodo para las tarjetas del centro de mando."""
    reportes = MonthlyReport.objects.filter(period=periodo)
    aprobados = reportes.filter(status="APROBADO")

    horas_ejecutadas = _horas_reporte(aprobados)
    horas_por_revisar = _horas_reporte(reportes.filter(status="POR REVISAR"))
    horas_borrador = _horas_reporte(reportes.filter(status="BORRADOR"))
    programadas, por_dia = horas_programadas_global(periodo)

    instructores = instructores_objetivo()
    horas_contratadas = 0
    con_contrato = 0
    for instructor in instructores:
        contrato = instructor.contracts.order_by("-start_date").first()
        if contrato:
            con_contrato += 1
            horas_contratadas += float(contrato.total_hours or 0)

    total_reportes = reportes.count()
    aprobados_n = aprobados.count()
    pendientes = reportes.filter(status__in=["BORRADOR", "POR REVISAR"]).count()
    devueltos = reportes.filter(status="DEVUELTO").count()

    cumplimiento = round(horas_ejecutadas / horas_contratadas * 100, 1) if horas_contratadas else 0
    tasa_aprobacion = round(aprobados_n / total_reportes * 100, 1) if total_reportes else 0
    fichas = ScheduleBlock.objects.filter(period=periodo).values("promotion").distinct().count()

    return {
        "periodo": periodo,
        "instructores": instructores.count(),
        "instructores_contrato": con_contrato,
        "fichas": fichas,
        "horas_contratadas": round(horas_contratadas, 1),
        "horas_programadas": round(programadas, 1),
        "horas_ejecutadas": round(horas_ejecutadas, 1),
        "horas_por_revisar": round(horas_por_revisar, 1),
        "horas_borrador": round(horas_borrador, 1),
        "reportes": total_reportes,
        "reportes_aprobados": aprobados_n,
        "reportes_pendientes": pendientes,
        "reportes_devueltos": devueltos,
        "cumplimiento": cumplimiento,
        "tasa_aprobacion": tasa_aprobacion,
        "por_dia": por_dia,
    }


def _estado_instructor(contrato, reportes):
    """Estado operativo resumido de un instructor en el periodo."""
    if contrato is None:
        return {"code": "SIN CONTRATO", "label": "Sin contrato", "tone": "rose"}
    if reportes.filter(status="DEVUELTO").exists():
        return {"code": "DEVUELTO", "label": "Devuelto", "tone": "rose"}
    if reportes.filter(status="POR REVISAR").exists():
        return {"code": "POR REVISAR", "label": "Por revisar", "tone": "amber"}
    if reportes.filter(status="BORRADOR").exists():
        return {"code": "BORRADOR", "label": "Borrador", "tone": "slate"}
    if reportes.filter(status="APROBADO").exists():
        return {"code": "APROBADO", "label": "Al dia", "tone": "emerald"}
    return {"code": "SIN REPORTE", "label": "Sin reporte", "tone": "slate"}


def ranking_instructores(periodo):
    """Desempeno por instructor en el periodo (cumplimiento, horas y estado)."""
    filas = []
    for instructor in instructores_objetivo():
        contrato = instructor.contracts.order_by("-start_date").first()
        comprometidas = float(contrato.total_hours or 0) if contrato else 0
        programadas = sum(horas_programadas(instructor, periodo).values())
        reportes = MonthlyReport.objects.filter(instructor=instructor, period=periodo)
        ejecutadas = _horas_reporte(reportes.filter(status="APROBADO"))
        fichas = (
            instructor.assignments.filter(is_active=True)
            .values("promotion")
            .distinct()
            .count()
        )
        cumplimiento = round(ejecutadas / comprometidas * 100, 1) if comprometidas else 0
        filas.append(
            {
                "instructor": instructor,
                "contrato": contrato,
                "comprometidas": round(comprometidas, 1),
                "programadas": round(programadas, 1),
                "ejecutadas": round(ejecutadas, 1),
                "fichas": fichas,
                "cumplimiento": cumplimiento,
                "estado": _estado_instructor(contrato, reportes),
            }
        )
    filas.sort(key=lambda f: (f["cumplimiento"], f["ejecutadas"]), reverse=True)
    return filas


def tendencia_periodos(periodo, cantidad=6):
    """Serie historica de los ultimos N periodos (programadas vs reportadas vs aprobadas)."""
    anio, mes = (int(p) for p in periodo.split("-"))
    periodos = []
    a, m = anio, mes
    for _ in range(cantidad):
        periodos.append(f"{a:04d}-{m:02d}")
        m -= 1
        if m == 0:
            m = 12
            a -= 1
    periodos.reverse()

    serie = []
    for p in periodos:
        programadas, _ = horas_programadas_global(p)
        reportadas = _horas_reporte(MonthlyReport.objects.filter(period=p).exclude(status="BORRADOR"))
        aprobadas = _horas_reporte(MonthlyReport.objects.filter(period=p, status="APROBADO"))
        serie.append(
            {
                "periodo": p,
                "etiqueta": _mes_corto(p),
                "programadas": round(programadas, 1),
                "reportadas": round(reportadas, 1),
                "aprobadas": round(aprobadas, 1),
            }
        )
    return serie


def distribucion_estados(periodo):
    """Reparto de reportes y horas por estado (para el grafico de anillo)."""
    data = []
    for code, label in MonthlyReport.ESTADOS:
        qs = MonthlyReport.objects.filter(period=periodo, status=code)
        data.append(
            {
                "code": code,
                "label": label,
                "reportes": qs.count(),
                "horas": round(_horas_reporte(qs), 1),
            }
        )
    return data


def avance_fichas(periodo, limite=None):
    """Avance del plan de trabajo por ficha (horas ejecutadas vs asignadas)."""
    ids = set(ScheduleBlock.objects.filter(period=periodo).values_list("promotion_id", flat=True))
    ids |= set(ReportRow.objects.filter(report__period=periodo).values_list("promotion_id", flat=True))

    filas = []
    for promo in Promotion.objects.filter(pk__in=ids).select_related("program"):
        asignadas = float(
            Assignment.objects.filter(promotion=promo).aggregate(t=Sum("hours"))["t"] or 0
        )
        ejecutadas = float(
            ReportRow.objects.filter(promotion=promo).aggregate(t=Sum("hours"))["t"] or 0
        )
        avance = round(ejecutadas / asignadas * 100, 1) if asignadas else 0
        filas.append(
            {
                "promotion": promo,
                "asignadas": round(asignadas, 1),
                "ejecutadas": round(ejecutadas, 1),
                "avance": min(avance, 100),
                "avance_real": avance,
            }
        )
    filas.sort(key=lambda f: f["avance_real"])
    if limite:
        filas = filas[:limite]
    return filas


def alertas_coordinacion(periodo, maximo=10):
    """Situaciones que requieren decision del coordinador, ordenadas por gravedad."""
    hoy = timezone.localdate()
    alertas = []
    ids = set(ScheduleBlock.objects.filter(period=periodo).values_list("promotion_id", flat=True))

    # Contratos proximos a vencer (proximos 30 dias).
    limite = hoy + timedelta(days=30)
    for contrato in Contract.objects.filter(
        end_date__gte=hoy, end_date__lte=limite
    ).select_related("instructor"):
        alertas.append(
            {
                "nivel": "alto",
                "icono": "calendario",
                "titulo": f"Contrato por vencer: {contrato.instructor.display_name}",
                "detalle": f"Vence el {contrato.end_date:%d/%m/%Y}.",
                "url": f"/horas/instructores/{contrato.instructor_id}/",
            }
        )

    # Reportes devueltos en el periodo.
    for reporte in MonthlyReport.objects.filter(
        period=periodo, status="DEVUELTO"
    ).select_related("instructor"):
        alertas.append(
            {
                "nivel": "alto",
                "icono": "devolucion",
                "titulo": f"Reporte devuelto: {reporte.instructor.display_name}",
                "detalle": (reporte.observations[:120] or "Pendiente de correccion."),
                "url": f"/horas/revision/{reporte.pk}/",
            }
        )

    # Sobreejecucion de resultados de aprendizaje.
    for asignacion in Assignment.objects.filter(promotion_id__in=ids).select_related(
        "promotion", "outcome"
    ):
        cap = float(asignacion.hours or 0)
        if cap <= 0:
            continue
        ejecutadas = float(horas_ejecutadas(asignacion.promotion_id, asignacion.outcome_id))
        if ejecutadas > cap + 0.01:
            alertas.append(
                {
                    "nivel": "alto",
                    "icono": "alerta",
                    "titulo": f"Sobreejecucion en ficha {asignacion.promotion.code}",
                    "detalle": f"RA {asignacion.outcome.code}: {ejecutadas:.1f} h de {cap:.1f} h asignadas.",
                    "url": f"/horas/instructores/",
                }
            )

    # Instructores sin contrato.
    for instructor in instructores_objetivo():
        if not instructor.contracts.exists():
            alertas.append(
                {
                    "nivel": "medio",
                    "icono": "usuario",
                    "titulo": f"Sin contrato: {instructor.display_name}",
                    "detalle": "El instructor no tiene contrato registrado.",
                    "url": f"/horas/instructores/{instructor.pk}/",
                }
            )

    # Fichas con horario pero sin plan de trabajo.
    for promo in Promotion.objects.filter(pk__in=ids):
        if not Assignment.objects.filter(promotion=promo).exists():
            alertas.append(
                {
                    "nivel": "medio",
                    "icono": "ficha",
                    "titulo": f"Ficha sin plan de trabajo: {promo.code}",
                    "detalle": "Tiene horario en el periodo pero no tiene resultados asignados.",
                    "url": f"/horas/horario/?periodo={periodo}",
                }
            )

    orden = {"alto": 0, "medio": 1, "bajo": 2}
    alertas.sort(key=lambda a: orden.get(a["nivel"], 3))
    return alertas[:maximo]
