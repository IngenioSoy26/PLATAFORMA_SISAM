"""Vistas del modulo de horas (manejo de horas de los instructores)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.permissions import coordinador_required, revision_required
from apps.catalog.models import Assignment, LearningOutcome, Promotion
from apps.core.models import Holiday

from .forms import (
    ActivityEntryForm,
    AssignmentForm,
    ContractForm,
    FollowUpRowForm,
    ReportRowForm,
    ScheduleBlockForm,
)
from .models import (
    ActivityEntry,
    FollowUpRow,
    MonthlyReport,
    ReportRow,
    ScheduleBlock,
)
from .services import (
    alertas_coordinacion,
    avance_fichas,
    distribucion_estados,
    factor_seguimiento,
    horas_programadas,
    instructores_objetivo,
    ranking_instructores,
    resumen_periodo,
    sugerir_formacion,
    sugerir_seguimiento,
    tendencia_periodos,
)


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


# ---------------------------------------------------------------------------
# Horario concertado con la I.E
# ---------------------------------------------------------------------------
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
@require_POST
def schedule_delete(request, pk):
    """Elimina un bloque del horario del instructor autenticado."""
    bloque = get_object_or_404(ScheduleBlock, pk=pk, instructor=request.user)
    periodo = bloque.period
    bloque.delete()
    messages.success(request, "Bloque de horario eliminado.")
    return redirect(f"{reverse('hours:schedule')}?periodo={periodo}")


# ---------------------------------------------------------------------------
# Contrato y asignaciones (Coordinador)
# ---------------------------------------------------------------------------
def _instructores():
    """Usuarios a gestionar como instructores (ver services.instructores_objetivo)."""
    return instructores_objetivo()


def _contexto_detalle(instructor, contrato_form=None, asignacion_form=None):
    contrato = instructor.contracts.order_by("-start_date").first()
    asignaciones = (
        instructor.assignments.select_related(
            "promotion", "promotion__program", "outcome", "outcome__competency"
        ).order_by("promotion__code", "sort_order", "outcome__code")
    )
    return {
        "instructor": instructor,
        "contrato": contrato,
        "contrato_form": contrato_form or ContractForm(instance=contrato),
        "asignacion_form": asignacion_form or AssignmentForm(),
        "asignaciones": asignaciones,
        "total_fichas": asignaciones.values("promotion").distinct().count(),
        "total_horas": asignaciones.aggregate(t=Sum("hours"))["t"] or 0,
    }


@login_required
def contract_list(request):
    """Listado de instructores con el resumen de su contrato y fichas."""
    busqueda = request.GET.get("q", "").strip()
    instructores = _instructores()
    if busqueda:
        instructores = instructores.filter(
            Q(person__first_name__icontains=busqueda)
            | Q(person__first_lastname__icontains=busqueda)
            | Q(username__icontains=busqueda)
        )

    filas = []
    for instructor in instructores:
        asignaciones = instructor.assignments.all()
        filas.append(
            {
                "instructor": instructor,
                "contrato": instructor.contracts.order_by("-start_date").first(),
                "fichas": asignaciones.values("promotion").distinct().count(),
                "asignaciones": asignaciones.count(),
                "horas": asignaciones.aggregate(t=Sum("hours"))["t"] or 0,
            }
        )
    return render(
        request,
        "hours/contract_list.html",
        {"filas": filas, "busqueda": busqueda},
    )


@login_required
def contract_detail(request, user_id):
    """Detalle del instructor: contrato y asignaciones del plan de trabajo."""
    instructor = get_object_or_404(_instructores(), pk=user_id)
    return render(
        request, "hours/contract_detail.html", _contexto_detalle(instructor)
    )


@login_required
@require_POST
def contract_save(request, user_id):
    """Crea o actualiza el contrato mas reciente del instructor."""
    instructor = get_object_or_404(_instructores(), pk=user_id)
    contrato = instructor.contracts.order_by("-start_date").first()
    form = ContractForm(request.POST, instance=contrato)
    if form.is_valid():
        contrato = form.save(commit=False)
        contrato.instructor = instructor
        contrato.save()
        messages.success(request, "Contrato guardado.")
        return redirect("hours:contract_detail", user_id=instructor.pk)
    messages.error(request, "Revisa los datos del contrato.")
    return render(
        request,
        "hours/contract_detail.html",
        _contexto_detalle(instructor, contrato_form=form),
    )


@login_required
@require_POST
def assignment_create(request, user_id):
    """Asigna un resultado de aprendizaje de una ficha al instructor."""
    instructor = get_object_or_404(_instructores(), pk=user_id)
    form = AssignmentForm(request.POST)
    if form.is_valid():
        asignacion = form.save(commit=False)
        asignacion.instructor = instructor
        asignacion.save()
        messages.success(request, "Asignacion registrada.")
        return redirect("hours:contract_detail", user_id=instructor.pk)
    messages.error(request, "Revisa los datos de la asignacion.")
    return render(
        request,
        "hours/contract_detail.html",
        _contexto_detalle(instructor, asignacion_form=form),
    )


@login_required
@require_POST
def assignment_delete(request, pk):
    """Elimina una asignacion del plan de trabajo."""
    asignacion = get_object_or_404(Assignment, pk=pk)
    user_id = asignacion.instructor_id
    asignacion.delete()
    messages.success(request, "Asignacion eliminada.")
    return redirect("hours:contract_detail", user_id=user_id)


@login_required
def assignment_outcomes(request):
    """Opciones de resultados de aprendizaje del programa de una ficha (HTMX)."""
    promotion_id = request.GET.get("promotion")
    outcomes = LearningOutcome.objects.none()
    if promotion_id:
        promotion = Promotion.objects.filter(pk=promotion_id).first()
        if promotion:
            outcomes = (
                LearningOutcome.objects.filter(competency__program=promotion.program)
                .select_related("competency")
                .order_by("competency__sort_order", "sort_order", "code")
            )
    return render(
        request,
        "hours/partials/outcome_options.html",
        {"outcomes": outcomes},
    )


# ---------------------------------------------------------------------------
# Reporte mensual de horas (instructor)
# ---------------------------------------------------------------------------
def _reporte_editable(reporte):
    """El reporte solo se edita mientras esta en borrador o devuelto."""
    return reporte.status in ("BORRADOR", "DEVUELTO")


def _contexto_reporte(reporte, formacion_form=None, novedad_form=None):
    instructor = reporte.instructor
    periodo = reporte.period
    filas = reporte.rows.select_related(
        "promotion", "promotion__program", "outcome", "outcome__competency"
    ).order_by("promotion__code", "outcome__competency__sort_order", "outcome__sort_order")
    seguimientos = {f.promotion_id: f for f in reporte.followups.select_related("promotion")}
    novedades = reporte.activities.select_related("activity_type").order_by("date")

    programadas = horas_programadas(instructor, periodo)
    sugeridos = sugerir_seguimiento(instructor, periodo)
    promociones = {
        p.pk: p for p in Promotion.objects.filter(pk__in=programadas.keys())
    }
    fichas_seguimiento = []
    for promotion_id, horas in programadas.items():
        promocion = promociones.get(promotion_id)
        if promocion is None:
            continue
        fila = seguimientos.get(promotion_id)
        fichas_seguimiento.append(
            {
                "promotion": promocion,
                "programadas": round(horas, 2),
                "sugeridas": sugeridos.get(promotion_id, 0),
                "horas": fila.hours if fila else "",
                "note": fila.note if fila else "",
            }
        )

    contrato = reporte.contract or instructor.contracts.order_by("-start_date").first()
    return {
        "reporte": reporte,
        "instructor": instructor,
        "periodo": periodo,
        "filas": filas,
        "fichas_seguimiento": fichas_seguimiento,
        "novedades": novedades,
        "formacion_form": formacion_form
        or ReportRowForm(instructor=instructor, report=reporte),
        "novedad_form": novedad_form or ActivityEntryForm(),
        "contrato": contrato,
        "seguimiento_factor": factor_seguimiento(),
        "editable": _reporte_editable(reporte),
        "total_formacion": reporte.training_hours,
        "total_seguimiento": reporte.followup_hours,
        "total_novedades": reporte.activity_hours,
        "total_horas": reporte.total_hours,
    }


@login_required
def report_list(request):
    """Reportes mensuales del instructor autenticado."""
    periodo = _periodo_valido(request.GET.get("periodo"))
    reportes = (
        MonthlyReport.objects.filter(instructor=request.user)
        .select_related("contract")
        .order_by("-period")
    )
    return render(
        request,
        "hours/report_list.html",
        {
            "reportes": reportes,
            "periodo": periodo,
            "actual": reportes.filter(period=periodo).first(),
        },
    )


@login_required
def report_detail(request, pk):
    """Detalle del reporte: formacion, seguimiento y novedades."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    return render(request, "hours/report_detail.html", _contexto_reporte(reporte))


