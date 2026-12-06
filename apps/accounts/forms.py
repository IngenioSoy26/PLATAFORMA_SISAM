"""Formularios del modulo de cuentas."""
from django import forms
from django.contrib.auth.forms import AuthenticationForm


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
            else:
                widget.attrs.setdefault("class", self.input_classes)


class LoginForm(SisamFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_estilos()
