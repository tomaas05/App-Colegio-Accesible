"""Encuadre de las pantallas (decisión 0007, acta del 19/11): accesibilidad en navegador.

Cada pantalla, en los 6 tamaños de revisión (ayudas.RESOLUCIONES), con el perfil por defecto
y con el peor perfil (Sofía: letra 32, botones 88, alto contraste):
  - axe sin fallos (WCAG 2.2 AA);
  - sin desplazamiento: ni la página ni <main> (el estudiante nunca hace scroll);
  - nada fuera de la pantalla ni de su caja, y los elementos de una lista no se montan;
  - objetivos de 48 px o más;
  - con el peor perfil, ningún texto por debajo del 80 % de la letra del perfil.
Se lanzan con:  pytest -m e2e tests/e2e/test_encuadre.py
"""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.agenda import servicios
from apps.agenda.models import Ejecucion, EstadoEjecucion
from apps.centro import comedor
from apps.centro import servicios as centro
from apps.horario import servicios as horario
from apps.perfil.models import CATEGORIAS_PERFIL
from apps.usuarios.models import Clase, Estudiante, Usuario
from tests.e2e.ayudas import PEOR_PERFIL, RESOLUCIONES, con_sesion, revisar

pytestmark = pytest.mark.e2e

# Hugo tiene el perfil por defecto; Sofía, el peor.
ESTUDIANTES = {"defecto": "A04", "peor": PEOR_PERFIL}
# Visita al colegio (decisión 0008): el inicio con la semana y «Mi pantalla» (categorías y
# las opciones de una); «Mi semana» se ha retirado.
PANTALLAS_ESTUDIANTE = [
    "inicio",
    "mi-horario",
    "agenda",
    "tarea-en-curso",
    "tarea-antes-de-la-hora",
    "mi-pantalla",
    "mi-pantalla-letra",
    "mi-pantalla-colores",
    # HU-04-05: el temporizador, en tres categorías (la de dos preguntas es la más alta).
    "mi-pantalla-temporizador",
    "mi-pantalla-mostrar-temporizador",
    "como-me-siento",  # B09, HU-06-01 (decisión 0010)
]
# Pendiente de decidir con el dueño de la pantalla (Tomás): con letra 32 y botones de 88, la
# parte «Hacerla» de una tarea en marcha (pasos, el paso con «Hecho», el aviso y «No puedo
# hacerla») mide ella sola más que un móvil pequeño. Hoy se desplaza <main>, el último recurso
# de la decisión 0005. Para quitarlo hay que partir «Hacerla» en más pantallas.
PENDIENTES = {
    ("peor", "movil-360", "tarea-en-curso"),
    ("peor", "iphone-15-safari", "tarea-en-curso"),
}


def a_las(hora, minuto=0):
    return timezone.make_aware(datetime.combine(timezone.localdate(), time(hora, minuto)))


@pytest.fixture
def estudiante(request, datos, page, live_server, client, monkeypatch):
    """El estudiante del perfil pedido, a las 10:32, con «Lavarse las manos» empezada y
    permiso para cambiar todo su perfil (para ver «Mi pantalla»)."""
    monkeypatch.setattr(servicios, "ahora", lambda: a_las(10, 32))
    monkeypatch.setattr(horario, "ahora", lambda: a_las(10, 32))
    est = Estudiante.objects.get(codigo_estudiante=ESTUDIANTES[request.param])
    est.perfil.puede_cambiar = list(CATEGORIAS_PERFIL)
    est.perfil.save(update_fields=["puede_cambiar"])
    con_sesion(page, live_server, client, est.usuario)
    manos = est.asignaciones.get(tarea__nombre__icontains="manos")
    servicios.empezar(est, manos.pk, a_las(10, 30))
    return est


def mochila_hecha(est):
    """«Preparar la mochila» (9:00) hecha hoy, para preguntarle cómo se ha sentido (B09)."""
    mochila = est.asignaciones.get(tarea__nombre="Preparar la mochila")
    Ejecucion.objects.update_or_create(
        asignacion=mochila,
        fecha=timezone.localdate(),
        defaults={
            "estado": EstadoEjecucion.HECHA,
            "inicio_real": a_las(9, 1),
            "fin_real": a_las(9, 12),
        },
    )
    return mochila


def url_estudiante(est, pantalla):
    if pantalla == "como-me-siento":
        return reverse("seguimiento:emocion_tarea", args=[mochila_hecha(est).pk])
    manos = est.asignaciones.get(tarea__nombre__icontains="manos")
    cuento = est.asignaciones.get(tarea__nombre__icontains="cuento")
    mi_pantalla = reverse("perfil:mi_pantalla")
    return {
        "inicio": reverse("horario:inicio"),
        "mi-horario": reverse("horario:mi_horario"),
        "agenda": reverse("agenda:dia"),
        "tarea-en-curso": reverse("agenda:detalle", args=[manos.pk]),
        "tarea-antes-de-la-hora": reverse("agenda:detalle", args=[cuento.pk]),
        "mi-pantalla": mi_pantalla,
        "mi-pantalla-letra": mi_pantalla + "?categoria=tamano_letra",
        "mi-pantalla-colores": mi_pantalla + "?categoria=paleta",
        "mi-pantalla-temporizador": mi_pantalla + "?categoria=tipo_temporizador",
        "mi-pantalla-mostrar-temporizador": mi_pantalla + "?categoria=mostrar_temporizador",
    }[pantalla]


