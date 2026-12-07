"""Visita al colegio (30/11): lo que se puede comprobar sin navegador.

Las pruebas en navegador están en tests/e2e/test_visita_colegio.py.
"""

import pytest
from django.urls import reverse

from apps.tareas.models import PlanB, Tarea
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

BUSCAR = reverse("pictogramas:buscar")


def entrar(client, usuario):
    client.force_login(Usuario.objects.get(username=usuario))
    return client


# --- Plan B: el buscador de pictogramas de ARASAAC ---------------------------------


def test_el_buscador_respeta_el_campo_del_plan_b(client, datos, arasaac):
    html = (
        entrar(client, "tutor")
        .get(BUSCAR, {"q_picto": "perro", "campo": "arasaac_id_alternativa"})
        .content.decode()
    )
    # Los radios llevan el nombre del campo del plan B y el estado va a su región.
    assert 'name="arasaac_id_alternativa" value="2349"' in html
    assert 'id="estado-arasaac_id_alternativa"' in html
    assert "arasaac_id_tarea" not in html


def test_si_arasaac_falla_el_aviso_llega_a_la_region_del_plan_b(client, datos, arasaac):
    arasaac.lento()
    html = (
        entrar(client, "tutor")
        .get(BUSCAR, {"q_picto": "perro", "campo": "arasaac_id_alternativa"})
        .content.decode()
    )
    assert 'id="estado-arasaac_id_alternativa"' in html
    assert "Ahora no se puede buscar en ARASAAC" in html


def test_el_buscador_sigue_aceptando_q(client, datos, arasaac):
    html = entrar(client, "tutor").get(BUSCAR, {"q": "perro"}).content.decode()
    assert 'name="arasaac_id_tarea" value="2349"' in html


def test_un_campo_inventado_vuelve_al_de_la_tarea(client, datos, arasaac):
    html = (
        entrar(client, "tutor")
        .get(BUSCAR, {"q_picto": "perro", "campo": "<script>"})
        .content.decode()
    )
    assert 'name="arasaac_id_tarea"' in html and "<script>" not in html


def test_el_texto_del_buscador_de_pictogramas_no_filtra_la_biblioteca(client, datos, arasaac):
    """Antes, el texto del pictograma se llamaba «q» y filtraba la biblioteca del plan B."""
    regar = Tarea.objects.get(nombre="Regar las plantas")
    url = reverse("tareas:plan_b", args=[regar.pk])
    html = (
        entrar(client, "tutor")
        .post(
            url, {"accion": "crear", "nombre": "", "q_picto": "perro", "arasaac_id_alternativa": ""}
        )
        .content.decode()
    )
    assert "Ninguna tarea coincide" not in html
    assert "«perro»" not in html


def test_crear_una_alternativa_con_el_pictograma_buscado(client, datos, arasaac):
    regar = Tarea.objects.get(nombre="Regar las plantas")
    url = reverse("tareas:plan_b", args=[regar.pk])
    respuesta = entrar(client, "tutor").post(
        url,
        {
            "accion": "crear",
            "nombre": "Barrer el patio",
            "q_picto": "perro",
            "arasaac_id_alternativa": "2349",
        },
    )
    assert respuesta.status_code == 302
    nueva = Tarea.objects.get(nombre="Barrer el patio")
    assert nueva.imagen
    assert PlanB.objects.filter(tarea=regar, alternativa=nueva).exists()


# --- Tamaños más grandes y que se puedan ampliar sin fallos (decisión 0008) ---------------


def test_cada_tamano_del_perfil_tiene_su_regla_en_los_tokens():
    """Añadir un tamaño al modelo sin su regla en tokens.css dejaría la pantalla sin escalar."""
    from pathlib import Path

    from apps.perfil.models import TamanoBotones, TamanoLetra

    tokens = (Path(__file__).resolve().parent.parent / "static/css/tokens.css").read_text("utf-8")
    for valor in TamanoLetra.values:
        assert f'[data-letra="{valor}"] {{' in tokens, valor
    for valor in TamanoBotones.values:
        assert f'[data-botones="{valor}"] {{' in tokens, valor


def test_los_tamanos_suben_y_la_letra_maxima_sigue_en_32():
    from apps.perfil.models import Perfil, TamanoBotones, TamanoLetra

    assert TamanoLetra.values == [20, 24, 28, 32]
    assert TamanoBotones.values == [56, 72, 88]
    perfil = Perfil()
    assert (perfil.tamano_letra, perfil.tamano_botones) == (24, 56)


