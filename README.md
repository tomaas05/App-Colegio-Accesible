# Despega · Agenda accesible

Aplicación web para que el alumnado del Colegio de Educación Especial Purísima Concepción organice su tiempo y sus tareas, y para que tutores, profesionales y familias la configuren y la sigan. Proyecto de DGP y MDA (Universidad de Granada) de **Despega Team**.

> **Estado: iteración 3.** Están en `main` todas las historias de usuario de las iteraciones 1, 2 y 3, con sus pruebas unitarias y de navegador (axe y sin desplazamiento en 6 tamaños).

### Qué funciona ya

| Dirección | Pantalla | HU | Responsable |
| --- | --- | --- | --- |
| `/` | Portada «¿Cuál es tu clase?» y, en pequeño, «Soy un adulto» (B01 + B02). Aquí llega quien no ha entrado | HU-01-06 | Manu |
| `/estudiante/clase/<id>/` | Avatares de la clase (B03) → 2 de 6 imágenes o contraseña. `/estudiante/` lleva a la portada | HU-01-06 | Manu |
| `/horario/semana/` | Inicio del estudiante al entrar: los días de lunes a viernes con su forma, hoy bien distinto; cada día abre «Mi horario» de ese día. Es la única pantalla del estudiante con la barra completa y «Salir» ([decisión 0008](docs/decisiones/0008-pantallas-del-estudiante-mas-visuales.md)) | HU-03-11 · HU-01-06 | Javi · Manu |
| `/entrar/` | Entrar como tutor, profesional, familiar o administrador (B12), con bloqueo tras 5 fallos | HU-01-07 | Manu |
| `/panel/` | Pantalla principal del adulto, con su nombre y sus opciones (B13) | HU-01-07 | Manu |
| `/usuarios/` | Cuentas con filtros (B20), crear cuenta (B21) y cargar una lista de estudiantes desde un CSV. Solo el administrador | HU-01-01 | Manu |
| `/clases/` | Clases del centro: buscar, crear, cambiar el nombre, el curso, la imagen y los estudiantes, poner el tutor de toda la clase y eliminar una vacía. Solo el administrador (reunión del 10/12) | HU-01-01 · HU-01-05 | Manu |
| `/usuarios/vinculos/` | Tutor y familiar de cada estudiante (B25). Solo el administrador. Cada adulto ve a sus estudiantes en su panel. Si se cambia un tutor que ya tenía, antes pregunta (quién será, cuántas tareas pasan, que el anterior deja de verlo) y las tareas vigentes que le puso el anterior pasan al nuevo | HU-01-04 · HU-01-05 | Manu |
| `/agenda/` | Agenda del día del estudiante y modo «Escuchar» para oír el nombre de botones y tareas. Si un adulto le cambia o le cancela una tarea, lo ve como una ventana en la pantalla en la que esté, con el pictograma y una frase con lo que hará en su lugar. Los botones de todas sus pantallas van arriba o abajo, según su perfil | HU-02-01 a HU-02-04 · HU-04-03 · HU-04-06 · HU-07-05 | Tomás · Jorge |
| `/agenda/tarea/<id>/` | Detalle de una tarea: pasos, temporizador, avisos y opciones al agotarse el tiempo, Empezar y Terminar | HU-02-02 a HU-02-04 · HU-07-01 a HU-07-03 | Tomás · Jorge |
| `/tareas/crear/` · `/tareas/catalogo/` · `/tareas/asignar/` | Crear una tarea, ver las creadas y asignarlas a mis estudiantes; cambiar y borrar solo las propias. El familiar crea tareas para casa, fuera del horario escolar. Solo tutor, profesional y familiar | HU-03-01 · HU-03-03 · HU-03-07 | Úrsula |
| `/tareas/ocio/` · `/tareas/ocio/permisos/` · `/tareas/ocio/pendientes/` | El estudiante con permiso de su tutor crea, cambia y borra sus tareas de ocio (B31, B32); el tutor da el permiso y las aprueba | HU-03-09 · HU-03-10 | Úrsula |
| `/pictogramas/buscar/` · `/pictogramas/<id>.png` | Buscador de pictogramas de ARASAAC en el servidor y copia local de cada uno. Solo adultos ([decisión 0004](docs/decisiones/0004-pictogramas-arasaac.md)) | HU-03-01 | Úrsula |
| `/perfil/` · `/perfil/<codigo>/` | «Alumnos» del tutor; al pulsar uno, su perfil visual, qué tareas ve, baja sobrecarga sensorial y temporizador y tipo de aviso (B52, B53, B54), con vista previa en cada opción, cómo se ve la hora (reloj, números, los dos o ninguno) la posición de los botones (arriba o abajo) y qué categorías puede cambiar el alumno. El temporizador, por categorías (tipo, tipo de aviso, verlo o esconderlo y sonidos); los avisos y la baja sobrecarga, solo el tutor | HU-04-01 · HU-04-02 · HU-04-04 · HU-04-05 · HU-04-06 · HU-07-01 a HU-07-03 · HU-07-06 | Jorge |
| `/perfil/mi-pantalla/` | El estudiante cambia cómo ve su pantalla, solo en lo que su tutor le deja; cada opción se guarda al tocarla | HU-04-05 | Jorge · Manu |
| `/horario/` · `/horario/mi-horario/` | El administrador carga el horario de cada clase (B37); el estudiante ve el de su clase, un día cada vez, con un reloj de agujas en cada clase | HU-03-11 | Javi |
| `/panel/mis-estudiantes/` | El profesional elige en la lista del centro los estudiantes que atiende (B26) | HU-01-08 | Javi |
| `/panel/mis-estudiantes/<código>/agenda/` | Agenda de un estudiante que atiendo, solo consulta, día a día (B27) | HU-01-09 | Javi |
| `/centro/comedor/` | El administrador asigna, mes a mes, el comedor de cada día y el reparto del menú a un estudiante, y sube el menú del mes. Salen en su agenda como una tarea más; lo que no tiene estudiante, «Pendiente de asignar» (B67) | HU-05-03 | Javi |
| `/centro/comedor/listado/` · `/centro/comedor/listado/pdf/?dia=AAAA-MM-DD` | El administrador elige un día y ve, clase por clase, quién come, quién no y quién está sin marcar, con el total del centro (B68). Si el comedor de ese día no está terminado, se dice «Listado incompleto» y qué clases faltan. «Descargar PDF» da el mismo listado en A4 para la cocina, sin datos médicos | HU-05-05 | Javi (hecha por Manu) |
| `/centro/comedor/hoy/` | El estudiante encargado del comedor de hoy entra desde su tarea «Comedor» ya empezada: ve las clases (B60) y, en cada una, marca a cada compañero con «Come» o «No come» (B61, dos botones desde la decisión 0008); al acabar, «Clase terminada». Al pie, cuántos comen hoy en el centro | HU-05-04 | Javi |
| `/centro/menu/` | El estudiante que reparte el menú este mes entra desde su tarea «Reparto del menú» ya empezada (cualquier día del mes mientras sea el encargado): ve las clases con «Entregados N de M» o «✓ Terminada» (B62) y, en cada una, toca «Dar el menú» en cada compañero; ya dado, queda «✓ Entregado» sin botón y no se puede dar dos veces (B63). Al pie, cuántos le faltan. Si el administrador cambia de encargado a mitad de mes, el nuevo ve lo que ya entregó el anterior | HU-05-06 | Javi |
| `/centro/reprografia/` | El tutor (con los alumnos de su clase) o el administrador pone a un estudiante, un día y a una hora, la tarea «Reprografía» con sus copias, tipo de trabajo, color y aula; sale en su agenda con tres fases (recoger, hacer el trabajo, repartir). Se cambia o se quita mientras el estudiante no la ha empezado (B66) | HU-05-01 | Javi |
| `/agenda/tarea/<id>/` (la tarea «Reprografía») | El estudiante ve en su tarea, antes de empezar y con ella en marcha, las copias, qué hay que hacer (imprimir, fotocopiar o plastificar; en color o en blanco y negro) y el aula donde recoger y devolver el material (B64). Lo pone `centro/_en_la_tarea.html` dentro de la pantalla de la tarea de Tomás. Con «No puedo hacerla» se avisa a su tutor, y el tutor ve en su lista si está empezada, hecha o sin hacer | HU-05-02 | Javi |
| `/centro/visitas/` · `/centro/visitas/aulas/` | El administrador crea las aulas de visita (nombre, descripción y orden en el recorrido) y cada visita guiada con su día, sus horas, sus aulas y uno o más estudiantes embajadores, que la tienen en su agenda como una tarea más; sin embajador, «Pendiente de asignar». Se cambia o se quita sin perder lo que un embajador ya ha empezado (B67) | HU-05-07 | Javi |
| `/seguimiento/como-me-siento/tarea/<id>/` · `/seguimiento/como-me-siento/dia/` | Al terminar una tarea, «¿Cómo te has sentido?» con tres caras (Bien, Regular, Mal) y «No responder» (B09); al acabar, el «¡Bravo!». Cuando ya no le queda nada por hacer hoy, «¿Cómo ha ido el día?» al volver a su inicio o a «Tareas de hoy». Se guarda la emoción y cuándo la dijo; si no contesta, no se insiste ([decisión 0010](docs/decisiones/0010-como-me-siento.md)) | HU-06-01 | Manu |
| `/seguimiento/` · `/seguimiento/dia/<código>/` | El tutor y el profesional ven en el seguimiento de hoy, plegado en cada alumno, «Cómo se ha sentido» en cada tarea hecha y en el día; el familiar lo ve como una parte más del día de su estudiante | HU-06-01 · HU-06-02 · HU-06-03 | Manu |
| `/agenda/tarea/<id>/visita/` · `/agenda/tarea/<id>/visita/<aula>/` | El estudiante embajador, desde su tarea «Visita guiada» de hoy («Ver las aulas»), ve las aulas de su visita en el orden del recorrido, cada una con su número, y al tocar una ve su nombre y su descripción, con «Escuchar» (B65). Una visita que se queda sin aulas no sale en su agenda | HU-05-08 | Tomás |

