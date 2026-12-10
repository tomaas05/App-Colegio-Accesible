"""Carga datos de prueba ficticios para desarrollar sin depender de otras HU.

Uso:
    python manage.py cargar_datos_prueba               # carga si la base está vacía
    python manage.py cargar_datos_prueba --reiniciar   # borra los datos y los vuelve a cargar
    python manage.py cargar_datos_prueba --tarea-ahora # tarea para Lucía dentro de 1 minuto
                                                       # y para Hugo dentro de 6 (aviso previo);
                                                       # y hoy, tareas hechas con su emoción
    python manage.py cargar_datos_prueba --visita      # 5 aulas de visita y una visita guiada
                                                       # de hoy que guía Hugo (HU-05-08)

Todos los datos son inventados. Las imágenes son marcadores de posición
generados al vuelo (cuadros de color con texto), no pictogramas reales.
"""

import io
import shutil
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from apps.agenda.models import Ejecucion, EjecucionPaso, EstadoEjecucion, EstadoPaso
from apps.centro import visitas
from apps.centro.models import AsistenciaComedor, AulaVisita, ClaseComedorTerminada, VisitaGuiada
from apps.centro.servicios import ErrorDeCentro
from apps.comun import pictos_interfaz
from apps.comun.fuentes import fuente_titulos
from apps.horario.catalogo import crear_actividades
from apps.horario.models import ActividadDelDia, Asignatura, Franja, HorarioClase, TipoAsignatura
from apps.perfil.models import (
    HorarioDelDia,
    MetodoAcceso,
    Paleta,
    TamanoBotones,
    TamanoLetra,
    Tema,
    TipoTemporizador,
)
from apps.seguimiento.models import Emocion, EmocionDia, EmocionTarea
from apps.tareas import planificacion
from apps.tareas.models import Ambito, Asignacion, Paso, PlanB, Tarea
from apps.usuarios import avatares
from apps.usuarios.acceso import establecer_contrasena_imagenes
from apps.usuarios.models import Atencion, Clase, Estudiante, ImagenAcceso, Rol, Usuario

CONTRASENA = "despega2026"
CURSO = "2026-2027"
TODOS_LOS_DIAS = [1, 2, 3, 4, 5, 6, 7]  # también fin de semana, para poder probar cualquier día
CARPETAS_MEDIA = ["avatares", "tareas", "pasos", "asignaturas", "clases", "acceso"]

# Rejilla común de la contraseña de imágenes y combinación de prueba de los estudiantes.
# Visita al colegio (decisión 0008): 6 imágenes y se eligen 2 (antes, 12 y 3).
IMAGENES_ACCESO = ["perro", "gato", "sol", "luna", "coche", "casa"]
COMBINACION = ["perro", "sol"]
CONTRASENA_MATEO = "mateo2026"

# Colores oscuros: el texto blanco encima cumple contraste AA.
COLORES = ["#0B3C49", "#1F6F6B", "#7A3E9D", "#B54708", "#1D4ED8", "#9F1239", "#3F6212", "#5B21B6"]


def imagen(texto, color, nombre, redonda=False, picto=None):
    """El pictograma de ARASAAC de `picto` si ya está descargado; si no, un marcador.

    El marcador es un PNG de 256×256 con un texto centrado. Los pictogramas se bajan una
    vez con `python manage.py descargar_pictogramas` (decisión 0004).
    """
    descargado = pictos_interfaz.archivo(picto) if picto else None
    if descargado:
        return ContentFile(descargado.read_bytes(), name=f"{nombre}.png")
    lado = 256
    lienzo = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(lienzo)
    if redonda:
        dibujo.ellipse((0, 0, lado - 1, lado - 1), fill=color)
    else:
        dibujo.rounded_rectangle((0, 0, lado - 1, lado - 1), radius=40, fill=color)
    tamano = 120 if len(texto) <= 2 else 46
    fuente = fuente_titulos(tamano)  # Nunito: la de Pillow no dibuja las tildes
    caja = dibujo.textbbox((0, 0), texto, font=fuente)
    x = (lado - (caja[2] - caja[0])) / 2 - caja[0]
    y = (lado - (caja[3] - caja[1])) / 2 - caja[1]
    dibujo.text((x, y), texto, font=fuente, fill="white")
    salida = io.BytesIO()
    lienzo.save(salida, format="PNG")
    return ContentFile(salida.getvalue(), name=f"{nombre}.png")


