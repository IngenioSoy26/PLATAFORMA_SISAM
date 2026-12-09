"""Carga Instituciones Educativas, Programas de formacion y Fichas.

Lee el Excel de programas solicitados (hoja DATOS) y crea/actualiza:
  * Instituciones Educativas (una por nombre, unificando variantes de tildes,
    espacios y las variantes evidentes declaradas en IE_ALIAS).
  * Programas de formacion, usando el nombre normalizado oficial de la hoja
    VERIFICACION (los programas sin equivalente conservan el nombre de DATOS).
  * Fichas (Promotion) solo cuando traen numero asignado; se enlazan a su
    programa e institucion con el grado de la fila.

Es re-ejecutable: no duplica registros existentes.
"""
import re
import unicodedata
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook

from apps.catalog.models import EducationalInstitution, Promotion, TrainingProgram
from apps.core.models import CatalogItem

RUTA_DEFECTO = "Docs/PROGRAMAS_SOLICITADOS_NORMALIZADOS.xlsx"


def clave(texto):
    """Clave de comparacion: sin tildes, sin espacios repetidos, en mayusculas."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = t.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", t).strip().upper()


# --- Programas: nombre en la hoja DATOS -> nombre normalizado oficial ---
PROGRAMAS = {clave(k): v for k, v in {
    "ASESORIA COMERCIAL": "ASESORÍA COMERCIAL",
    "ASIS ADMINISTRATIVA": "ASISTENCIA ADMINISTRATIVA",
    "ASIS PARA LA INTELIGENCIA EMPRESARIAL": "ASISTENCIA PARA LA INTELIGENCIA EMPRESARIAL",
    "COCINA": "COCINA",
    "CONTABILIZACION DE OCF": "CONTABILIZACIÓN DE OPERACIONES COMERCIALES Y FINANCIERAS",
    "EJECUCION DE LA DANZA": "EJECUCIÓN DE LA DANZA",
    "EJECUCION DE PROGRAMAS DEPORTIVOS": "EJECUCIÓN DE PROGRAMAS DEPORTIVOS",
    "EMPRENDIMIENTO Y FOMENTO EMPRESARIAL": "EMPRENDIMIENTO Y FOMENTO EMPRESARIAL",
    "INTEGRACIÓN DE OPERACIONES LOGÍSTICAS": "INTEGRACIÓN DE OPERACIONES LOGÍSTICAS",
    "MANT E INST DE SISTEMAS SOLARES FOTOVOLTAICOS":
        "MANTENIMIENTO E INSTALACIÓN DE SISTEMAS SOLARES FOTOVOLTAICOS",
    "MONITOREO AMBIENTAL": "MONITOREO AMBIENTAL",
    "OPERACION TURISTICA LOCAL": "OPERACIÓN TURÍSTICA LOCAL",
    "PROCESAMIENTO DE DATOS PARA MODELOS DE IA":
        "PROCESAMIENTO DE DATOS PARA MODELOS DE INTELIGENCIA ARTIFICIAL",
    "PROG PARA LA ANALITICA DE DATOS": "PROGRAMACIÓN PARA ANALÍTICA DE DATOS",
    "PROMOTORIA EN MANEJO AMBIENTAL": "PROMOTORÍA EN MANEJO AMBIENTAL",
    "RECREACION": "RECREACIÓN",
    "RECURSOS HUMANOS": "RECURSOS HUMANOS",
    "SERVICIO DE RECEPCION HOTELERA": "SERVICIO DE RECEPCIÓN HOTELERA",
    "SISTEMAS TELEINFORMATICOS": "SISTEMAS TELEINFORMÁTICOS",
    "TRATAMIENTO DE RIESGOS DE CIBERSEGURIDAD EN MIPYMES":
        "TRATAMIENTO DE RIESGOS DE CIBERSEGURIDAD EN LA MICRO, PEQUEÑA Y MEDIANA EMPRESA (MIPYMES)",
}.items()}

# --- Instituciones: variantes evidentes -> nombre canonico ---
IE_ALIAS = {clave(k): v for k, v in {
    "INSTITUCIÓN EDUCATIVA NÚMERO 15":
        "INSTITUCION EDUCATIVA NO. 15 - SEDE PRINCIPAL - ELFA ELINA VIECCO DE CUELLO",
    "INSTITUCION EDUCATIVA INDIGENA NO. 10 - SEDE PRINCIPAL - PIPUMAANA":
        "INSTITUCION EDUCATIVA INDIGENA NO. 10 - SEDE PRINCIPAL - PIPAMANA",
}.items()}

# --- Secretaria -> municipio de la I.E ---
MUNICIPIO = {
    "RIOHACHA": "RIOHACHA",
    "MAICAO": "MAICAO",
    "URIBIA": "URIBIA",
    "DEPARTAMENTAL": "",
}

# --- Municipio de la I.E -> codigo de la secretaria de educacion ---
SECRETARIA_POR_MUNICIPIO = {
    "RIOHACHA": "Sec_Riohacha",
    "MAICAO": "Sec_Maicao",
    "URIBIA": "Sec_Uribia",
    "": "Sec_Dptal",
}


class Command(BaseCommand):
    help = "Carga I.E, programas de formacion y fichas asignadas desde el Excel de programas solicitados."

    def add_arguments(self, parser):
        parser.add_argument(
            "--ruta", default=RUTA_DEFECTO,
            help=f"Ruta del Excel (por defecto {RUTA_DEFECTO}).",
        )

    def handle(self, *args, **opciones):
        ruta = Path(settings.BASE_DIR) / opciones["ruta"]
        if not ruta.exists():
            raise CommandError(f"No se encontro el archivo: {ruta}")

        wb = load_workbook(ruta, data_only=True)
        ws = wb["DATOS"]
        filas = [
            f for f in ws.iter_rows(min_row=2, values_only=True)
            if f[0] is not None or f[1] is not None
        ]

        # 1. Recolectar nombres canonicos (unificando variantes)
        nombres_ie = {}
        for _ficha, bruto_ie, *_ in filas:
            nombre = self._nombrar_ie(bruto_ie)
            if not nombre:
                continue
            k = clave(nombre)
            if k not in nombres_ie or len(nombre) > len(nombres_ie[k]):
                nombres_ie[k] = nombre

        programas = {}
        for _ficha, _ie, bruto_pr, *_ in filas:
            nombre = self._nombrar_programa(bruto_pr)
            if nombre:
                programas.setdefault(clave(nombre), nombre)

        resumen = {"ie": [0, 0], "programas": [0, 0], "fichas": [0, 0]}
        with transaction.atomic():
            ies = {}
            for k, nombre in sorted(nombres_ie.items()):
                municipio = self._municipio_de(filas, k)
                ie, creada = self._obtener_ie(nombre, municipio)
                ies[k] = ie
                resumen["ie"][creada] += 1

            progs = {}
            for k, nombre in sorted(programas.items()):
                prog, creado = self._obtener_programa(nombre)
                progs[k] = prog
                resumen["programas"][creado] += 1

            for ficha, bruto_ie, bruto_pr, _sec, grado, _resp in filas:
                if str(ficha or "").strip().upper() == "SINASIG" or not str(ficha or "").strip():
                    continue
                ie = ies.get(clave(self._nombrar_ie(bruto_ie)))
                prog = progs.get(clave(self._nombrar_programa(bruto_pr)))
                if ie is None or prog is None:
                    continue
                _, creada = Promotion.objects.update_or_create(
                    code=str(ficha).strip(),
                    defaults={
                        "program": prog,
                        "institution": ie,
                        "grade": "" if grado is None else str(grado),
                    },
                )
                resumen["fichas"][creada] += 1

        self.stdout.write(self.style.SUCCESS("Carga completada:"))
        self.stdout.write(
            f"  I.E          : {resumen['ie'][1]} nuevas, "
            f"{resumen['ie'][0]} ya existian"
        )
        self.stdout.write(
            f"  Programas    : {resumen['programas'][1]} nuevos, "
            f"{resumen['programas'][0]} ya existian"
        )
        self.stdout.write(
            f"  Fichas       : {resumen['fichas'][1]} nuevas, "
            f"{resumen['fichas'][0]} actualizadas"
        )

    # --- utilidades ---

    def _nombrar_ie(self, bruto):
        nombre = re.sub(r"\s+", " ", (bruto or "")).strip()
        return IE_ALIAS.get(clave(nombre), nombre)

    def _nombrar_programa(self, bruto):
        nombre = re.sub(r"\s+", " ", (bruto or "")).strip()
        return PROGRAMAS.get(clave(nombre), nombre.upper())

    def _municipio_de(self, filas, clave_ie):
        for _ficha, bruto_ie, _pr, sec, _grado, _resp in filas:
            if clave(self._nombrar_ie(bruto_ie)) == clave_ie:
                return MUNICIPIO.get(clave(sec), "")
        return ""

    def _siguiente_codigo(self, modelo, prefijo):
        patron = re.compile(rf"^{prefijo}-(\d+)$")
        maximo = 0
        for codigo in modelo.objects.filter(
            code__startswith=f"{prefijo}-"
        ).values_list("code", flat=True):
            coincidencia = patron.match(codigo or "")
            if coincidencia:
                maximo = max(maximo, int(coincidencia.group(1)))
        return f"{prefijo}-{maximo + 1:04d}"

    def _obtener_ie(self, nombre, municipio):
        ie = EducationalInstitution.objects.filter(name=nombre).first()
        secretaria = self._secretaria_de(municipio)
        if ie is None:
            ie = EducationalInstitution.objects.create(
                code=self._siguiente_codigo(EducationalInstitution, "IE"),
                name=nombre,
                city=municipio,
                secretaria=secretaria,
            )
            return ie, 1
        campos = []
        if municipio and ie.city != municipio:
            ie.city = municipio
            campos.append("city")
        if secretaria and ie.secretaria_id != secretaria.pk:
            ie.secretaria = secretaria
            campos.append("secretaria")
        if campos:
            ie.save(update_fields=campos)
        return ie, 0

    def _secretaria_de(self, municipio):
        codigo = SECRETARIA_POR_MUNICIPIO.get((municipio or "").strip().upper(), "Sec_Dptal")
        return CatalogItem.objects.filter(
            catalog__code="SECRETARIA_EDUCACION", code=codigo
        ).first()

    def _obtener_programa(self, nombre):
        prog = TrainingProgram.objects.filter(name=nombre).first()
        if prog is None:
            prog = TrainingProgram.objects.create(
                code=self._siguiente_codigo(TrainingProgram, "PF"),
                name=nombre,
            )
            return prog, 1
        return prog, 0