Cuando se fusione tu historia, añade aquí sus pantallas.

Los adultos tienen una barra con el logotipo (lleva a su pantalla principal) y un panel lateral con sus opciones: [decisión 0003](docs/decisiones/0003-estructura-y-navegacion.md). Todas las pantallas tienen además una barra de título (dónde estoy, la fecha de hoy y, el estudiante, su nombre y la hora) y ninguna se desplaza: lo que no cabe pasa de pantalla con «Anterior / Siguiente» ([decisión 0005](docs/decisiones/0005-sin-desplazamiento-y-revision-profesora.md)). La letra de las pantallas sale del perfil del estudiante y la maquetación se comprueba en 6 tamaños con el peor perfil ([decisión 0007](docs/decisiones/0007-letra-del-perfil-y-encuadre.md); guía en [.claude/skills/despega-maquetacion](.claude/skills/despega-maquetacion/SKILL.md)). La auditoría de interfaz está en [docs/iteracion-1/auditoria-ui.md](docs/iteracion-1/auditoria-ui.md).

## Tecnologías

| Capa | Herramienta |
| --- | --- |
| Servidor | Python 3.12 + Django 5.2 LTS (Django REST Framework solo para endpoints JSON) |
| Interfaz | Plantillas de Django + HTMX + CSS propio con variables |
| Base de datos | PostgreSQL 16 |
| Seguridad | Argon2, django-axes, HTTPS con Caddy |
| Contenedores | Docker + Docker Compose |
| Pruebas | pytest-django, Playwright + axe-core, Lighthouse |
| Calidad | GitHub Actions, ruff, pre-commit |

