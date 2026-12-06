"""Procesadores de contexto globales para las plantillas."""
from django.conf import settings


def sisam_context(request):
    return {
        "sisam_app_name": settings.SISAM_APP_NAME,
        "sisam_app_description": settings.SISAM_APP_DESCRIPTION,
    }