@login_required
@require_POST
def report_open(request):
    """Abre (o crea) el reporte del instructor para un periodo."""
    periodo = _periodo_valido(request.POST.get("periodo"))
    contrato = request.user.contracts.order_by("-start_date").first()
    reporte, creado = MonthlyReport.objects.get_or_create(
        instructor=request.user, period=periodo, defaults={"contract": contrato}
    )
    if creado:
        messages.success(request, f"Reporte de {periodo} creado.")
    return redirect("hours:report_detail", pk=reporte.pk)


@login_required
@require_POST
def report_suggest(request, pk):
    """Pre-llena la formacion desde el horario concertado, sin sobre-ejecutar."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    if not _reporte_editable(reporte):
        messages.error(request, "Este reporte ya no se puede editar.")
        return redirect("hours:report_detail", pk=reporte.pk)
    creadas = 0
    for sugerencia in sugerir_formacion(
        request.user, reporte.period, exclude_report=reporte
    ):
        _, creado = ReportRow.objects.update_or_create(
            report=reporte,
            promotion=sugerencia["promotion"],
            outcome=sugerencia["outcome"],
            defaults={"hours": sugerencia["hours"]},
        )
        if creado:
            creadas += 1
    if creadas:
        messages.success(request, f"Formacion sugerida desde el horario ({creadas} lineas).")
    else:
        messages.info(request, "No hay horas de horario por distribuir en este periodo.")
    return redirect("hours:report_detail", pk=reporte.pk)


@login_required
@require_POST
def report_row_create(request, pk):
    """Agrega (o actualiza) una linea de formacion del reporte."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    if not _reporte_editable(reporte):
        messages.error(request, "Este reporte ya no se puede editar.")
        return redirect("hours:report_detail", pk=reporte.pk)
    form = ReportRowForm(request.POST, instructor=request.user, report=reporte)
    if form.is_valid():
        fila = form.save(commit=False)
        fila.report = reporte
        existente = ReportRow.objects.filter(
            report=reporte, promotion=fila.promotion, outcome=fila.outcome
        ).first()
        if existente:
            existente.hours = fila.hours
            existente.note = fila.note
            existente.save()
        else:
            fila.save()
        messages.success(request, "Linea de formacion guardada.")
        return redirect("hours:report_detail", pk=reporte.pk)
    messages.error(request, "Revisa los datos de la linea de formacion.")
    return render(
        request,
        "hours/report_detail.html",
        _contexto_reporte(reporte, formacion_form=form),
    )