Justificación completa en la Propuesta Técnica (apartado 5.2) y en [docs/decisiones/0001-stack.md](docs/decisiones/0001-stack.md).

## Empezar

Guías paso a paso (al principio de cada una hay una tabla para saber qué camino te toca según tu versión):

- [Ubuntu 20.04 / 22.04 / 24.04](docs/instalacion/ubuntu.md)
- [Windows 10 / 11](docs/instalacion/windows.md)

| Sistema | Camino recomendado |
| --- | --- |
| Ubuntu 22.04 o 24.04 | Docker |
| Ubuntu 20.04 | Actualizar a 22.04 (ver guía) |
| Windows 11 23H2 o posterior | Docker Desktop |
| Windows 10 | Sin Docker (Python y PostgreSQL instalados) |

Resumen con Docker:

```bash
# Si ya tienes el repositorio: git switch main && git pull   (en lugar de clonar)
git clone https://github.com/tomaas05/App-Colegio-Accesible.git
cd App-Colegio-Accesible
cp .env.example .env
docker compose up --build
```

Abre <http://localhost:8000>: debe aparecer la portada «¿Quién eres?». Después carga los datos de prueba (`docker compose exec web python manage.py cargar_datos_prueba`) y entra como estudiante o como adulto (ver [Datos de prueba](#datos-de-prueba)).

## Estructura