def test_letra_grande_se_marca_en_la_pagina_del_estudiante(client, datos):
    from apps.usuarios.models import Estudiante

    sofia = Estudiante.objects.get(codigo_estudiante="A03")  # letra 32
    hugo = Estudiante.objects.get(codigo_estudiante="A04")  # letra 24
    client.force_login(sofia.usuario)
    assert "data-letra-grande" in client.get(reverse("agenda:dia")).content.decode()
    client.force_login(hugo.usuario)
    assert "data-letra-grande" not in client.get(reverse("agenda:dia")).content.decode()


def test_ningun_css_depende_de_un_tamano_concreto():
    """Los ajustes de letra grande van con data-letra-grande, no con data-letra="24"…"""
    from pathlib import Path

    css = Path(__file__).resolve().parent.parent / "static/css"
    for archivo in css.glob("*.css"):
        if archivo.name == "tokens.css":
            continue
        texto = archivo.read_text("utf-8")
        assert "[data-letra=" not in texto and "[data-botones=" not in texto, archivo.name


def test_el_buscador_de_pictogramas_se_llama_q_picto():
    from pathlib import Path

    parcial = Path(__file__).resolve().parent.parent / (
        "apps/tareas/templates/tareas/_buscador_pictograma.html"
    )
    html = parcial.read_text("utf-8")
    assert 'name="q_picto"' in html and 'name="q"' not in html


# --- Reloj de agujas en lugar de «De 10:00 a 11:00» -----------------------------------------


def test_el_reloj_resalta_la_franja_de_la_hora():
    from datetime import time

    from apps.comun.templatetags.reloj import franja

    # De 10 a 11: el trozo empieza en las 10 y es pequeño (arco corto).
    trazo = franja(time(10), time(11))
    assert trazo.startswith("M 50 50 L ") and " 0 0 1 " in trazo
    # Cruza las 12 (11:30 a 12:30) sin dar la vuelta entera.
    assert " 0 0 1 " in franja(time(11, 30), time(12, 30))
    # Más de seis horas: el arco grande.
    assert " 0 1 1 " in franja(time(8), time(15))
    # Doce horas o más, la esfera entera; nada, ningún trozo.
    assert franja(time(8), time(20)).startswith("M 50 8 A 42 42 0 1 1")
    assert franja(time(10), time(10)) == ""


def test_el_reloj_se_lee_con_la_hora_y_no_lleva_comas_en_los_numeros():
    from datetime import time

    from django.template import Context, Template

    html = Template("{% load reloj %}{% reloj inicio fin %}").render(
        Context({"inicio": time(9, 30), "fin": time(10, 15)})
    )
    assert 'role="img"' in html and 'aria-label="De 09:30 a 10:15"' in html
    # Con el idioma español, Django escribiría 12,5 y el dibujo se rompería.
    dibujo = html[html.index("<svg") : html.index("</svg>")]
    assert "," not in dibujo


# --- Inicio del estudiante: la semana con solo los días (decisión 0008) -----------------


def a_las(dia, hora=10):
    from datetime import datetime, time

    from django.utils import timezone

    return timezone.make_aware(datetime.combine(dia, time(hora)))


def entrar_estudiante(client, codigo="A01"):
    from apps.usuarios.models import Estudiante

    estudiante = Estudiante.objects.get(codigo_estudiante=codigo)
    client.force_login(estudiante.usuario)
    return estudiante


def test_el_inicio_ensena_los_cinco_dias_y_hoy_bien_distinto(client, datos, monkeypatch):
    from datetime import date

    from apps.horario import servicios as horario

    monkeypatch.setattr(horario, "ahora", lambda: a_las(date(2026, 11, 18)))  # miércoles
    entrar_estudiante(client)
    html = client.get(reverse("horario:inicio")).content.decode()

    for numero in range(1, 6):
        assert f'href="{reverse("horario:mi_horario")}?dia={numero}"' in html
    assert html.count('aria-current="date"') == 1
    hoy = html[html.index('aria-current="date"') - 300 : html.index('aria-current="date"')]
    assert "?dia=3" in hoy and "Miércoles, hoy" in html
    assert "Esta semana" in html
    # Es la única pantalla del estudiante con la barra completa y «Salir».
    assert 'class="salir-est"' in html and "barra--sencilla" not in html


def test_en_fin_de_semana_el_inicio_ensena_la_semana_que_viene(client, datos, monkeypatch):
    from datetime import date

    from apps.horario import servicios as horario

    monkeypatch.setattr(horario, "ahora", lambda: a_las(date(2026, 11, 21)))  # sábado
    entrar_estudiante(client)
    html = client.get(reverse("horario:inicio")).content.decode()
    assert "La semana que viene" in html and 'aria-current="date"' not in html