@login_required
@require_POST
def report_row_delete(request, pk, row_pk):
    """Elimina una linea de formacion del reporte."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    if not _reporte_editable(reporte):
        messages.error(request, "Este reporte ya no se puede editar.")
        return redirect("hours:report_detail", pk=reporte.pk)
    ReportRow.objects.filter(pk=row_pk, report=reporte).delete()
    messages.success(request, "Linea de formacion eliminada.")
    return redirect("hours:report_detail", pk=reporte.pk)


@login_required
@require_POST
def followup_save(request, pk):
    """Guarda las horas de seguimiento de una ficha."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    if not _reporte_editable(reporte):
        messages.error(request, "Este reporte ya no se puede editar.")
        return redirect("hours:report_detail", pk=reporte.pk)
    form = FollowUpRowForm(request.POST)
    if form.is_valid():
        FollowUpRow.objects.update_or_create(
            report=reporte,
            promotion=form.cleaned_data["promotion"],
            defaults={
                "hours": form.cleaned_data["hours"],
                "note": form.cleaned_data["note"],
            },
        )
        messages.success(request, "Seguimiento guardado.")
    else:
        messages.error(request, "Revisa las horas de seguimiento.")
    return redirect("hours:report_detail", pk=reporte.pk)


@login_required
@require_POST
def novedad_create(request, pk):
    """Registra una novedad u otra actividad del mes."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    if not _reporte_editable(reporte):
        messages.error(request, "Este reporte ya no se puede editar.")
        return redirect("hours:report_detail", pk=reporte.pk)
    form = ActivityEntryForm(request.POST)
    if form.is_valid():
        novedad = form.save(commit=False)
        novedad.report = reporte
        novedad.save()
        messages.success(request, "Novedad registrada.")
        return redirect("hours:report_detail", pk=reporte.pk)
    messages.error(request, "Revisa los datos de la novedad.")
    return render(
        request,
        "hours/report_detail.html",
        _contexto_reporte(reporte, novedad_form=form),
    )


@login_required
@require_POST
def novedad_delete(request, pk, entry_pk):
    """Elimina una novedad del reporte."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    if not _reporte_editable(reporte):
        messages.error(request, "Este reporte ya no se puede editar.")
        return redirect("hours:report_detail", pk=reporte.pk)
    ActivityEntry.objects.filter(pk=entry_pk, report=reporte).delete()
    messages.success(request, "Novedad eliminada.")
    return redirect("hours:report_detail", pk=reporte.pk)


