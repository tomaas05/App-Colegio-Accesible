"""Visita al colegio (30/11): tamaños de letra y de botones más grandes (decisión 0008).

Cada perfil guardado sube un puesto en la escala: la letra 16→20, 20→24, 24→28 y 32→32; los
botones 48→56, 64→72 y 80→88. Se puede deshacer (vuelve al tamaño del mismo puesto).
"""

from django.db import migrations, models
from django.db.models import Case, Q, Value, When

LETRA = {16: 20, 20: 24, 24: 28, 32: 32}
BOTONES = {48: 56, 64: 72, 80: 88}


def _pasar(apps, letra, botones):
    Perfil = apps.get_model("perfil", "Perfil")
    # Un solo UPDATE con CASE: si se hiciera valor a valor, 16→20 y después 20→24 subiría dos
    # puestos a quien tenía 16.
    Perfil.objects.update(
        tamano_letra=Case(
            *[When(tamano_letra=antes, then=Value(despues)) for antes, despues in letra.items()],
            default=models.F("tamano_letra"),
            output_field=models.PositiveSmallIntegerField(),
        ),
        tamano_botones=Case(
            *[When(tamano_botones=antes, then=Value(despues)) for antes, despues in botones.items()],
            default=models.F("tamano_botones"),
            output_field=models.PositiveSmallIntegerField(),
        ),
    )


def subir(apps, schema_editor):
    _pasar(apps, LETRA, BOTONES)


def bajar(apps, schema_editor):
    _pasar(apps, {v: k for k, v in LETRA.items()}, {v: k for k, v in BOTONES.items()})


class Migration(migrations.Migration):
    dependencies = [
        ("perfil", "0006_perfil_avisos_y_sonidos"),
    ]

    operations = [
        migrations.RemoveConstraint(model_name="perfil", name="perfil_tamano_letra_valido"),
        migrations.RemoveConstraint(model_name="perfil", name="perfil_tamano_botones_valido"),
        migrations.AlterField(
            model_name="perfil",
            name="tamano_letra",
            field=models.PositiveSmallIntegerField(
                choices=[
                    (20, "Normal (20 px)"),
                    (24, "Mediana (24 px)"),
                    (28, "Grande (28 px)"),
                    (32, "Muy grande (32 px)"),
                ],
                default=24,
                verbose_name="tamaño de letra",
            ),
        ),
        migrations.AlterField(
            model_name="perfil",
            name="tamano_botones",
            field=models.PositiveSmallIntegerField(
                choices=[
                    (56, "Normal (56 px)"),
                    (72, "Grande (72 px)"),
                    (88, "Muy grande (88 px)"),
                ],
                default=56,
                verbose_name="tamaño de los botones",
            ),
        ),
        migrations.RunPython(subir, bajar),
        migrations.AddConstraint(
            model_name="perfil",
            constraint=models.CheckConstraint(
                condition=Q(tamano_letra__in=[20, 24, 28, 32]),
                name="perfil_tamano_letra_valido",
            ),
        ),
        migrations.AddConstraint(
            model_name="perfil",
            constraint=models.CheckConstraint(
                condition=Q(tamano_botones__in=[56, 72, 88]),
                name="perfil_tamano_botones_valido",
            ),
        ),
    ]