def test_con_un_aviso_sin_ver_el_inicio_lo_ensena_primero(client, datos):
    from apps.comun.models import avisar

    estudiante = entrar_estudiante(client)
    avisar(estudiante.usuario, "Hoy no hay piscina.")
    respuesta = client.get(reverse("horario:inicio"))
    assert respuesta.status_code == 302 and respuesta["Location"] == reverse("agenda:dia")


def test_mi_pantalla_solo_sale_en_el_inicio_si_el_tutor_lo_permite(client, datos):
    estudiante = entrar_estudiante(client)
    url = reverse("perfil:mi_pantalla")
    assert url not in client.get(reverse("horario:inicio")).content.decode()
    estudiante.perfil.puede_cambiar = ["tema"]
    estudiante.perfil.save()
    assert f'href="{url}"' in client.get(reverse("horario:inicio")).content.decode()


def test_un_adulto_no_entra_en_el_inicio_del_estudiante(client, datos):
    respuesta = entrar(client, "tutor").get(reverse("horario:inicio"))
    assert respuesta.status_code in (302, 403)


# --- Contraseña: el administrador pone las 2 imágenes nuevas -------------------------------


def test_el_administrador_pone_las_dos_imagenes_nuevas_en_editar_cuenta(client, datos):
    from apps.usuarios.models import Estudiante, ImagenAcceso

    lucia = Estudiante.objects.select_related("usuario").get(codigo_estudiante="A01")
    url = reverse("usuarios:editar", args=[lucia.usuario.pk])
    admin = entrar(client, "admin")
    assert 'name="imagenes"' in admin.get(url).content.decode()

    ids = [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in ("gato", "luna")]
    datos_cuenta = {
        "nombre": "Lucía",
        "apellidos": lucia.usuario.last_name,
        "clase": lucia.clase_id,
        "estado": "activa",
    }
    # Una sola no vale; dos, sí (y vacío la deja como estaba).
    respuesta = admin.post(url, {**datos_cuenta, "imagenes": ids[:1]})
    assert "Elige 2 imágenes." in respuesta.content.decode()
    assert admin.post(url, {**datos_cuenta, "imagenes": ids}).status_code == 302
    client.logout()
    entrar_url = reverse("usuarios:entrar_estudiante", args=["A01"])
    assert client.post(entrar_url, {"imagenes": ids}).status_code == 302


# --- Perfil: lo que el alumno puede cambiar (decisión 0008, HU-04-05) -------------------


def datos_perfil(**cambios):
    from apps.perfil.models import Paleta, TamanoBotones, TamanoLetra, Tema, TipoLetra

    base = {
        "tema": Tema.CLARO,
        "paleta": Paleta.ESTANDAR,
        "tipo_letra": TipoLetra.NUNITO,
        "tamano_letra": TamanoLetra.MEDIANA,
        "tamano_botones": TamanoBotones.NORMAL,
        "usa_lector_pantalla": False,
    }
    base.update(cambios)
    return base


def test_el_tutor_ve_una_casilla_de_permiso_en_cada_categoria(client, datos):
    from apps.perfil.models import CATEGORIAS_PERFIL

    html = entrar(client, "tutor").get(reverse("perfil:editar", args=["A01"])).content.decode()
    for clave in CATEGORIAS_PERFIL:
        assert f'name="puede_cambiar" value="{clave}"' in html, clave
    assert 'name="permisos" value="todos"' in html and 'name="permisos" value="ninguno"' in html


def test_el_tutor_permite_algunas_categorias(client, datos):
    from apps.usuarios.models import Estudiante

    url = reverse("perfil:editar", args=["A01"])
    entrar(client, "tutor").post(url, datos_perfil(puede_cambiar=["paleta", "tema"]))
    perfil = Estudiante.objects.get(codigo_estudiante="A01").perfil
    assert perfil.puede_cambiar == ["tema", "paleta"]  # en el orden de la pantalla


@pytest.mark.parametrize("permisos, cuantas", [("todos", -1), ("ninguno", 0)])
def test_permitir_todo_o_nada_de_un_toque(client, datos, permisos, cuantas):
    from apps.perfil.models import CATEGORIAS_PERFIL
    from apps.usuarios.models import Estudiante

    cuantas = len(CATEGORIAS_PERFIL) if cuantas < 0 else cuantas

    url = reverse("perfil:editar", args=["A01"])
    tutor = entrar(client, "tutor")
    tutor.post(url, datos_perfil(puede_cambiar=["tema"], permisos=permisos))
    assert len(Estudiante.objects.get(codigo_estudiante="A01").perfil.puede_cambiar) == cuantas


