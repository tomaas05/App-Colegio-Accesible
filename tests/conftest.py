import os

import pytest

# Playwright (síncrono) y el servidor de pruebas de Django comparten hilo en
# las pruebas e2e; sin esto Django protesta con SynchronousOnlyOperation.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@pytest.fixture(autouse=True)
def media_temporal(settings, tmp_path):
    """Las imágenes que se suben en las pruebas van a una carpeta temporal."""
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def datos(db):
    """Base de datos con los datos de prueba del comando cargar_datos_prueba."""
    from django.core.management import call_command

    call_command("cargar_datos_prueba", verbosity=0)


@pytest.fixture(autouse=True)
def sin_pregunta_del_dia(request, monkeypatch):
    """HU-06-01: cuando al estudiante ya no le queda nada por hacer hoy, su inicio y «Tareas de
    hoy» llevan antes a «¿Cómo ha ido el día?». Los datos de prueba son de hoy: pasada la última
    tarea, el día sale acabado y esas pantallas redirigen, así que las pruebas fallaban según la
    hora a la que se pasaran (la CI, por la tarde). Solo las de HU-06-01 (marca
    `pregunta_del_dia`) dejan la pregunta, y ellas fijan la hora."""
    if request.node.get_closest_marker("pregunta_del_dia"):
        return
    from types import SimpleNamespace

    from apps.seguimiento import middleware

    # Se cambia el nombre que mira el middleware en cada petición (no el método: el servidor
    # de las pruebas e2e monta la cadena de middlewares una vez por sesión).
    nunca = SimpleNamespace(hay_que_preguntar_el_dia=lambda *a, **k: False)
    monkeypatch.setattr(middleware, "emociones", nunca)


@pytest.fixture(autouse=True)
def cache_limpia():
    """La caché (búsquedas de pictogramas, límite de peticiones) empieza vacía en cada prueba."""
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def arasaac(monkeypatch):
    """ARASAAC de mentira: ninguna prueba sale a Internet (decisión 0004)."""
    from apps.comun import pictogramas

    from .arasaac_falso import ArasaacFalso

    falso = ArasaacFalso()
    monkeypatch.setattr(pictogramas.requests, "get", falso.get)
    return falso


@pytest.fixture(autouse=True)
def sin_internet(request, monkeypatch):
    """Si una prueba intenta salir a ARASAAC sin el fixture `arasaac`, falla con un aviso claro."""
    if "arasaac" in request.fixturenames:
        return
    from apps.comun import pictogramas

    def prohibido(url, **opciones):
        raise AssertionError(f"Esta prueba ha intentado salir a Internet: {url}")

    monkeypatch.setattr(pictogramas.requests, "get", prohibido)


@pytest.fixture
def horario_de_clase(datos):
    """Todos los alumnos ven en «Mi horario» el horario de su clase.

    Desde la sesión con la profesora del 03/12 (decisión 0009), por defecto cada alumno
    rellena su horario del día. Las pruebas del horario de la clase (HU-03-11) lo cambian.
    """
    from apps.perfil.models import HorarioDelDia, Perfil

    Perfil.objects.update(horario_del_dia=HorarioDelDia.CLASE)


@pytest.fixture(autouse=True)
def _posicion_de_los_botones(monkeypatch):
    """HU-04-06: con DESPEGA_POSICION_BOTONES=arriba, todas las pruebas ven a todos los
    estudiantes con los botones arriba. Así las de navegador que ya hay (axe, encuadre,
    tamaños, sin desplazamiento) comprueban también esa posición:

        DESPEGA_POSICION_BOTONES=arriba pytest -m e2e
    """
    posicion = os.environ.get("DESPEGA_POSICION_BOTONES")
    if posicion:
        from apps.perfil.models import Perfil

        monkeypatch.setattr(Perfil, "posicion_efectiva", property(lambda self: posicion))
