from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("ingresar/", views.SisamLoginView.as_view(), name="login"),
    path("salir/", views.SisamLogoutView.as_view(), name="logout"),
    path("perfil/", views.profile, name="profile"),
]
