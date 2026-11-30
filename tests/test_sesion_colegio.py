"""Sesión con la profesora y el alumnado del colegio (acta en docs/actas/): sin navegador.

Cada prueba lleva el punto del acta (2.x: apuntes del alumnado; 3.x: de la profesora). Lo que
necesita navegador (flechas a los lados, foco, tamaños, que nada se desplace con el peor
perfil) está en tests/e2e/test_sesion_colegio.py.
"""

import re
from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios
from apps.centro import servicios as centro
from apps.horario import servicios as horario
from apps.horario.templatetags.reloj import franja, reloj
from apps.perfil.models import Perfil
from apps.usuarios.acceso import IMAGENES_POR_CONTRASENA
from apps.usuarios.models import Estudiante, ImagenAcceso, Usuario

pytestmark = pytest.mark.django_db


def a_las(hora, minuto=0, dia=None):
    dia = dia or timezone.localdate()
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


def un_lunes():
    hoy = timezone.localdate()
    return hoy - timedelta(days=hoy.weekday())


def est(codigo):
    return Estudiante.objects.select_related("usuario", "clase").get(codigo_estudiante=codigo)


@pytest.fixture
def lucia(datos, client):
    e = est("A01")
    client.force_login(e.usuario)
    return e


@pytest.fixture
def hora(monkeypatch):
    def fijar(h, m=0):
        monkeypatch.setattr(servicios, "ahora", lambda: a_las(h, m))

    return fijar


@pytest.fixture
def lunes_a_las(monkeypatch):
    """«Mi horario» de un lunes a la hora que se pida."""

    def fijar(h, m=0):
        monkeypatch.setattr(horario, "ahora", lambda: a_las(h, m, un_lunes()))

    return fijar


# --- 2.1 y 3.1 · Contraseña: menos opciones y menos información ---------------------------


def test_2_1_la_rejilla_tiene_6_imagenes_y_se_eligen_2(client, datos):
    assert IMAGENES_POR_CONTRASENA == 2
    assert ImagenAcceso.objects.filter(activa=True).count() == 6
    html = client.get(reverse("usuarios:entrar_estudiante", args=["A01"])).content.decode()
    assert "Elige tus 2 imágenes" in html
    assert 'data-rejilla-acceso="2"' in html  # usuarios.js no deja marcar una tercera
    # «Has elegido 0 de 2» solo se lee (se ve el ✓ de cada imagen elegida).
    assert 'class="contador visualmente-oculto"' in html


def test_2_1_entra_con_sus_2_imagenes(client, datos):
    ids = [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in ("sol", "perro")]
    respuesta = client.post(reverse("usuarios:entrar_estudiante", args=["A01"]), {"imagenes": ids})
    assert respuesta.status_code == 302


# --- 2.3 · «Mi horario» en dos pantallas: los días (solo iconos) y el horario de un día ---


def test_2_3_al_entrar_ve_la_pantalla_de_los_dias(client, datos, lunes_a_las):
    lunes_a_las(10, 30)
    ids = [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in ("perro", "sol")]
    respuesta = client.post(reverse("usuarios:entrar_estudiante", args=["A01"]), {"imagenes": ids})
    assert respuesta["Location"] == reverse("horario:mi_horario")
    html = client.get(respuesta["Location"]).content.decode()
    assert html.count('<a class="dia-elegir') == 5
    assert 'class="linea' not in html  # el horario de un día va en otra pantalla
    # Solo los iconos del colegio: el nombre de cada día no se ve, se lee.
    assert "mi-horario__dia-nombre" not in html
    assert '<span class="visualmente-oculto">Lunes, hoy</span>' in html
    assert html.count('aria-current="date"') == 1
    assert "Salir" in html and "Tareas de hoy" in html


def test_2_3_cada_dia_lleva_a_su_horario(client, lucia, lunes_a_las):
    lunes_a_las(10, 30)
    dias = client.get(reverse("horario:mi_horario")).content.decode()
    for n in range(1, 6):
        assert f'href="?dia={n}"' in dias
    html = client.get(reverse("horario:mi_horario"), {"dia": 2}).content.decode()
    assert '<ol class="linea mi-horario__linea" id="casillas"' in html
    # «‹ Días» vuelve a la primera pantalla.
    assert (
        f'href="{reverse("horario:mi_horario")}" aria-label="Días, volver a elegir el día"' in html
    )


