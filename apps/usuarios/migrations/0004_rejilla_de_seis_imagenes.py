"""Visita al colegio (30/11, decisión 0008): la rejilla de la contraseña pasa de 12 imágenes a 6.

Se quedan activas las 6 primeras (por su orden) y el resto se desactiva, sin borrarlas: el
administrador puede cambiar cuáles en /admin/. Las contraseñas de imágenes se guardan con hash,
así que las de 3 imágenes dejan de valer: hay que ponerle a cada estudiante sus 2 imágenes nuevas
en «Editar cuenta». Se puede deshacer (vuelven a estar activas todas).
"""

from django.db import migrations

IMAGENES_EN_LA_REJILLA = 6


def dejar_seis(apps, schema_editor):
    ImagenAcceso = apps.get_model("usuarios", "ImagenAcceso")
    activas = list(
        ImagenAcceso.objects.filter(activa=True).order_by("orden").values_list("pk", flat=True)
    )
    ImagenAcceso.objects.filter(pk__in=activas[IMAGENES_EN_LA_REJILLA:]).update(activa=False)


def volver_a_todas(apps, schema_editor):
    apps.get_model("usuarios", "ImagenAcceso").objects.update(activa=True)


class Migration(migrations.Migration):
    dependencies = [
        ("usuarios", "0003_contrasena_temporal"),
    ]

    operations = [migrations.RunPython(dejar_seis, volver_a_todas)]
