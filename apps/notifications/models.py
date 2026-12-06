"""Modelos de notificaciones internas."""
from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Aviso dirigido a un usuario."""

    NIVELES = [
        ("info", "Informacion"),
        ("success", "Exito"),
        ("warning", "Advertencia"),
        ("error", "Error"),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="destinatario",
    )
    title = models.CharField("titulo", max_length=200)
    message = models.TextField("mensaje", blank=True)
    level = models.CharField("nivel", max_length=10, choices=NIVELES, default="info")
    url = models.CharField("enlace", max_length=300, blank=True)
    read_at = models.DateTimeField("leido el", null=True, blank=True)
    created_at = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        verbose_name = "notificacion"
        verbose_name_plural = "notificaciones"
        ordering = ("-created_at",)

    def __str__(self):
        return self.title

    @property
    def is_read(self):
        return self.read_at is not None
