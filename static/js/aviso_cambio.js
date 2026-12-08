/*
 * Despega · Aviso de un cambio en mi agenda (HU-07-05).
 * base.html pide el aviso con HTMX al cargar cada pantalla del alumno y cada 30 s. Si llega
 * uno (agenda/_aviso_cambio.html), aquí se abre como ventana con el foco en «Entendido», que
 * lo deja apuntado y vuelve a la misma pantalla. Esc también la cierra: el aviso no queda
 * visto y vuelve a salir en la siguiente petición. Al cerrarla, el foco vuelve a donde estaba.
 * Mientras haya otra ventana abierta (por ejemplo «En 5 minutos») no se pide: llega después.
 */
(function () {
  "use strict";

  var zona = document.getElementById("aviso-cambio");
  if (!zona || typeof HTMLDialogElement === "undefined") return;

  document.addEventListener("htmx:beforeRequest", function (e) {
    if (e.detail.elt === zona && document.querySelector("dialog[open]")) e.preventDefault();
  });

  // Solo se mete una ventana de aviso: si la sesión ha caducado (llega la página de entrar)
  // o hay un error, no se toca nada.
  document.addEventListener("htmx:beforeSwap", function (e) {
    if (e.detail.target !== zona) return;
    var texto = (e.detail.xhr && e.detail.xhr.responseText) || "";
    if (e.detail.xhr.status !== 200 || texto.indexOf("data-aviso-cambio") === -1) {
      e.detail.shouldSwap = false;
    }
  });

  document.addEventListener("htmx:afterSwap", function (e) {
    if (e.detail.target !== zona) return;
    var ventana = zona.querySelector("dialog[data-aviso-cambio]");
    if (!ventana) return;
    var antes = document.activeElement;
    ventana.addEventListener(
      "close",
      function () {
        var main = document.getElementById("contenido");
        if (antes && antes !== document.body && document.contains(antes) && antes.focus) {
          antes.focus();
        } else if (main) {
          main.focus();
        }
      },
      { once: true }
    );
    ventana.showModal();
    var entendido = ventana.querySelector("[data-entendido]");
    if (entendido) entendido.focus();
  });
})();
