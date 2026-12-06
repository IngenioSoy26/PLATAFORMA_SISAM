"""Formularios del modulo de cuentas."""
from django import forms
from django.contrib.auth.forms import AuthenticationForm

from apps.core import catalogs
from apps.core.models import CatalogItem

from .models import Person, Role, User


class SisamFormMixin:
    """Aplica clases visuales uniformes a los campos del formulario."""

    input_classes = (
        "w-full rounded-lg border border-slate-300 px-3 py-2 text-slate-900 "
        "focus:border-sky-600 focus:outline-none focus:ring-1 focus:ring-sky-600"
    )

    def aplicar_estilos(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput,)):
                widget.attrs.setdefault("class", "h-4 w-4 rounded border-slate-300")
            elif isinstance(widget, forms.CheckboxSelectMultiple):
                continue
            else:
                widget.attrs.setdefault("class", self.input_classes)


class LoginForm(SisamFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_estilos()


class UserForm(SisamFormMixin, forms.ModelForm):
    """Crea o edita un usuario con sus datos personales y sus roles.

    Los datos personales son la fuente unica de verdad (modelo Persona); al
    guardar se crea o actualiza la Persona y se vincula al Usuario.
    """

    identification_type = forms.ModelChoiceField(
        label="Tipo de identificacion",
        queryset=CatalogItem.objects.none(),
        required=False,
    )
    identification_number = forms.CharField(
        label="Numero de identificacion", max_length=30
    )
    first_name = forms.CharField(label="Primer nombre", max_length=80)
    second_name = forms.CharField(label="Segundo nombre", max_length=80, required=False)
    first_lastname = forms.CharField(label="Primer apellido", max_length=80)
    second_lastname = forms.CharField(
        label="Segundo apellido", max_length=80, required=False
    )
    personal_email = forms.EmailField(label="Correo personal", required=False)
    institutional_email = forms.EmailField(
        label="Correo institucional", required=False
    )
    phone = forms.CharField(label="Telefono", max_length=30, required=False)
    mobile = forms.CharField(label="Celular", max_length=30, required=False)
    vinculacion = forms.ModelChoiceField(
        label="Tipo de vinculacion",
        queryset=CatalogItem.objects.none(),
        required=False,
    )
    password1 = forms.CharField(
        label="Contrasena", required=False, widget=forms.PasswordInput
    )
    password2 = forms.CharField(
        label="Confirmar contrasena", required=False, widget=forms.PasswordInput
    )

    class Meta:
        model = User
        fields = ("username", "roles", "is_active")
        labels = {"username": "Usuario", "roles": "Roles", "is_active": "Activo"}
        widgets = {"roles": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["identification_type"].queryset = CatalogItem.objects.filter(
            catalog__code=catalogs.TIPO_IDENTIFICACION, is_active=True
        )
        self.fields["vinculacion"].queryset = CatalogItem.objects.filter(
            catalog__code=catalogs.TIPO_VINCULACION, is_active=True
        )
        self.fields["roles"].queryset = Role.objects.filter(is_active=True).order_by(
            "name"
        )
        self.fields["roles"].required = True

        person = self.instance.person if self.instance.pk else None
        if person:
            self.initial.update(
                {
                    "identification_type": person.identification_type_id,
                    "identification_number": person.identification_number,
                    "first_name": person.first_name,
                    "second_name": person.second_name,
                    "first_lastname": person.first_lastname,
                    "second_lastname": person.second_lastname,
                    "personal_email": person.email,
                    "institutional_email": person.institutional_email,
                    "phone": person.phone,
                    "mobile": person.mobile,
                    "vinculacion": person.vinculacion_id,
                }
            )
        self.aplicar_estilos()

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 or password2:
            if password1 != password2:
                self.add_error("password2", "Las contrasenas no coinciden.")
            elif len(password1) < 8:
                self.add_error("password1", "Usa al menos 8 caracteres.")
        elif not self.instance.pk:
            self.add_error("password1", "La contrasena es obligatoria.")

        numero = cleaned.get("identification_number")
        if numero:
            existentes = Person.objects.filter(identification_number=numero)
            if self.instance.pk and self.instance.person_id:
                existentes = existentes.exclude(pk=self.instance.person_id)
            if existentes.exists():
                self.add_error(
                    "identification_number",
                    "Ya existe una persona con este numero de identificacion.",
                )
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        datos = {
            "identification_type": self.cleaned_data.get("identification_type"),
            "identification_number": self.cleaned_data["identification_number"],
            "first_name": self.cleaned_data["first_name"],
            "second_name": self.cleaned_data.get("second_name", ""),
            "first_lastname": self.cleaned_data["first_lastname"],
            "second_lastname": self.cleaned_data.get("second_lastname", ""),
            "email": self.cleaned_data.get("personal_email", ""),
            "institutional_email": self.cleaned_data.get("institutional_email", ""),
            "phone": self.cleaned_data.get("phone", ""),
            "mobile": self.cleaned_data.get("mobile", ""),
            "vinculacion": self.cleaned_data.get("vinculacion"),
        }
        person = self.instance.person if self.instance.pk and self.instance.person_id else Person()
        for campo, valor in datos.items():
            setattr(person, campo, valor)
        person.save()
        user.person = person
        password = self.cleaned_data.get("password1")
        if password:
            user.set_password(password)
        if commit:
            user.save()
            self.save_m2m()
        return user


class RoleForm(SisamFormMixin, forms.ModelForm):
    """Crea o edita un rol configurable."""

    class Meta:
        model = Role
        fields = ("code", "name", "description", "is_active")
        labels = {
            "code": "Codigo",
            "name": "Nombre",
            "description": "Descripcion",
            "is_active": "Activo",
        }
        help_texts = {
            "code": "Identificador del rol (se usa en las validaciones del sistema).",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_estilos()
