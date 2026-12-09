# Ajusta la nomenclatura al formato V{AA}-{FASE}-{ACTIVIDAD}-{CODIGO}-{GRADO}-FIC-{FICHA}
# y registra el modelo del Acta de compromiso con la I.E como plantilla descargable.

from django.conf import settings
from django.core.files import File
from django.core.files.storage import default_storage
from django.db import migrations, models

PATRON = "V{AA}-{FASE}-{ACTIVIDAD}-{CODIGO}-{GRADO}-FIC-{FICHA}"
CODIGO_ACTA = "CIE"
PLANTILLA = "plantillas/Acta_de_compromiso_IE.doc"
FUENTE = "Docs/Acta de Compromiso con la IE.doc"


def aplicar_cambios(apps, schema_editor):
    DocumentSpec = apps.get_model("documents", "DocumentSpec")

    DocumentSpec.objects.all().update(nomenclature=PATRON)

    acta = DocumentSpec.objects.filter(code="F0_IE_Acta_de_compromiso_IE").first()
    if acta is None:
        return
    acta.document_code = CODIGO_ACTA

    ruta = settings.BASE_DIR / FUENTE
    if ruta.exists():
        if not default_storage.exists(PLANTILLA):
            with open(ruta, "rb") as archivo:
                default_storage.save(PLANTILLA, File(archivo))
        acta.template_file = PLANTILLA

    acta.save(update_fields=["document_code", "template_file"])


class Migration(migrations.Migration):

    dependencies = [
        ("documents", "0002_seed_estructura"),
    ]

    operations = [
        migrations.AddField(
            model_name="documentspec",
            name="document_code",
            field=models.CharField(
                blank=True,
                help_text="Sigla corta del documento para la nomenclatura (ej. CIE).",
                max_length=12,
                verbose_name="codigo del documento",
            ),
        ),
        migrations.AlterField(
            model_name="documentspec",
            name="nomenclature",
            field=models.CharField(
                default="V{AA}-{FASE}-{ACTIVIDAD}-{CODIGO}-{GRADO}-FIC-{FICHA}",
                help_text=(
                    "Tokens: {VIGENCIA} {AA} {FASE} {ACTIVIDAD} {CODIGO} {GRADO} "
                    "{FICHA} {IE} {PROGRAMA} {SECRETARIA} {CONSECUTIVO}"
                ),
                max_length=255,
                verbose_name="patron de nomenclatura",
            ),
        ),
        migrations.RunPython(aplicar_cambios, migrations.RunPython.noop),
    ]
