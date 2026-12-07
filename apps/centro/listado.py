"""HU-05-05 · Generar el listado del comedor en PDF (AGENDA-282). Manu.

El administrador elige un día y ve, por clase, quién come y quién no (boceto B68). Lo descarga
en PDF para la cocina (RF5.2.9).

Solo nombre, clase y si come: nada de dietas, alergias ni datos médicos (decisión del equipo
del 20/10 y minimización de datos del RGPD). El nombre es el que se enseña al encargado del
comedor: el de pila y, si se repite en la clase, la inicial del apellido.

No se guarda nada nuevo. Sale de lo que anota el encargado del comedor (HU-05-04) con las
funciones que Javi dejó en `comedor.py`:
- `resumen(fecha)`: las marcas y las clases terminadas de todo el centro, en tres consultas;
  dentro usa `por_clase()` y `tutor_corto()`;
- `con_nombres()`: «Ana», o «Ana M.» si hay dos en la clase.

Si alguna clase no está terminada, el listado está incompleto: lo dice arriba, marca esas
clases «Sin terminar» y el total es «comen hasta ahora». Si ese día nadie ha anotado nada, en
lugar de la tabla sale una frase.
"""

import io
from dataclasses import dataclass, field
from datetime import date

from . import comedor, servicios

TITULO = "Listado del comedor"


def enumerar(nombres):
    """«Ana», «Ana y Leo», «Ana, Hugo y Leo»."""
    if len(nombres) < 2:
        return "".join(nombres)
    return f"{', '.join(nombres[:-1])} y {nombres[-1]}"


@dataclass(frozen=True)
class Fila:
    """Una clase del listado."""

    clase: str
    tutor: str  # «A. Martín», o "" si la clase tiene más de un tutor (comedor.por_clase)
    comen: list = field(default_factory=list)
    no_comen: list = field(default_factory=list)
    sin_marcar: list = field(default_factory=list)
    terminada: bool = False

    @property
    def texto_comen(self):
        return enumerar(self.comen)

    @property
    def texto_no_comen(self):
        return enumerar(self.no_comen)

    @property
    def texto_sin_marcar(self):
        return enumerar(self.sin_marcar)


@dataclass(frozen=True)
class Listado:
    fecha: date
    hoy: date
    filas: list = field(default_factory=list)

    @property
    def texto_dia(self):
        """«jueves 5 de noviembre de 2026»."""
        return f"{servicios.texto_fecha(self.fecha)} de {self.fecha.year}"

    @property
    def texto_corto(self):
        """«jueves 5 de noviembre» (sin el año)."""
        return servicios.texto_fecha(self.fecha)

    @property
    def hay_comedor(self):
        return self.fecha.isoweekday() in servicios.DIAS_LECTIVOS

    @property
    def anotado(self):
        """Si alguien ha anotado algo ese día (si no, en lugar de la tabla, una frase)."""
        return any(f.comen or f.no_comen for f in self.filas)

    @property
    def completo(self):
        return all(f.terminada for f in self.filas)

    @property
    def faltan(self):
        return [f.clase for f in self.filas if not f.terminada]

    @property
    def comen(self):
        return sum(len(f.comen) for f in self.filas)

    @property
    def no_comen(self):
        return sum(len(f.no_comen) for f in self.filas)

    @property
    def sin_marcar(self):
        return sum(len(f.sin_marcar) for f in self.filas)

    @property
    def frase(self):
        """Lo que se dice en lugar de la tabla, o "" si hay tabla."""
        if not self.hay_comedor:
            return "Ese día no hay comedor: es fin de semana."
        if self.fecha > self.hoy:
            return "Ese día todavía no ha llegado: aún no hay nada anotado."
        if not self.anotado:
            if self.fecha == self.hoy:
                return "Todavía no se ha anotado nada en el comedor de hoy."
            return "Ese día no se anotó nada en el comedor."
        return ""

    @property
    def texto_comen(self):
        """«18 comen» o «1 come»."""
        return "1 come" if self.comen == 1 else f"{self.comen} comen"

    @property
    def texto_total(self):
        """«18 comen» o, si faltan clases, «12 comen hasta ahora»."""
        return self.texto_comen if self.completo else f"{self.texto_comen} hasta ahora"

    @property
    def texto_incompleto(self):
        """«Listado incompleto: faltan por anotar PTVAL 1 y PTVAL 2.», o "" si está completo."""
        faltan = self.faltan
        if not faltan:
            return ""
        return f"Listado incompleto: faltan por anotar {enumerar(faltan)}."

    @property
    def nombre_archivo(self):
        return f"comedor-{self.fecha:%Y-%m-%d}.pdf"


