"""Los CSS del proyecto, bien cerrados.

Una llave sin cerrar no da ningún error: el navegador ignora en silencio todo lo que va
detrás (pasó al juntar dos ramas que añadían al final de agenda.css). Esta prueba lo pilla.
"""

import pathlib
import re

import pytest

CSS = sorted((pathlib.Path(__file__).resolve().parent.parent / "static" / "css").glob("*.css"))


@pytest.mark.parametrize("ruta", CSS, ids=lambda r: r.name)
def test_las_llaves_estan_equilibradas(ruta):
    sin_comentarios = re.sub(r"/\*.*?\*/", "", ruta.read_text(), flags=re.S)
    profundidad = 0
    for numero, linea in enumerate(sin_comentarios.split("\n"), start=1):
        profundidad += linea.count("{") - linea.count("}")
        assert profundidad >= 0, f"{ruta.name}: «}}» de más en la línea {numero}"
    assert profundidad == 0, f"{ruta.name}: falta cerrar {profundidad} llave(s)"


@pytest.mark.parametrize("ruta", CSS, ids=lambda r: r.name)
def test_los_comentarios_estan_cerrados(ruta):
    texto = ruta.read_text()
    assert texto.count("/*") == texto.count("*/"), f"{ruta.name}: un comentario sin cerrar"
