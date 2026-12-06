"""Vistas del modulo de horas (manejo de horas de los instructores)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.catalog.models import Assignment, LearningOutcome, Promotion
from apps.core.models import Holiday

from .forms import AssignmentForm, ContractForm, ScheduleBlockForm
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
    """Usuarios a gestionar como instructores.

    Si existe el rol INSTRUCTOR y hay usuarios con el, se listan solo esos. Si
    los roles aun no estan configurados, se listan todos los usuarios.
    """
    con_rol = User.objects.filter(roles__code="INSTRUCTOR").distinct()
    if con_rol.exists():
        return con_rol.order_by("person__first_lastname", "person__first_name")
    return User.objects.all().order_by("person__first_lastname", "person__first_name")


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
