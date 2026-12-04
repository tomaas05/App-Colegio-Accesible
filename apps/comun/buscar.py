"""Buscar en las listas de los adultos (visita al colegio, decisión 0008).

Todos los buscadores funcionan igual: sin mirar tildes ni mayúsculas («lucia» encuentra a
Lucía) y con varias palabras, cada una en alguno de los campos («lucia ptval» encuentra a
Lucía, de PTVAL 1). Dos formas:

- `filtrar(qs, texto, campos)`: en la base de datos, para las listas largas (usuarios,
  biblioteca, tareas planificadas…). Usa LOWER y TRANSLATE de PostgreSQL, que no necesitan
  la extensión «unaccent» (pide permisos de superusuario para instalarla).
- `coincide(texto, *textos)`: en Python, para las listas que ya se han calculado (el
  seguimiento de hoy, la reprografía).

El texto se corta a LARGO_MAXIMO caracteres y a PALABRAS_MAXIMAS palabras (el campo tiene
maxlength="80"): una búsqueda enorme no hace una consulta enorme.
"""

from django.db.models import CharField, Func, Q, Value
from django.db.models.functions import Coalesce, Lower

from apps.usuarios.texto import normalizar

LARGO_MAXIMO = 80
PALABRAS_MAXIMAS = 6

# Letras con tilde (y la ñ, la ç y la ü) y su letra sin tilde, una a una.
CON_TILDE = "áàäâãéèëêíìïîóòöôõúùüûñç"
SIN_TILDE = "aaaaaeeeeiiiiooooouuuunc"


class SinTildes(Func):
    """El campo en minúsculas y sin tildes: «Lucía» → «lucia» (en la base de datos)."""

    function = "TRANSLATE"
    output_field = CharField()

    def __init__(self, campo):
        super().__init__(
            Lower(Coalesce(campo, Value(""), output_field=CharField())),
            Value(CON_TILDE),
            Value(SIN_TILDE),
        )


def palabras(texto):
    """Las palabras que se buscan, ya sin tildes ni mayúsculas."""
    return normalizar((texto or "")[:LARGO_MAXIMO]).split()[:PALABRAS_MAXIMAS]


def filtrar(qs, texto, campos):
    """Las filas de `qs` en las que cada palabra de `texto` está en alguno de los `campos`.

    `campos` son nombres de campo de Django («usuario__first_name»). Sin texto, todo.
    """
    buscadas = palabras(texto)
    if not buscadas:
        return qs
    alias = {f"_buscar_{i}": SinTildes(campo) for i, campo in enumerate(campos)}
    qs = qs.alias(**alias)
    for palabra in buscadas:
        cualquiera = Q()
        for nombre in alias:
            cualquiera |= Q(**{f"{nombre}__contains": palabra})
        qs = qs.filter(cualquiera)
    return qs


def coincide(texto, *textos):
    """True si cada palabra de `texto` está en alguno de los `textos` (en Python)."""
    buscadas = palabras(texto)
    donde = [normalizar(t or "") for t in textos]
    return all(any(p in d for d in donde) for p in buscadas)


def texto_buscado(request):
    """Lo que se ha escrito en el buscador de la página (?q=), ya recortado."""
    return (request.GET.get("q") or "").strip()[:LARGO_MAXIMO]