@login_required
@require_POST
def report_submit(request, pk):
    """Envia el reporte a revision del coordinador."""
    reporte = get_object_or_404(MonthlyReport, pk=pk, instructor=request.user)
    if not _reporte_editable(reporte):
        messages.error(request, "Este reporte ya fue enviado.")
        return redirect("hours:report_detail", pk=reporte.pk)
    if reporte.total_hours <= 0:
        messages.error(request, "El reporte no tiene horas registradas.")
        return redirect("hours:report_detail", pk=reporte.pk)
    reporte.status = "POR REVISAR"
    reporte.submitted_at = timezone.localdate()
    reporte.save(update_fields=["status", "submitted_at", "updated_at"])
    messages.success(request, "Reporte enviado a revision.")
    return redirect("hours:report_detail", pk=reporte.pk)


# ---------------------------------------------------------------------------
# Revision y carga de horas (Auxiliar / Coordinador / Administrador)
# ---------------------------------------------------------------------------
@login_required
@revision_required
def review_list(request):
    """Reportes por revisar y cargar en el sistema de la empresa."""
    estado = request.GET.get("estado", "POR REVISAR")
    reportes = MonthlyReport.objects.select_related("instructor", "contract")
    if estado:
        reportes = reportes.filter(status=estado)
    reportes = reportes.order_by("-period", "instructor__person__first_lastname")
    return render(
        request,
        "hours/review_list.html",
        {"reportes": reportes, "estado": estado, "estados": MonthlyReport.ESTADOS},
    )


@login_required
@revision_required
def review_detail(request, pk):
    """Detalle de un reporte para revisar, aprobar (cargar) o devolver."""
    reporte = get_object_or_404(MonthlyReport, pk=pk)
    return render(request, "hours/review_detail.html", _contexto_reporte(reporte))


@login_required
@revision_required
@require_POST
def review_approve(request, pk):
    """Aprueba el reporte: queda cargado en el sistema de la empresa."""
    reporte = get_object_or_404(MonthlyReport, pk=pk)
    if reporte.status != "POR REVISAR":
        messages.error(request, "Solo se pueden aprobar reportes por revisar.")
        return redirect("hours:review_detail", pk=reporte.pk)
    reporte.status = "APROBADO"
    reporte.reviewed_at = timezone.now()
    reporte.reviewed_by = request.user
    reporte.observations = request.POST.get("observations", "").strip()
    reporte.save(
        update_fields=["status", "reviewed_at", "reviewed_by", "observations", "updated_at"]
    )
    messages.success(request, "Reporte aprobado y cargado en el sistema.")
    return redirect("hours:review_detail", pk=reporte.pk)


