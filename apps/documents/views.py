"""Vistas del modulo de gestion documental."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.catalog.models import EducationalInstitution, Promotion, TrainingProgram

from .forms import DocumentUploadForm
from .models import Document, DocumentSpec
from .services import evaluar_documento, nombre_archivo


def _resumen(documentos):
    return {
        "total": documentos.count(),
        "aprobados": documentos.filter(status="APROBADO").count(),
        "rechazados": documentos.filter(status="RECHAZADO").count(),
        "revision": documentos.filter(status="REVISION").count(),
    }


@login_required
def document_list(request):
    """Listado de documentos cargados con filtros."""
    documentos = Document.objects.select_related(
        "spec", "spec__activity", "spec__activity__phase", "institution",
        "program", "owner",
    )
    spec_id = request.GET.get("documento") or ""
    estado = request.GET.get("estado") or ""
    if spec_id:
        documentos = documentos.filter(spec_id=spec_id)
    if estado:
        documentos = documentos.filter(status=estado)

    contexto = {
        "documentos": documentos,
        "specs": DocumentSpec.objects.filter(is_active=True).select_related(
            "activity", "activity__phase"
        ),
        "spec_id": spec_id,
        "estado": estado,
        "estados": Document.ESTADOS,
        "resumen": _resumen(documentos),
    }
    return render(request, "documents/document_list.html", contexto)


@login_required
def document_upload(request):
    """Carga un documento, calcula su nomenclatura y lo evalua."""
    if request.method == "POST":
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            datos = form.cleaned_data
            spec = datos["spec"]
            secretaria = datos["secretaria"].name if datos["secretaria"] else ""
            nomenclatura = nombre_archivo(
                spec,
                vigencia=datos["vigencia"],
                institution=datos["institution"],
                program=datos["program"],
                grade=datos["grade"],
                secretaria=secretaria,
                promotion=datos.get("promotion"),
            )
            documento = Document.objects.filter(
                spec=spec,
                vigencia=datos["vigencia"],
                institution=datos["institution"],
                program=datos["program"],
                grade=datos["grade"],
                promotion=datos.get("promotion"),
            ).first() or Document(spec=spec)

            archivo = datos["file"]
            documento.owner = request.user
            documento.vigencia = datos["vigencia"]
            documento.secretaria = secretaria
            documento.institution = datos["institution"]
            documento.program = datos["program"]
            documento.grade = datos["grade"]
            documento.promotion = datos.get("promotion")
            documento.file = archivo
            documento.original_name = archivo.name
            documento.size = archivo.size
            documento.mime_type = getattr(archivo, "content_type", "") or ""
            documento.nomenclature = nomenclatura
            documento.status = "PENDIENTE"
            documento.save()
            evaluar_documento(documento)

            if documento.status == "APROBADO":
                messages.success(
                    request,
                    f"Documento aprobado y cargado en la carpeta: {nomenclatura}",
                )
                return redirect("documents:document_detail", pk=documento.pk)
            if documento.status == "RECHAZADO":
                messages.error(
                    request,
                    "El documento NO cumple los requisitos minimos y no se cargo a la "
                    "carpeta. Quedo guardado en el historial con estado Rechazado.",
                )
                return redirect(
                    f"{reverse('documents:document_upload')}?rechazado={documento.pk}"
                )
            messages.warning(
                request,
                "El documento se cargo, pero requiere revision manual.",
            )
            return redirect("documents:document_detail", pk=documento.pk)
        messages.error(request, "Revisa los datos del formulario.")
    else:
        form = DocumentUploadForm()

    rechazado = None
    motivos = []
    if request.GET.get("rechazado"):
        rechazado = Document.objects.filter(pk=request.GET["rechazado"]).first()
        if rechazado:
            motivos = [
                r.get("mensaje")
                for r in (rechazado.evaluation_summary or {}).get("reglas", [])
                if r.get("bloqueante") and not r.get("cumple")
            ]
    return render(
        request,
        "documents/document_upload.html",
        {"form": form, "rechazado": rechazado, "motivos": motivos},
    )


@login_required
def document_detail(request, pk):
    """Detalle del documento con el resultado de la evaluacion."""
    documento = get_object_or_404(
        Document.objects.select_related(
            "spec", "spec__activity", "spec__activity__phase", "institution",
            "program", "owner",
        ),
        pk=pk,
    )
    reglas = (documento.evaluation_summary or {}).get("reglas", [])
    contexto = {
        "documento": documento,
        "bloqueantes": [r for r in reglas if r.get("bloqueante")],
        "advertencias": [r for r in reglas if not r.get("bloqueante")],
    }
    return render(request, "documents/document_detail.html", contexto)


@login_required
@require_POST
def document_revaluate(request, pk):
    """Vuelve a evaluar un documento ya cargado."""
    documento = get_object_or_404(Document, pk=pk)
    evaluar_documento(documento)
    messages.success(request, "Documento reevaluado.")
    return redirect("documents:document_detail", pk=pk)


@login_required
@require_POST
def document_delete(request, pk):
    """Elimina un documento cargado."""
    documento = get_object_or_404(Document, pk=pk)
    documento.delete()
    messages.success(request, "Documento eliminado.")
    return redirect("documents:document_list")


@login_required
def ubicacion_campos(request):
    """Fragmento HTMX con las listas en cascada de la ubicacion.

    Reutiliza el formulario para que las listas (I.E, programa, grado y ficha)
    se recalculen segun lo que el usuario ya selecciono.
    """
    form = DocumentUploadForm(request.GET or None)
    return render(request, "documents/_cascada.html", {"form": form})


@login_required
def nomenclature_preview(request):
    """Fragmento HTMX con la nomenclatura esperada segun los datos elegidos."""
    spec = None
    nomenclatura = ""
    spec_id = request.POST.get("spec") or ""
    if spec_id:
        spec = DocumentSpec.objects.filter(pk=spec_id).select_related(
            "activity", "activity__phase"
        ).first()
    if spec:
        institution = EducationalInstitution.objects.filter(
            pk=request.POST.get("institution") or 0
        ).first()
        program = TrainingProgram.objects.filter(
            pk=request.POST.get("program") or 0
        ).first()
        promotion = Promotion.objects.filter(
            pk=request.POST.get("promotion") or 0
        ).first()
        nomenclatura = nombre_archivo(
            spec,
            vigencia=request.POST.get("vigencia", ""),
            institution=institution,
            program=program,
            grade=request.POST.get("grade", ""),
            promotion=promotion,
        )
    return render(
        request,
        "documents/_nomenclature.html",
        {"nomenclatura": nomenclatura, "spec": spec},
    )
