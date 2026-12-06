"""Modelos de cuentas: Persona (fuente unica de verdad), Usuario y Roles."""
from django.contrib.auth.models import AbstractUser
from django.db import models

from apps.core.models import ActivatableModel, CatalogItem, TimeStampedModel


class Role(TimeStampedModel, ActivatableModel):
    """Rol configurable (Administrador, Coordinador, Instructor, Aprendiz...)."""

    code = models.SlugField("codigo", max_length=50, unique=True)
    name = models.CharField("nombre", max_length=80)
    description = models.CharField("descripcion", max_length=255, blank=True)
    is_system = models.BooleanField("rol del sistema", default=False)

    class Meta:
        verbose_name = "rol"
        verbose_name_plural = "roles"
        ordering = ("name",)

    def __str__(self):
        return self.name


class Person(TimeStampedModel):
    """Datos personales. Fuente unica de verdad de la informacion de la persona."""

    identification_type = models.ForeignKey(
        CatalogItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="tipo de identificacion",
        limit_choices_to={"catalog__code": "TIPO_IDENTIFICACION"},
    )
    identification_number = models.CharField(
        "numero de identificacion", max_length=30, unique=True
    )
    first_name = models.CharField("primer nombre", max_length=80)
    second_name = models.CharField("segundo nombre", max_length=80, blank=True)
    first_lastname = models.CharField("primer apellido", max_length=80)
    second_lastname = models.CharField("segundo apellido", max_length=80, blank=True)
    email = models.EmailField("correo personal", blank=True)
    institutional_email = models.EmailField("correo institucional", blank=True)
    phone = models.CharField("telefono", max_length=30, blank=True)
    mobile = models.CharField("celular", max_length=30, blank=True)
    address = models.CharField("direccion", max_length=200, blank=True)
    birth_date = models.DateField("fecha de nacimiento", null=True, blank=True)
    vinculacion = models.ForeignKey(
        CatalogItem,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="tipo de vinculacion",
        limit_choices_to={"catalog__code": "TIPO_VINCULACION"},
    )

    class Meta:
        verbose_name = "persona"
        verbose_name_plural = "personas"
        ordering = ("first_lastname", "first_name")

    def __str__(self):
        return self.full_name

    @property
    def full_name(self):
        parts = [
            self.first_name,
            self.second_name,
            self.first_lastname,
            self.second_lastname,
        ]
        return " ".join(p for p in parts if p).strip()


class User(AbstractUser):
    """Usuario del sistema vinculado a una Persona y a uno o varios Roles."""

    person = models.OneToOneField(
        Person,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="user",
        verbose_name="persona",
    )
    roles = models.ManyToManyField(
        Role, blank=True, related_name="users", verbose_name="roles"
    )
    must_change_password = models.BooleanField(
        "debe cambiar contrasena", default=False
    )

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        if self.person:
            return self.person.full_name
        return self.get_full_name() or self.username

    @property
    def primary_role(self):
        return self.roles.order_by("name").first()

    def has_role(self, code):
        return self.roles.filter(code=code).exists()

    def save(self, *args, **kwargs):
        # Sincroniza los datos personales hacia los campos nativos del usuario.
        if self.person:
            self.first_name = self.person.first_name
            self.last_name = self.person.first_lastname
            if self.person.email and not self.email:
                self.email = self.person.email
        super().save(*args, **kwargs)
