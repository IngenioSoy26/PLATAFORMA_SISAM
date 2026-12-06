from django.urls import path

from . import views

app_name = "hours"

urlpatterns = [
    path("horario/", views.schedule, name="schedule"),
    path("horario/<int:pk>/eliminar/", views.schedule_delete, name="schedule_delete"),
]