def test_2_3_un_dia_que_no_es_lectivo_lleva_a_los_dias(client, lucia):
    for valor in ("6", "0", "abc"):
        html = client.get(reverse("horario:mi_horario"), {"dia": valor}).content.decode()
        assert 'class="dia-elegir' in html


# --- 3.2 · Reloj de agujas con la franja resaltada, en lugar de la hora encima ---


def test_3_2_el_reloj_resalta_la_franja_de_la_clase():
    # De 9:00 a 10:00: de 270° a 300° (cada hora, 30°), en el sentido de las agujas.
    assert franja(time(9), time(10)) == "M50 50 L6.0 50.0 A44 44 0 0 1 11.89 28.0 Z"
    # De 12:30 a 13:30 cruza las 12: sigue siendo un sector pequeño.
    assert " 0 0 1 " in franja(time(12, 30), time(13, 30))
    # Más de 6 horas: el arco grande.
    assert " 0 1 1 " in franja(time(8), time(15))


def test_3_2_las_agujas_marcan_la_hora_de_empezar():
    datos = reloj(time(9), time(10))
    assert datos["minutos"] == {"x": 50.0, "y": 28.0}  # la larga, a las 12
    assert datos["horas"]["x"] < 50 and datos["horas"]["y"] == 50.0  # la corta, a las 9
    # Solo 12, 3, 6 y 9, grandes (con los 12 no se leían en un reloj pequeño).
    assert [n["n"] for n in datos["numeros"]] == [12, 3, 6, 9]
    assert sum(1 for m in datos["marcas"] if m["grande"]) == 4 and len(datos["marcas"]) == 12


def test_3_2_cada_asignatura_lleva_su_reloj_y_la_hora_solo_se_lee(client, lucia, lunes_a_las):
    lunes_a_las(10, 30)
    html = client.get(reverse("horario:mi_horario"), {"dia": 1}).content.decode()
    casillas = list(horario.del_dia(lucia.clase, 1))
    assert html.count('<svg class="reloj-agujas"') == len(casillas) > 0
    assert "tarjeta__hora" not in html  # ya no va «De 9:00 a 10:00» encima
    primera = casillas[0].franja
    hora_leida = f"De {primera.hora_inicio:%H:%M} a {primera.hora_fin:%H:%M}"
    assert f'<span class="visualmente-oculto">{hora_leida}' in html


# --- 2.4.9 · Las asignaturas no parecen botones (no se pulsan: no son tareas) ---


def test_2_4_9_las_asignaturas_no_son_enlaces_ni_tarjetas(client, lucia, lunes_a_las):
    lunes_a_las(10, 30)
    html = client.get(reverse("horario:mi_horario"), {"dia": 1}).content.decode()
    linea = html.split('id="casillas"')[1].split("</ol>")[0]
    assert "<a " not in linea and "<button" not in linea
    assert 'class="tarjeta' not in linea and 'class="clase' in linea


# --- 2.4.3 · Muchas menos cosas por defecto y siempre clara la de ahora o la más cercana ---


def test_2_4_3_por_defecto_3_tarjetas_y_letra_24(datos):
    martina = Perfil.objects.get(estudiante__codigo_estudiante="A05")
    assert martina.max_tarjetas == 3 and martina.tamano_letra == 24


def test_2_4_3_mi_horario_respeta_el_maximo_de_tarjetas(client, lucia, lunes_a_las):
    lunes_a_las(10, 30)
    lucia.perfil.max_tarjetas = 2
    lucia.perfil.save()
    html = client.get(reverse("horario:mi_horario"), {"dia": 1}).content.decode()
    assert 'id="casillas" aria-labelledby="titulo" data-paginar data-max="2"' in html


def test_2_4_3_en_el_recreo_se_destaca_la_siguiente(client, lucia, lunes_a_las):
    lunes_a_las(11, 10)  # recreo, de 11:00 a 11:30
    html = client.get(reverse("horario:mi_horario"), {"dia": 1}).content.decode()
    assert "▶</span> Ahora" not in html
    assert html.count("›</span> Lo siguiente") == 1
    destacada = html.split("clase--destacada")[0].rsplit("<li", 1)[1]
    assert 'data-inicio="11:30"' in destacada and "data-pag-inicio" in destacada


