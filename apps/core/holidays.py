"""Calculo del calendario de festivos de Colombia.

Incluye los festivos de fecha fija, los que se trasladan al lunes siguiente
(Ley Emiliani) y los que dependen de la Pascua (Semana Santa, Ascension,
Corpus Christi y Sagrado Corazon).
"""
from datetime import date, timedelta


def _easter_sunday(year):
    """Domingo de Pascua (algoritmo gregoriano de Meeus/Jones/Butcher)."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def _next_monday(value):
    """Lunes de la misma semana o el siguiente (si ya es lunes, no cambia)."""
    return value + timedelta(days=(7 - value.weekday()) % 7)


def festivos_colombia(year):
    """Devuelve {fecha: nombre} con los festivos de Colombia para un año."""
    easter = _easter_sunday(year)

    festivos = {
        date(year, 1, 1): "Año Nuevo",
        date(year, 5, 1): "Día del Trabajo",
        date(year, 7, 20): "Día de la Independencia",
        date(year, 8, 7): "Batalla de Boyacá",
        date(year, 12, 8): "Inmaculada Concepción",
        date(year, 12, 25): "Navidad",
    }

    # Festivos trasladables al lunes siguiente (Ley Emiliani).
    trasladables = [
        (date(year, 1, 6), "Reyes Magos"),
        (date(year, 3, 19), "San José"),
        (date(year, 6, 29), "San Pedro y San Pablo"),
        (date(year, 8, 15), "La Asunción"),
        (date(year, 10, 12), "Día de la Raza"),
        (date(year, 11, 1), "Todos los Santos"),
        (date(year, 11, 11), "Independencia de Cartagena"),
    ]
    for fecha, nombre in trasladables:
        festivos[_next_monday(fecha)] = nombre

    # Festivos dependientes de la Pascua.
    festivos[easter - timedelta(days=3)] = "Jueves Santo"
    festivos[easter - timedelta(days=2)] = "Viernes Santo"
    festivos[easter + timedelta(days=43)] = "Ascensión de Jesús"
    festivos[easter + timedelta(days=64)] = "Corpus Christi"
    festivos[easter + timedelta(days=71)] = "Sagrado Corazón de Jesús"

    return dict(sorted(festivos.items()))
