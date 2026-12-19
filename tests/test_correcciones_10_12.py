"""Reunión del 10/12 · Correcciones tras probar la app en un móvil, un iPad y un ordenador.

La sesión (puntos 1.1 y 1.2) tiene sus pruebas en test_sesion.py. Ninguna prueba depende de
la fecha ni de la hora reales.
"""

from datetime import time, timedelta
from pathlib import Path

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.centro import visitas
from apps.centro.models import AulaVisita
from apps.perfil import colores
from apps.perfil.models import Paleta
from apps.tareas import planificacion
from apps.tareas.models import (
    Ambito,
    Asignacion,
    ExcepcionAsignacion,
    PermisoOcio,
    Tarea,
    TipoExcepcion,
)
from apps.usuarios.models import Clase, Estudiante, Usuario
from apps.usuarios.navegacion import OPCIONES_POR_ROL

pytestmark = pytest.mark.django_db


# --- 1.3 · El aula de la visita solo decía «Aaa» ---------------------------------------


def test_reiniciar_borra_las_aulas_escritas_a_mano_y_visita_trae_aulas_con_contenido(datos):
    """«Aula 1: Aaa» la escribió alguien a mano y `--reiniciar` no la borraba. Ahora se borra,
    y `--visita` crea 5 aulas que dicen qué se hace en cada una."""
    visitas.crear_aula("Aula 1", "Aaa")
    call_command("cargar_datos_prueba", "--reiniciar", "--visita", verbosity=0)
    aulas = list(AulaVisita.objects.values_list("nombre", "descripcion"))
    assert [nombre for nombre, _ in aulas] == [
        "Biblioteca",
        "Huerto",
        "Taller de cocina",
        "Sala de informática",
        "Gimnasio",
    ]
    assert all(len(descripcion) > 30 for _, descripcion in aulas)


# --- 1.5 · «Clases» en la app, no en la administración de Django ------------------------


def como(client, usuario):
    client.force_login(Usuario.objects.get(username=usuario))
    return client


def ptval(n):
    return Clase.objects.get(nombre=f"PTVAL {n}")


def test_el_panel_lleva_a_clases_de_la_app(client, datos):
    html = como(client, "admin").get(reverse("usuarios:panel")).content.decode()
    assert f'href="{reverse("usuarios:lista_clases")}"' in html
    assert "/admin/usuarios/clase/" not in html
    assert all(
        "admin:" not in url for opciones in OPCIONES_POR_ROL.values() for *_, url in opciones
    )


def test_la_lista_ensena_cada_clase_con_su_tutor_y_cuantos_estudiantes(client, datos):
    html = como(client, "admin").get(reverse("usuarios:lista_clases")).content.decode()
    assert "PTVAL 1" in html and "PTVAL 2" in html
    assert "Ana Martín Ruiz" in html and "Pedro Gómez Sanz" in html
    assert 'data-columna="Estudiantes">6<' in html and 'data-columna="Estudiantes">3<' in html


def test_buscar_clase_sin_tildes_ni_mayusculas(client, datos):
    arboles = Clase.objects.create(nombre="Árboles", curso_escolar="2026-2027")
    html = como(client, "admin").get(reverse("usuarios:lista_clases") + "?q=ARBOLES").content
    html = html.decode()
    assert reverse("usuarios:editar_clase", args=[arboles.pk]) in html
    assert reverse("usuarios:editar_clase", args=[ptval(1).pk]) not in html
    assert "1 resultado" in html


@pytest.mark.parametrize("usuario", ["tutor", "familiar", "profesional"])
def test_solo_el_administrador_entra_en_clases(client, datos, usuario):
    assert como(client, usuario).get(reverse("usuarios:lista_clases")).status_code == 403


def test_crear_una_clase_con_estudiantes_los_pasa_a_ella(client, datos):
    vega = Estudiante.objects.get(codigo_estudiante="B03")
    respuesta = como(client, "admin").post(
        reverse("usuarios:crear_clase"),
        {"nombre": "PTVAL 3", "curso_escolar": "2026-2027", "estudiantes": [vega.pk]},
    )
    nueva = Clase.objects.get(nombre="PTVAL 3")
    assert respuesta["Location"] == reverse("usuarios:editar_clase", args=[nueva.pk])
    vega.refresh_from_db()
    assert vega.clase == nueva


