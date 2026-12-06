"""Siembra la configuracion inicial: catalogos, festivos y parametros.

Los catalogos y parametros quedan editables luego desde el administrador; esta
migracion solo deja valores por defecto razonables (nada queda fijo en codigo).
"""
from datetime import date

from django.db import migrations


CATALOGOS = [
    (
        "TIPO_IDENTIFICACION",
        "Tipos de identificacion",
        [
            ("CC", "Cedula de ciudadania"),
            ("CE", "Cedula de extranjeria"),
            ("TI", "Tarjeta de identidad"),
            ("PA", "Pasaporte"),
            ("RC", "Registro civil"),
            ("NIT", "NIT"),
        ],
    ),
    (
        "TIPO_VINCULACION",
        "Tipos de vinculacion",
        [
            ("PLANTA", "Planta"),
            ("CONTRATISTA", "Contratista"),
        ],
    ),
    (
        "TIPO_COMPETENCIA",
        "Tipos de competencia",
        [
            ("TECNICA", "Tecnica"),
            ("TRANSVERSAL", "Transversal"),
        ],
    ),
    (
        "TIPO_NOVEDAD",
        "Tipos de novedad",
        [
            ("PREPARACION", "Preparacion de clases"),
            ("INCAPACIDAD", "Incapacidad"),
            ("FESTIVO", "Festivo"),
            ("LICENCIA", "Licencia"),
            ("PERMISO_ESTUDIO", "Permiso por estudio"),
            ("ACT_CULTURAL", "Actividades culturales"),
        ],
    ),
    (
        "TIPO_PLANILLA",
        "Tipos de planilla",
        [
            ("GF", "GF"),
            ("GC", "GC"),
        ],
    ),
]

PARAMETROS = [
    (
        "SEGUIMIENTO_HORAS_SEMANA",
        "4",
        "Horas de seguimiento sugeridas por ficha a la semana",
    ),
    ("PAIS_CALENDARIO", "CO", "Pais del calendario de festivos"),
]


def crear_datos(apps, schema_editor):
    Catalog = apps.get_model("core", "Catalog")
    CatalogItem = apps.get_model("core", "CatalogItem")
    Holiday = apps.get_model("core", "Holiday")
    SystemSetting = apps.get_model("core", "SystemSetting")

    for code, name, items in CATALOGOS:
        catalog, _ = Catalog.objects.update_or_create(
            code=code, defaults={"name": name}
        )
        for orden, (item_code, item_name) in enumerate(items):
            CatalogItem.objects.update_or_create(
                catalog=catalog,
                code=item_code,
                defaults={"name": item_name, "sort_order": orden},
            )

    for key, value, description in PARAMETROS:
        SystemSetting.objects.update_or_create(
            key=key, defaults={"value": value, "description": description}
        )

    # Festivos de Colombia: anio actual y siguiente.
    from apps.core.holidays import festivos_colombia

    year = date.today().year
    for anio in (year, year + 1):
        for fecha, nombre in festivos_colombia(anio).items():
            Holiday.objects.update_or_create(date=fecha, defaults={"name": nombre})


def borrar_datos(apps, schema_editor):
    Catalog = apps.get_model("core", "Catalog")
    Holiday = apps.get_model("core", "Holiday")
    SystemSetting = apps.get_model("core", "SystemSetting")

    Catalog.objects.filter(code__in=[c[0] for c in CATALOGOS]).delete()
    SystemSetting.objects.filter(key__in=[p[0] for p in PARAMETROS]).delete()
    year = date.today().year
    Holiday.objects.filter(date__year__in=[year, year + 1]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0002_holiday"),
    ]

    operations = [
        migrations.RunPython(crear_datos, borrar_datos),
    ]
