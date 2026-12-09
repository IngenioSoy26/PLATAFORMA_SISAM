"""Formularios del modulo de gestion documental."""
from django import forms
from django.utils import timezone

from apps.accounts.forms import SisamFormMixin
from apps.catalog.models import EducationalInstitution, Promotion, TrainingProgram
from apps.core import catalogs
from apps.core.models import CatalogItem

from .models import DocumentSpec
from .services import nombre_archivo

MAX_MB = 15


def anios_disponibles():
    actual = timezone.localdate().year
    return [(str(a), str(a)) for a in range(actual, actual + 3)]


class DocumentUploadForm(SisamFormMixin, forms.Form):
    """Carga de un documento para una ubicacion (carpeta) concreta."""

    spec = forms.ModelChoiceField(
        label="Documento estandarizado",
        queryset=DocumentSpec.objects.none(),
        help_text="Documento esperado para la actividad (carpeta).",
    )
    vigencia = forms.ChoiceField(label="Vigencia", choices=[])
    secretaria = forms.ModelChoiceField(
        label="Secretaria de educacion",
        queryset=CatalogItem.objects.none(),
        required=False,
    )
    institution = forms.ModelChoiceField(
        label="Institucion educativa (I.E)",
        queryset=EducationalInstitution.objects.none(),
    )
    program = forms.ModelChoiceField(
        label="Programa de formacion",
        queryset=TrainingProgram.objects.none(),
    )
    grade = forms.ChoiceField(
        label="Grado",
        choices=[("10", "Grado 10"), ("11", "Grado 11")],
    )
    promotion = forms.ModelChoiceField(
        label="Ficha",
        queryset=Promotion.objects.none(),
        required=False,
        help_text="Opcional. Si el documento se asocia a una ficha, el nombre incluye FIC-<numero>.",
    )
    file = forms.FileField(label="Archivo (PDF)")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["spec"].queryset = (
            DocumentSpec.objects.filter(is_active=True)
            .select_related("activity", "activity__phase")
            .order_by("activity__phase__sort_order", "activity__sort_order")
        )
        self.fields["spec"].label_from_instance = (
            lambda o: f"{o.activity.phase.code} / {o.activity.name} · {o.name}"
        )
        self.fields["vigencia"].choices = anios_disponibles()
        self.fields["secretaria"].queryset = CatalogItem.objects.filter(
            catalog__code=catalogs.SECRETARIA_EDUCACION, is_active=True
        ).order_by("sort_order", "name")
        self.fields["institution"].queryset = (
            EducationalInstitution.objects.filter(is_active=True).order_by("name")
        )
        self.fields["program"].queryset = (
            TrainingProgram.objects.filter(is_active=True).order_by("name")
        )
        self.fields["promotion"].queryset = (
            Promotion.objects.filter(is_active=True)
            .select_related("program")
            .order_by("code")
        )
        self.fields["promotion"].label_from_instance = (
            lambda o: f"{o.code} · {o.program.name}"
        )
        self.aplicar_estilos()

    def clean_file(self):
        archivo = self.cleaned_data["file"]
        if not archivo.name.lower().endswith(".pdf"):
            raise forms.ValidationError("Solo se permiten archivos PDF.")
        if archivo.size > MAX_MB * 1024 * 1024:
            raise forms.ValidationError(f"El archivo no debe superar {MAX_MB} MB.")
        return archivo

    def nomenclatura(self):
        """Nomenclatura esperada; cadena vacia si aun faltan datos."""
        datos = getattr(self, "cleaned_data", None)
        if not datos:
            return ""
        try:
            return nombre_archivo(
                datos["spec"],
                vigencia=datos.get("vigencia", ""),
                institution=datos.get("institution"),
                program=datos.get("program"),
                grade=datos.get("grade", ""),
                secretaria=(datos["secretaria"].name if datos.get("secretaria") else ""),
                promotion=datos.get("promotion"),
            )
        except (KeyError, TypeError):
            return ""