def test_el_curso_tiene_que_ser_de_dos_anos_seguidos(client, datos):
    respuesta = como(client, "admin").post(
        reverse("usuarios:crear_clase"), {"nombre": "PTVAL 3", "curso_escolar": "2026"}
    )
    assert "Escribe el curso así: 2026-2027." in respuesta.content.decode()
    assert not Clase.objects.filter(nombre="PTVAL 3").exists()


def test_no_se_puede_dejar_a_un_estudiante_sin_clase(client, datos):
    clase = ptval(2)
    quedan = [e.pk for e in clase.estudiantes.all()][1:]
    respuesta = como(client, "admin").post(
        reverse("usuarios:editar_clase", args=[clase.pk]),
        {"nombre": "PTVAL 2", "curso_escolar": clase.curso_escolar, "estudiantes": quedan},
    )
    assert "Cada estudiante tiene que estar en una clase" in respuesta.content.decode()
    assert clase.estudiantes.count() == 3


def test_editar_cambia_el_nombre(client, datos):
    clase = ptval(2)
    todos = [e.pk for e in clase.estudiantes.all()]
    respuesta = como(client, "admin").post(
        reverse("usuarios:editar_clase", args=[clase.pk]),
        {
            "nombre": "Los Delfines",
            "curso_escolar": clase.curso_escolar,
            "descripcion_imagen": clase.descripcion_imagen,
            "estudiantes": todos,
        },
    )
    assert respuesta["Location"] == reverse("usuarios:lista_clases")
    clase.refresh_from_db()
    assert clase.nombre == "Los Delfines"


def test_poner_tutor_a_la_clase_pregunta_antes_y_pasa_las_tareas(client, datos):
    """Con la misma lógica que «Vínculos»: si ya tenían tutor, se pregunta (HU-01-05) y sus
    tareas pasan al nuevo."""
    clase, ana = ptval(2), Usuario.objects.get(username="tutor")
    pedro = Usuario.objects.get(username="tutor2")
    de_pedro = Asignacion.objects.filter(estudiante__clase=clase, asignado_por=pedro).count()
    url = reverse("usuarios:tutor_clase", args=[clase.pk])
    pregunta = como(client, "admin").post(url, {"tutor": ana.pk})
    assert "¿Cambiar el tutor de PTVAL 2?" in pregunta.content.decode()
    assert set(clase.estudiantes.values_list("tutor", flat=True)) == {pedro.pk}  # aún no

    client.post(url, {"tutor": ana.pk, "confirmado": "1"})
    assert set(clase.estudiantes.values_list("tutor", flat=True)) == {ana.pk}
    pasadas = Asignacion.objects.filter(estudiante__clase=clase, asignado_por=ana).count()
    assert pasadas >= de_pedro


def test_solo_se_elimina_una_clase_sin_estudiantes(client, datos):
    como(client, "admin")
    llena = ptval(1)
    client.post(reverse("usuarios:eliminar_clase", args=[llena.pk]))
    assert Clase.objects.filter(pk=llena.pk).exists()

    vacia = Clase.objects.create(nombre="Vacía", curso_escolar="2026-2027")
    assert (
        "¿Eliminar la clase Vacía"
        in client.get(reverse("usuarios:eliminar_clase", args=[vacia.pk])).content.decode()
    )
    respuesta = client.post(reverse("usuarios:eliminar_clase", args=[vacia.pk]))
    assert respuesta["Location"] == reverse("usuarios:lista_clases")
    assert not Clase.objects.filter(pk=vacia.pk).exists()


# --- 2.2 · Ocio: el día en una fila de botones -----------------------------------------