@pytest.mark.parametrize("pantalla", PANTALLAS_ESTUDIANTE)
@pytest.mark.parametrize("tamano", RESOLUCIONES)
@pytest.mark.parametrize("estudiante", ESTUDIANTES, indirect=True)
def test_pantallas_del_estudiante(request, live_server, page, estudiante, tamano, pantalla):
    perfil = "peor" if estudiante.codigo_estudiante == PEOR_PERFIL else "defecto"
    if (perfil, tamano, pantalla) in PENDIENTES:
        request.applymarker(
            pytest.mark.xfail(strict=True, reason="«Hacerla» no cabe en un móvil pequeño")
        )
    ancho, alto = RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + url_estudiante(estudiante, pantalla))
    revisar(page, letra=estudiante.codigo_estudiante == PEOR_PERFIL)


# --- El comedor del encargado (HU-05-04), que antes se rompía con letra grande ----------


@pytest.fixture
def encargado(request, datos, page, live_server, client, monkeypatch):
    """El estudiante del perfil pedido es hoy (un día lectivo) el encargado del comedor y ya
    ha marcado a dos compañeros: uno come y otro no."""
    hoy = timezone.localdate()
    dia = next(hoy + timedelta(days=n) for n in range(7) if (hoy + timedelta(days=n)).weekday() < 5)
    monkeypatch.setattr(centro, "hoy", lambda: dia)
    est = Estudiante.objects.select_related("usuario").get(
        codigo_estudiante=ESTUDIANTES[request.param]
    )
    centro.asignar_comedor(dia, est, time(13), time(14), Usuario.objects.get(username="admin"))
    comedor.marcar(est, Estudiante.objects.get(codigo_estudiante="A01"), True)
    comedor.marcar(est, Estudiante.objects.get(codigo_estudiante="A02"), False)
    con_sesion(page, live_server, client, est.usuario)
    return est


@pytest.mark.parametrize("pantalla", ["clases", "companeros"])
@pytest.mark.parametrize("tamano", RESOLUCIONES)
@pytest.mark.parametrize("encargado", ESTUDIANTES, indirect=True)
def test_comedor_del_encargado(live_server, page, encargado, tamano, pantalla):
    clase = Clase.objects.get(nombre="PTVAL 1")
    ruta = {
        "clases": reverse("centro:comedor_hoy"),
        "companeros": reverse("centro:comedor_clase", args=[clase.pk]),
    }[pantalla]
    ancho, alto = RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + ruta)
    revisar(page, letra=encargado.codigo_estudiante == PEOR_PERFIL)


def rutas_de_entrada():
    clase = Clase.objects.order_by("pk").first()
    return {
        "portada": "/",
        "clases": reverse("usuarios:clases"),
        "avatares": reverse("usuarios:avatares", args=[clase.pk]),
        "entrar-imagenes": reverse("usuarios:entrar_estudiante", args=["A04"]),
        "entrar-contrasena": reverse("usuarios:entrar_estudiante", args=["A02"]),
        "entrar-adulto": reverse("usuarios:entrar"),
    }


@pytest.mark.parametrize(
    "pantalla",
    ["portada", "clases", "avatares", "entrar-imagenes", "entrar-contrasena", "entrar-adulto"],
)
@pytest.mark.parametrize("tamano", RESOLUCIONES)
def test_pantallas_de_entrada(live_server, page, datos, tamano, pantalla):
    ancho, alto = RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + rutas_de_entrada()[pantalla])
    revisar(page)


def dia_incompleto():
    """El día de los datos de prueba con una sola clase terminada en el comedor."""
    from apps.centro.models import ClaseComedorTerminada

    fechas = list(ClaseComedorTerminada.objects.values_list("fecha", flat=True))
    return next(f for f in fechas if fechas.count(f) == 1).isoformat()


def rutas_de_adulto():
    clase = Clase.objects.order_by("pk").first()
    return {
        "comedor": ("admin", reverse("centro:comedor")),
        # HU-05-05: el día incompleto de los datos de prueba (con «Sin terminar» y «Sin marcar»).
        "listado-comedor": ("admin", f"{reverse('centro:comedor_listado')}?dia={dia_incompleto()}"),
        "horario-escolar": ("admin", reverse("horario:cargar") + f"?clase={clase.pk}"),
        "alumnos": ("tutor", reverse("perfil:lista")),
        "perfil-visual": ("tutor", reverse("perfil:editar", args=[PEOR_PERFIL])),
    }


@pytest.mark.parametrize(
    "pantalla", ["comedor", "listado-comedor", "horario-escolar", "alumnos", "perfil-visual"]
)
@pytest.mark.parametrize("tamano", RESOLUCIONES)
def test_pantallas_del_acta_de_adultos(live_server, page, client, datos, tamano, pantalla):
    usuario, ruta = rutas_de_adulto()[pantalla]
    con_sesion(page, live_server, client, Usuario.objects.get(username=usuario))
    ancho, alto = RESOLUCIONES[tamano]
    page.set_viewport_size({"width": ancho, "height": alto})
    page.goto(live_server.url + ruta)
    revisar(page)
