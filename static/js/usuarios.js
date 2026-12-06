/*
 * Despega · Pantallas de usuarios y acceso.
 * Sin JavaScript todo funciona igual: esto solo añade ayudas.
 */

/* HU-01-07 y HU-01-06 · Botón «Mostrar / Ocultar» de la contraseña. */
document.querySelectorAll("[data-ver-clave]").forEach((boton) => {
  const campo = document.getElementById(boton.getAttribute("aria-controls"));
  if (!campo) return;
  boton.hidden = false;
  boton.addEventListener("click", () => {
    const ver = campo.type === "password";
    campo.type = ver ? "text" : "password";
    boton.textContent = ver ? "Ocultar" : "Mostrar";
    boton.setAttribute("aria-pressed", String(ver));
  });
});

/*
 * HU-01-06 · Rejilla de la contraseña de imágenes (decisión 0008: 6 imágenes y se eligen 2,
 * lo dice data-maximo). Cuenta las elegidas. Ya no se desactivan las demás (se veían
 * apagadas y parecía que no se podían tocar): si se toca una más cuando ya están todas, no
 * se marca y el contador (aria-live) dice que hay que quitar una para cambiarla. El
 * servidor comprueba igualmente cuántas son.
 */
document.querySelectorAll("[data-rejilla-acceso]").forEach((rejilla) => {
  const maximo = Number(rejilla.dataset.maximo) || 2;
  const casillas = [...rejilla.querySelectorAll('input[type="checkbox"]')];
  const contador = document.querySelector("[data-contador]");
  const numero = document.querySelector("[data-contador-n]");
  const aviso = document.querySelector("[data-contador-aviso]");
  const elegidas = () => casillas.filter((c) => c.checked).length;
  const actualizar = (demasiadas) => {
    if (numero) numero.textContent = String(elegidas());
    if (!aviso) return;
    aviso.hidden = !demasiadas;
    // El aviso por su cuenta (entrar del estudiante): se escribe al aparecer, para que el
    // lector de pantalla lo anuncie.
    if (aviso.dataset.texto) {
      aviso.textContent = "";
      if (demasiadas) window.setTimeout(() => (aviso.textContent = aviso.dataset.texto), 50);
    }
  };
  if (contador) contador.hidden = false;
  casillas.forEach((c) =>
    c.addEventListener("change", () => {
      if (c.checked && elegidas() > maximo) {
        c.checked = false;
        actualizar(true);
        return;
      }
      actualizar(false);
    })
  );
  actualizar(false);
});

/*
 * HU-01-01 · Crear cuenta (B21): solo se ve la sección del rol elegido y, para un
 * estudiante, la rejilla o la contraseña según «Cómo entra». Sin JavaScript se ve
 * todo y el servidor comprueba igualmente qué hace falta para cada rol.
 */
document.querySelectorAll("[data-crear-cuenta]").forEach((form) => {
  const rol = form.querySelector('select[name="rol"]');
  const metodos = [...form.querySelectorAll('input[name="metodo_acceso"]')];
  const actualizar = () => {
    const tipo = !rol.value ? "" : rol.value === "estudiante" ? "estudiante" : "adulto";
    const metodo = (metodos.find((m) => m.checked) || {}).value || "imagenes";
    form.querySelectorAll("[data-solo], [data-solo-metodo]").forEach((parte) => {
      const fuera =
        (parte.dataset.solo && parte.dataset.solo !== tipo) ||
        (parte.dataset.soloMetodo && parte.dataset.soloMetodo !== metodo);
      // data-pag-fuera: el bloque tampoco cuenta al pasar de página (paginar.js).
      parte.toggleAttribute("data-pag-fuera", Boolean(fuera));
      parte.hidden = Boolean(fuera);
    });
    window.Despega?.paginar?.reajustar();
  };
  rol.addEventListener("change", actualizar);
  metodos.forEach((m) => m.addEventListener("change", actualizar));
  actualizar();
});

/*
 * HU-01-02 · Editar cuenta de un estudiante: la rejilla o la contraseña según «Cómo entra»
 * (revisión del 01/12). Sin JavaScript se ve todo y el servidor comprueba lo que hace falta.
 */
document.querySelectorAll("[data-editar-acceso]").forEach((form) => {
  const metodos = [...form.querySelectorAll('input[name="metodo_acceso"]')];
  if (!metodos.length) return;
  const actualizar = () => {
    const metodo = (metodos.find((m) => m.checked) || {}).value || "imagenes";
    form.querySelectorAll("[data-solo-metodo]").forEach((parte) => {
      const fuera = parte.dataset.soloMetodo !== metodo;
      parte.toggleAttribute("data-pag-fuera", fuera);
      parte.hidden = fuera;
    });
    window.Despega?.paginar?.reajustar();
  };
  metodos.forEach((m) => m.addEventListener("change", actualizar));
  actualizar();
});

/*
 * HU-01-02 · Editar cuenta (B23): «Copiar» la contraseña temporal. Solo aparece si el
 * navegador sabe copiar; sin él, se selecciona y se copia a mano.
 */
document.querySelectorAll("[data-copiar]").forEach((boton) => {
  const campo = document.getElementById(boton.dataset.copiar);
  if (!campo || !navigator.clipboard) return;
  boton.hidden = false;
  boton.addEventListener("click", () => {
    navigator.clipboard.writeText(campo.value).then(() => {
      boton.textContent = boton.dataset.copiado || "Copiada";
    });
  });
});

