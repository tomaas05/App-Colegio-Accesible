"""Buscador de pictogramas de ARASAAC en el servidor (decisión 0004).

Solo lectura para el navegador: el navegador pide aquí la búsqueda y las imágenes;
a ARASAAC solo habla el servidor (apps/comun/pictogramas.py).
"""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.tareas.models import PermisoOcio

from . import pictogramas

BUSQUEDAS_POR_MINUTO = 30
IMAGENES_POR_MINUTO = 240  # cada búsqueda enseña hasta 12 vistas previas
UN_ANO = 365 * 24 * 60 * 60
# El nombre del campo del formulario al que irá el pictograma elegido.
CAMPOS = ("arasaac_id_ocio")

# Los campos de formulario a los que puede ir el pictograma elegido: el de la tarea, el de una
# actividad nueva del plan B y, por su patrón, el de cada paso («pasos-N-arasaac_id_paso»).
CAMPOS_FIJOS = ("arasaac_id_tarea", "arasaac_id_alternativa")
CAMPO_PASO = "arasaac_id_paso"

def _puede_usar_pictogramas(user):
    """Adultos siempre; estudiantes solo si tienen permiso de ocio activo."""
    if not getattr(user, "es_estudiante", False):
        return True
    estudiante = getattr(user, "estudiante", None)
    if not estudiante:
        return False
    return PermisoOcio.objects.filter(estudiante=estudiante, permitido=True).exists()


def adulto_o_ocio(vista):
    """Con sesión y adulto o estudiante con permiso de ocio. Si no, 403."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not _puede_usar_pictogramas(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura


def _campo(nombre):
    """Solo los campos conocidos (CAMPOS_FIJOS o pasos-N-arasaac_id_paso); si no, el de la tarea.

    El nombre vuelve en los radios y en los id del parcial: si no coincidiera con el de la
    página, el estado no se vería y el pictograma elegido no llegaría a su formulario (pasaba
    con el plan B, que se renombraba a arasaac_id_tarea).
    """
    if nombre in CAMPOS_FIJOS:
        return nombre
    partes = nombre.split("-")
    if (
        len(partes) == 3
        and partes[0] == "pasos"
        and partes[1].isdigit()
        and partes[2] == CAMPO_PASO
    ):
        return nombre
    return CAMPOS_FIJOS[0]


@adulto_o_ocio
@require_GET
def buscar(request):
    """GET /pictogramas/buscar/?q_picto=perro&campo=arasaac_id_tarea → parcial para HTMX.

    El texto llega como «q_picto» (el buscador va dentro de formularios que ya usan «q» para
    otra cosa, como el filtro de la biblioteca del plan B); «q» se sigue aceptando.
    """
    campo = _campo(request.GET.get("campo", ""))
    texto = pictogramas.texto_valido(request.GET.get("q_picto") or request.GET.get("q", ""))
    contexto = {"campo": campo, "texto": texto, "resultados": [], "aviso": ""}
    if not texto:
        contexto["aviso"] = "Escribe una palabra de 2 a 40 letras para buscar."
    else:
        try:
            pictogramas.contar_peticion(request.user, "buscar", BUSQUEDAS_POR_MINUTO)
            contexto["resultados"] = pictogramas.buscar(texto)
        except pictogramas.DemasiadasPeticiones:
            contexto["aviso"] = "Has buscado muchas veces seguidas. Espera un minuto."
        except pictogramas.ErrorArasaac:
            contexto["aviso"] = (
                "Ahora no se puede buscar en ARASAAC. "
                "Puedes subir una imagen de tu equipo con «Imagen»."
            )
    return render(request, "comun/_pictogramas_resultados.html", contexto)


@adulto_o_ocio
@require_GET
def vista_previa(request, identificador):
    """GET /pictogramas/<id>.png: la copia local del pictograma (se descarga una vez)."""
    try:
        pictogramas.contar_peticion(request.user, "imagen", IMAGENES_POR_MINUTO)
        ruta = pictogramas.obtener(identificador)
    except pictogramas.DemasiadasPeticiones:
        return HttpResponse(status=429)
    except pictogramas.ErrorArasaac:
        raise Http404("No se ha podido traer el pictograma.") from None
    respuesta = FileResponse(default_storage.open(ruta), content_type="image/png")
    # El pictograma de un número no cambia: el navegador no vuelve a pedirlo.
    respuesta["Cache-Control"] = f"private, max-age={UN_ANO}, immutable"
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta
