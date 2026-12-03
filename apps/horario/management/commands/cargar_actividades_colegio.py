"""Carga el catálogo pequeño de actividades del colegio (decisión 0009).

Uso:
    python manage.py cargar_actividades_colegio

Solo crea las que faltan (se puede lanzar las veces que haga falta). Necesita los pictogramas
descargados (`python manage.py descargar_pictogramas`).
"""

from django.core.management.base import BaseCommand

from apps.horario.catalogo import crear_actividades


class Command(BaseCommand):
    help = "Crea las actividades del colegio que falten (recreo, logopedia, asamblea…)."

    def handle(self, *args, **opciones):
        resultado = crear_actividades()
        nuevas = [nombre for nombre, creada in resultado if creada]
        self.stdout.write(
            self.style.SUCCESS(
                f"{len(nuevas)} actividades nuevas" + (f": {', '.join(nuevas)}." if nuevas else ".")
            )
        )
