from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy

from .forms import LoginForm, RoleForm, UserForm
from .models import Role, User
from .permissions import admin_required


class SisamLoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class SisamLogoutView(auth_views.LogoutView):
    next_page = reverse_lazy("accounts:login")


@login_required
def profile(request):
    return render(request, "accounts/profile.html")


# ---------------------------------------------------------------------------
# Gestion de usuarios y roles (Administrador)
# ---------------------------------------------------------------------------
@login_required
@admin_required
def user_list(request):
    """Listado de usuarios con filtro por texto y por rol."""
    texto = request.GET.get("q", "").strip()
    rol = request.GET.get("rol", "").strip()
    usuarios = (
        User.objects.select_related("person")
        .prefetch_related("roles")
        .order_by("person__first_lastname", "person__first_name", "username")
    )
    if texto:
        usuarios = usuarios.filter(
            Q(username__icontains=texto)
            | Q(person__first_name__icontains=texto)
            | Q(person__first_lastname__icontains=texto)
            | Q(person__identification_number__icontains=texto)
        )
    if rol:
        usuarios = usuarios.filter(roles__code=rol)
    return render(
        request,
        "accounts/user_list.html",
        {
            "usuarios": usuarios,
            "q": texto,
            "rol": rol,
            "roles": Role.objects.filter(is_active=True).order_by("name"),
        },
    )


@login_required
@admin_required
def user_create(request):
    """Crea un usuario nuevo con su persona y sus roles."""
    if request.method == "POST":
        form = UserForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            messages.success(
                request,
                f"Usuario {usuario.username} creado. Puede ingresar con su contrasena.",
            )
            return redirect("accounts:user_list")
    else:
        form = UserForm()
    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "titulo": "Nuevo usuario", "accion": "Crear usuario"},
    )


@login_required
@admin_required
def user_edit(request, pk):
    """Edita los datos personales, los roles y el estado de un usuario."""
    usuario = get_object_or_404(User, pk=pk)
    if request.method == "POST":
        form = UserForm(request.POST, instance=usuario)
        if form.is_valid():
            form.save()
            messages.success(request, f"Usuario {usuario.username} actualizado.")
            return redirect("accounts:user_list")
    else:
        form = UserForm(instance=usuario)
    return render(
        request,
        "accounts/user_form.html",
        {
            "form": form,
            "usuario": usuario,
            "titulo": f"Editar {usuario.display_name}",
            "accion": "Guardar cambios",
        },
    )


@login_required
@admin_required
def role_list(request):
    """Listado de roles configurables del sistema."""
    return render(
        request,
        "accounts/role_list.html",
        {"roles": Role.objects.order_by("name")},
    )


@login_required
@admin_required
def role_create(request):
    """Crea un rol configurable."""
    if request.method == "POST":
        form = RoleForm(request.POST)
        if form.is_valid():
            rol = form.save()
            messages.success(request, f"Rol {rol.name} creado.")
            return redirect("accounts:role_list")
    else:
        form = RoleForm()
    return render(
        request,
        "accounts/role_form.html",
        {"form": form, "titulo": "Nuevo rol", "accion": "Crear rol"},
    )


@login_required
@admin_required
def role_edit(request, pk):
    """Edita un rol configurable."""
    rol = get_object_or_404(Role, pk=pk)
    if request.method == "POST":
        form = RoleForm(request.POST, instance=rol)
        if form.is_valid():
            form.save()
            messages.success(request, f"Rol {rol.name} actualizado.")
            return redirect("accounts:role_list")
    else:
        form = RoleForm(instance=rol)
    return render(
        request,
        "accounts/role_form.html",
        {"form": form, "rol": rol, "titulo": f"Editar {rol.name}", "accion": "Guardar cambios"},
    )
