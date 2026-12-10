"""Lo que se comprueba en cada petición antes de llegar a la pantalla (Manu).

1. Pantallas de entrada (portada, avatares, contraseña del estudiante y entrada de
   adultos): son para quien todavía no ha entrado. Quien ya tiene sesión va a su pantalla:
   el estudiante a su semana y el adulto a su panel (como ya hacía «Entrar»). Para que
   entre otro, antes «Salir» (reunión del 10/12: al estudiante no se le cierra la sesión
   sola; antes la cerraba abrir la portada, y el acceso directo del iPad lleva a ella).
   Además, la sesión del estudiante se renueva cada día que la usa (sesion.py).

Antes lo hacía el context processor del perfil al pintar la plantilla; un context
processor no debe tener efectos secundarios (se ejecuta en cada plantilla, también en
las de error). Aquí ocurre una vez, antes de la vista, y solo con GET.

2. HU-01-02: el adulto que entra con una contraseña temporal solo puede cambiarla o salir.
"""

from django.conf import settings
from django.shortcuts import redirect
from django.urls import reverse

from .sesion import renovar_si_hace_falta

# La portada «¿Quién eres?», elegir clase y avatar, y la entrada de adultos.
RUTAS_ENTRADA = ("/estudiante/", "/entrar/")


def es_ruta_de_entrada(ruta):
    return ruta == "/" or ruta.startswith(RUTAS_ENTRADA)


class PantallasDeEntradaConSesion:
    """Pantallas de entrada con alguien ya dentro: cada uno va a su pantalla.

    También renueva la sesión del estudiante el primer día que la usa (sesion.py).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = getattr(request, "user", None)
        if getattr(usuario, "is_authenticated", False):
            if usuario.es_estudiante:
                renovar_si_hace_falta(request)
            if request.method == "GET" and es_ruta_de_entrada(request.path):
                return redirect("horario:inicio" if usuario.es_estudiante else "usuarios:panel")
        return self.get_response(request)


class CambiarContrasenaTemporal:
    """Con una contraseña temporal, cualquier pantalla lleva a «Cambia tu contraseña» (B15).

    Se dejan pasar la propia pantalla, «Salir» y los archivos estáticos y subidos (el
    logotipo, las hojas de estilo), que no enseñan datos de nadie.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = getattr(request, "user", None)
        if (
            getattr(usuario, "is_authenticated", False)
            and usuario.es_adulto
            and usuario.debe_cambiar_contrasena
            and not self._se_deja_pasar(request.path)
        ):
            return redirect("usuarios:cambiar_contrasena")
        return self.get_response(request)

    @staticmethod
    def _se_deja_pasar(ruta):
        if ruta in (reverse("usuarios:cambiar_contrasena"), reverse("usuarios:salir")):
            return True
        prefijos = ("/" + settings.STATIC_URL.lstrip("/"), "/" + settings.MEDIA_URL.lstrip("/"))
        return ruta.startswith(prefijos)
