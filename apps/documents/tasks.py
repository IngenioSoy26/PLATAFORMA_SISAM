"""Tarea asincrona de evaluacion automatica de documentos (OCR + reglas).

Flujo: el documento se sube -> se encola esta tarea -> se extrae el texto
(OCR con Tesseract o extraccion de PDF) -> se aplican las reglas configurables
del tipo de documento -> se define el estado final y se registra el resultado.
"""
import io
import logging

from celery import shared_task
from django.core.files.storage import default_storage
from django.utils import timezone

logger = logging.getLogger(__name__)

EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
EXTENSIONES_PDF = {".pdf"}


def _extension(nombre):
    if "." not in nombre:
        return ""
    return "." + nombre.rsplit(".", 1)[-1].lower()


def _extraer_texto(contenido, nombre, requiere_ocr):
    """Devuelve (texto, errores). Intenta OCR solo cuando se requiere."""
    extension = _extension(nombre)
    texto = ""
    errores = []

    if extension in EXTENSIONES_PDF:
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(contenido))
            texto = "\n".join((pagina.extract_text() or "") for pagina in reader.pages)
            num_paginas = len(reader.pages)
        except Exception as exc:  # noqa: BLE001
            errores.append(f"No se pudo leer el PDF: {exc}")
            num_paginas = 0
        if not texto.strip() and requiere_ocr:
            try:
                from pdf2image import convert_from_bytes
                import pytesseract

                imagenes = convert_from_bytes(contenido)
                texto = "\n".join(pytesseract.image_to_string(img, lang="spa") for img in imagenes)
            except Exception as exc:  # noqa: BLE001
                errores.append(f"OCR de PDF no disponible: {exc}")
        return texto, num_paginas, errores

    if extension in EXTENSIONES_IMAGEN and requiere_ocr:
        try:
            from PIL import Image
            import pytesseract

            imagen = Image.open(io.BytesIO(contenido))
            texto = pytesseract.image_to_string(imagen, lang="spa")
        except Exception as exc:  # noqa: BLE001
            errores.append(f"OCR de imagen no disponible: {exc}")

    return texto, 1 if extension in EXTENSIONES_IMAGEN else 0, errores


def _evaluar_reglas(documento, texto, num_paginas):
    """Aplica las reglas configuradas y devuelve (aprobado, detalle)."""
    detalle = []
    aprobado = True
    nombre = (documento.original_name or documento.file.name or "").lower()
    extension = _extension(nombre)
    tamano_mb = (documento.size or 0) / (1024 * 1024)

    for regla in documento.document_type.rules.filter(is_active=True):
        parametro = regla.parameter or {}
        cumple = True
        observacion = ""

        if regla.kind == "extension":
            permitidas = [e.lower().lstrip(".") for e in parametro.get("values", [])]
            if permitidas:
                cumple = extension.lstrip(".") in permitidas
                observacion = f"Extension {extension or 'desconocida'} no permitida"
        elif regla.kind == "max_size":
            maximo = float(parametro.get("value", 0) or 0)
            cumple = tamano_mb <= maximo if maximo else True
            observacion = f"Tamaño {tamano_mb:.2f} MB mayor al maximo {maximo} MB"
        elif regla.kind == "required_keywords":
            faltantes = [p for p in parametro.get("values", []) if p.lower() not in texto.lower()]
            cumple = not faltantes
            observacion = f"Faltan palabras clave: {', '.join(faltantes)}"
        elif regla.kind == "min_pages":
            minimo = int(parametro.get("value", 0) or 0)
            cumple = num_paginas >= minimo
            observacion = f"Paginas {num_paginas} menor al minimo {minimo}"
        elif regla.kind == "min_text_length":
            minimo = int(parametro.get("value", 0) or 0)
            cumple = len(texto.strip()) >= minimo
            observacion = f"Texto detectado {len(texto.strip())} menor al minimo {minimo}"

        detalle.append(
            {
                "regla": regla.get_kind_display(),
                "cumple": cumple,
                "bloqueante": regla.is_blocking,
                "mensaje": regla.message or observacion,
            }
        )
        if not cumple and regla.is_blocking:
            aprobado = False

    return aprobado, detalle


@shared_task(name="documents.evaluar_documento")
def evaluar_documento(documento_id):
    """Evalua un documento y actualiza su estado."""
    from .models import Document, DocumentEvaluation

    try:
        documento = Document.objects.get(pk=documento_id)
    except Document.DoesNotExist:
        logger.warning("Documento %s no existe", documento_id)
        return

    documento.status = "EVALUANDO"
    documento.save(update_fields=["status", "updated_at"])

    contenido = b""
    try:
        with default_storage.open(documento.file.name, "rb") as archivo:
            contenido = archivo.read()
    except Exception as exc:  # noqa: BLE001
        logger.error("No se pudo leer el archivo del documento %s: %s", documento_id, exc)

    texto, num_paginas, errores_ocr = _extraer_texto(
        contenido, documento.original_name or documento.file.name, documento.document_type.requires_ocr
    )
    aprobado, detalle = _evaluar_reglas(documento, texto, num_paginas)

    documento.ocr_text = texto[:20000]
    documento.status = "APROBADO" if aprobado else "RECHAZADO"
    documento.evaluation_summary = {
        "aprobado": aprobado,
        "reglas": detalle,
        "errores_ocr": errores_ocr,
        "evaluado_el": timezone.now().isoformat(),
    }
    documento.save(
        update_fields=["ocr_text", "status", "evaluation_summary", "updated_at"]
    )

    DocumentEvaluation.objects.update_or_create(
        document=documento, defaults={"passed": aprobado, "details": documento.evaluation_summary}
    )
    return documento.status
