"""Control de acceso por roles.

Los roles viven en la base de datos (editables); aqui solo se centralizan los
codigos que habilitan la revision y carga de horas en el sistema de la empresa,
y la gestion de usuarios y roles.
"""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect

ROLES_REVISION = ("AUXILIAR", "COORDINADOR", "ADMINISTRADOR")
ROLES_ADMIN = ("ADMINISTRADOR",)
ROLES_COORDINACION = ("COORDINADOR", "ADMINISTRADOR")


def es_revisor(user):
    """Indica si el usuario puede revisar, aprobar y cargar reportes de horas."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.roles.filter(code__in=ROLES_REVISION).exists()


def es_coordinador(user):
    """Indica si el usuario puede supervisar la operacion (centro de mando)."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.roles.filter(code__in=ROLES_COORDINACION).exists()


def es_administrador(user):
    """Indica si el usuario puede gestionar usuarios y roles."""
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.roles.filter(code__in=ROLES_ADMIN).exists()


def revision_required(view):
    """Restringe la vista a revisores; a los demas los redirige a su inicio."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not es_revisor(request.user):
            messages.error(request, "No tienes permiso para acceder a esta sección.")
            return redirect("core:home")
        return view(request, *args, **kwargs)

    return wrapper


def admin_required(view):
    """Restringe la vista a administradores; a los demas los redirige a su inicio."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not es_administrador(request.user):
            messages.error(request, "No tienes permiso para acceder a esta sección.")
            return redirect("core:home")
        return view(request, *args, **kwargs)

    return wrapper


def coordinador_required(view):
    """Restringe la vista a coordinadores; a los demas los redirige a su inicio."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not es_coordinador(request.user):
            messages.error(request, "No tienes permiso para acceder a esta sección.")
            return redirect("core:home")
        return view(request, *args, **kwargs)

    return wrapper