def test_una_categoria_inventada_no_se_guarda(client, datos):
    from apps.usuarios.models import Estudiante

    url = reverse("perfil:editar", args=["A01"])
    respuesta = entrar(client, "tutor").post(url, datos_perfil(puede_cambiar=["contrasena"]))
    assert respuesta.status_code == 200  # el formulario vuelve con el error
    assert Estudiante.objects.get(codigo_estudiante="A01").perfil.puede_cambiar == []


def test_cada_opcion_del_perfil_lleva_su_vista_previa(client, datos):
    from apps.perfil.models import TamanoBotones, TamanoLetra, Tema

    html = entrar(client, "tutor").get(reverse("perfil:editar", args=["A01"])).content.decode()
    for valor in TamanoLetra.values:
        assert f'class="opcion__letra" data-letra="{valor}"' in html
    for valor in TamanoBotones.values:
        assert f'class="muestra-tam-boton" data-botones="{valor}"' in html
    for valor in Tema.values:
        assert f'class="muestra-color" data-tema="{valor}"' in html


# --- «Mi pantalla»: el alumno cambia lo que su tutor le deja ------------------------------


MI_PANTALLA = reverse("perfil:mi_pantalla")


def con_permiso(client, *claves, codigo="A01"):
    estudiante = entrar_estudiante(client, codigo)
    estudiante.perfil.puede_cambiar = list(claves)
    estudiante.perfil.save()
    return estudiante


def test_sin_permisos_mi_pantalla_no_se_abre(client, datos):
    entrar_estudiante(client)
    assert client.get(MI_PANTALLA).status_code == 403


def test_mi_pantalla_ensena_solo_las_categorias_permitidas(client, datos):
    con_permiso(client, "tema", "tamano_letra")
    html = client.get(MI_PANTALLA).content.decode()
    assert "?categoria=tema" in html and "?categoria=tamano_letra" in html
    assert "?categoria=paleta" not in html
    # Lo no permitido no se abre ni se cambia.
    assert client.get(MI_PANTALLA, {"categoria": "paleta"}).status_code == 403
    datos_post = {"categoria": "paleta", "campo": "paleta", "valor": "suave"}
    assert client.post(MI_PANTALLA, datos_post).status_code == 403


def test_tocar_una_opcion_la_guarda_al_momento(client, datos):
    estudiante = con_permiso(client, "tamano_letra")
    antes = estudiante.perfil.tema
    respuesta = client.post(
        MI_PANTALLA, {"categoria": "tamano_letra", "campo": "tamano_letra", "valor": "32"}
    )
    assert respuesta.status_code == 302
    assert respuesta["Location"] == f"{MI_PANTALLA}?categoria=tamano_letra&campo=tamano_letra"
    estudiante.perfil.refresh_from_db()
    assert estudiante.perfil.tamano_letra == 32 and estudiante.perfil.tema == antes
    html = client.get(respuesta["Location"]).content.decode()
    assert "Hecho: Muy grande (32 px)." in html and 'data-letra="32"' in html
    assert 'value="32" class="mi-pantalla__opcion mi-pantalla__opcion--elegida"' in html
    # Vuelve a la página de la opción que acaba de elegir (si no caben todas en una).
    inicio = html[html.index("data-pag-inicio") :]
    assert html.count("data-pag-inicio") == 1
    assert inicio.index('value="32"') < inicio.index("</button>")


def test_un_campo_de_otra_categoria_no_se_cambia(client, datos):
    con_permiso(client, "tema")
    datos_post = {"categoria": "tema", "campo": "paleta", "valor": "suave"}
    assert client.post(MI_PANTALLA, datos_post).status_code == 403


def test_una_opcion_que_no_existe_no_se_guarda(client, datos):
    estudiante = con_permiso(client, "tamano_letra")
    datos_post = {"categoria": "tamano_letra", "campo": "tamano_letra", "valor": "99"}
    assert client.post(MI_PANTALLA, datos_post).status_code == 400
    estudiante.perfil.refresh_from_db()
    assert estudiante.perfil.tamano_letra != 99


def test_el_temporizador_se_cambia_pregunta_a_pregunta(client, datos):
    # HU-04-05: «Mostrar u ocultar el temporizador» tiene dos preguntas; los avisos no salen.
    estudiante = con_permiso(client, "mostrar_temporizador")
    html = client.get(MI_PANTALLA, {"categoria": "mostrar_temporizador"}).content.decode()
    assert "Ver el tiempo al abrir una tarea" in html and "Poder esconder el tiempo" in html
    assert "Aviso cuando quedan 5 minutos" not in html
    datos_post = {
        "categoria": "mostrar_temporizador",
        "campo": "temporizador_visible",
        "valor": "0",
    }
    assert client.post(MI_PANTALLA, datos_post).status_code == 302
    estudiante.perfil.refresh_from_db()
    assert estudiante.perfil.temporizador_visible is False