def test_ocio_ofrece_los_7_dias_desde_hoy_en_botones(client, datos):
    from django.utils import timezone

    from apps.tareas.models import PermisoOcio

    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    PermisoOcio.objects.update_or_create(estudiante=lucia, defaults={"permitido": True})
    client.force_login(lucia.usuario)
    html = client.get(reverse("tareas:crear_tarea_ocio")).content.decode()
    hoy = timezone.localdate()
    assert html.count('class="dia-elegir"') == 7
    assert f'value="{hoy.isoformat()}"' in html
    assert 'type="date"' not in html
    assert ", hoy</span>" in html
    assert "barra--sencilla" in html  # la barra del estudiante, más baja


# --- 3.1 · «Volver a la tarea» en los pasos del día del familiar -------------------------


def test_los_pasos_del_dia_del_familiar_tienen_volver_a_la_tarea(client, datos):
    como(client, "familiar")
    html = client.get(reverse("seguimiento:dia", args=["A01"])).content.decode()
    assert "pasos</summary>" in html
    assert "data-cerrar-plegable" in html and "Volver a la tarea" in html


# --- 3.2 · Subir foto o elegir pictograma, en la misma parte -----------------------------


def test_crear_tarea_tiene_foto_y_pictograma_juntos(client, datos):
    html = como(client, "familiar").get(reverse("tareas:crear_tarea")).content.decode()
    bloque = html[html.index('class="bloque imagen-o-picto"') :]
    bloque = bloque[: bloque.index("</fieldset>")]
    assert 'type="file"' in bloque and "Buscar un pictograma en ARASAAC" in bloque


# --- 3.3 · Asignar: primero el día, después la hora, con lo que ya tiene -----------------


def test_asignar_pide_los_dias_antes_que_la_hora(client, datos):
    html = como(client, "tutor").get(reverse("tareas:asignar_tarea")).content.decode()
    assert html.index("<legend>Qué días</legend>") < html.index("<legend>A qué hora</legend>")
    assert reverse("tareas:asignar_ya_tiene") in html


def test_asignar_ensena_lo_que_ya_tiene_y_avisa_del_solape(client, datos):
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    url = reverse("tareas:asignar_ya_tiene")
    datos_get = {"estudiantes": [lucia.pk], "dias_semana": ["1"]}
    html = como(client, "tutor").get(url, datos_get).content.decode()
    assert "Preparar la mochila" in html and "09:00–09:15" in html
    assert "Se solapa" not in html  # sin hora elegida

    html = client.get(url, {**datos_get, "hora_inicio": "09:05", "hora_fin": "09:10"})
    html = html.content.decode()
    assert "Hay 1 tarea que se solapa" in html and "Se solapa" in html

    libre = client.get(url, {**datos_get, "hora_inicio": "15:00", "hora_fin": "15:10"})
    assert "Esa hora está libre esos días." in libre.content.decode()


def test_asignar_solo_ensena_estudiantes_propios(client, datos):
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    html = (
        como(client, "tutor2")
        .get(reverse("tareas:asignar_ya_tiene"), {"estudiantes": [lucia.pk], "dias_semana": ["1"]})
        .content.decode()
    )
    assert "Lucía" not in html and "Preparar la mochila" not in html


# --- 4.1 · La tabla de Usuarios se lee de un vistazo ------------------------------------


def test_la_tabla_de_usuarios_tiene_etiqueta_de_rol_y_un_vinculo_por_linea(client, datos):
    html = " ".join(como(client, "admin").get(reverse("usuarios:lista")).content.decode().split())
    assert '<span class="chip-rol chip-rol--estudiante">Estudiante</span>' in html
    assert '<span class="chip-rol chip-rol--tutor">Tutor</span>' in html
    assert '<span class="vinculo__que">Tutor:</span> Ana Martín Ruiz' in html
    assert '<span class="vinculo__que">Familiar:</span> <em class="vinculo__falta">' in html
    # Los filtros por rol y por clase, y el título lo dice.
    assert 'name="rol"' in html and 'name="clase"' in html
    assert "Buscar y filtrar por rol o clase" in html


def test_filtrar_usuarios_por_rol_y_por_clase(client, datos):
    admin = como(client, "admin")
    html = admin.get(reverse("usuarios:lista") + "?rol=tutor").content.decode()
    assert "chip-rol--tutor" in html and "chip-rol--estudiante" not in html
    clase = ptval(2)
    html = admin.get(
        reverse("usuarios:lista") + f"?rol=estudiante&clase={clase.pk}"
    ).content.decode()
    assert "Daniela Torres" in html and "Lucía Fernández" not in html