@login_required
@revision_required
@require_POST
def review_return(request, pk):
    """Devuelve el reporte al instructor con observaciones."""
    reporte = get_object_or_404(MonthlyReport, pk=pk)
    if reporte.status != "POR REVISAR":
        messages.error(request, "Solo se pueden devolver reportes por revisar.")
        return redirect("hours:review_detail", pk=reporte.pk)
    observaciones = request.POST.get("observations", "").strip()
    if not observaciones:
        messages.error(request, "Indica el motivo de la devolucion.")
        return redirect("hours:review_detail", pk=reporte.pk)
    reporte.status = "DEVUELTO"
    reporte.reviewed_at = timezone.now()
    reporte.reviewed_by = request.user
    reporte.observations = observaciones
    reporte.save(
        update_fields=["status", "reviewed_at", "reviewed_by", "observations", "updated_at"]
    )
    messages.success(request, "Reporte devuelto al instructor.")
    return redirect("hours:review_detail", pk=reporte.pk)


# ---------------------------------------------------------------------------
# Centro de mando (Dashboard del Coordinador)
# ---------------------------------------------------------------------------
@login_required
@coordinador_required
def dashboard(request):
    """Centro de mando: indicadores, analitica y alertas de la operacion."""
    periodo = _periodo_valido(request.GET.get("periodo"))

    resumen = resumen_periodo(periodo)
    ranking = ranking_instructores(periodo)
    tendencia = tendencia_periodos(periodo, cantidad=6)
    estados = distribucion_estados(periodo)
    fichas = avance_fichas(periodo, limite=8)
    alertas = alertas_coordinacion(periodo)

    # Reparto de horas programadas por dia de la semana (lunes a sabado).
    por_dia = resumen["por_dia"]
    carga_dias = [
        {"dia": etiqueta, "horas": por_dia.get(codigo, 0)}
        for codigo, etiqueta in ScheduleBlock.DIAS
    ]

    # Indicador circular (gauge) del cumplimiento global del periodo.
    circunferencia = round(2 * 3.14159265 * 52, 2)
    cumplimiento = min(resumen["cumplimiento"], 100)
    gauge_offset = round(circunferencia * (1 - cumplimiento / 100), 1)

    # Datos planos serializables para los graficos (Chart.js).
    ranking_chart = [
        {
            "name": f["instructor"].display_name,
            "cumplimiento": f["cumplimiento"],
            "ejecutadas": f["ejecutadas"],
            "comprometidas": f["comprometidas"],
        }
        for f in ranking[:5]
    ]
    estados_chart = [
        {"code": e["code"], "label": e["label"], "reportes": e["reportes"], "horas": e["horas"]}
        for e in estados
    ]
    carga_chart = [{"dia": d["dia"], "horas": d["horas"]} for d in carga_dias]
    fichas_chart = [
        {
            "code": f["promotion"].code,
            "program": f["promotion"].program.name,
            "avance": f["avance"],
            "ejecutadas": f["ejecutadas"],
            "asignadas": f["asignadas"],
        }
        for f in fichas
    ]

    contexto = {
        "periodo": periodo,
        "resumen": resumen,
        "ranking": ranking,
        "ranking_top": ranking[:5],
        "tendencia": tendencia,
        "estados": estados,
        "fichas": fichas,
        "alertas": alertas,
        "carga_dias": carga_dias,
        "gauge_circunferencia": circunferencia,
        "gauge_offset": gauge_offset,
        "ranking_chart": ranking_chart,
        "estados_chart": estados_chart,
        "fichas_chart": fichas_chart,
        "carga_chart": carga_chart,
        "tendencia_chart": tendencia,
    }
    return render(request, "hours/dashboard.html", contexto)