def test_un_adulto_no_entra_en_mi_pantalla(client, datos):
    assert entrar(client, "tutor").get(MI_PANTALLA).status_code in (302, 403)


# --- Un buscador en todas las listas de los adultos (decisión 0008) -----------------------


def test_filtrar_no_mira_tildes_ni_mayusculas_y_admite_varias_palabras(datos):
    from apps.comun.buscar import filtrar
    from apps.usuarios.models import Estudiante

    todos = Estudiante.objects.all()
    campos = ["usuario__first_name", "usuario__last_name", "codigo_estudiante"]

    def nombres(texto):
        return {e.usuario.first_name for e in filtrar(todos, texto, campos)}

    assert nombres("lucia") == {"Lucía"}
    assert nombres("LUCÍA") == {"Lucía"}
    assert nombres("fernandez lucia") == {"Lucía"}  # en cualquier orden
    assert nombres("lucia moreno") == set()  # cada palabra tiene que estar
    assert nombres("a03") == {"Sofía"}  # también por código
    assert nombres("  ") == {e.usuario.first_name for e in todos}  # sin texto, todos
    assert nombres("100%") == set()  # % no es un comodín


def test_coincide_en_python_igual_que_en_la_base_de_datos():
    from apps.comun.buscar import coincide

    assert coincide("sofia ptval", "Sofía Moreno", "PTVAL 1")
    assert not coincide("sofia ptval 2", "Sofía Moreno", "PTVAL 1")
    assert coincide("", "lo que sea")


def test_alumnos_del_tutor_sin_tildes(client, datos):
    html = entrar(client, "tutor").get(reverse("perfil:lista"), {"q": "lucia"}).content.decode()
    assert "Lucía" in html and "Mateo" not in html


def test_biblioteca_con_varias_palabras_en_cualquier_orden(client, datos):
    html = entrar(client, "tutor").get(reverse("tareas:catalogo"), {"q": "plantas regar"})
    assert "Regar las plantas" in html.content.decode()


def test_tareas_planificadas_tienen_buscador(client, datos):
    tutor = entrar(client, "tutor")
    url = reverse("tareas:tareas_planificadas")
    html = tutor.get(url).content.decode()
    assert 'name="q"' in html and 'type="search"' in html
    html = tutor.get(url, {"q": "regar"}).content.decode()
    assert "Regar las plantas" in html and "Lavarse las manos" not in html
    # Al volver de «Modificar» se conserva lo buscado.
    assert 'name="f_q" value="regar"' in html


def test_seguimiento_de_hoy_tiene_buscador(client, datos):
    tutor = entrar(client, "tutor")
    url = reverse("seguimiento:hoy")
    html = tutor.get(url, {"q": "sofia"}).content.decode()
    assert 'role="search"' in html and "Sofía Moreno" in html and "Mateo García" not in html
    assert "1 resultado para «sofia»." in html
    html = tutor.get(url, {"q": "nadie"}).content.decode()
    assert "Ningún estudiante coincide con «nadie»." in html


def test_la_reprografia_tiene_buscador_si_hay_trabajos(client, datos):
    html = entrar(client, "admin").get(reverse("centro:reprografia")).content.decode()
    # Sin trabajos, no hay nada que buscar: el buscador no sale.
    assert ("Todavía no hay trabajos" in html) != ('aria-label="Buscar trabajo"' in html)


@pytest.mark.parametrize(
    "usuario, ruta, para",
    [
        ("admin", "centro:comedor", 'data-filtrar="id_'),  # con «abrir=comedor»
        ("admin", "centro:reprografia_nueva", 'data-filtrar="id_'),
        ("tutor", "tareas:asignar_tarea", 'data-filtrar="lista-estudiantes"'),
        ("admin", "horario:cargar", 'data-filtrar="asignatura"'),
    ],
)
def test_los_desplegables_largos_se_pueden_filtrar(client, datos, usuario, ruta, para):
    consulta = {"abrir": "comedor"} if ruta == "centro:comedor" else {}
    html = entrar(client, usuario).get(reverse(ruta), consulta).content.decode()
    assert para in html
    # Sin JavaScript no se ve (la lista está entera) y el campo no se envía.
    campo = html.index(para)
    hueco = html[html.rindex("data-filtrar-hueco", 0, campo) : campo]
    assert "hidden" in hueco and 'name="' not in hueco


