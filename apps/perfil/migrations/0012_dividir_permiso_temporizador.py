"""HU-04-05 (AGENDA-250): el permiso «Temporizador» se divide en tres, como en el boceto B55.

Quien podía cambiar «temporizador» pasa a poder cambiar «tipo_temporizador»,
«mostrar_temporizador» y «sonidos», en el mismo sitio de la lista. Los avisos y la baja
sobrecarga sensorial, que antes iban dentro, quedan solo para el tutor. Se puede deshacer:
quien tenga alguna de las tres vuelve a tener «temporizador».

Las claves se copian aquí (no se importan del modelo) para que la migración no cambie si
mañana cambian las categorías.
"""

from django.db import migrations

ANTES = "temporizador"
AHORA = ["tipo_temporizador", "mostrar_temporizador", "sonidos"]


def _cambiar(apps, cambio):
    Perfil = apps.get_model("perfil", "Perfil")
    for perfil in Perfil.objects.exclude(puede_cambiar=[]).only("pk", "puede_cambiar"):
        nuevas = cambio(list(perfil.puede_cambiar or []))
        if nuevas != perfil.puede_cambiar:
            Perfil.objects.filter(pk=perfil.pk).update(puede_cambiar=nuevas)


def _dividir(claves):
    if ANTES not in claves:
        return claves
    resultado = []
    for clave in claves:
        if clave == ANTES:
            resultado.extend(c for c in AHORA if c not in claves and c not in resultado)
        elif clave not in resultado:
            resultado.append(clave)
    return resultado


def _juntar(claves):
    if not any(c in AHORA for c in claves):
        return claves
    resultado = []
    for clave in claves:
        if clave in AHORA or clave == ANTES:
            if ANTES not in resultado:
                resultado.append(ANTES)
        elif clave not in resultado:
            resultado.append(clave)
    return resultado


def dividir(apps, schema_editor):
    _cambiar(apps, _dividir)


def juntar(apps, schema_editor):
    _cambiar(apps, _juntar)


class Migration(migrations.Migration):
    dependencies = [
        ("perfil", "0011_horario_del_dia_y_aviso_previo"),
    ]

    operations = [
        migrations.RunPython(dividir, juntar),
    ]
