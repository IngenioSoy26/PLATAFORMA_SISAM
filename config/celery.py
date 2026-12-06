"""Configuracion de Celery para tareas asincronas (evaluacion de documentos)."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("sisam")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
