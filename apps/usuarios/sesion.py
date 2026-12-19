"""Cuánto dura la sesión de cada uno (reunión del 10/12, decisión 0002).

- **Adultos:** una jornada. La cookie dura 12 horas (`SESSION_COOKIE_AGE`) y no se borra al
  cerrar el navegador: el tutor que deja la tableta un rato la encuentra igual, y al día
  siguiente tiene que volver a entrar. Es lo que hacen las aplicaciones de los centros: un
  equipo compartido no se queda abierto con los datos de los alumnos de un día para otro.
- **Estudiantes:** su sesión no caduca mientras use la agenda. Solo sale al pulsar «Salir»
  (así entra el siguiente) o si pasa un mes sin abrirla. Antes la cookie se borraba al cerrar
  el navegador, y en el iPad y en Android eso pasa solo cuando la app se queda un rato en
  segundo plano: al niño se le cerraba la sesión sin haber hecho nada.
"""

from datetime import timedelta

from django.utils import timezone

DURACION_ESTUDIANTE = timedelta(days=30)
CLAVE_RENOVADA = "estudiante_sesion_renovada"


def alargar_sesion_de_estudiante(request):
    """Su sesión dura un mes desde hoy. Django la guarda con la fecha nueva al responder."""
    request.session.set_expiry(int(DURACION_ESTUDIANTE.total_seconds()))
    request.session[CLAVE_RENOVADA] = timezone.localdate().isoformat()


def renovar_si_hace_falta(request):
    """El primer uso de cada día vuelve a empezar el mes (como mucho una escritura al día).
    Sin esto caducaría a los 30 días de entrar aunque la usara cada día."""
    if request.session.get(CLAVE_RENOVADA) != timezone.localdate().isoformat():
        alargar_sesion_de_estudiante(request)
