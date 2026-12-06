from django.urls import path

from . import views

app_name = "hours"

urlpatterns = [
    path("horario/", views.schedule, name="schedule"),
    path("horario/<int:pk>/eliminar/", views.schedule_delete, name="schedule_delete"),
    path("instructores/", views.contract_list, name="contract_list"),
    path("instructores/resultados/", views.assignment_outcomes, name="assignment_outcomes"),
    path("instructores/<int:user_id>/", views.contract_detail, name="contract_detail"),
    path("instructores/<int:user_id>/contrato/", views.contract_save, name="contract_save"),
    path(
        "instructores/<int:user_id>/asignaciones/nueva/",
        views.assignment_create,
        name="assignment_create",
    ),
    path(
        "instructores/asignaciones/<int:pk>/eliminar/",
        views.assignment_delete,
        name="assignment_delete",
    ),
]
