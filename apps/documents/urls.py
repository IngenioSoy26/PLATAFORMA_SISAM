"""Rutas del modulo de gestion documental."""
from django.urls import path

from . import views

app_name = "documents"

urlpatterns = [
    path("", views.document_list, name="document_list"),
    path("cargar/", views.document_upload, name="document_upload"),
    path("ubicacion/", views.ubicacion_campos, name="ubicacion_campos"),
    path("nomenclatura/", views.nomenclature_preview, name="nomenclature"),
    path("<int:pk>/", views.document_detail, name="document_detail"),
    path("<int:pk>/reevaluar/", views.document_revaluate, name="document_revaluate"),
    path("<int:pk>/eliminar/", views.document_delete, name="document_delete"),
]
