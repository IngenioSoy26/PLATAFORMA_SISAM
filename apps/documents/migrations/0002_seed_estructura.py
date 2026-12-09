"""Semilla de la estructura documental (fases, actividades, documentos y reglas).

Refleja el arbol de carpetas oficial usado en la vigencia (por ejemplo
crear_estructura_2027): Fase -> Actividad. Cada actividad tiene un documento
estandarizado con su nomenclatura y sus reglas de validacion.
"""
from django.db import migrations

SECRETARIAS = [
    ("Sec_Riohacha", "SECRETARIA DE EDUCACION MUNICIPAL DE RIOHACHA"),
    ("Sec_Maicao", "SECRETARIA DE EDUCACION MUNICIPAL DE MAICAO"),
    ("Sec_Uribia", "SECRETARIA DE EDUCACION MUNICIPAL DE URIBIA"),
    ("Sec_Dptal", "SECRETARIA DE EDUCACION DEPARTAMENTAL DE LA GUAJIRA"),
]

# (codigo, abreviatura, nombre, grados, [(actividad, abrev, grados), ...])
FASES = [
    ("F0_IE", "F0", "Institucion Educativa", "", [
        ("Acta_de_compromiso_IE", "ACTA", ""),
        ("Programa_de_Formacion", "PROG", ""),
    ]),
    ("F1_Sensibilizacion", "F1", "Sensibilizacion", "10", [
        ("Proyecto_de_Viabilidad", "VIA", ""),
        ("Acta_del_Consejo_Academico_y_Directivo", "CONSEJO", ""),
        ("Carta_de_Presentacion_del_Proyecto_a_Secretaria", "CARTA", ""),
        ("Resolucion_Funcionamiento", "RESOL", ""),
        ("Presentacion_Proyectos", "PRES", ""),
    ]),
    ("F2_Evaluacion_Proyectos", "F2", "Evaluacion de proyectos", "10", [
        ("Aprobacion_SENA", "APROB", ""),
        ("Autodiagnostico_GFPI-F-033", "AUTOD", ""),
        ("Acta_Verificacion_Ambientes", "VERIF", ""),
        ("Lista_Chequeo", "CHEQ", ""),
    ]),
    ("F3_Alistamiento", "F3", "Alistamiento", "", [
        ("Plan_Operativo_LE", "POLE", "10"),
        ("Sensibilizacion_Grado_9", "SENS", "10"),
        ("Articulacion_Curricular", "ARTC", "10"),
        ("Proyecto_Formativo", "PROYF", "10"),
        ("Planeacion_Pedagogica", "PLANE", "10"),
        ("Guia_Aprendizaje", "GUIA", "10"),
        ("Transferencia_Tecnico_Pedagog", "TRANSF", "10"),
        ("Proyecto_Productivo", "PRODP", ""),
    ]),
    ("F4_Convenio", "F4", "Convenio", "10", [
        ("Convenio", "CONV", ""),
        ("Plan_Operativo", "PO", ""),
    ]),
    ("F5_Ingreso", "F5", "Ingreso", "10", [
        ("Carta_Solicitud_Matricula", "CARTA", ""),
        ("Listado_Matriculados_SOFIAPLUS", "LIST", ""),
    ]),
    ("F6_Ejecucion_Formacion", "F6", "Ejecucion de la formacion", "", [
        ("Proyecto_Formativo", "PROYF", ""),
        ("Planeacion_Pedagogica", "PLANE", ""),
        ("Juicios_Evaluativos", "JUICE", ""),
        ("Portafolio_Evidencias_Apre_Instr", "PORTA", ""),
    ]),
    ("F7_Seguimiento", "F7", "Seguimiento", "", [
        ("Comite_Evaluacion_Seguimiento", "COMITE", ""),
        ("Actas_Seguimiento", "ACTSEG", ""),
        ("Informe_Mensual", "INF", ""),
        ("Evidencias_Fotograficas", "EVID", ""),
    ]),
    ("F8_Certificacion", "F8", "Certificacion", "", [
        ("Cambio_de_Alternativa", "CAMB", ""),
        ("Carta_Radicada_y_Documentos", "CARTRAD", ""),
        ("Formato_Evaluacion_EP_GFPI-F-023", "GF023", ""),
        ("Bitacora_Mensual_12", "BIT", ""),
        ("Certificacion_Laboral", "CERTL", ""),
        ("Documento_Identidad", "DOCID", ""),
        ("Reporte_Notas_Transversales", "NOTAS", ""),
        ("Certificacion_APE", "CERTAPE", ""),
    ]),
]

PATRON_NOMENCLATURA = "{AA}-{FASE}-{ACTIVIDAD}-{IE}-{PROGRAMA}-{GRADO}"

REGLAS_BASE = [
    {"kind": "extension", "parameter": {"allowed": ["pdf"]},
     "message": "Solo se permiten archivos PDF."},
    {"kind": "max_size", "parameter": {"mb": 15},
     "message": "El archivo no debe superar 15 MB."},
    {"kind": "min_pages", "parameter": {"pages": 1},
     "message": "El PDF debe tener al menos 1 pagina."},
]