# --- 4.2 · Tutor y familiar también desde «Editar cuenta» -------------------------------


def editar_lucia(**cambios):
    lucia = Estudiante.objects.select_related("usuario").get(codigo_estudiante="A01")
    datos = {
        "nombre": lucia.usuario.first_name,
        "apellidos": lucia.usuario.last_name,
        "clase": lucia.clase_id,
        "estado": "activa",
        "tutor": lucia.tutor_id or "",
        "familiar": lucia.familiar_id or "",
    }
    datos.update(cambios)
    return lucia, reverse("usuarios:editar", args=[lucia.usuario_id]), datos


def test_cambiar_de_la_lista_abre_editar_cuenta_por_tutor_y_familiar(client, datos):
    admin = como(client, "admin")
    lucia, url, _ = editar_lucia()
    assert f'href="{url}?parte=vinculos"' in admin.get(reverse("usuarios:lista")).content.decode()
    html = admin.get(url + "?parte=vinculos").content.decode()
    assert "<legend>Su tutor</legend>" in html and "<legend>Su familiar</legend>" in html
    assert 'id="vinculos" data-pag-inicio' in html
    assert 'name="tutor"' in html and 'name="familiar"' in html
    # La misma ventana «¿Cambiar el tutor?» que en Vínculos.
    assert 'id="confirmar-tutor"' in html and 'form="form-editar" name="confirmado"' in html


def test_editar_cuenta_cambia_el_familiar_sin_preguntar(client, datos):
    admin = como(client, "admin")
    familiar2 = Usuario.objects.get(username="familiar2")
    lucia, url, datos_form = editar_lucia(familiar=familiar2.pk)
    respuesta = admin.post(url, datos_form)
    assert respuesta.status_code == 302
    lucia.refresh_from_db()
    assert lucia.familiar == familiar2 and lucia.fecha_alta_familiar is not None


def test_editar_cuenta_pregunta_antes_de_cambiar_el_tutor_y_pasa_las_tareas(client, datos):
    admin = como(client, "admin")
    pedro = Usuario.objects.get(username="tutor2")
    lucia, url, datos_form = editar_lucia(tutor=pedro.pk, nombre="Lucía María")
    anterior = lucia.tutor
    vigentes = Asignacion.objects.filter(estudiante=lucia, asignado_por=anterior).count()

    # Sin confirmar: no se guarda nada y se pregunta en el paso «Su tutor».
    html = admin.post(url, datos_form).content.decode()
    lucia.refresh_from_db()
    assert lucia.tutor == anterior and lucia.usuario.first_name == "Lucía"
    assert "¿Cambiar el tutor de Lucía?" in html and 'name="confirmado"' in html

    # Confirmado: se guarda todo junto, con la lógica de Vínculos.
    respuesta = admin.post(url, {**datos_form, "confirmado": "1"}, follow=True)
    lucia.refresh_from_db()
    assert lucia.tutor == pedro and lucia.usuario.first_name == "Lucía María"
    texto = " ".join(respuesta.content.decode().split())
    assert "su tutor" in texto and "Su tutor ahora es Pedro" in texto
    if vigentes:
        assert Asignacion.objects.filter(estudiante=lucia, asignado_por=anterior).count() < vigentes


def test_editar_cuenta_sin_los_campos_de_vinculos_no_quita_a_nadie(client, datos):
    """Un envío que no trae tutor ni familiar (otra versión de la página) los deja como están."""
    admin = como(client, "admin")
    lucia, url, datos_form = editar_lucia(nombre="Lucy")
    del datos_form["tutor"], datos_form["familiar"]
    tutor, familiar = lucia.tutor_id, lucia.familiar_id
    assert admin.post(url, datos_form).status_code == 302
    lucia.refresh_from_db()
    assert (lucia.tutor_id, lucia.familiar_id) == (tutor, familiar)


# --- 5 · El color favorito, con una paleta que cumple AA --------------------------------

TOKENS = Path("static/css/tokens.css")


