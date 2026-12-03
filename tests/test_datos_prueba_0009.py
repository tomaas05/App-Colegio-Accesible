"""Los datos de prueba de la decisión 0009 (para probar a mano lo que pidió la profesora).

- Lucía y Hugo, con «Mi horario» vacío; Mateo, relleno; Martina ve el horario de su clase.
- «Preparar la mochila» tiene 4 pasos.
- Con --tarea-ahora, a Hugo una tarea dentro de 6 minutos: al minuto le sale el aviso.
"""

from datetime import datetime, time, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.agenda import servicios as agenda
from apps.horario.models import ActividadDelDia
from apps.perfil.models import HorarioDelDia
from apps.tareas.models import Tarea
from apps.usuarios.models import Estudiante

pytestmark = pytest.mark.django_db

HOY = timezone.localdate()
# El día que rellena el comando: hoy si es lectivo; si no, el lunes que viene.
DIA = HOY + timedelta(days=(7 - HOY.weekday()) % 7 if HOY.weekday() >= 5 else 0)


def est(codigo):
    return Estudiante.objects.get(codigo_estudiante=codigo)


def test_un_horario_vacio_otro_relleno_y_otro_de_clase(datos):
    assert not ActividadDelDia.objects.filter(estudiante=est("A01")).exists()
    assert not ActividadDelDia.objects.filter(estudiante=est("A04")).exists()
    de_mateo = ActividadDelDia.objects.filter(estudiante=est("A02"), fecha=DIA)
    assert [a.asignatura.nombre for a in de_mateo.order_by("hora_inicio")] == [
        "Asamblea",
        "Matemáticas",
        "Recreo",
        "Música",
    ]
    assert est("A01").perfil.horario_del_dia == HorarioDelDia.ALUMNO
    assert est("A05").perfil.horario_del_dia == HorarioDelDia.CLASE  # Martina


def test_la_mochila_tiene_4_pasos(datos):
    assert Tarea.objects.get(nombre="Preparar la mochila").pasos.count() == 4


def test_con_tarea_ahora_hugo_tiene_una_tarea_en_6_minutos_y_le_llega_el_aviso(datos, monkeypatch):
    lunes = HOY + timedelta(days=(7 - HOY.weekday()) % 7 or 7)  # un día lectivo cualquiera
    momento = timezone.make_aware(datetime.combine(lunes, time(10, 0)))
    real = timezone.localtime
    monkeypatch.setattr(
        timezone, "localtime", lambda valor=None, zona=None: real(valor or momento, zona)
    )
    call_command("cargar_datos_prueba", tarea_ahora=True, verbosity=0)
    hugo = est("A04")
    nueva = hugo.asignaciones.get(vigencia_desde=lunes, tarea__nombre="Preparar la mochila")
    assert (nueva.hora_inicio, nueva.hora_fin) == (time(10, 6), time(10, 16))
    # Al minuto de cargar los datos, «En 5 minutos: Preparar la mochila».
    t = agenda.tarea_que_va_a_empezar(hugo, momento + timedelta(minutes=1))
    assert t.asignacion == nueva
    assert agenda.minutos_para_empezar(t) == 5