# Reglas particulares del Acta de compromiso con la I.E (F0_IE).
REGLAS_ACTA = REGLAS_BASE + [
    {
        "kind": "forbidden_blanks",
        "parameter": {
            "pattern": (
                r"nombre de la instituci|nombre del programa|nombre de la secretaria"
                r"|nit:\s*_{2,}|modalidad:\s*_{2,}|firman en\s*_{2,}"
                r"|a los\s*_{2,}|mes de\s*_{2,}|tecnico en:\s*_{2,}"
            )
        },
        "message": "El acta tiene campos sin diligenciar.",
    },
    {
        "kind": "required_keywords",
        "parameter": {"keywords": [
            "Rector de la Institucion Educativa",
            "Responsable Integracion Educacion Media",
        ]},
        "message": "Deben firmar el Rector de la I.E y el Responsable de Integracion Educacion Media.",
        "is_blocking": True,
    },
    {
        "kind": "date_range",
        "parameter": {
            "mode": "vigencia", "start_month": 10, "start_year_offset": -1,
            "end_month": 2, "end_year_offset": 0,
        },
        "message": "La fecha debe estar entre octubre del ano anterior y febrero de la vigencia.",
    },
    {
        "kind": "context_match",
        "parameter": {"fields": ["institution", "program", "vigencia"]},
        "message": "Los datos del acta no coinciden con la ubicacion (I.E / programa / vigencia).",
    },
    {
        "kind": "required_keywords",
        "parameter": {"keywords": ["Subdirector del Centro"]},
        "message": "Falta la firma del Subdirector del Centro (puede completarse luego).",
        "is_blocking": False,
    },
]


def crear_estructura(apps, schema_editor):
    Phase = apps.get_model("documents", "Phase")
    Activity = apps.get_model("documents", "Activity")
    DocumentSpec = apps.get_model("documents", "DocumentSpec")
    ValidationRule = apps.get_model("documents", "ValidationRule")
    Catalog = apps.get_model("core", "Catalog")
    CatalogItem = apps.get_model("core", "CatalogItem")

    catalogo, _ = Catalog.objects.get_or_create(
        code="SECRETARIA_EDUCACION",
        defaults={
            "name": "Secretarias de Educacion",
            "description": "Secretarias usadas para ubicar los documentos.",
        },
    )
    for orden, (codigo, nombre) in enumerate(SECRETARIAS, start=1):
        CatalogItem.objects.update_or_create(
            catalog=catalogo,
            code=codigo,
            defaults={"name": nombre, "sort_order": orden, "is_active": True},
        )

    for orden_fase, (fcode, fabbrev, fname, fgrades, actividades) in enumerate(FASES, start=1):
        fase, _ = Phase.objects.update_or_create(
            code=fcode,
            defaults={
                "abbreviation": fabbrev,
                "name": f"F{orden_fase - 1} · {fname}",
                "sort_order": orden_fase,
                "grades": fgrades,
                "is_active": True,
            },
        )
        for orden_act, (acode, aabbrev, agrades) in enumerate(actividades, start=1):
            nombre_act = acode.replace("_", " ")
            actividad, _ = Activity.objects.update_or_create(
                phase=fase,
                code=acode,
                defaults={
                    "abbreviation": aabbrev,
                    "name": nombre_act,
                    "sort_order": orden_act,
                    "grades": agrades,
                    "is_active": True,
                },
            )
            spec, _ = DocumentSpec.objects.update_or_create(
                code=f"{fcode}_{acode}",
                defaults={
                    "activity": actividad,
                    "name": nombre_act,
                    "nomenclature": PATRON_NOMENCLATURA,
                    "extension": "pdf",
                    "requires_ocr": True,
                    "is_required": True,
                    "sort_order": orden_act,
                    "is_active": True,
                },
            )
            es_acta = fcode == "F0_IE" and acode == "Acta_de_compromiso_IE"
            spec.rules.all().delete()
            for regla in (REGLAS_ACTA if es_acta else REGLAS_BASE):
                ValidationRule.objects.create(
                    document_spec=spec,
                    kind=regla["kind"],
                    parameter=regla["parameter"],
                    message=regla.get("message", ""),
                    is_blocking=regla.get("is_blocking", True),
                    is_active=True,
                )


def borrar_estructura(apps, schema_editor):
    Phase = apps.get_model("documents", "Phase")
    Activity = apps.get_model("documents", "Activity")
    DocumentSpec = apps.get_model("documents", "DocumentSpec")
    ValidationRule = apps.get_model("documents", "ValidationRule")
    Catalog = apps.get_model("core", "Catalog")

    spec_codes = [f"{f[0]}_{a[0]}" for f in FASES for a in f[4]]
    ValidationRule.objects.filter(document_spec__code__in=spec_codes).delete()
    DocumentSpec.objects.filter(code__in=spec_codes).delete()
    Activity.objects.filter(code__in=[a[0] for f in FASES for a in f[4]]).delete()
    Phase.objects.filter(code__in=[f[0] for f in FASES]).delete()
    CatalogItem = apps.get_model("core", "CatalogItem")
    CatalogoItem = CatalogItem.objects.filter(code__in=[s[0] for s in SECRETARIAS])
    CatalogoItem.delete()
    Catalog.objects.filter(code="SECRETARIA_EDUCACION").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_seed_config"),
        ("documents", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(crear_estructura, borrar_estructura),
    ]