def test_tokens_css_tiene_los_colores_que_calcula_colores_py():
    """Si alguien cambia un tono en colores.py y no vuelve a generar, esto falla."""
    assert colores.bloque_en_tokens(TOKENS.read_text(encoding="utf-8")) == colores.css()


def test_cada_color_es_una_opcion_del_perfil_y_tiene_su_css():
    css = TOKENS.read_text(encoding="utf-8")
    for p in colores.paletas():
        assert p.clave in Paleta.values
        assert f'[data-paleta="{p.clave}"]:not([data-tema="oscuro"]) {{' in css
        assert f'[data-tema="oscuro"][data-paleta="{p.clave}"] {{' in css
    # Siguen el verde azulado de siempre, «Suave» y «Alto contraste».
    assert {"estandar", "suave", "alto_contraste"} <= set(Paleta.values)


BASE_CLARO = {"--texto": "#1e2b2f", "--blanco": "#ffffff", "--focus": "#0b57d0"}
BASE_OSCURO = {"--texto": "#f2f7f6", "--focus": "#70b8ff"}


@pytest.mark.parametrize("p", colores.paletas(), ids=lambda p: p.clave)
@pytest.mark.parametrize("tema", ["claro", "oscuro"])
def test_cada_color_cumple_el_contraste_aa_en_los_dos_temas(p, tema):
    c = {**BASE_CLARO, **p.claro} if tema == "claro" else {**BASE_OSCURO, **p.oscuro}
    contraste = colores.contraste
    for fondo in ("--blanco", "--menta", "--menta-hover"):
        for texto in ("--texto", "--petroleo", "--verde-oscuro", "--gris"):
            assert contraste(c[texto], c[fondo]) >= 4.5, (p.clave, tema, texto, fondo)
        assert contraste(c["--petroleo"], c[fondo]) >= 7, (p.clave, tema, fondo)
        assert contraste(c["--focus"], c[fondo]) >= 3, (p.clave, tema, fondo)
    # El botón principal (letra --blanco sobre --petroleo) y los bordes (--verde).
    assert contraste(c["--blanco"], c["--petroleo"]) >= 7
    assert contraste(c["--verde"], c["--blanco"]) >= 3


def test_el_tutor_ve_las_muestras_de_color_y_la_pantalla_en_pequeno(client, datos):
    html = como(client, "tutor").get(reverse("perfil:editar", args=["A04"])).content.decode()
    assert "Su color favorito" in html
    for clave, nombre in Paleta.choices:
        assert f'value="{clave}"' in html and nombre in html
        assert f'muestra-color--paleta" data-paleta="{clave}"' in html
    assert 'class="muestra-pantalla" aria-hidden="true"' in html
    # «Hugo puede cambiarlo» sigue en «Colores».
    assert 'name="puede_cambiar" value="paleta"' in html


def test_el_color_elegido_se_pinta_en_las_pantallas_del_estudiante(client, datos):
    hugo = Estudiante.objects.get(codigo_estudiante="A04")
    hugo.perfil.paleta = Paleta.MORADO
    hugo.perfil.save(update_fields=["paleta"])
    client.force_login(hugo.usuario)
    assert 'data-paleta="morado"' in client.get(reverse("agenda:dia")).content.decode()


def test_editar_cuenta_se_guarda_entera_o_nada(client, datos, monkeypatch):
    """Si falla el cambio de tutor o de familiar, la clase tampoco se queda cambiada."""

    def falla(*args, **kwargs):
        raise RuntimeError("se cayó a medias")

    monkeypatch.setattr("apps.usuarios.forms.guardar_vinculos", falla)
    admin = como(client, "admin")
    lucia, url, datos_form = editar_lucia(clase=ptval(2).pk)
    with pytest.raises(RuntimeError):
        admin.post(url, datos_form)
    lucia.refresh_from_db()
    assert lucia.clase == ptval(1)


# --- «Asignar»: lo que ya tiene dice lo mismo que se comprobará al guardar ---------------

HOY = timezone.localdate()
# El próximo jueves: solo se mira de hoy en adelante.
JUEVES = HOY + timedelta(days=(3 - HOY.weekday()) % 7 + 7)