def test_2_4_3_con_el_dia_acabado_se_abre_por_la_ultima(client, lucia, lunes_a_las):
    lunes_a_las(18, 0)
    html = client.get(reverse("horario:mi_horario"), {"dia": 1}).content.decode()
    assert "clase--destacada" not in html
    inicio = html.split("data-pag-inicio")[0].rsplit("<li", 1)[1]
    ultima = list(horario.del_dia(lucia.clase, 1))[-1].franja
    assert f'data-inicio="{ultima.hora_inicio:%H:%M}"' in inicio


def test_2_4_3_tareas_de_hoy_destaca_la_siguiente_si_no_hay_ahora(client, lucia, hora):
    hora(10, 50)  # entre «Lavarse las manos» y «Regar las plantas»
    html = client.get(reverse("agenda:dia")).content.decode()
    siguiente = html.split("›</span> Lo siguiente")[0].rsplit("<li", 1)[1]
    assert "Regar las plantas" in siguiente
    assert "tarjeta--ahora" in siguiente and "data-pag-inicio" in siguiente
    assert html.count("Lo siguiente") == 1


def test_2_4_3_tareas_de_hoy_con_el_dia_acabado_se_abre_por_la_ultima(client, lucia, hora):
    hora(23, 0)
    html = client.get(reverse("agenda:dia")).content.decode()
    assert html.count("data-pag-inicio") == 1
    assert 'data-pag-inicio data-inicio="20:00"' in html  # «Poner la mesa», la última


# --- 2.4 · Dentro de una tarea, sin etiquetas de «Pendiente»: solo la de ahora ---


def test_2_4_sin_etiqueta_pendiente_en_la_tarea_ni_en_sus_pasos(client, lucia, hora):
    hora(8, 0)
    mochila = lucia.asignaciones.get(tarea__nombre="Preparar la mochila")
    html = client.get(reverse("agenda:detalle", args=[mochila.pk])).content.decode()
    assert "chip--pendiente" not in html and "○</span> Pendiente" not in html
    # Se sigue leyendo.
    assert '<span class="visualmente-oculto">Pendiente</span>' in html


def test_2_4_sin_etiqueta_pendiente_en_tareas_de_hoy(client, lucia, hora):
    hora(10, 35)
    html = client.get(reverse("agenda:dia")).content.decode()
    assert "○</span> Pendiente" not in html
    assert html.count('<span class="visualmente-oculto">Pendiente</span>') == 3  # se leen
    assert "▶</span> Ahora" in html  # la de ahora sí


# --- 2.4.2 y 2.4.6 · Terminar y No puedo: dos botones grandes y una confirmación clara ---


def test_2_4_2_terminar_y_no_puedo_son_dos_botones_grandes(client, lucia, hora):
    hora(12, 5)
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))
    html = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    zona = html.split('class="zona-botones')[1].split("</div>\n  </div>")[0]
    assert zona.startswith(" zona-botones--dos")
    assert 'class="boton boton--principal boton--tarea"' in zona and "</span> Terminar</a>" in zona
    assert 'class="boton boton--no-puedo boton--tarea"' in zona
    assert "</span> No puedo hacerla</a>" in zona


def test_2_4_6_la_confirmacion_no_tiene_si_ni_no(client, lucia, hora):
    hora(12, 5)
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    servicios.empezar(lucia, regar.pk, a_las(12, 5))
    html = client.get(reverse("agenda:detalle", args=[regar.pk])).content.decode()
    for id_, confirma in (
        ("confirmar-fin", "He terminado"),
        ("confirmar-no-puedo", "No puedo hacerla"),
    ):
        ventana = html.split(f'id="{id_}"', 1)[1].split("</dialog>", 1)[0]
        assert f"</span> {confirma}</button>" in ventana
        assert "</span> Volver a la tarea</button>" in ventana
        assert ">Sí<" not in ventana and ">No<" not in ventana
        # El foco empieza en el que no cambia nada.
        assert ventana.index("autofocus") > ventana.index(confirma)


