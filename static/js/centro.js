/*
 * Despega · Tareas del centro: anotar quién come (HU-05-04, boceto B61). Opcional: sin
 * JavaScript cada toque recarga la pantalla y funciona igual.
 *  1. «Come» o «No come» guarda la marca sin recargar (HTMX, decisión 0008). Los botones
 *     no se sustituyen, así que el foco se queda en el tocado y el barrido sigue donde
 *     estaba; aquí se les pone aria-pressed según lo que ha guardado el servidor.
 *  2. Intro mantenido se repite solo: la repetición no cuenta como otro toque. Un toque
 *     cada medio segundo como mucho en cada botón.
 *  3. Si la respuesta no es la pantalla de la clase (sesión caducada, ya no es el
 *     encargado…), se recarga: lo mismo que pasaría sin JavaScript. Si la clase se ha
 *     terminado en otra pestaña, el servidor pide cargarla de nuevo (HX-Redirect).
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

  function esMarcar(evento) {
    var config = evento.detail && evento.detail.requestConfig;
    return Boolean(config && config.elt && config.elt.closest("[data-marcar]"));
  }

  document.addEventListener(
    "keydown",
    function (evento) {
      if ((evento.key === "Enter" || evento.key === " ") && evento.repeat) {
        evento.preventDefault();
      }
    },
    true
  );

  document.addEventListener(
    "submit",
    function (evento) {
      if (!evento.target.matches("[data-marcar]")) return;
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
    if (esMarcar(evento)) ponerPulsados();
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