def ya_tiene_mochila(horas=(time(9, 5), time(9, 10)), desde=JUEVES, hasta=JUEVES):
    """Las filas de «Preparar la mochila» de Lucía (9:00 a 9:15) y el choque al guardar."""
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    filas = planificacion.ya_tiene(lucia, [4], desde, hasta, *horas)
    choque = planificacion.choque_en_serie(lucia, [4], *horas, desde, hasta)
    return any(y.se_solapa for y in filas), choque is not None


def excepcion_mochila(**campos):
    mochila = Asignacion.objects.get(
        estudiante__codigo_estudiante="A01", tarea__nombre="Preparar la mochila"
    )
    Asignacion.objects.filter(pk=mochila.pk).update(vigencia_desde=JUEVES - timedelta(days=9))
    return ExcepcionAsignacion.objects.create(
        asignacion=mochila, fecha=JUEVES, creada_por=mochila.asignado_por, **campos
    )


def test_ya_tiene_no_avisa_de_una_tarea_cancelada_ese_dia(datos):
    excepcion_mochila(tipo=TipoExcepcion.CANCELADA)
    assert ya_tiene_mochila() == (False, False)
    # El jueves siguiente sí la tiene.
    assert ya_tiene_mochila(hasta=JUEVES + timedelta(days=7)) == (True, True)


def test_ya_tiene_avisa_de_la_hora_cambiada_un_solo_dia(datos):
    """Antes decía «Esa hora está libre» y al guardar daba error."""
    excepcion_mochila(tipo=TipoExcepcion.MODIFICADA, hora_inicio=time(15), hora_fin=time(15, 30))
    assert ya_tiene_mochila((time(15, 10), time(15, 20))) == (True, True)
    assert ya_tiene_mochila() == (False, False)


def test_ya_tiene_aguanta_datos_raros_y_fechas_al_reves(client, datos):
    lucia = Estudiante.objects.get(codigo_estudiante="A01")
    tutor, url = como(client, "tutor"), reverse("tareas:asignar_ya_tiene")
    raro = {"estudiantes": ["²", "abc", "9" * 30], "dias_semana": ["²", "8"], "hora_inicio": "x"}
    assert tutor.get(url, raro).status_code == 200
    al_reves = {
        "estudiantes": [lucia.pk],
        "dias_semana": ["1"],
        "hora_inicio": "15:00",
        "hora_fin": "15:10",
        "vigencia_desde": "2099-12-20",
        "vigencia_hasta": "2099-12-10",
    }
    assert "está libre" not in tutor.get(url, al_reves).content.decode()


def test_editar_ocio_con_un_error_no_pierde_el_dia_que_tenia(client, datos):
    """Una tarea de ocio de hace días: si el formulario vuelve con un error, su día sigue ahí."""
    leo = Estudiante.objects.select_related("usuario").get(codigo_estudiante="A04")
    PermisoOcio.objects.update_or_create(estudiante=leo, defaults={"permitido": True})
    antes = timezone.localdate() - timedelta(days=20)
    tarea = Tarea.objects.create(
        nombre="Dibujar",
        descripcion_imagen="Dibujar",
        ambito=Ambito.OCIO,
        creador=leo.usuario,
    )
    asignacion = Asignacion.objects.create(
        tarea=tarea,
        estudiante=leo,
        asignado_por=leo.usuario,
        hora_inicio=time(18),
        hora_fin=time(18, 30),
        dias_semana=[antes.isoweekday()],
        vigencia_desde=antes,
        vigencia_hasta=antes,
    )
    client.force_login(leo.usuario)
    url = reverse("tareas:editar_tarea_ocio", args=[asignacion.pk])
    for respuesta in (
        client.get(url),
        client.post(url, {"nombre": "Dibujar", "fecha": antes, "hora_inicio": "", "hora_fin": ""}),
    ):
        valores = [str(v) for v, _ in respuesta.context["form"].fields["fecha"].widget.choices]
        assert respuesta.status_code == 200 and valores[0] == antes.isoformat()
        assert valores == sorted(valores) and len(valores) == 8
