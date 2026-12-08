# Generated for HU-07-06 (AGENDA-107): elegir el tipo de temporizador y de aviso

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("perfil", "0012_dividir_permiso_temporizador"),
    ]

    operations = [
        migrations.AddField(
            model_name="perfil",
            name="tipo_aviso",
            field=models.CharField(
                choices=[
                    ("visual_sonido", "Visual y sonido"),
                    ("visual", "Solo visual"),
                    ("visual_voz", "Visual y voz"),
                ],
                default="visual_sonido",
                max_length=15,
                verbose_name="tipo de aviso",
            ),
        ),
    ]
