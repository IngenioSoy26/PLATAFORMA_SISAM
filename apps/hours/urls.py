from django.urls import path

from . import views

app_name = "hours"

urlpatterns = [
    path("panel/", views.dashboard, name="dashboard"),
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
    # Reporte mensual de horas (instructor)
    path("reportes/", views.report_list, name="report_list"),
    path("reportes/abrir/", views.report_open, name="report_open"),
    path("reportes/<int:pk>/", views.report_detail, name="report_detail"),
    path("reportes/<int:pk>/sugerir/", views.report_suggest, name="report_suggest"),
    path(
        "reportes/<int:pk>/formacion/nueva/",
        views.report_row_create,
        name="report_row_create",
    ),
    path(
        "reportes/<int:pk>/formacion/<int:row_pk>/eliminar/",
        views.report_row_delete,
        name="report_row_delete",
    ),
    path(
        "reportes/<int:pk>/seguimiento/guardar/",
        views.followup_save,
        name="followup_save",
    ),
    path(
        "reportes/<int:pk>/novedades/nueva/",
        views.novedad_create,
        name="novedad_create",
    ),
    path(
        "reportes/<int:pk>/novedades/<int:entry_pk>/eliminar/",
        views.novedad_delete,
        name="novedad_delete",
    ),
    path("reportes/<int:pk>/enviar/", views.report_submit, name="report_submit"),
    # Revision y carga de horas (Auxiliar / Coordinador / Administrador)
    path("revision/", views.review_list, name="review_list"),
    path("revision/<int:pk>/", views.review_detail, name="review_detail"),
    path("revision/<int:pk>/aprobar/", views.review_approve, name="review_approve"),
    path("revision/<int:pk>/devolver/", views.review_return, name="review_return"),
]
