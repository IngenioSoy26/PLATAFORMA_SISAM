"""Tarea asincrona de evaluacion automatica de documentos.

Delega toda la logica en apps.documents.services para que la vista y la tarea
apliquen exactamente las mismas reglas sobre cada documento.
"""
import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="documents.evaluar_documento")
def evaluar_documento(documento_id):
    """Evalua un documento y actualiza su estado."""
    from .models import Document
    from .services import evaluar_documento as evaluar

    documento = Document.objects.filter(pk=documento_id).first()
    if documento is None:
        logger.warning("Documento %s no existe", documento_id)
        return None
    evaluar(documento)
    return documento.status
