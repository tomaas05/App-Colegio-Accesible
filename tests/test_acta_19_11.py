"""Acta del 19/11: lo que se puede comprobar sin navegador (marcado y CSS).

Las pruebas en navegador están en tests/e2e/test_acta_19_11.py y test_encuadre.py.
"""

import re
from pathlib import Path

import pytest
from django.urls import reverse

from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

RAIZ = Path(__file__).resolve().parent.parent
CSS = RAIZ / "static" / "css"


# --- Decisión 0007: la letra sale del perfil ---


def test_ningun_componente_pone_la_letra_en_px_ni_en_rem():
    """Un font-size en rem o px no crece con la letra del perfil (data-letra)."""
    malos = []
    for archivo in CSS.glob("*.css"):
        for n, linea in enumerate(archivo.read_text("utf-8").splitlines(), 1):
            m = re.search(r"font-size:\s*([^;]+);", linea)
            if m and re.search(r"\d(px|rem)\b", m.group(1)) and "clamp(" not in m.group(1):
                malos.append(f"{archivo.name}:{n}: {m.group(1)}")
    assert not malos, "\n".join(malos)


def test_la_escala_de_letra_se_recalcula_donde_cambia_el_perfil():
    tokens = (CSS / "tokens.css").read_text("utf-8")
    assert (
        ":root,\n[data-letra] {\n  --letra-xs: max(1rem, calc(var(--tamano-base) * 0.8));" in tokens
    )


def test_sin_order_ni_lazy_load():
    for archivo in CSS.glob("*.css"):
        assert not re.search(r"(^|[\s;{])order:", archivo.read_text("utf-8")), archivo.name
    for plantilla in RAIZ.glob("**/templates/**/*.html"):
        assert 'loading="lazy"' not in plantilla.read_text("utf-8"), plantilla


def test_el_alto_de_pantalla_es_dvh_con_respaldo_vh():
    base = (CSS / "base.css").read_text("utf-8")
    assert "height: 100vh; /* respaldo */\n  height: 100dvh;" in base


# --- d · Temporizador del perfil visual en grupos con título ---
# HU-04-05 (AGENDA-250, boceto B55): cada grupo es ya su propia categoría, con su legend; los
# avisos y la baja sobrecarga, aparte y sin casilla de «puede cambiarlo».


def test_d_el_temporizador_va_en_grupos_con_legend(client, datos):
    client.force_login(Usuario.objects.get(username="tutor"))
    html = client.get(reverse("perfil:editar", args=["A01"])).content.decode()

    def panel(clave):
        trozo = html[html.index(f'data-panel="{clave}"') :]
        return trozo[: trozo.index("</fieldset>")]

    grupos = {
        "tipo_temporizador": ("Tipo de temporizador", ["tipo_temporizador"]),
        "mostrar_temporizador": (
            "Mostrar u ocultar el temporizador",
            ["temporizador_visible", "puede_ocultar_temporizador"],
        ),
        "sonidos": ("Sonidos", ["sonidos_activos"]),
        "avisos": ("Avisos", ["aviso_5_min", "aviso_1_min", "aviso_antes_de_empezar"]),
        "baja_sobrecarga": ("Baja sobrecarga sensorial", ["baja_sobrecarga_sensorial"]),
    }
    for clave, (legend, campos) in grupos.items():
        trozo = panel(clave)
        assert f"<legend>{legend}</legend>" in trozo, clave
        for campo in campos:
            assert f'name="{campo}"' in trozo, (clave, campo)
        con_casilla = clave not in ("avisos", "baja_sobrecarga")
        assert (f'name="puede_cambiar" value="{clave}"' in trozo) is con_casilla, clave
    assert panel("tipo_temporizador").count('type="radio"') == 3
    assert 'role="radiogroup"' not in panel("tipo_temporizador")  # el fieldset ya agrupa


# --- g · «Salir» del estudiante con un SVG, no con un glifo que en Android no existe ---


def test_g_salir_lleva_un_dibujo_y_no_un_glifo(client, datos):
    """Visita al colegio (decisión 0008): «Salir» está en el inicio y lleva el pictograma de
    ARASAAC, como los demás botones de volver (antes, un SVG; al principio, el glifo ⏻)."""
    from apps.usuarios.models import Estudiante

    client.force_login(Estudiante.objects.get(codigo_estudiante="A03").usuario)
    html = client.get(reverse("horario:inicio")).content.decode()
    salir = html[html.index('<form class="salir-est"') :]
    salir = salir[: salir.index("</form>")]
    assert "img/pictogramas/salir.png" in salir and 'alt=""' in salir
    assert "Salir</button>" in salir
    assert "⏻" not in (CSS / "tokens.css").read_text("utf-8")


# --- j · Todos los «Quitar» son papeleras con su nombre accesible ---

PLANTILLAS_QUITAR = [
    "apps/centro/templates/centro/comedor.html",
    "apps/centro/templates/centro/reprografia_form.html",
    "apps/horario/templates/horario/cargar.html",
    "apps/tareas/templates/tareas/_paso.html",
    "apps/usuarios/templates/usuarios/mis_estudiantes.html",
    "apps/usuarios/templates/usuarios/vinculos.html",
]


@pytest.mark.parametrize("ruta", PLANTILLAS_QUITAR)
def test_j_quitar_es_una_papelera_con_nombre(ruta):
    html = (RAIZ / ruta).read_text("utf-8")
    botones = re.findall(r"<button[^>]*boton--papelera[^>]*>.*?</button>", html, re.S)
    assert botones, ruta
    for boton in botones:
        assert 'nombre="papelera"' in boton
        assert '<span class="visualmente-oculto">Quitar ' in boton  # nombre: «Quitar …»
        assert ">Quitar<" not in boton and ">Quitar " not in boton.split("visualmente-oculto")[0]
    # Ningún «Quitar» de texto queda suelto (salvo «Quitar filtros», que no borra nada).
    assert not re.search(r'(?<!"visualmente-oculto")>\s*Quitar\b', html)


def test_j_la_papelera_usa_el_rojo_de_la_paleta_y_mide_48():
    base = (CSS / "base.css").read_text("utf-8")
    regla = base[base.index(".boton--papelera {") :]
    regla = regla[: regla.index("}")]
    assert "min-width: var(--toque);" in regla and "min-height: var(--toque);" in regla
    assert "color: var(--error);" in regla and "border: 2px solid var(--error);" in regla