def test_vinculos_filtra_tutor_y_familiar(client, datos):
    url = reverse("usuarios:vinculos") + "?estudiante=A01"
    html = entrar(client, "admin").get(url).content.decode()
    assert html.count("data-filtrar=") == 2


# --- Cómo se ve la hora (Perfil.muestra_hora) y el reloj que se amplía ---------------------


def horario_de(client, monkeypatch, codigo="A04", **perfil):
    """El «Mi horario» de un lunes a las 10:30 del estudiante, con su perfil cambiado.

    El lunes y la hora se fijan: si no, la prueba dependería del día en que se lance (en fin de
    semana o de martes a viernes, el lunes de quien rellena su horario no es «hoy»)."""
    from datetime import date, datetime, time

    from django.utils import timezone

    from apps.agenda import servicios as agenda
    from apps.horario import servicios as horario
    from apps.usuarios.models import Estudiante

    momento = timezone.make_aware(datetime.combine(date(2026, 11, 16), time(10, 30)))  # lunes
    monkeypatch.setattr(horario, "ahora", lambda: momento)
    monkeypatch.setattr(agenda, "ahora", lambda: momento)

    estudiante = Estudiante.objects.get(codigo_estudiante=codigo)
    for campo, valor in perfil.items():
        setattr(estudiante.perfil, campo, valor)
    estudiante.perfil.save()
    client.force_login(estudiante.usuario)
    return client.get(reverse("horario:mi_horario"), {"dia": 1}).content.decode()


@pytest.mark.parametrize(
    "modo, dibujo, numeros",
    [
        ("reloj", True, False),
        ("numero", False, True),
        ("ambos", True, True),
        ("ninguno", False, False),
    ],
)
def test_el_tutor_elige_como_se_ve_la_hora(
    client, horario_de_clase, monkeypatch, modo, dibujo, numeros
):
    html = horario_de(client, monkeypatch, muestra_hora=modo)
    assert ('class="reloj-agujas__dibujo"' in html) is dibujo
    assert ('class="reloj-agujas__texto"' in html) is numeros
    # Siempre se puede saber la hora (a la vista o con lector de pantalla).
    assert "09:00" in html and "10:00" in html
    if modo in ("reloj", "ambos"):
        assert 'aria-label="De 09:00 a 10:00"' in html
    if modo == "ninguno":
        assert '<span class="visualmente-oculto">De 09:00 a 10:00</span>' in html
    # Solo se amplía si hay reloj.
    assert ("data-reloj-ampliable" in html) is dibujo


def test_por_defecto_el_reloj_y_en_mi_horario_se_puede_ampliar(
    client, horario_de_clase, monkeypatch
):
    html = horario_de(client, monkeypatch)
    assert 'class="reloj-agujas__dibujo"' in html and 'class="reloj-agujas__texto"' not in html
    assert 'data-reloj-ampliable data-reloj-titulo="Matemáticas"' in html


def test_un_adulto_sin_perfil_ve_el_reloj_y_los_numeros():
    from datetime import time

    from django.template import Context, Template

    html = Template("{% load reloj %}{% reloj inicio fin %}").render(
        Context({"inicio": time(9), "fin": time(10)})
    )
    assert "reloj-agujas__dibujo" in html and "reloj-agujas__texto" in html


def test_en_tareas_de_hoy_el_reloj_no_se_amplia_y_en_la_tarea_si(client, datos):
    """La tarjeta es un enlace: un botón dentro no vale. Dentro de la tarea, sí se amplía."""
    from apps.usuarios.models import Estudiante

    hugo = Estudiante.objects.get(codigo_estudiante="A04")
    client.force_login(hugo.usuario)
    assert "data-reloj-ampliable" not in client.get(reverse("agenda:dia")).content.decode()
    manos = hugo.asignaciones.get(tarea__nombre__icontains="manos")
    html = client.get(reverse("agenda:detalle", args=[manos.pk])).content.decode()
    assert 'data-reloj-ampliable data-reloj-titulo="Lavarse las manos"' in html


@pytest.mark.parametrize("quien", ["rellena", "clase"])
def test_mi_horario_respeta_el_maximo_de_tarjetas(client, datos, monkeypatch, quien):
    """Lo rellene él (decisión 0009) o vea el de su clase, no más tarjetas que su máximo."""
    from apps.perfil.models import HorarioDelDia

    hugo = {"horario_del_dia": HorarioDelDia.ALUMNO if quien == "rellena" else HorarioDelDia.CLASE}
    assert 'data-max="3"' in horario_de(client, monkeypatch, **hugo)  # por defecto, 3
    assert 'data-max="1"' in horario_de(client, monkeypatch, max_tarjetas=1, **hugo)
    con_baja = horario_de(client, monkeypatch, baja_sobrecarga_sensorial=True, **hugo)
    assert 'data-max="1"' in con_baja


