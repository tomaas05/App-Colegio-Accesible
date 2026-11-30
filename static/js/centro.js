/*
 * Despega · Tareas del centro: anotar quién come (HU-05-04, boceto B61). Opcional: sin
 * JavaScript cada toque recarga la pantalla y funciona igual.
 *  1. «Come» o «No come» cambian la marca del compañero sin recargar (HTMX). Los botones no
 *     se sustituyen, así que el foco se queda en el pulsado y el barrido sigue donde
 *     estaba; al llegar la marca guardada (data-marca) se les pone aria-pressed (sesión con
 *     el colegio: dos botones con icono en lugar de un toque que va cambiando).
 *  2. Intro mantenido se repite solo: la repetición no cuenta como otro toque. Un toque
 *     cada medio segundo como mucho en cada compañero.
 *  3. Si la respuesta no es la pantalla de la clase (sesión caducada, ya no es el
 *     encargado…), se recarga: lo mismo que pasaría sin JavaScript. Si la clase se ha
 *     terminado en otra pestaña, el servidor pide cargarla de nuevo (HX-Redirect).
 */
(function () {
  "use strict";

  var ESPERA_MS = 500;
  // Hora del último toque de cada compañero: un toque en otro compañero nunca se descarta.
  var ultimos = new WeakMap();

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
      if (ahora - (ultimos.get(evento.target) || 0) < ESPERA_MS) {
        evento.preventDefault();
        evento.stopImmediatePropagation();
        return;
      }
      ultimos.set(evento.target, ahora);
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

  // La marca guardada manda: cada botón dice si está pulsado y la tarjeta, cómo está.
  function pintarMarcas() {
    document.querySelectorAll("form[data-marcar]").forEach(function (form) {
      var dato = form.querySelector("[data-marca]");
      if (!dato) return;
      var marca = dato.dataset.marca;
      form.querySelectorAll('button[name="come"]').forEach(function (boton) {
        var pulsado = (boton.value === "1" && marca === "come") || (boton.value === "0" && marca === "no_come");
        boton.setAttribute("aria-pressed", pulsado ? "true" : "false");
      });
      var tarjeta = form.closest(".comedor__companero");
      if (tarjeta) {
        tarjeta.classList.toggle("comedor__companero--come", marca === "come");
        tarjeta.classList.toggle("comedor__companero--no-come", marca === "no_come");
      }
    });
  }
  document.addEventListener("htmx:afterSwap", pintarMarcas);

  document.addEventListener("htmx:sendError", function (evento) {
    var mensajes = document.getElementById("mensajes");
    if (!esMarcar(evento) || !mensajes) return;
    var aviso = document.createElement("div");
    aviso.className = "aviso-error aviso-error--estudiante";
    aviso.setAttribute("role", "alert");
    aviso.textContent = "No se ha podido guardar. Vuelve a pulsar «Come» o «No come».";
    mensajes.replaceChildren(aviso);
  });
})();
