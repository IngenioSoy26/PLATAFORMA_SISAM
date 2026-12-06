from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("ingresar/", views.SisamLoginView.as_view(), name="login"),
    path("salir/", views.SisamLogoutView.as_view(), name="logout"),
    path("perfil/", views.profile, name="profile"),
    # Gestion de usuarios y roles (Administrador)
    path("usuarios/", views.user_list, name="user_list"),
    path("usuarios/nuevo/", views.user_create, name="user_create"),
    path("usuarios/<int:pk>/editar/", views.user_edit, name="user_edit"),
    path("roles/", views.role_list, name="role_list"),
    path("roles/nuevo/", views.role_create, name="role_create"),
    path("roles/<int:pk>/editar/", views.role_edit, name="role_edit"),
]
