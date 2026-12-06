"""Carga o actualiza los festivos de Colombia para uno o varios años."""
from datetime import date

from django.core.management.base import BaseCommand

from apps.core.holidays import festivos_colombia
from apps.core.models import Holiday


class Command(BaseCommand):
    help = "Carga los festivos de Colombia (año actual y siguiente si no se indican años)."

    def add_arguments(self, parser):
        parser.add_argument(
            "years",
            nargs="*",
            type=int,
            help="Años a cargar. Ej: cargar_festivos 2026 2027",
        )

    def handle(self, *args, **options):
        years = options["years"] or [date.today().year, date.today().year + 1]
        creados = 0
        actualizados = 0
        for year in years:
            for fecha, nombre in festivos_colombia(year).items():
                _, created = Holiday.objects.update_or_create(
                    date=fecha, defaults={"name": nombre}
                )
                if created:
                    creados += 1
                else:
                    actualizados += 1
            self.stdout.write(f"  {year}: {len(festivos_colombia(year))} festivos")

        self.stdout.write(
            self.style.SUCCESS(
                f"Festivos cargados. Nuevos: {creados}, actualizados: {actualizados}."
            )
        )
