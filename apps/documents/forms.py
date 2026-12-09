"""Formularios del modulo de gestion documental."""
import re

from django import forms
from django.urls import reverse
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
        self._aplicar_cascada()
        self._aplicar_htmx()
        self.aplicar_estilos()

    # --- Opciones en cascada (secretaria -> I.E -> programa -> grado -> ficha) ---

    @staticmethod
    def _grado_base(valor):
        """Grado normalizado (10, 11...) a partir del valor guardado en la ficha."""
        coincidencia = re.match(r"(\d{1,2})", (valor or "").strip())
        return coincidencia.group(1) if coincidencia else (valor or "").strip()

    def _seleccion(self, nombre):
        """Valor elegido para un campo, ya sea en un envio (bound) o en el inicial."""
        origen = self.data if self.is_bound else self.initial
        return str(origen.get(nombre) or "")

    def _aplicar_cascada(self):
        """Limita cada lista segun la seleccion anterior del usuario."""
        secretaria_id = self._seleccion("secretaria")
        institution_id = self._seleccion("institution")
        program_id = self._seleccion("program")
        grade = self._seleccion("grade")

        instituciones = EducationalInstitution.objects.filter(is_active=True)
        if secretaria_id:
            instituciones = instituciones.filter(secretaria_id=secretaria_id)
        instituciones = instituciones.order_by("name")
        self.fields["institution"].queryset = instituciones

        institution = None
        if institution_id:
            institution = instituciones.filter(pk=institution_id).first()

        if institution is not None:
            programas = TrainingProgram.objects.filter(
                is_active=True,
                promotions__institution=institution,
                promotions__is_active=True,
            ).distinct().order_by("name")
        else:
            programas = TrainingProgram.objects.none()
        self.fields["program"].queryset = programas

        program = None
        if program_id:
            program = programas.filter(pk=program_id).first()

        if institution is not None:
            fichas = Promotion.objects.filter(is_active=True, institution=institution)
        else:
            fichas = Promotion.objects.none()
        if program is not None:
            fichas = fichas.filter(program=program)

        grados = sorted(
            {
                self._grado_base(g)
                for g in fichas.values_list("grade", flat=True)
                if self._grado_base(g)
            }
        )
        self.fields["grade"].choices = [("", "---------")] + [
            (g, f"Grado {g}") for g in grados
        ]

        if grade:
            fichas = fichas.filter(grade__startswith=grade)
        self.fields["promotion"].queryset = fichas.select_related("program").order_by(
            "code"
        )
        self.fields["promotion"].label_from_instance = (
            lambda o: f"{o.code} · {o.program.name}"
        )

    def _aplicar_htmx(self):
        """Al cambiar un campo, recarga el bloque de ubicacion por HTMX."""
        atributos = {
            "hx-get": reverse("documents:ubicacion_campos"),
            "hx-target": "#cascada",
            "hx-swap": "innerHTML",
            "hx-trigger": "change",
            "hx-include": "closest form",
        }
        for nombre in ("secretaria", "institution", "program", "grade"):
            self.fields[nombre].widget.attrs.update(atributos)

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
