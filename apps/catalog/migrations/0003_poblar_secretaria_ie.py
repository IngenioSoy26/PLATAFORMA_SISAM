"""Asigna la secretaria de educacion a cada Institucion Educativa segun su ciudad.

La secretaria se usa para los filtros en cascada del formulario de documentos:
al elegir una secretaria solo se ofrecen las I.E de esa secretaria. El catalogo
de secretarias lo siembra documents.0002_seed_estructura, de ahi la dependencia.
"""
from django.db import migrations

# Ciudad de la I.E -> codigo del CatalogItem de la secretaria.
SECRETARIA_POR_CIUDAD = {
    "RIOHACHA": "Sec_Riohacha",
    "MAICAO": "Sec_Maicao",
    "URIBIA": "Sec_Uribia",
}
SECRETARIA_DEPARTAMENTAL = "Sec_Dptal"


def poblar(apps, schema_editor):
    EducationalInstitution = apps.get_model("catalog", "EducationalInstitution")
    CatalogItem = apps.get_model("core", "CatalogItem")

    items = {
        item.code: item
        for item in CatalogItem.objects.filter(catalog__code="SECRETARIA_EDUCACION")
    }
    departamental = items.get(SECRETARIA_DEPARTAMENTAL)

    for ie in EducationalInstitution.objects.all():
        codigo = SECRETARIA_POR_CIUDAD.get((ie.city or "").strip().upper())
        item = items.get(codigo) if codigo else departamental
        item = item or departamental
        if item is not None and ie.secretaria_id != item.pk:
            ie.secretaria = item
            ie.save(update_fields=["secretaria"])


def reverso(apps, schema_editor):
    EducationalInstitution = apps.get_model("catalog", "EducationalInstitution")
    EducationalInstitution.objects.update(secretaria=None)


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0002_educationalinstitution_secretaria"),
        ("documents", "0002_seed_estructura"),
    ]

    operations = [
        migrations.RunPython(poblar, reverso),
    ]