class Command(BaseCommand):
    help = "Carga datos de prueba ficticios (usuarios, clases, horario, tareas y asignaciones)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reiniciar",
            action="store_true",
            help="Borra todos los datos (también los usuarios) y los carga de nuevo.",
        )
        parser.add_argument(
            "--tarea-ahora",
            action="store_true",
            help=(
                "Añade a Lucía una tarea que empieza dentro de un minuto y dura 15, y a Hugo "
                "otra dentro de 6 minutos (para ver el aviso de 5 minutos antes)."
            ),
        )
        parser.add_argument(
            "--visita",
            action="store_true",
            help=(
                "Crea 5 aulas de visita con lo que se hace en cada una y una visita guiada "
                "de hoy, de una hora, que guía Hugo (reunión del 10/12)."
            ),
        )

    def handle(self, *args, **opciones):
        if opciones["reiniciar"]:
            self.borrar_todo()
        elif Usuario.objects.filter(username="tutor").exists():
            self.stdout.write(
                self.style.WARNING(
                    "Los datos de prueba ya están cargados. Usa --reiniciar para recargarlos."
                )
            )
            if opciones["tarea_ahora"]:
                self.tarea_ahora()
                self.emociones_de_hoy()
            if opciones["visita"]:
                self.visita_de_hoy()
            return

        with transaction.atomic():
            self.cargar()
            self.emociones_de_ejemplo()
        if opciones["tarea_ahora"]:
            self.tarea_ahora()
            self.emociones_de_hoy()
        if opciones["visita"]:
            self.visita_de_hoy()
        self.resumen()

    # ------------------------------------------------------------------ borrar
    def borrar_todo(self):
        with transaction.atomic():
            Ejecucion.objects.all().delete()
            # Las visitas y sus aulas también: antes se quedaban, y un aula de prueba escrita
            # a mano («Aula 1»: «Aaa») seguía saliendo tras reiniciar (reunión del 10/12).
            VisitaGuiada.objects.all().delete()
            AulaVisita.objects.all().delete()
            ActividadDelDia.objects.all().delete()
            Asignacion.objects.all().delete()
            Paso.objects.all().delete()
            Tarea.objects.all().delete()
            HorarioClase.objects.all().delete()
            Asignatura.objects.all().delete()
            Franja.objects.all().delete()
            Atencion.objects.all().delete()
            ImagenAcceso.objects.all().delete()
            Estudiante.objects.all().delete()
            Clase.objects.all().delete()
            Usuario.objects.all().delete()
        for carpeta in CARPETAS_MEDIA:
            shutil.rmtree(settings.MEDIA_ROOT / carpeta, ignore_errors=True)
        self.stdout.write("Datos anteriores borrados.")

    # ------------------------------------------------------------------ cargar
    def cargar(self):
        hoy = timezone.localdate()

        # --- Adultos -------------------------------------------------------
        Usuario.objects.create_superuser("admin", password=CONTRASENA, first_name="Administración")
        tutora = self.adulto("tutor", "Ana", "Martín Ruiz", Rol.TUTOR)
        tutor2 = self.adulto("tutor2", "Pedro", "Gómez Sanz", Rol.TUTOR)
        profesional = self.adulto("profesional", "Luis", "Navarro Gil", Rol.PROFESIONAL)
        familiar = self.adulto("familiar", "Carmen", "López Vega", Rol.FAMILIAR)
        familiar2 = self.adulto("familiar2", "Javier", "Ortega Ramos", Rol.FAMILIAR)

        # --- Clases --------------------------------------------------------
        clase_a = Clase(nombre="PTVAL 1", curso_escolar=CURSO, descripcion_imagen="Clase PTVAL 1")
        clase_a.imagen.save(
            "ptval1.png", imagen("P1", COLORES[0], "ptval1", picto="girasol"), save=False
        )
        clase_a.save()
        clase_b = Clase(nombre="PTVAL 2", curso_escolar=CURSO, descripcion_imagen="Clase PTVAL 2")
        clase_b.imagen.save(
            "ptval2.png", imagen("P2", COLORES[1], "ptval2", picto="cohete"), save=False
        )
        clase_b.save()

        # --- Rejilla de la contraseña de imágenes --------------------------
        for orden, palabra in enumerate(IMAGENES_ACCESO, start=1):
            imagen_acceso = ImagenAcceso(orden=orden, descripcion_imagen=palabra)
            imagen_acceso.imagen.save(
                f"acceso{orden}.png",
                imagen(
                    palabra[:2].capitalize(),
                    COLORES[orden % len(COLORES)],
                    f"acceso{orden}",
                    picto=palabra,
                ),
                save=False,
            )
            imagen_acceso.save()
        self.combinacion = [ImagenAcceso.objects.get(descripcion_imagen=p).pk for p in COMBINACION]

        # --- Estudiantes ---------------------------------------------------
        nombres_a = [
            ("A01", "Lucía", "Fernández"),
            ("A02", "Mateo", "García"),
            ("A03", "Sofía", "Moreno"),
            ("A04", "Hugo", "Romero"),
            ("A05", "Martina", "Alonso"),
            ("A06", "Leo", "Jiménez"),
        ]
        nombres_b = [
            ("B01", "Daniela", "Torres"),
            ("B02", "Pablo", "Díaz"),
            ("B03", "Vega", "Ruiz"),
        ]
        estudiantes_a = [
            self.estudiante(c, n, a, clase_a, tutora, hoy, i)
            for i, (c, n, a) in enumerate(nombres_a)
        ]
        estudiantes_b = [
            self.estudiante(c, n, a, clase_b, tutor2, hoy, i + 3)
            for i, (c, n, a) in enumerate(nombres_b)
        ]
        lucia, mateo, sofia, hugo = estudiantes_a[:4]

        # Familiares: Carmen es la familiar de Lucía; Javier, de Daniela.
        for estudiante, adulto in [(lucia, familiar), (estudiantes_b[0], familiar2)]:
            estudiante.familiar = adulto
            estudiante.fecha_alta_familiar = hoy - timedelta(days=30)
            estudiante.save()

        # Luis (logopeda) atiende a Lucía y a Hugo.
        Atencion.objects.create(profesional=profesional, estudiante=lucia)
        Atencion.objects.create(profesional=profesional, estudiante=hugo)

        # Perfiles variados (el perfil se crea solo al crear el estudiante).
        p = lucia.perfil
        p.tamano_letra, p.tamano_botones = TamanoLetra.GRANDE, TamanoBotones.GRANDE
        p.tipo_temporizador, p.puede_ocultar_temporizador = TipoTemporizador.RADIAL, True
        p.save()
        p = mateo.perfil
        p.tema, p.tipo_temporizador = Tema.OSCURO, TipoTemporizador.NUMERICO
        # Mateo entra con contraseña de texto; el resto, con dos imágenes.
        p.metodo_acceso = MetodoAcceso.CONTRASENA
        p.save()
        mateo.usuario.set_password(CONTRASENA_MATEO)
        mateo.usuario.save()
        p = sofia.perfil
        p.usa_lector_pantalla = True
        p.paleta, p.max_tarjetas = Paleta.ALTO_CONTRASTE, 3
        p.tamano_botones, p.tamano_letra = TamanoBotones.MUY_GRANDE, TamanoLetra.MUY_GRANDE
        p.save()

        # --- Horario escolar -----------------------------------------------
        horas = [
            ((9, 0), (10, 0)),
            ((10, 0), (11, 0)),
            ((11, 30), (12, 30)),
            ((12, 30), (13, 30)),
            ((13, 30), (14, 30)),
        ]
        franjas = [
            Franja.objects.create(orden=i + 1, hora_inicio=time(*ini), hora_fin=time(*fin))
            for i, (ini, fin) in enumerate(horas)
        ]
        materias = [
            ("Lengua", TipoAsignatura.ASIGNATURA, "Le"),
            ("Matemáticas", TipoAsignatura.ASIGNATURA, "Ma"),
            ("Educación física", TipoAsignatura.ASIGNATURA, "EF"),
            ("Música", TipoAsignatura.ASIGNATURA, "Mú"),
            ("Taller de cocina", TipoAsignatura.TALLER, "Co"),
            ("Taller de reprografía", TipoAsignatura.TALLER, "Re"),
            ("Huerto", TipoAsignatura.TALLER, "Hu"),
        ]
        asignaturas = []
        for i, (nombre, tipo, sigla) in enumerate(materias):
            asignatura = Asignatura(nombre=nombre, tipo=tipo, descripcion_imagen=nombre)
            asignatura.imagen.save(
                f"asig{i}.png",
                imagen(sigla, COLORES[i % len(COLORES)], f"asig{i}", picto=nombre),
                save=False,
            )
            asignatura.save()
            asignaturas.append(asignatura)
        # Actividades del colegio (decisión 0009): recreo, logopedia, asamblea…
        siguiente_color = [len(materias)]

        def imagen_actividad(nombre):
            siguiente_color[0] += 1
            n = siguiente_color[0]
            return imagen(nombre[:2], COLORES[n % len(COLORES)], f"asig{n}", picto=nombre)

        crear_actividades(imagen_actividad)
        for desplazamiento, clase in [(0, clase_a), (3, clase_b)]:
            for dia in range(1, 6):
                for f, franja in enumerate(franjas):
                    asignatura = asignaturas[(dia + f + desplazamiento) % len(asignaturas)]
                    HorarioClase.objects.create(
                        clase=clase, dia_semana=dia, franja=franja, asignatura=asignatura
                    )

        # --- Tareas y pasos ------------------------------------------------
        mochila = self.tarea(
            "Preparar la mochila",
            "Meter en la mochila lo que necesito para hoy.",
            "Mo",
            Ambito.ESCOLAR,
            tutora,
            0,
            ["Coger la agenda", "Meter el estuche", "Meter el almuerzo", "Cerrar la mochila"],
        )
        manos = self.tarea(
            "Lavarse las manos",
            "Lavarse las manos con agua y jabón antes de comer.",
            "Ma",
            Ambito.ESCOLAR,
            tutora,
            1,
            ["Abrir el grifo", "Poner jabón", "Aclarar y secar"],
        )
        regar = self.tarea(
            "Regar las plantas",
            "Regar las plantas del huerto con la regadera.",
            "Ri",
            Ambito.ESCOLAR,
            tutora,
            2,
            [],
        )
        cuento = self.tarea(
            "Leer un cuento",
            "Elegir un cuento de la biblioteca y leerlo.",
            "Cu",
            Ambito.OCIO,
            tutora,
            3,
            [],
        )
        mesa = self.tarea(
            "Poner la mesa",
            "Ayudar a poner la mesa para la cena.",
            "Me",
            Ambito.CASA,
            familiar,
            4,
            ["Poner el mantel", "Poner los platos", "Poner los cubiertos"],
        )
        musica = self.tarea(
            "Escuchar música",
            "Escuchar una canción en el rincón de la música.",
            "Mú",
            Ambito.ESCOLAR,
            tutora,
            5,
            [],
            picto="musica",
        )
        # Plan B (HU-03-06): si no se puede regar (llueve, no hay agua…), por este orden.
        for orden, alternativa in enumerate([musica, cuento], start=1):
            PlanB.objects.create(tarea=regar, alternativa=alternativa, orden=orden)

        # --- Asignaciones --------------------------------------------------
        desde = hoy - timedelta(days=7)
        plan_a = [
            (mochila, (9, 0), (9, 15)),
            (manos, (10, 30), (10, 45)),
            (regar, (12, 0), (12, 30)),
            (cuento, (17, 0), (17, 30)),
        ]
        for estudiante in estudiantes_a:
            for tarea, ini, fin in plan_a:
                self.asignar(tarea, estudiante, tutora, ini, fin, desde)
        for estudiante in estudiantes_b:
            self.asignar(mochila, estudiante, tutor2, (9, 0), (9, 15), desde)
            self.asignar(manos, estudiante, tutor2, (11, 0), (11, 15), desde)
        # Tarea de casa que pone la familiar de Lucía.
        self.asignar(mesa, lucia, familiar, (20, 0), (20, 20), desde)

        # --- Mi horario que rellena el alumno (decisión 0009) ---------------
        # Por defecto lo rellena cada alumno. Lucía y Hugo lo tienen vacío; Mateo, relleno el
        # día lectivo de hoy (o el lunes, en fin de semana), alrededor de sus tareas (10:30
        # «Lavarse las manos» y 12:00 «Regar las plantas»), con un hueco libre de 12:30 a
        # 14:30. Martina ve el horario de su clase, como antes.
        dia = hoy + timedelta(days=(7 - hoy.weekday()) % 7 if hoy.weekday() >= 5 else 0)
        for nombre, ini, fin in [
            ("Asamblea", (9, 30), (10, 0)),
            ("Matemáticas", (10, 0), (10, 30)),
            ("Recreo", (10, 45), (11, 15)),
            ("Música", (11, 15), (12, 0)),
        ]:
            ActividadDelDia.objects.create(
                estudiante=mateo,
                fecha=dia,
                asignatura=Asignatura.objects.get(nombre=nombre),
                hora_inicio=time(*ini),
                hora_fin=time(*fin),
            )
        martina = estudiantes_a[4]
        martina.perfil.horario_del_dia = HorarioDelDia.CLASE
        martina.perfil.save()

        # --- Historial de ayer para Lucía ----------------------------------
        ayer = hoy - timedelta(days=1)
        hecha = Ejecucion.objects.create(
            asignacion=lucia.asignaciones.get(tarea=mochila),
            fecha=ayer,
            inicio_real=self.momento(ayer, 9, 1),
            fin_real=self.momento(ayer, 9, 12),
            estado=EstadoEjecucion.HECHA,
        )
        for paso in mochila.pasos.all():
            EjecucionPaso.objects.create(ejecucion=hecha, paso=paso, estado=EstadoPaso.HECHO)
        Ejecucion.objects.create(
            asignacion=lucia.asignaciones.get(tarea=manos),
            fecha=ayer,
            estado=EstadoEjecucion.VENCIDA,
        )
        Ejecucion.objects.create(
            asignacion=lucia.asignaciones.get(tarea=regar),
            fecha=ayer,
            inicio_real=self.momento(ayer, 12, 5),
            fin_real=self.momento(ayer, 12, 28),
            estado=EstadoEjecucion.HECHA,
        )

        # --- HU-05-05 · Comedor anotado dos días, para el listado en PDF ------
        self.comedor_de_ejemplo(hoy, estudiantes_a, estudiantes_b, hugo)

    def comedor_de_ejemplo(self, hoy, clase_a, clase_b, encargado):
        """Dos días lectivos antes del último (hoy, si es lectivo): uno completo y otro con
        PTVAL 2 sin terminar. Ni el último día lectivo ni el de hace una semana, que son los
        que anotan las pruebas del familiar (HU-06-03); las del encargado (HU-05-04) usan el
        miércoles que viene."""

        def lectivo_antes(dia):
            dia -= timedelta(days=1)
            while dia.isoweekday() > 5:
                dia -= timedelta(days=1)
            return dia

        ultimo = hoy if hoy.isoweekday() <= 5 else lectivo_antes(hoy)
        incompleto = lectivo_antes(ultimo)
        completo = lectivo_antes(incompleto)
        por = encargado.usuario

        def marcar(dia, estudiante, come):
            AsistenciaComedor.objects.create(
                fecha=dia, estudiante=estudiante, come=come, anotada_por=por
            )

        # Completo: todos marcados (no comen Leo y Vega) y las dos clases terminadas.
        for e in clase_a + clase_b:
            marcar(completo, e, e.codigo_estudiante not in ("A06", "B03"))
        for e in (clase_a[0], clase_b[0]):
            ClaseComedorTerminada.objects.create(fecha=completo, clase=e.clase, terminada_por=por)
        # Incompleto: PTVAL 1 terminada (no come Martina); en PTVAL 2, Daniela come, Pablo no
        # y Vega está sin marcar, así que la clase no se ha podido terminar.
        for e in clase_a:
            marcar(incompleto, e, e.codigo_estudiante != "A05")
        ClaseComedorTerminada.objects.create(
            fecha=incompleto, clase=clase_a[0].clase, terminada_por=por
        )
        marcar(incompleto, clase_b[0], True)
        marcar(incompleto, clase_b[1], False)
        self.dias_comedor = (completo, incompleto)

    # ------------------------------------------------------------- auxiliares
    def adulto(self, username, nombre, apellidos, rol):
        usuario = Usuario(username=username, first_name=nombre, last_name=apellidos, rol=rol)
        usuario.set_password(CONTRASENA)
        usuario.save()
        return usuario

    def estudiante(self, codigo, nombre, apellidos, clase, tutor, hoy, color):
        usuario = Usuario(
            username=f"est-{codigo.lower()}",
            first_name=nombre,
            last_name=apellidos,
            rol=Rol.ESTUDIANTE,
        )
        establecer_contrasena_imagenes(usuario, self.combinacion, guardar=False)
        usuario.save()
        estudiante = Estudiante(
            usuario=usuario,
            codigo_estudiante=codigo,
            clase=clase,
            tutor=tutor,
            fecha_alta_tutor=hoy - timedelta(days=60),
        )
        # Avatares de su propia galería, distintos de las imágenes de la contraseña
        # (retrospectiva del 19/11): A01 el primero, A02 el segundo…
        archivo = avatares.archivo(avatares.de_codigo(codigo), codigo)
        estudiante.avatar.save(archivo.name, archivo, save=False)
        estudiante.save()
        return estudiante

    def tarea(self, nombre, descripcion, sigla, ambito, creador, color, pasos, picto=None):
        tarea = Tarea(
            nombre=nombre,
            descripcion=descripcion,
            descripcion_imagen=nombre,
            ambito=ambito,
            creador=creador,
        )
        tarea.imagen.save(
            f"t{color}.png",
            imagen(sigla, COLORES[color % len(COLORES)], f"t{color}", picto=picto or nombre),
            save=False,
        )
        tarea.save()
        for orden, texto in enumerate(pasos, start=1):
            paso = Paso(tarea=tarea, orden=orden, descripcion=texto, descripcion_imagen=texto)
            paso.imagen.save(
                f"t{color}p{orden}.png",
                imagen(
                    str(orden),
                    COLORES[(color + 2) % len(COLORES)],
                    f"t{color}p{orden}",
                    picto=texto,
                ),
                save=False,
            )
            paso.save()
        return tarea

    def asignar(self, tarea, estudiante, por, inicio, fin, desde):
        return Asignacion.objects.create(
            tarea=tarea,
            estudiante=estudiante,
            asignado_por=por,
            hora_inicio=time(*inicio),
            hora_fin=time(*fin),
            dias_semana=TODOS_LOS_DIAS,
            vigencia_desde=desde,
        )

    @staticmethod
    def momento(dia, hora, minuto):
        return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))

    def tarea_ahora(self):
        lucia = Estudiante.objects.get(codigo_estudiante="A01")
        ahora = timezone.localtime() + timedelta(minutes=1)
        inicio = ahora.replace(second=0, microsecond=0)
        fin = inicio + timedelta(minutes=15)
        if fin.date() != inicio.date():
            self.stdout.write(self.style.WARNING("Es casi medianoche: no se añade la tarea."))
            return
        choque = planificacion.choque_en_fecha(lucia, inicio.date(), inicio.time(), fin.time())
        if choque:
            self.stdout.write(self.style.WARNING(f"No se añade: se solaparía con {choque.texto}."))
            return
        tarea = Tarea.objects.get(nombre="Lavarse las manos")
        Asignacion.objects.create(
            tarea=tarea,
            estudiante=lucia,
            asignado_por=lucia.tutor,
            hora_inicio=inicio.time(),
            hora_fin=fin.time(),
            dias_semana=[inicio.isoweekday()],
            vigencia_desde=inicio.date(),
            vigencia_hasta=inicio.date(),
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Tarea para Lucía hoy de {inicio:%H:%M} a {fin:%H:%M}: «{tarea.nombre}»."
            )
        )
        self.tarea_pronto()

    # Las aulas que se enseñan en las visitas, en el orden del recorrido (HU-05-08).
    AULAS_VISITA = [
        ("Biblioteca", "Aquí leemos cuentos, buscamos libros y escuchamos historias."),
        ("Huerto", "Plantamos tomates, lechugas y flores, y las regamos cada día."),
        ("Taller de cocina", "Preparamos recetas sencillas: bocadillos, macedonia y galletas."),
        ("Sala de informática", "Usamos los ordenadores y las tabletas para aprender y jugar."),
        ("Gimnasio", "Hacemos psicomotricidad y jugamos con pelotas, aros y colchonetas."),
    ]

    def visita_de_hoy(self):
        """Reunión del 10/12: para probar «Visita guiada» → «Ver las aulas». Crea las aulas que
        falten y una visita de una hora que guía Hugo, desde la hora en punto siguiente."""
        aulas = [
            AulaVisita.objects.filter(nombre=nombre).first() or visitas.crear_aula(nombre, texto)
            for nombre, texto in self.AULAS_VISITA
        ]
        hugo = Estudiante.objects.get(codigo_estudiante="A04")
        ahora = timezone.localtime()
        if ahora.isoweekday() > 5:
            self.stdout.write(
                self.style.WARNING("Hoy no es lectivo: hay 5 aulas, pero no se crea la visita.")
            )
            return
        # Desde ahora (o las 8:00) y, si choca con otra tarea de Hugo, desde cada hora en punto.
        primera = max(ahora.replace(second=0, microsecond=0), ahora.replace(hour=8, minute=0))
        candidatas = [primera] + [
            ahora.replace(hour=h, minute=0, second=0, microsecond=0)
            for h in range(primera.hour + 1, 20)
        ]
        for inicio in candidatas:
            fin = inicio + timedelta(hours=1)
            if fin.date() != inicio.date():
                break
            datos = visitas.Datos(
                fecha=inicio.date(),
                hora_inicio=inicio.time(),
                hora_fin=fin.time(),
                aulas=aulas,
                embajadores=[hugo],
            )
            try:
                visitas.crear_visita(datos, por=Usuario.objects.get(username="admin"))
            except ErrorDeCentro:
                continue  # choca con otra tarea de Hugo: la hora siguiente
            self.stdout.write(
                self.style.SUCCESS(
                    f"Visita guiada hoy de {datos.hora_inicio:%H:%M} a {datos.hora_fin:%H:%M}, "
                    "con Hugo de embajador y 5 aulas."
                )
            )
            return
        self.stdout.write(self.style.WARNING("Hoy ya no hay hueco: hay 5 aulas, sin visita."))

    def tarea_pronto(self):
        """Decisión 0009: a Hugo, una tarea dentro de 6 minutos. Al minuto de entrar le sale
        «En 5 minutos: Preparar la mochila» (aviso 5 minutos antes de empezar). Es la de 4
        pasos, para ver también los pasos hechos."""
        hugo = Estudiante.objects.get(codigo_estudiante="A04")
        inicio = (timezone.localtime() + timedelta(minutes=6)).replace(second=0, microsecond=0)
        fin = inicio + timedelta(minutes=10)
        if fin.date() != inicio.date():
            return
        choque = planificacion.choque_en_fecha(hugo, inicio.date(), inicio.time(), fin.time())
        if choque:
            self.stdout.write(
                self.style.WARNING(f"No se añade la de Hugo: se solaparía con {choque.texto}.")
            )
            return
        tarea = Tarea.objects.get(nombre="Preparar la mochila")
        Asignacion.objects.create(
            tarea=tarea,
            estudiante=hugo,
            asignado_por=hugo.tutor,
            hora_inicio=inicio.time(),
            hora_fin=fin.time(),
            dias_semana=[inicio.isoweekday()],
            vigencia_desde=inicio.date(),
            vigencia_hasta=inicio.date(),
        )
        aviso = inicio - timedelta(minutes=5)
        self.stdout.write(
            self.style.SUCCESS(
                f"Tarea para Hugo hoy de {inicio:%H:%M} a {fin:%H:%M}: «{tarea.nombre}» "
                f"(el aviso de 5 minutos antes sale a las {aviso:%H:%M})."
            )
        )

    # --------------------------------------------- cómo se han sentido (HU-06-01)
    def emociones_de_ejemplo(self):
        """El último día lectivo antes de hoy, Lucía y Hugo. Hoy, con --tarea-ahora."""
        anterior = timezone.localdate() - timedelta(days=1)
        while anterior.weekday() >= 5:
            anterior -= timedelta(days=1)
        lucia = Estudiante.objects.get(codigo_estudiante="A01")
        hugo = Estudiante.objects.get(codigo_estudiante="A04")
        self.emociones_del_dia(anterior, lucia, hugo, dia_de_lucia=Emocion.REGULAR)

    def hecha(self, estudiante, tarea, dia, ini, fin, plan_b=None, emocion=""):
        """Una tarea hecha ese día (con plan B si se da) y, si se da, cómo se sintió."""
        ejecucion, _ = Ejecucion.objects.update_or_create(
            asignacion=estudiante.asignaciones.get(tarea=tarea, vigencia_hasta__isnull=True),
            fecha=dia,
            defaults={
                "inicio_real": self.momento(dia, *ini),
                "fin_real": self.momento(dia, *fin),
                "estado": EstadoEjecucion.HECHA,
                "no_realizable_el": self.momento(dia, *ini) if plan_b else None,
                "plan_b": plan_b,
            },
        )
        if emocion:
            EmocionTarea.objects.update_or_create(
                ejecucion=ejecucion,
                defaults={"emocion": emocion, "registrada_el": self.momento(dia, *fin)},
            )
        return ejecucion

    def emociones_del_dia(self, dia, lucia, hugo, dia_de_lucia="", dia_de_hugo=Emocion.BIEN):
        """HU-06-01. Lucía: «Preparar la mochila», Bien, y «Regar las plantas» sin contestar.
        Hugo: «Preparar la mochila», Bien; «Lavarse las manos» sin contestar; y «Regar las
        plantas» no se pudo y eligió del plan B «Escuchar música», Regular. Y cómo ha ido el
        día, si se da (solo cuando ya no les queda nada por hacer)."""
        nombres = (
            "Preparar la mochila",
            "Lavarse las manos",
            "Regar las plantas",
            "Escuchar música",
        )
        mochila, manos, regar, musica = (Tarea.objects.get(nombre=n) for n in nombres)
        self.hecha(lucia, mochila, dia, (9, 1), (9, 12), emocion=Emocion.BIEN)
        self.hecha(lucia, regar, dia, (12, 5), (12, 28))
        self.hecha(hugo, mochila, dia, (9, 0), (9, 14), emocion=Emocion.BIEN)
        self.hecha(hugo, manos, dia, (10, 31), (10, 44))
        self.hecha(hugo, regar, dia, (12, 2), (12, 25), plan_b=musica, emocion=Emocion.REGULAR)
        for estudiante, emocion in ((lucia, dia_de_lucia), (hugo, dia_de_hugo)):
            if emocion:
                EmocionDia.objects.update_or_create(
                    estudiante=estudiante,
                    fecha=dia,
                    defaults={"emocion": emocion, "registrada_el": self.momento(dia, 17, 35)},
                )

    def emociones_de_hoy(self):
        """Con --tarea-ahora: lo mismo hoy, sin la del día (aún les quedan tareas)."""
        hoy = timezone.localdate()
        lucia = Estudiante.objects.get(codigo_estudiante="A01")
        hugo = Estudiante.objects.get(codigo_estudiante="A04")
        self.emociones_del_dia(hoy, lucia, hugo, dia_de_hugo="")
        self.stdout.write(
            self.style.SUCCESS(
                "Hoy Lucía y Hugo ya han hecho algunas tareas y han dicho cómo se sentían "
                "(seguimiento de hoy y día del familiar)."
            )
        )

    def resumen(self):
        self.stdout.write(self.style.SUCCESS("Datos de prueba cargados."))
        self.stdout.write(
            f"\n  Contraseña de todos los adultos: {CONTRASENA}\n"
            "  admin        Administración (también entra en /admin/)\n"
            "  tutor        Ana, tutora de PTVAL 1 (6 estudiantes)\n"
            "  tutor2       Pedro, tutor de PTVAL 2 (3 estudiantes)\n"
            "  profesional  Luis, logopeda; atiende a Lucía y a Hugo\n"
            "  familiar     Carmen, familiar de Lucía\n"
            "  familiar2    Javier, familiar de Daniela\n"
            "\n  Estudiantes (pulsan su avatar): Lucía, Mateo, Sofía, Hugo, Martina y Leo\n"
            "  en PTVAL 1; Daniela, Pablo y Vega en PTVAL 2.\n"
            f"  Después eligen 2 imágenes: {', '.join(COMBINACION)} (en cualquier orden).\n"
            f"  Mateo, en cambio, escribe la contraseña {CONTRASENA_MATEO}.\n"
            "  Sofía tiene marcado que usa lector de pantalla.\n"
            "  Mi horario (decisión 0009): lo rellena cada alumno. Mateo ya lo tiene relleno\n"
            "  hoy; Lucía y Hugo, vacío; Martina ve el horario de su clase.\n"
            "  «Preparar la mochila» tiene 4 pasos.\n"
            f"  {Tarea.objects.count()} tareas, {Asignacion.objects.count()} asignaciones, "
            f"{HorarioClase.objects.count()} casillas de horario, "
            f"{Ejecucion.objects.count()} tareas ya empezadas o hechas (Lucía y Hugo).\n"
            "  Cómo se han sentido (HU-06-01): Lucía y Hugo, el último día lectivo; hoy,\n"
            "  con --tarea-ahora. El familiar lo ve en «Día en el colegio» (Carmen, Lucía).\n"
        )
        completo, incompleto = getattr(self, "dias_comedor", (None, None))
        if completo:
            self.stdout.write(
                "  Listado del comedor (admin): completo el "
                f"{completo:%d/%m/%Y}; incompleto el {incompleto:%d/%m/%Y} (falta PTVAL 2).\n"
            )