def test_2_4_6_sin_javascript_la_misma_pregunta_en_una_pagina(client, lucia, hora):
    hora(11, 50)
    regar = lucia.asignaciones.get(tarea__nombre="Regar las plantas")
    html = client.get(reverse("agenda:no_puedo", args=[regar.pk])).content.decode()
    assert "¿No puedes hacerla?" in html
    assert "</span> No puedo hacerla</button>" in html
    assert "</span> Volver a la tarea</a>" in html and ">No<" not in html


# --- 2.4.4 · Flechas a los lados en lugar de «Antes / Después» al pie ---


@pytest.mark.parametrize(
    "ruta, lista",
    [
        (reverse("agenda:dia"), "tareas"),
        (reverse("agenda:semana"), "semana"),
        (reverse("horario:mi_horario") + "?dia=1", "casillas"),
    ],
)
def test_2_4_4_flechas_a_los_lados(client, lucia, hora, ruta, lista):
    hora(10, 35)
    html = client.get(ruta).content.decode()
    antes = html.index(f'class="flecha-lado flecha-lado--antes" data-paginador="{lista}"')
    despues = html.index(f'class="flecha-lado flecha-lado--despues" data-paginador="{lista}"')
    # Orden del DOM = visual = barrido: ‹, la lista, ›.
    assert antes < html.index(f'id="{lista}"') < despues
    # En el móvil, juntas al pie.
    assert f'class="flechas-pie" data-paginador="{lista}"' in html
    assert "_paginador" not in html and f'data-paginador="{lista}" aria-label=' not in html


# --- 2.4.5 y 2.4.7 · Las tareas, a un botón grande con pictograma ---


def test_2_4_7_el_boton_de_tareas_lleva_pictograma(client, lucia, lunes_a_las):
    lunes_a_las(10, 30)
    for params in ({}, {"dia": 1}):
        html = client.get(reverse("horario:mi_horario"), params).content.decode()
        boton = html.split('class="boton boton--tareas"')[1].split("</a>")[0]
        assert f'href="{reverse("agenda:dia")}"' in html
        assert "img/pictogramas/mis-tareas" in boton and boton.endswith(" Tareas de hoy")


# --- 2.4.1 · Comedor: dos botones con icono y la marca pulsada ---


@pytest.fixture
def hugo_encargado(datos, client, monkeypatch):
    hoy = timezone.localdate() + timedelta(days=(2 - timezone.localdate().weekday()) % 7)
    monkeypatch.setattr(centro, "hoy", lambda: hoy)
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(13, 5, hoy))
    admin = Usuario.objects.get(username="admin")
    hugo = est("A04")
    centro.asignar_comedor(hoy, hugo, time(13), time(14), admin)
    client.force_login(hugo.usuario)
    return hugo


def test_2_4_1_cada_companero_tiene_come_y_no_come(client, hugo_encargado):
    clase = hugo_encargado.clase
    html = client.get(reverse("centro:comedor_clase", args=[clase.pk])).content.decode()
    # Un grupo por compañero con su nombre y dos botones con el pictograma del comedor.
    assert html.count('class="comedor__botones" role="group" aria-labelledby="marca-') == 6
    assert html.count("picto-comedor--tachado") == 6
    assert html.count("img/pictogramas/comedor") == 12
    # Como mucho las tarjetas a la vez del perfil (3 por defecto): menos paradas de barrido.
    assert 'id="companeros" aria-labelledby="titulo" data-paginar data-max="3"' in html
    url = reverse("centro:comedor_marcar", args=[clase.pk, "A02"])
    client.post(url, {"come": "0"})
    html = client.get(reverse("centro:comedor_clase", args=[clase.pk])).content.decode()
    mateo = html.split('id="marca-A02"')[1].split("</li>")[0]
    assert re.search(r'value="0" class="[^"]*" aria-pressed="true"', mateo)
    assert "comedor__companero--no-come" in html


# --- 2.4.8 · Perfil: cada tamaño de letra escrito con su tamaño ---


def test_2_4_8_cada_tamano_de_letra_se_ve_con_su_tamano(client, datos):
    client.force_login(Usuario.objects.get(username="tutor"))
    html = client.get(reverse("perfil:editar", args=["A01"])).content.decode()
    for valor in (16, 20, 24, 32):
        assert f'class="opcion__letra opcion__letra--{valor}">{valor} px</span>' in html
    assert "Cada opción está escrita con el tamaño que verá el alumno." in html
