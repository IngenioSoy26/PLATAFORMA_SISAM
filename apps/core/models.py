"""Modelos base y de configuracion del nucleo de la plataforma."""
from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    """Agrega marcas de creacion y actualizacion a cualquier modelo."""

    created_at = models.DateTimeField("creado el", auto_now_add=True)
    updated_at = models.DateTimeField("actualizado el", auto_now=True)

    class Meta:
        abstract = True


class ActivatableModel(models.Model):
    """Agrega un indicador de activo para elementos configurables."""

    is_active = models.BooleanField("activo", default=True)

    class Meta:
        abstract = True


class SystemSetting(TimeStampedModel):
    """Configuracion global editable (clave/valor) sin tocar codigo."""

    key = models.CharField("clave", max_length=100, unique=True)
    value = models.TextField("valor", blank=True)
    description = models.CharField("descripcion", max_length=255, blank=True)

    class Meta:
        verbose_name = "parametro del sistema"
        verbose_name_plural = "parametros del sistema"
        ordering = ("key",)

    def __str__(self):
        return self.key

    @classmethod
    def get(cls, key, default=None):
        """Devuelve el valor de un parametro o un valor por defecto."""
        return cls.objects.filter(key=key).values_list("value", flat=True).first() or default


class Catalog(TimeStampedModel):
    """Lista configurable (tipos de identificacion, actividades, etc.)."""

    code = models.SlugField("codigo", max_length=60, unique=True)
    name = models.CharField("nombre", max_length=120)
    description = models.CharField("descripcion", max_length=255, blank=True)

    class Meta:
        verbose_name = "catalogo"
        verbose_name_plural = "catalogos"
        ordering = ("name",)

    def __str__(self):
        return self.name


class CatalogItem(TimeStampedModel, ActivatableModel):
    """Elemento perteneciente a un catalogo configurable."""

    catalog = models.ForeignKey(
        Catalog,
        on_delete=models.CASCADE,
        related_name="items",
        verbose_name="catalogo",
    )
    code = models.CharField("codigo", max_length=60)
    name = models.CharField("nombre", max_length=150)
    sort_order = models.PositiveIntegerField("orden", default=0)
    extra = models.JSONField("datos adicionales", default=dict, blank=True)

    class Meta:
        verbose_name = "elemento de catalogo"
        verbose_name_plural = "elementos de catalogo"
        ordering = ("catalog", "sort_order", "name")
        constraints = [
            models.UniqueConstraint(
                fields=["catalog", "code"], name="uniq_catalogitem_por_codigo"
            )
        ]

    def __str__(self):
        return self.name


class Holiday(models.Model):
    """Dia festivo del calendario (configurable; por defecto Colombia).

    Se usa para no programar ni contar clases en dias no habiles.
    """

    date = models.DateField("fecha", unique=True)
    name = models.CharField("nombre", max_length=150)

    class Meta:
        verbose_name = "festivo"
        verbose_name_plural = "festivos"
        ordering = ("date",)

    def __str__(self):
        return f"{self.date:%d/%m/%Y} · {self.name}"


class AuditLog(models.Model):
    """Bitacora de acciones relevantes del sistema."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="usuario",
    )
    action = models.CharField("accion", max_length=100)
    model_name = models.CharField("modelo", max_length=100, blank=True)
    object_id = models.CharField("id del objeto", max_length=64, blank=True)
    object_repr = models.CharField("representacion", max_length=255, blank=True)
    changes = models.JSONField("cambios", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("direccion IP", null=True, blank=True)
    created_at = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        verbose_name = "registro de auditoria"
        verbose_name_plural = "registros de auditoria"
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.action} - {self.object_repr}"