def del_dia(fecha):
    """El listado de un día: cada clase del centro con quién come, quién no y quién está sin
    marcar, y si el encargado la ha terminado."""
    filas = []
    if fecha.isoweekday() in servicios.DIAS_LECTIVOS and fecha <= servicios.hoy():
        for dia in comedor.resumen(fecha).clases:
            nombres = dict(comedor.con_nombres([c.estudiante for c in dia.companeros]))
            comen, no_comen, sin_marcar = [], [], []
            for c in dia.companeros:
                (comen if c.come else no_comen if c.no_come else sin_marcar).append(
                    nombres[c.estudiante]
                )
            filas.append(
                Fila(dia.clase.nombre, dia.tutor, comen, no_comen, sin_marcar, dia.terminada)
            )
    return Listado(fecha, servicios.hoy(), filas)


# --- El PDF (ReportLab) ----------------------------------------------------------------
# Texto de verdad (se puede buscar, copiar y leer con un lector de pantalla), A4 y con el
# título y el idioma en los metadatos. Colores de tokens.css: petróleo y menta.

PETROLEO = "#0b3c49"
MENTA = "#e3f4ef"


def _celda(nombres):
    """«3 · Ana, Hugo y Leo», o «—» si no hay nadie."""
    if not nombres:
        return "—"
    return f"<b>{len(nombres)}</b> · {_escapar(enumerar(nombres))}"


def _escapar(texto):
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pdf(listado):
    """El listado en PDF (bytes)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

    salida = io.BytesIO()
    documento = SimpleDocTemplate(
        salida,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"{TITULO} del {listado.texto_dia}",
        author="Despega · Colegio de Educación Especial Purísima Concepción",
        subject="Quién come en el comedor, por clase",
        creator="Despega",
        lang="es-ES",
    )
    base = getSampleStyleSheet()
    titulo = ParagraphStyle(
        "titulo",
        parent=base["Title"],
        fontSize=20,
        leading=25,
        alignment=0,
        textColor=colors.HexColor(PETROLEO),
        spaceAfter=4 * mm,
    )
    texto = ParagraphStyle("texto", parent=base["Normal"], fontSize=12, leading=16)
    aviso = ParagraphStyle(
        "aviso",
        parent=texto,
        fontName="Helvetica-Bold",
        textColor=colors.HexColor(PETROLEO),
        spaceAfter=3 * mm,
    )
    celda = ParagraphStyle("celda", parent=texto, fontSize=11.5, leading=15)
    cabecera = ParagraphStyle(
        "cabecera", parent=celda, fontName="Helvetica-Bold", textColor=colors.white
    )

    dia = f"Comedor del {_escapar(listado.texto_dia)}"
    if listado.frase:
        documento.build([Paragraph(dia, titulo), Paragraph(_escapar(listado.frase), texto)])
        return salida.getvalue()

    # El título en dos líneas, para que el total no se parta: «Comedor del …:» y «7 comen».
    partes = [Paragraph(f"{dia}:<br/>{_escapar(listado.texto_total)}", titulo)]

    if listado.texto_incompleto:
        partes.append(Paragraph(_escapar(listado.texto_incompleto), aviso))

    con_sin_marcar = listado.sin_marcar > 0
    cabeceras = ["Clase", "Come", "No come"] + (["Sin marcar"] if con_sin_marcar else [])
    filas = [[Paragraph(c, cabecera) for c in cabeceras]]
    for f in listado.filas:
        clase = f"<b>{_escapar(f.clase)}</b>"
        if f.tutor:
            clase += f"<br/>{_escapar(f.tutor)}"
        if not f.terminada:
            clase += "<br/><b>Sin terminar</b>"
        fila = [
            Paragraph(clase, celda),
            Paragraph(_celda(f.comen), celda),
            Paragraph(_celda(f.no_comen), celda),
        ]
        if con_sin_marcar:
            fila.append(Paragraph(_celda(f.sin_marcar), celda))
        filas.append(fila)
    total = [
        Paragraph("<b>Total del centro</b>", celda),
        Paragraph(f"<b>{_escapar(listado.texto_total)}</b>", celda),
        Paragraph(
            f"<b>{listado.no_comen}</b> no come{'' if listado.no_comen == 1 else 'n'}", celda
        ),
    ]
    if con_sin_marcar:
        total.append(Paragraph(f"<b>{listado.sin_marcar}</b> sin marcar", celda))
    filas.append(total)

    ancho = A4[0] - 36 * mm
    columnas = [0.22, 0.30, 0.24, 0.24] if con_sin_marcar else [0.24, 0.46, 0.30]
    tabla = Table(filas, colWidths=[ancho * c for c in columnas], repeatRows=1)
    tabla.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(PETROLEO)),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor(MENTA)),
                ("GRID", (0, 0), (-1, -1), 0.75, colors.HexColor(PETROLEO)),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    documento.build([*partes, tabla])
    return salida.getvalue()
