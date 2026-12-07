"""HU-04-06 · Posición de los botones en las pantallas del estudiante.

Cada pantalla del estudiante marca qué es su contenido y qué es su zona de botones:

    {% load botones %}
    {% zona_botones %}
      … el contenido (la tarea, la lista, las tarjetas…) …
    {% botones %}
      … la zona de botones (Empezar, Terminar, Entendido, el pie…) …
    {% endzona_botones %}

y la etiqueta la pone después del contenido (abajo, como siempre) o antes (arriba), según el
perfil del estudiante con sesión (`perfil_activo.posicion_efectiva`).

Se cambia el orden en el HTML, no con CSS (`order`, `*-reverse`, `position`): así lo que se
ve, lo que lee el lector de pantalla y lo que recorre el pulsador van siempre en el mismo
orden (WCAG 1.3.2 y 2.4.3, decisión 0005). Con «abajo», o si quien mira no es un estudiante,
sale exactamente el mismo HTML que antes de esta historia.
"""

from django import template

register = template.Library()


def botones_arriba(context):
    """Si los botones van arriba para el estudiante con sesión (si no hay, abajo)."""
    perfil = context.get("perfil_activo")
    return getattr(perfil, "posicion_efectiva", "abajo") == "arriba"


class ZonaBotonesNode(template.Node):
    def __init__(self, contenido, botones):
        self.contenido = contenido
        self.botones = botones

    def render(self, context):
        contenido = self.contenido.render(context)
        botones = self.botones.render(context)
        if botones_arriba(context):
            return botones + contenido
        return contenido + botones


@register.tag("zona_botones")
def zona_botones(parser, token):
    if len(token.split_contents()) != 1:
        raise template.TemplateSyntaxError("«zona_botones» no lleva argumentos.")
    contenido = parser.parse(("botones",))
    parser.delete_first_token()
    botones = parser.parse(("endzona_botones",))
    parser.delete_first_token()
    return ZonaBotonesNode(contenido, botones)