/*
 * HU-01-03 · «Eliminar cuenta» abre la ventana B24 en vez de ir a la página de la pregunta.
 * Al cerrarla (Cancelar o Escape) el foco vuelve al botón. Sin <dialog>, va a la página.
 */
document.querySelectorAll("[data-confirmar]").forEach((enlace) => {
  const ventana = document.getElementById(enlace.dataset.confirmar);
  if (!ventana || typeof ventana.showModal !== "function") return;
  enlace.addEventListener("click", (evento) => {
    evento.preventDefault();
    ventana.showModal();
  });
  // El botón está en el último bloque del formulario: si al cerrar la paginación lo ha
  // dejado en otra pantalla, primero se enseña esa pantalla y después se le da el foco.
  ventana.addEventListener("close", () => {
    window.requestAnimationFrame(() => {
      window.Despega?.paginar?.mostrar(enlace);
      enlace.focus();
    });
  });
});

/* Si el formulario vuelve con errores, el foco va al resumen para que se lea primero. */
document.querySelector("[data-enfocar]")?.focus();

/*
 * HU-01-04 · Vínculos (B25). Al escribir en «Buscar estudiante» la lista se filtra
 * sin recargar (por nombre, apellidos o código; da igual las tildes). Para ver sus
 * vínculos se pulsa el botón: cambiar la lista no lleva a otra página (WCAG 3.2.2).
 */
const sinTildes = (texto) =>
  texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();

document.querySelectorAll("[data-elegir-estudiante]").forEach((form) => {
  const buscar = form.querySelector('input[name="q"]');
  const lista = form.querySelector('select[name="estudiante"]');
  if (!buscar || !lista) return;
  const grupos = [...lista.querySelectorAll("optgroup")].map((g) => g.cloneNode(true));
  if (!grupos.length) return;
  buscar.addEventListener("input", () => {
    const q = sinTildes(buscar.value);
    const elegido = lista.value;
    lista.replaceChildren();
    grupos.forEach((grupo) => {
      const opciones = [...grupo.children].filter(
        (o) => !q || sinTildes(o.textContent).includes(q) || sinTildes(o.value) === q,
      );
      if (!opciones.length) return;
      const copia = grupo.cloneNode(false);
      opciones.forEach((o) => copia.append(o.cloneNode(true)));
      lista.append(copia);
    });
    if (!lista.options.length) {
      lista.append(new Option("Ningún estudiante coincide", ""));
    } else if ([...lista.options].some((o) => o.value === elegido)) {
      lista.value = elegido;
    }
  });
});

/* RF1.2.4 · Al cambiar el tutor se avisa, antes de guardar, de quién deja de verlo. */
document.querySelectorAll("[data-vinculos]").forEach((form) => {
  const tutor = form.querySelector('select[name="tutor"]');
  const aviso = form.querySelector("[data-aviso-tutor]");
  if (!tutor || !aviso) return;
  const { estudiante, tutorActual, tutorActualId } = form.dataset;
  const actualizar = () => {
    const cambia = tutor.value !== tutorActualId;
    aviso.hidden = !cambia;
    if (!cambia) return;
    const nuevo = tutor.value ? tutor.selectedOptions[0].textContent.trim() : "";
    if (tutorActual && nuevo) {
      aviso.textContent = `Al guardar, el tutor pasa de ${tutorActual} a ${nuevo} y ${tutorActual} dejará de ver a ${estudiante} en su panel.`;
    } else if (nuevo) {
      aviso.textContent = `Al guardar, ${nuevo} será el tutor de ${estudiante}.`;
    } else {
      aviso.textContent = `Al guardar, ${estudiante} se queda sin tutor y ${tutorActual} dejará de ver a ${estudiante} en su panel.`;
    }
  };
  tutor.addEventListener("change", actualizar);
  actualizar();

  /*
   * HU-01-05 · Si ya tenía tutor y se elige otro (o «Sin tutor»), «Guardar» pregunta antes en
   * la ventana «¿Cambiar el tutor de…?»: quién será, cuántas tareas pasan, que el anterior deja
   * de verlo y que entra igual. El foco empieza en «Cancelar» (no guarda nada) y, al cerrarla
   * (Cancelar o Escape), vuelve a «Guardar». «Sí, cambiar» manda el formulario con
   * «confirmado». Sin <dialog> no se abre y el servidor pregunta en una página.
   */
  const ventana = document.getElementById("confirmar-tutor");
  if (!ventana || typeof ventana.showModal !== "function" || !tutorActualId) return;
  let guardar = null;
  form.addEventListener("submit", (evento) => {
    const boton = evento.submitter;
    if (!boton || boton.name === "confirmado") return; // ya confirmado
    if (boton.name === "accion" && boton.value !== "guardar") return; // Quitar / Añadir
    if (tutor.value === tutorActualId) return; // el tutor no cambia: no se pregunta
    evento.preventDefault();
    guardar = boton;
    const nuevo = tutor.value ? tutor.selectedOptions[0].textContent.trim() : "";
    ventana.querySelectorAll("[data-tutor-nuevo]").forEach((el) => {
      el.textContent = nuevo;
    });
    ventana.querySelectorAll("[data-con-tutor]").forEach((el) => {
      el.hidden = !nuevo;
    });
    ventana.querySelectorAll("[data-sin-tutor]").forEach((el) => {
      el.hidden = Boolean(nuevo);
    });
    ventana.showModal();
  });
  ventana.addEventListener("close", () => {
    window.requestAnimationFrame(() => {
      if (!guardar) return;
      window.Despega?.paginar?.mostrar(guardar);
      guardar.focus();
    });
  });
});