def test_con_el_dia_acabado_mi_horario_se_abre_por_la_ultima(client, horario_de_clase, monkeypatch):
    from datetime import date

    from apps.horario import servicios as horario
    from apps.usuarios.models import Estudiante

    monkeypatch.setattr(horario, "ahora", lambda: a_las(date(2026, 11, 16), 20))  # lunes
    client.force_login(Estudiante.objects.get(codigo_estudiante="A04").usuario)
    html = client.get(reverse("horario:mi_horario")).content.decode()
    lis = html.split('id="casillas"')[1].split("</ol>")[0].split("<li ")[1:]
    assert "data-pag-inicio" in lis[-1] and not any("data-pag-inicio" in li for li in lis[:-1])


def test_el_tutor_cambia_como_se_ve_la_hora_con_su_muestra(client, datos):
    from apps.usuarios.models import Estudiante

    tutor = entrar(client, "tutor")
    html = tutor.get(reverse("perfil:editar", args=["A01"])).content.decode()
    assert 'data-abrir="hora"' in html and "Cómo se ve la hora" in html
    assert html.count('class="muestra-hora"') == 3  # reloj, números y los dos («Sin hora», no)
    tutor.post(reverse("perfil:editar", args=["A01"]), datos_perfil(muestra_hora="numero"))
    assert Estudiante.objects.get(codigo_estudiante="A01").perfil.muestra_hora == "numero"


def test_si_se_le_deja_el_alumno_cambia_como_ve_la_hora(client, datos):
    estudiante = con_permiso(client, "hora")
    html = client.get(MI_PANTALLA, {"categoria": "hora"}).content.decode()
    assert "Reloj de agujas" in html and 'class="muestra-hora"' in html
    datos_post = {"categoria": "hora", "campo": "muestra_hora", "valor": "ambos"}
    assert client.post(MI_PANTALLA, datos_post).status_code == 302
    estudiante.perfil.refresh_from_db()
    assert estudiante.perfil.muestra_hora == "ambos"


def test_la_contrasena_no_ensena_el_contador_pero_si_el_aviso():
    from pathlib import Path

    plantilla = Path(__file__).resolve().parent.parent / (
        "apps/usuarios/templates/usuarios/entrar_estudiante.html"
    )
    html = plantilla.read_text("utf-8")
    assert 'class="contador visualmente-oculto" data-contador' in html
    assert 'class="contador contador--aviso" data-contador-aviso' in html


# --- Ajustes que no hacían lo que decían (revisión del 01/12) ------------------------------
# Cada prueba se escribió antes del arreglo y fallaba: así se comprobó que el fallo existía.


# 1 · «La semana completa» hacía lo mismo que «Todo el día» con «Mi semana» retirada.


def test_con_mi_semana_retirada_el_tutor_no_ve_la_semana_completa(client, datos):
    html = entrar(client, "tutor").get(reverse("perfil:editar", args=["A01"])).content.decode()
    assert 'name="alcance_agenda" value="dia"' in html
    assert 'name="alcance_agenda" value="semana"' not in html


def test_quien_tenia_la_semana_completa_ve_todo_el_dia_elegido(client, datos):
    from apps.usuarios.models import Estudiante

    perfil = Estudiante.objects.get(codigo_estudiante="A01").perfil
    perfil.alcance_agenda = "semana"
    perfil.save()
    import re

    html = entrar(client, "tutor").get(reverse("perfil:editar", args=["A01"])).content.decode()
    radio = re.search(r'<input[^>]*name="alcance_agenda"[^>]*value="dia"[^>]*>', html).group(0)
    assert "checked" in radio  # se ve «Todo el día» elegido, que es lo que ve
    assert 'data-valor-de="alcance_agenda">Todo el día<' in html


def test_en_mi_pantalla_tampoco_sale_la_semana_completa(client, datos):
    con_permiso(client, "alcance_agenda")
    html = client.get(MI_PANTALLA, {"categoria": "alcance_agenda"}).content.decode()
    assert 'name="valor" value="dia"' in html and 'name="valor" value="semana"' not in html
    datos_post = {"categoria": "alcance_agenda", "campo": "alcance_agenda", "valor": "semana"}
    assert client.post(MI_PANTALLA, datos_post).status_code == 400


