"""Siembra los roles base del sistema (editables luego desde el administrador).

Los roles son configurables: esta migracion solo deja valores por defecto
razonables. El rol AUXILIAR es quien carga las horas en el sistema de la empresa.
"""
from django.db import migrations

ROLES = [
    ("ADMINISTRADOR", "Administrador", "Acceso total al sistema"),
    ("COORDINADOR", "Coordinador", "Gestiona contratos, asignaciones y revisa horas"),
    ("AUXILIAR", "Auxiliar", "Carga las horas en el sistema de la empresa"),
    ("INSTRUCTOR", "Instructor", "Reporta horas de formacion y seguimiento"),
    ("APRENDIZ", "Aprendiz", "Consulta su informacion"),
]


def crear_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, name, description in ROLES:
        Role.objects.update_or_create(
            code=code,
            defaults={"name": name, "description": description, "is_system": True},
        )


def borrar_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Role.objects.filter(code__in=[r[0] for r in ROLES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_initial"),
    ]

    operations = [
        migrations.RunPython(crear_roles, borrar_roles),
    ]
