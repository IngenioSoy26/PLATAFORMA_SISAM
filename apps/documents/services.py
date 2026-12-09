"""Servicios de gestion documental: nomenclatura y evaluacion automatica.

Centraliza la construccion de la nomenclatura unica de cada documento y la
evaluacion de los PDF cargados (texto embebido u OCR) contra las reglas
configuradas en cada DocumentSpec.
"""
from __future__ import annotations

import re
import shutil
import unicodedata
from calendar import monthrange
from datetime import date

from django.utils import timezone

from .models import DocumentEvaluation

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6,
    "julio": 7, "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10,
    "noviembre": 11, "diciembre": 12,
}


# ---------------------------------------------------------------------------
# Utilidades de texto
# ---------------------------------------------------------------------------
def sin_acentos(texto):
    """Quita tildes/diacriticos y caracteres de reemplazo."""
    texto = unicodedata.normalize("NFKD", texto or "")
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto.replace("\ufffd", "")


def normalizar(texto):
    """Minusculas, sin tildes y con espacios simples."""
    return re.sub(r"\s+", " ", sin_acentos(texto).lower()).strip()


def _slug(texto):
    return re.sub(r"[^A-Za-z0-9]+", "_", texto or "").strip("_")


# ---------------------------------------------------------------------------
# Nomenclatura
# ---------------------------------------------------------------------------
PATRON_DEFECTO = "V{AA}-{FASE}-{ACTIVIDAD}-{CODIGO}-{GRADO}-FIC-{FICHA}"


def construir_nomenclatura(
    spec, *, vigencia="", institution=None, program=None, grade="",
    secretaria="", consecutivo=None, promotion=None,
):
    """Devuelve la nomenclatura unica y corta del documento (sin extension).

    Formato por defecto: V{AA}-{FASE}-{ACTIVIDAD}-{CODIGO}-{GRADO}-FIC-{FICHA}
    Si no hay ficha, el segmento FIC se omite.
    """
    actividad = spec.activity
    fase = actividad.phase.abbreviation or actividad.phase.code
    vig = str(vigencia or "")
    ficha = getattr(promotion, "code", "") or ""
    tokens = {
        "VIGENCIA": vig,
        "AA": vig[2:4] if len(vig) >= 4 else vig,
        "FASE": fase,
        "ACTIVIDAD": actividad.abbreviation or actividad.code,
        "CODIGO": spec.document_code or "",
        "IE": f"IE{institution.pk:04d}" if institution else "",
        "PROGRAMA": f"PR{program.pk:04d}" if program else "",
        "GRADO": str(grade or ""),
        "FICHA": ficha,
        "SECRETARIA": _slug(secretaria),
        "CONSECUTIVO": f"{int(consecutivo):03d}" if consecutivo else "",
    }
    patron = spec.nomenclature or PATRON_DEFECTO
    try:
        nombre = patron.format(**tokens)
    except (KeyError, ValueError):
        nombre = PATRON_DEFECTO.format(**tokens)

    # Sin ficha: se quita el segmento FIC (queda mas corto).
    if not ficha:
        nombre = re.sub(r"-?FIC(?=[-_]|$)", "-", nombre)

    # Se descartan los segmentos vacios y se unifican separadores.
    partes = [p for p in re.split(r"[-_\s]+", nombre) if p]
    return "-".join(partes).upper()


def nombre_archivo(spec, **kwargs):
    """Nomenclatura mas la extension esperada."""
    extension = (spec.extension or "pdf").lstrip(".")
    return f"{construir_nomenclatura(spec, **kwargs)}.{extension}"


# ---------------------------------------------------------------------------
# Extraccion de texto
# ---------------------------------------------------------------------------
def ocr_disponible():
    """Indica si el servidor puede hacer OCR (requiere tesseract y poppler)."""
    return bool(shutil.which("tesseract")) and bool(shutil.which("pdftoppm"))


def extraer_texto_pdf(ruta, max_paginas=15):
    """Texto embebido del PDF (PDF digital). Devuelve (texto, num_paginas)."""
    from pypdf import PdfReader

    reader = PdfReader(ruta)
    total = len(reader.pages)
    partes = []
    for pagina in reader.pages[:max_paginas]:
        try:
            partes.append(pagina.extract_text() or "")
        except Exception:  # pragma: no cover - tolerante a PDFs dañados
            continue
    return "\n".join(partes).strip(), total