def test_si_vuelve_mi_semana_vuelve_la_semana_completa(client, datos, monkeypatch):
    from apps.agenda import views as agenda_views

    monkeypatch.setattr(agenda_views, "SEMANA_ACTIVA", True)
    html = entrar(client, "tutor").get(reverse("perfil:editar", args=["A01"])).content.decode()
    assert 'name="alcance_agenda" value="semana"' in html


# 3 · El alumno que entra con contraseña no podía tener una nueva, ni cambiar cómo entra.


def editar_alumno(client, codigo, **cambios):
    from apps.usuarios.models import Estudiante

    estudiante = Estudiante.objects.select_related("usuario").get(codigo_estudiante=codigo)
    datos_cuenta = {
        "nombre": estudiante.usuario.first_name,
        "apellidos": estudiante.usuario.last_name,
        "clase": estudiante.clase_id,
        "estado": "activa",
    }
    datos_cuenta.update(cambios)
    url = reverse("usuarios:editar", args=[estudiante.usuario.pk])
    return entrar(client, "admin").post(url, datos_cuenta)


def entra_con(codigo, **credenciales):
    from django.test import Client

    url = reverse("usuarios:entrar_estudiante", args=[codigo])
    return Client().post(url, credenciales).status_code == 302


def ids_de(*palabras):
    from apps.usuarios.models import ImagenAcceso

    return [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in palabras]


def test_editar_cuenta_de_un_alumno_deja_elegir_como_entra(client, datos):
    from apps.usuarios.models import Estudiante

    mateo = Estudiante.objects.get(codigo_estudiante="A02")  # entra con contraseña
    url = reverse("usuarios:editar", args=[mateo.usuario.pk])
    html = entrar(client, "admin").get(url).content.decode()
    assert 'name="metodo_acceso"' in html and 'name="contrasena_estudiante"' in html
    assert 'name="imagenes"' in html  # por si pasa a entrar con imágenes


def test_al_alumno_con_contrasena_se_le_pone_una_nueva(client, datos):
    respuesta = editar_alumno(
        client, "A02", metodo_acceso="contrasena", contrasena_estudiante="mateo2027"
    )
    assert respuesta.status_code == 302
    assert entra_con("A02", password="mateo2027") and not entra_con("A02", password="mateo2026")


def test_sin_escribir_nada_la_contrasena_se_queda_como_estaba(client, datos):
    assert editar_alumno(client, "A02", metodo_acceso="contrasena").status_code == 302
    assert entra_con("A02", password="mateo2026")


def test_un_alumno_pasa_de_imagenes_a_contrasena(client, datos):
    from apps.usuarios.models import Estudiante

    respuesta = editar_alumno(
        client, "A01", metodo_acceso="contrasena", contrasena_estudiante="lucia2026"
    )
    assert respuesta.status_code == 302
    assert Estudiante.objects.get(codigo_estudiante="A01").perfil.metodo_acceso == "contrasena"
    assert entra_con("A01", password="lucia2026")
    assert not entra_con("A01", imagenes=ids_de("perro", "sol"))


def test_un_alumno_pasa_de_contrasena_a_imagenes(client, datos):
    respuesta = editar_alumno(
        client, "A02", metodo_acceso="imagenes", imagenes=ids_de("gato", "sol")
    )
    assert respuesta.status_code == 302
    assert entra_con("A02", imagenes=ids_de("sol", "gato"))
    assert not entra_con("A02", password="mateo2026")


def test_al_cambiar_como_entra_hay_que_poner_la_nueva(client, datos):
    """Sin imágenes o sin contraseña nuevas no podría entrar: no se guarda y se dice por qué."""
    from apps.usuarios.models import Estudiante

    a_imagenes = editar_alumno(client, "A02", metodo_acceso="imagenes")
    assert a_imagenes.status_code == 200 and "Elige 2 imágenes." in a_imagenes.content.decode()
    a_contrasena = editar_alumno(client, "A01", metodo_acceso="contrasena")
    assert a_contrasena.status_code == 200
    assert "Escribe su contraseña." in a_contrasena.content.decode()
    assert Estudiante.objects.get(codigo_estudiante="A01").perfil.metodo_acceso == "imagenes"
    assert Estudiante.objects.get(codigo_estudiante="A02").perfil.metodo_acceso == "contrasena"


def test_una_contrasena_de_alumno_demasiado_corta_no_vale(client, datos):
    respuesta = editar_alumno(client, "A02", metodo_acceso="contrasena", contrasena_estudiante="ab")
    assert "al menos 4 caracteres" in respuesta.content.decode()
    assert entra_con("A02", password="mateo2026")