```text
App-Colegio-Accesible/
├── apps/                    # Una app de Django por módulo del reparto de la iteración 1
│   ├── usuarios/            #   Usuario, clase, estudiante, atención            (Manu)
│   ├── agenda/              #   Ejecución y avance de pasos                     (Tomás)
│   ├── tareas/              #   Tarea, paso, asignación                         (Úrsula)
│   ├── perfil/              #   Perfil visual y temporizador                    (Jorge)
│   ├── horario/             #   Franja, asignatura, horario de clase            (Javi)
│   ├── centro/              #   Tareas del centro (iteración 2)
│   ├── seguimiento/         #   Seguimiento y bienestar (iteración 2)
│   └── comun/               #   Comando cargar_datos_prueba
│       ├── models.py        #     tablas de la app (ver docs/iteracion-1/base-datos/)
│       ├── admin.py         #     cómo se ven en /admin/
│       ├── migrations/
│       ├── templates/<app>/ #     plantillas propias de la app
│       └── tests/
├── config/                  # Proyecto Django
│   ├── settings/            #   base.py · dev.py · test.py
│   └── urls.py
├── templates/               # base.html y sus parciales (_cabecera, _aside); 403, 404 y 500
├── static/
│   ├── css/                 #   tokens.css (paleta y tamaños) · base.css (foco, botones…)
│   ├── fonts/               #   Open Sans y Nunito servidas por nosotros (RNF1.1.2)
│   ├── img/                 #   Logotipo, icono y pictogramas de la interfaz
│   ├── js/
│   └── vendor/htmx/
├── tests/                   # Pruebas de humo, de la base de datos y e2e de accesibilidad
├── docker/                  # entrypoint.sh y Caddyfile (HTTPS para la demo)
├── docs/
│   ├── instalacion/         #   Guías Ubuntu y Windows
│   ├── iteracion-1/         #   Bocetos y diseño de la base de datos (entregables It1)
│   ├── decisiones/          #   Registro de decisiones técnicas (ADR)
│   ├── actas/               #   Actas de reunión
│   ├── manual-coordinacion.md
│   ├── contribuir.md        #   Ramas, commits y pull requests
│   └── demo-https.md        #   Cómo montar la demo en la Wi-Fi del aula
├── requirements/            # base.txt (ejecución) · dev.txt (pruebas y calidad)
├── Dockerfile · docker-compose.yml
└── pyproject.toml           # Configuración de ruff y pytest
```

## Órdenes habituales

| Para… | Con Docker | Sin Docker (entorno virtual activado) |
| --- | --- | --- |
| Arrancar | `docker compose up` | `python manage.py runserver` |
| Pruebas | `docker compose exec web pytest` | `pytest` |
| Accesibilidad | — (necesita navegador, hazlo sin Docker) | `pytest -m e2e` |
| Migraciones | `docker compose exec web python manage.py makemigrations` | `python manage.py makemigrations` |
| Cargar datos de prueba | `docker compose exec web python manage.py cargar_datos_prueba` | `python manage.py cargar_datos_prueba` |
| Volver a cargarlos desde cero | `… cargar_datos_prueba --reiniciar` | ídem |
| Tarea para Lucía en 1 minuto | `… cargar_datos_prueba --tarea-ahora` | ídem |
| Revisar estilo | `docker compose exec web ruff check .` | `ruff check .` |
| Descargar los pictogramas de la interfaz | `docker compose exec web python manage.py descargar_pictogramas` | `python manage.py descargar_pictogramas` |
| Desbloquear a quien ha fallado 5 veces | `docker compose exec web python manage.py axes_reset` | `python manage.py axes_reset` |

## Datos de prueba

`cargar_datos_prueba` crea usuarios, dos clases, el horario, cinco tareas con pasos y sus asignaciones. Todo es ficticio, y las imágenes son marcadores de posición generados al vuelo. **Contraseña de todos los adultos: `despega2026`.**

| Usuario | Quién es |
| --- | --- |
| `admin` | Administración; también entra en <http://localhost:8000/admin/> |
| `tutor` | Ana, tutora de PTVAL 1 (Lucía, Mateo, Sofía, Hugo, Martina y Leo) |
| `tutor2` | Pedro, tutor de PTVAL 2 (Daniela, Pablo y Vega) |
| `profesional` | Luis, logopeda; atiende a Lucía y a Hugo |
| `familiar` | Carmen, familiar de Lucía |
| `familiar2` | Javier, familiar de Daniela |