def extraer_texto_ocr(ruta, max_paginas=10):
    """OCR del PDF escaneado (requiere tesseract + poppler)."""
    from pdf2image import convert_from_path
    import pytesseract

    imagenes = convert_from_path(ruta, first_page=1, last_page=max_paginas)
    textos = []
    for imagen in imagenes:
        try:
            textos.append(pytesseract.image_to_string(imagen, lang="spa"))
        except Exception:
            textos.append(pytesseract.image_to_string(imagen))
    return "\n".join(textos).strip()


# ---------------------------------------------------------------------------
# Evaluacion
# ---------------------------------------------------------------------------
def evaluar_documento(documento):
    """Evalua el documento contra las reglas de su documento estandarizado."""
    spec = documento.spec
    reglas = list(spec.rules.filter(is_active=True).order_by("id"))
    ruta = _ruta_local(documento)

    texto, paginas, escaneado, aviso = "", 0, False, ""
    if ruta:
        try:
            texto, paginas = extraer_texto_pdf(ruta)
        except Exception as exc:
            aviso = f"No se pudo leer el PDF: {exc}"

    if len(texto) < 40 and ruta:
        escaneado = True
        if spec.requires_ocr and ocr_disponible():
            try:
                texto = extraer_texto_ocr(ruta)
            except Exception as exc:
                aviso = f"OCR fallo: {exc}"
        elif spec.requires_ocr:
            aviso = (
                "PDF escaneado: el servidor no tiene OCR instalado, "
                "se requiere revision manual."
            )

    hay_texto = len(texto) >= 40

    resultados = []
    for regla in reglas:
        cumple, detalle = _aplicar_regla(regla, documento, texto, paginas)
        resultados.append(
            {
                "kind": regla.kind,
                "label": regla.get_kind_display(),
                "cumple": cumple,
                "bloqueante": regla.is_blocking,
                "mensaje": regla.message or detalle,
                "detalle": detalle,
            }
        )

    bloqueantes_ok = all(r["cumple"] for r in resultados if r["bloqueante"])
    if not bloqueantes_ok:
        estado = "RECHAZADO"
    elif escaneado and not hay_texto:
        estado = "REVISION"
    else:
        estado = "APROBADO"

    documento.is_scanned = escaneado
    documento.ocr_text = texto[:20000]
    documento.status = estado
    documento.evaluation_summary = {
        "reglas": resultados,
        "aviso": aviso,
        "paginas": paginas,
        "escaneado": escaneado,
        "texto_detectado": hay_texto,
        "evaluado_en": timezone.now().isoformat(),
    }
    documento.save(
        update_fields=[
            "status", "is_scanned", "ocr_text", "evaluation_summary", "updated_at",
        ]
    )
    DocumentEvaluation.objects.update_or_create(
        document=documento,
        defaults={"passed": estado == "APROBADO", "details": documento.evaluation_summary},
    )
    return documento


def _ruta_local(documento):
    try:
        return documento.file.path
    except (NotImplementedError, ValueError):
        return None


