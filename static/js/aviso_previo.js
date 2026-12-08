/*
 * Despega · «En 5 minutos: <tarea>» (decisión 0009, C).
 * base.html pide el aviso con HTMX al cargar cada pantalla del alumno y cada 30 s. Si llega
 * uno (agenda/_aviso_previo.html), aquí se abre como ventana: el foco va a «Entendido», Esc
 * también la cierra y, al cerrarla, el foco vuelve a donde estaba. Suena una vez, bajito, si
 * el perfil lo permite (la vista solo pone el <audio> entonces).
 * Mientras una ventana de aviso está abierta no se pide otra: la siguiente llega después.
 */
(function () {
  "use strict";

  var zona = document.getElementById("aviso-previo");
  if (!zona || typeof HTMLDialogElement === "undefined") return;

  document.addEventListener("htmx:beforeRequest", function (e) {
    // Ni esta ni el aviso de un cambio (HU-07-05): una ventana cada vez.
    if (e.detail.elt === zona && document.querySelector("dialog[open]")) e.preventDefault();
  });

  // Solo se mete una ventana de aviso: si la sesión ha caducado (llega la página de entrar)
  // o hay un error, no se toca nada.
  document.addEventListener("htmx:beforeSwap", function (e) {
    if (e.detail.target !== zona) return;
    var texto = (e.detail.xhr && e.detail.xhr.responseText) || "";
    if (e.detail.xhr.status !== 200 || texto.indexOf("data-aviso-previo") === -1) {
      e.detail.shouldSwap = false;
    }
  });

  document.addEventListener("htmx:afterSwap", function (e) {
    if (e.detail.target !== zona) return;
    var ventana = zona.querySelector("dialog[data-aviso-previo]");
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
    var audio = ventana.querySelector("[data-aviso-previo-audio]");
    if (audio) {
      audio.volume = 0.5;
      var sonando = audio.play();
      // Si el navegador no deja sonar sin tocar antes la pantalla, no pasa nada: se ve.
      if (sonando && sonando.catch) sonando.catch(function () {});
    }
    var textoVoz = ventana.dataset.vozAviso;
    if (textoVoz && "speechSynthesis" in window) {
      if (window.Despega && window.Despega.voz && typeof window.Despega.voz.hablar === "function") {
        window.Despega.voz.hablar(textoVoz, null, true);
      } else if (typeof window.SpeechSynthesisUtterance === "function") {
        try {
          var frase = new SpeechSynthesisUtterance(textoVoz);
          frase.lang = "es-ES";
          window.speechSynthesis.speak(frase);
        } catch (error) {
          // Sin síntesis de voz disponible.
        }
      }
    }
  });
})();
