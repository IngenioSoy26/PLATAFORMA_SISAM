"""Procesadores de contexto globales para las plantillas."""
from django.conf import settings


def sisam_context(request):
    from apps.accounts.permissions import (
        es_administrador,
        es_coordinador,
        es_revisor,
    )

    return {
        "sisam_app_name": settings.SISAM_APP_NAME,
        "sisam_app_description": settings.SISAM_APP_DESCRIPTION,
        "puede_revisar": es_revisor(getattr(request, "user", None)),
        "puede_gestionar_usuarios": es_administrador(getattr(request, "user", None)),
        "puede_ver_dashboard": es_coordinador(getattr(request, "user", None)),
    }