Los adultos entran en <http://localhost:8000/entrar/> y llegan a su pantalla principal (`/panel/`). Tras **5 intentos fallidos seguidos**, ese usuario queda bloqueado **5 minutos** en ese equipo; los demás pueden seguir entrando (ver [docs/decisiones/0002-entrada-y-sesion.md](docs/decisiones/0002-entrada-y-sesion.md)). Para no esperar mientras pruebas: `axes_reset` (tabla de arriba).

Los estudiantes entran desde la portada: **Estudiante → su clase → su avatar** y después, según su perfil, eligen 2 imágenes (**perro y sol**, en cualquier orden) o, en el caso de **Mateo**, escriben la contraseña **`mateo2026`**. Sofía tiene marcado que usa lector de pantalla. Las tareas de PTVAL 1 son a las 9:00, 10:30, 12:00 y 17:00, todos los días (también el fin de semana, para poder probar cualquier día). Lucía tiene además ejecuciones de ayer y una tarea de casa a las 20:00. Lucía, Mateo y Sofía tienen perfiles distintos del de por defecto.

> Por ejemplo, Lucía: <http://localhost:8000> → Estudiante → PTVAL 1 → Lucía → perro, sol y flor → su agenda. Al equivocarse sale «No es correcto. Vuelve a intentarlo.» y puede repetir sin límite: a los estudiantes no se les bloquea (ver la decisión 0002).
>
> El atajo de desarrollo `/agenda/?como=A01` (con `AGENDA_ENTRAR_COMO=1` en el `.env`) ya no hace falta y se quitará.

### Crear cuentas y cargar una lista de estudiantes

Entra como `admin` → **Usuarios**. Desde ahí, **Crear cuenta** da de alta a un estudiante (clase, avatar, código automático y 2 imágenes o contraseña) o a un adulto (usuario y contraseña inicial). Un administrador creado así también entra en <http://localhost:8000/admin/>, igual que `admin`. Los usuarios que empiezan por `est-` están reservados a los estudiantes (`est-a01` es Lucía por dentro). **Cargar lista de estudiantes** crea una clase entera desde un CSV con estas columnas (hay una plantilla para descargar en la propia pantalla):

```text
nombre;apellidos;imagenes;contrasena
Lucía;García Pérez;perro sol;
Mateo;López Ruiz;;mateo2026
```

En `imagenes` van 2 palabras de la rejilla separadas por espacios; si el estudiante entra con contraseña, se rellena `contrasena` y se deja `imagenes` vacía. Vale `;` (lo que guarda Excel en español) o `,`. Las filas correctas se crean y las que tienen algún error se listan con su número y el motivo, para corregirlas y cargarlas aparte. Las clases se siguen creando desde <http://localhost:8000/admin/>.

### Vincular un estudiante con su tutor y su familiar

Entra como `admin` → **Vínculos** (o **Cambiar** en la columna «Tutor · Familiar» de Usuarios). Busca al estudiante, elige su tutor y su familiar y pulsa **Guardar vínculos**. Cada estudiante tiene como mucho un familiar: para cambiarlo, primero **Quitar** y después **Añadir**; si se añade otro sin quitar el que tiene, sale un aviso y no se cambia nada. Un familiar sí puede tener a varios estudiantes (hermanos).

Cada adulto ve a sus estudiantes en **Tus estudiantes**, en su panel: Ana ve PTVAL 1, Pedro PTVAL 2, Carmen solo a Lucía y Luis a Lucía y a Hugo. Esa regla está en un solo sitio, `estudiantes_de(usuario)` en `apps/usuarios/vinculos.py` (ver [docs/contribuir.md](docs/contribuir.md)).

## Documentación del equipo

- [Manual de Coordinación](docs/manual-coordinacion.md)
- [Cómo contribuir](docs/contribuir.md)
- [Iteración 1: bocetos y base de datos](docs/iteracion-1/README.md)

## Pictogramas

Pictogramas: Sergio Palao. Origen: ARASAAC (arasaac.org). Licencia: CC BY-NC-SA. Propiedad: Gobierno de Aragón.

Los de la interfaz (portada, clases, avatares, rejilla de entrada y tareas de prueba) se descargan una vez, con Internet: `python manage.py descargar_pictogramas` y después `python manage.py cargar_datos_prueba`. Mientras no se descarguen se ven emojis y marcadores.

La licencia es de atribución, **uso no comercial** y compartir igual. El navegador nunca habla con ARASAAC: el servidor busca y guarda una copia de cada pictograma elegido ([decisión 0004](docs/decisiones/0004-pictogramas-arasaac.md)).
