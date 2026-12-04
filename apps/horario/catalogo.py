"""Catálogo pequeño de actividades del colegio (sesión con la profesora del 03/12, decisión 0009).

No conocemos aún el catálogo real del colegio: son las actividades más habituales de un centro
de educación especial, con su pictograma de ARASAAC (static/img/pictogramas/, decisión 0004).
El administrador las cambia, quita o añade en /admin/ (Asignaturas y talleres, tipo
«Actividad del colegio»). Se cargan con `python manage.py cargar_actividades_colegio`.
"""

from django.core.files.base import ContentFile

from apps.comun import pictos_interfaz

from .models import Asignatura, TipoAsignatura

ACTIVIDADES_DEL_COLEGIO = [
    "Asamblea",
    "Recreo",
    "Almuerzo",
    "Logopedia",
    "Fisioterapia",
    "Psicomotricidad",
    "Biblioteca",
    "Informática",
    "Plástica",
    "Piscina",
    "Relajación",
    "Aseo",
]


def pictograma(nombre):
    """El pictograma descargado de la actividad, o None si aún no está."""
    ruta = pictos_interfaz.archivo(nombre)
    if ruta is None:
        return None
    return ContentFile(ruta.read_bytes(), name=f"{pictos_interfaz.nombre_de_archivo(nombre)}.png")


def crear_actividades(imagen_de=pictograma):
    """Crea las actividades que falten. Devuelve [(nombre, creada)].

    `imagen_de(nombre)` da el ContentFile de su imagen; si da None, esa no se crea (la imagen
    es obligatoria: el alumno la reconoce por el dibujo).
    """
    resultado = []
    for nombre in ACTIVIDADES_DEL_COLEGIO:
        if Asignatura.objects.filter(nombre=nombre).exists():
            resultado.append((nombre, False))
            continue
        archivo = imagen_de(nombre)
        if archivo is None:
            resultado.append((nombre, False))
            continue
        actividad = Asignatura(
            nombre=nombre, tipo=TipoAsignatura.ACTIVIDAD, descripcion_imagen=nombre
        )
        actividad.imagen.save(archivo.name, archivo, save=False)
        actividad.save()
        resultado.append((nombre, True))
    return resultado