def _aplicar_regla(regla, documento, texto, paginas):
    """Devuelve (cumple, detalle) para una regla concreta."""
    p = regla.parameter or {}
    kind = regla.kind

    if kind == "extension":
        permitidas = [e.lower().lstrip(".") for e in p.get("allowed", [documento.spec.extension])]
        nombre = documento.file.name or ""
        ext = nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
        return ext in permitidas, f"Extension '{ext}'. Permitidas: {', '.join(permitidas)}."

    if kind == "max_size":
        limite = float(p.get("mb", 10))
        actual = (documento.size or 0) / (1024 * 1024)
        return actual <= limite, f"Tamaño {actual:.2f} MB (maximo {limite:g} MB)."

    if kind == "min_pages":
        minimo = int(p.get("pages", 1))
        return paginas >= minimo, f"{paginas} pagina(s); minimo {minimo}."

    if kind == "filename_pattern":
        patron = p.get("pattern", "")
        if not patron:
            return bool(documento.nomenclature), f"Nomenclatura: {documento.nomenclature}."
        cumple = bool(re.search(patron, normalizar(documento.nomenclature), re.IGNORECASE))
        return cumple, f"Nomenclatura: {documento.nomenclature}."

    if kind == "required_keywords":
        claves = p.get("keywords", [])
        base = normalizar(texto)
        faltan = [k for k in claves if normalizar(k) not in base]
        detalle = f"Faltan: {', '.join(faltan)}." if faltan else "Textos requeridos presentes."
        return not faltan, detalle

    if kind == "forbidden_blanks":
        patron = p.get("pattern", "")
        if not patron:
            return True, "Sin campos en blanco."
        hallados = re.findall(patron, sin_acentos(texto), re.IGNORECASE)
        hallados = sorted({h if isinstance(h, str) else h[0] for h in hallados})
        detalle = (
            "Campos sin diligenciar: " + ", ".join(hallados[:5]) + "."
            if hallados
            else "Sin campos en blanco."
        )
        return not hallados, detalle

    if kind == "date_range":
        fechas = _fechas_en_texto(texto)
        inicio, fin = _rango_fechas(regla, documento)
        rango = f"{inicio:%d/%m/%Y} y {fin:%d/%m/%Y}"
        if not fechas:
            return False, f"No se detecto fecha. Debe estar entre {rango}."
        return any(inicio <= f <= fin for f in fechas), f"Debe estar entre {rango}."

    if kind == "context_match":
        campos = p.get("fields", ["institution", "program", "vigencia"])
        faltan = []
        for campo in campos:
            valor = _valor_contexto(campo, documento)
            if valor and not _coincide(texto, valor):
                faltan.append(valor)
        detalle = (
            "No coincide con la ubicacion: " + "; ".join(faltan) + "."
            if faltan
            else "Coincide con la ubicacion."
        )
        return not faltan, detalle

    if kind == "min_text_length":
        minimo = int(p.get("characters", 300))
        return len(texto) >= minimo, f"{len(texto)} caracteres detectados (minimo {minimo})."

    return True, "Regla sin verificador."


def _fechas_en_texto(texto):
    """Fechas detectadas en el texto (normalizadas al dia 1 del mes)."""
    t = normalizar(texto)
    fechas = []
    patrones = [
        (r"\b(\d{1,2})\s+de\s+([a-z]+)\s+de\s+(\d{4})\b", 2, 3, 1),
        (r"\b([a-z]+)\s+de\s+(\d{4})\b", 1, 2, None),
    ]
    for patron, gm, ga, gd in patrones:
        for m in re.finditer(patron, t):
            mes = MESES.get(m.group(gm))
            if mes:
                dia = int(m.group(gd)) if gd else 1
                try:
                    fechas.append(date(int(m.group(ga)), mes, dia))
                except ValueError:
                    continue
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t):
        try:
            fechas.append(date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
        except ValueError:
            continue
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", t):
        try:
            fechas.append(date(int(m.group(3)), int(m.group(2)), int(m.group(1))))
        except ValueError:
            continue
    return fechas


def _rango_fechas(regla, documento):
    """Rango permitido: absoluto o relativo a la vigencia del documento."""
    p = regla.parameter or {}
    if p.get("mode") == "vigencia":
        vigencia = int(documento.vigencia or timezone.now().year)
        anio_ini = vigencia + int(p.get("start_year_offset", -1))
        anio_fin = vigencia + int(p.get("end_year_offset", 0))
        inicio = date(anio_ini, int(p.get("start_month", 10)), 1)
        mes_fin = int(p.get("end_month", 2))
        fin = date(anio_fin, mes_fin, monthrange(anio_fin, mes_fin)[1])
        return inicio, fin
    return date.fromisoformat(p["from"]), date.fromisoformat(p["to"])


def _valor_contexto(campo, documento):
    if campo == "institution":
        return documento.institution.name if documento.institution else ""
    if campo == "program":
        return documento.program.name if documento.program else ""
    if campo == "grade":
        return documento.grade
    if campo == "vigencia":
        return documento.vigencia
    if campo == "secretaria":
        return documento.secretaria
    return ""


def _coincide(texto, valor):
    """True si el valor (o sus palabras significativas) aparece en el texto."""
    base = normalizar(texto)
    objetivo = normalizar(valor)
    if not objetivo:
        return True
    if objetivo in base:
        return True
    palabras = [w for w in re.split(r"[^a-z0-9]+", objetivo) if len(w) >= 4]
    if not palabras:
        return False
    presentes = sum(1 for w in palabras if w in base)
    return presentes >= max(1, (len(palabras) + 1) // 2)
