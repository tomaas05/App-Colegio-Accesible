"""Escribe en static/css/tokens.css los colores del perfil (reunión del 10/12).

    python manage.py generar_colores

Los calcula apps/perfil/colores.py: cada color favorito con su tema claro y su tema oscuro,
ajustados para que el texto cumpla el contraste de WCAG AA.
"""

from django.core.management.base import BaseCommand

from apps.perfil import colores


class Command(BaseCommand):
    help = "Escribe en tokens.css los colores del perfil calculados en apps/perfil/colores.py."

    def handle(self, *args, **opciones):
        colores.escribir_en_tokens()
        self.stdout.write(self.style.SUCCESS(f"Colores escritos en {colores.TOKENS}."))
