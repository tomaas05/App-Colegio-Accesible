/*
 * Despega · Tareas del centro: anotar quién come (HU-05-04, boceto B61) y a quién se ha dado
 * el menú (HU-05-06, boceto B63). Opcional: sin JavaScript cada toque recarga la pantalla y
 * funciona igual.
 *  1. «Come» o «No come» guarda la marca sin recargar (HTMX, decisión 0008). Los botones
 *     no se sustituyen, así que el foco se queda en el tocado y el barrido sigue donde
 *     estaba; aquí se les pone aria-pressed según lo que ha guardado el servidor.
 *  2. Intro mantenido se repite solo: la repetición no cuenta como otro toque. Un toque
 *     cada medio segundo como mucho en cada botón.
 *  3. Si la respuesta no es la pantalla de la clase (sesión caducada, ya no es el
 *     encargado…), se recarga: lo mismo que pasaría sin JavaScript. Si la clase se ha
 *     terminado en otra pestaña, el servidor pide cargarla de nuevo (HX-Redirect).
 *  4. «Dar el menú» (data-entregar) desaparece al darlo: en su sitio queda «✓ Entregado».
 *     El foco pasa al «Dar el menú» siguiente (aunque esté en otra página de la lista) o, si
 *     ya no queda ninguno, a «Volver a las clases», como «Hecho» en los pasos de la tarea
 *     (agenda.js). Después, medio segundo sin responder: una pulsación larga o con temblor
 *     no le da también el menú al siguiente.
 */
(function () {
  "use strict";

  var ESPERA_MS = 500;
  // Hora del último toque de cada botón: un toque en otro botón (el otro de ese compañero,
  // para corregir, o el de otro compañero) nunca se descarta.
  var ultimos = new WeakMap();

  // Lo que dice el servidor (#marca-…, data-come = "1", "0" o vacío) pasa a los botones.
  function ponerPulsados() {
    document.querySelectorAll("form[data-marcar]").forEach(function (form) {
      var estado = form.querySelector("[data-come]");
      if (!estado) return;
      form.querySelectorAll("button[name=come]").forEach(function (boton) {
        boton.setAttribute("aria-pressed", String(boton.value === estado.dataset.come));
      });
    });
  }

  function formDe(evento) {
    var config = evento.detail && evento.detail.requestConfig;
    var elt = config && config.elt;
    return (elt && elt.closest("[data-marcar], [data-entregar]")) || null;
  }

  function esMarcar(evento) {
    return Boolean(formDe(evento));
  }

  // Tras llevar el foco al «Dar el menú» siguiente, nada responde hasta esta hora.
  var bloqueadoHasta = 0;

  document.addEventListener(
    "keydown",
    function (evento) {
      var activa = evento.key === "Enter" || evento.key === " ";
      if (activa && (evento.repeat || Date.now() < bloqueadoHasta)) {
        evento.preventDefault();
      }
    },
    true
  );
  document.addEventListener(
    "click",
    function (evento) {
      if (Date.now() < bloqueadoHasta && evento.target.closest("[data-entregar]")) {
        evento.preventDefault();
        evento.stopImmediatePropagation();
      }
    },
    true
  );

  // El destino del foco tras dar el menú: el «Dar el menú» siguiente; si no hay, el primero
  // que quede antes; si ya no queda ninguno, «Volver a las clases» o el recuento.
  function siguienteDe(form) {
    var botones = Array.prototype.slice.call(
      document.querySelectorAll("form[data-entregar] button")
    );
    var despues = botones.filter(function (b) {
      var sigue = form.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING;
      return sigue && !form.contains(b);
    });
    var destino = despues[0] || botones[0] || document.querySelector("#menu-acciones a");
    if (!destino) {
      destino = document.getElementById("menu-cuenta");
      if (destino) destino.setAttribute("tabindex", "-1");
    }
    return destino;
  }

  function enfocarSiguiente(form) {
    // Después de que paginar.js reparta la lista (en este mismo evento y, si cambia el tamaño,
    // en el fotograma siguiente), como en agenda.js.
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        var destino = siguienteDe(form);
        if (!destino || destino === document.activeElement) return;
        var paginar = window.Despega && window.Despega.paginar;
        if (paginar && destino.closest("[hidden]")) paginar.mostrar(destino);
        destino.focus();
        bloqueadoHasta = Date.now() + ESPERA_MS;
      });
    });
  }

  document.addEventListener(
    "submit",
    function (evento) {
      if (!evento.target.matches("[data-marcar], [data-entregar]")) return;
      var ahora = Date.now();
      var boton = evento.submitter || evento.target;
      if (ahora - (ultimos.get(boton) || 0) < ESPERA_MS) {
        evento.preventDefault();
        evento.stopImmediatePropagation();
        return;
      }
      ultimos.set(boton, ahora);
    },
    true
  );

  document.addEventListener("htmx:beforeSwap", function (evento) {
    if (!esMarcar(evento)) return;
    var xhr = evento.detail.xhr;
    if (xhr.status === 204) return; // HX-Redirect: htmx carga la pantalla de la clase
    if (xhr.status !== 200 || xhr.responseText.indexOf('id="companeros"') === -1) {
      evento.detail.shouldSwap = false;
      evento.detail.isError = false;
      window.location.reload();
    }
  });

  document.addEventListener("htmx:afterSettle", function (evento) {
    var form = formDe(evento);
    if (!form) return;
    if (form.hasAttribute("data-entregar")) enfocarSiguiente(form);
    else ponerPulsados();
  });

  document.addEventListener("htmx:sendError", function (evento) {
    var mensajes = document.getElementById("mensajes");
    if (!esMarcar(evento) || !mensajes) return;
    var aviso = document.createElement("div");
    aviso.className = "aviso-error aviso-error--estudiante";
    aviso.setAttribute("role", "alert");
    aviso.textContent = "No se ha podido guardar. Vuelve a tocarlo.";
    mensajes.replaceChildren(aviso);
  });
})();
