/*
 * Despega · Voz del dispositivo para el estudiante (HU-02-02 y HU-04-03, AGENDA-240).
 *
 * Dos usos, siempre a petición expresa del estudiante (nunca suena nada por sí solo, PA4):
 *  1. Botón «Escuchar» de la barra ([data-modo-voz], HU-04-03): activa o desactiva el modo
 *     escucha. Con él activo, tocar cualquier botón, enlace o tarjeta de tarea no ejecuta su
 *     acción ni cambia de pantalla, sino que dice su nombre con la voz del dispositivo.
 *  2. Botón «Escuchar» dentro de una tarea ([data-escuchar], HU-02-02): lee el nombre, la
 *     descripción y los pasos de la tarea.
 *
 * Si el estudiante usa lector de pantalla (Perfil.usa_lector_pantalla), base.html no carga
 * este archivo ni ofrece estos botones, para no pisar a VoiceOver o TalkBack (RNF4.1.5).
 */
(function () {
  "use strict";

  var sinVoz = false;
  try {
    sinVoz = window.sessionStorage.getItem("despega-sin-voz") === "1";
  } catch (error) {
    sinVoz = false;
  }

  if (!("speechSynthesis" in window) || typeof window.SpeechSynthesisUtterance !== "function" || sinVoz) {
    return;
  }

  var sintesis = window.speechSynthesis;
  var mensajeActual = null;
  var alTerminarActual = null;

  // iPhone y iPad en modo silencio callan la voz del navegador aunque el volumen esté alto.
  // Un sonido mudo dentro de un <audio>, puesto al pulsar, hace que el sistema trate la voz
  // como contenido multimedia y suene con el volumen del dispositivo.
  var SILENCIO =
    "data:audio/wav;base64,UklGRkQDAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YSADAACAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgA==";
  var mudo = null;

  function abrirSonido() {
    try {
      if (!mudo) {
        mudo = new Audio(SILENCIO);
        mudo.loop = true;
        mudo.setAttribute("playsinline", "");
      }
      var promesa = mudo.play();
      if (promesa && promesa.catch) {
        promesa.catch(function () {});
      }
    } catch (error) {
      mudo = null;
    }
  }

  function cerrarSonido() {
    if (mudo) {
      mudo.pause();
    }
  }

  function vozEnEspanol() {
    var voces = sintesis.getVoices ? sintesis.getVoices() : [];
    var espanol = voces.filter(function (voz) {
      return voz.lang && voz.lang.toLowerCase().replace("_", "-").indexOf("es") === 0;
    });
    var deEspana = espanol.filter(function (voz) {
      return voz.lang.toLowerCase().replace("_", "-") === "es-es";
    });
    var normal = function (lista) {
      return lista.filter(function (voz) {
        return /m[oó]nica|jorge|marisol|paulina/i.test(voz.name || "");
      })[0];
    };
    return normal(deEspana) || normal(espanol) || deEspana[0] || espanol[0] || null;
  }

  // Safari carga las voces de forma asíncrona: pedirlas ya hace que estén listas al pulsar.
  vozEnEspanol();

  function parar() {
    var cb = alTerminarActual;
    mensajeActual = null;
    alTerminarActual = null;
    sintesis.cancel();
    cerrarSonido();
    if (cb) {
      cb();
    }
  }

  function marcarSinVoz() {
    parar();
    document.querySelectorAll("[data-modo-voz], [data-escuchar]").forEach(function (b) {
      b.hidden = true;
    });
    desactivarModoEscucha();
    try {
      window.sessionStorage.setItem("despega-sin-voz", "1");
    } catch (error) {
      // Sin almacenamiento: se esconde en esta página.
    }
  }

  function hablar(texto, alTerminar, esAutomatico) {
    var limpio = String(texto || "").replace(/\s+/g, " ").trim();
    if (!limpio) {
      return false;
    }
    if (alTerminarActual) {
      var anterior = alTerminarActual;
      alTerminarActual = null;
      anterior();
    }
    if (sintesis.speaking || sintesis.pending) {
      sintesis.cancel();
    }
    var frase = new SpeechSynthesisUtterance(limpio);
    var voz = vozEnEspanol();
    frase.lang = voz ? voz.lang : "es-ES";
    if (voz) {
      frase.voice = voz;
    }
    var haEmpezado = false;
    frase.onstart = function () {
      haEmpezado = true;
    };
    if (!esAutomatico) {
      window.setTimeout(function () {
        if (mensajeActual !== frase || haEmpezado || sintesis.speaking) {
          return;
        }
        marcarSinVoz();
      }, 4000);
    }
    frase.onend = frase.onerror = function () {
      if (mensajeActual === frase) {
        mensajeActual = null;
        var fin = alTerminarActual;
        alTerminarActual = null;
        cerrarSonido();
        if (fin) {
          fin();
        }
      }
    };
    abrirSonido();
    mensajeActual = frase;
    alTerminarActual = alTerminar || null;
    document.documentElement.dataset.ultimoLeido = limpio;
    sintesis.speak(frase);
    if (sintesis.paused) {
      sintesis.resume();
    }
    return true;
  }

  // Extrae el nombre limpio de un botón, enlace o tarjeta de tarea sin adornos decorativos.
  function textoAccesibleSinOcultos(nodo) {
    var partes = [];
    function recorrer(actual) {
      if (!actual) return;
      if (actual.nodeType === 3) {
        var trozo = actual.nodeValue;
        if (trozo && trozo.trim()) partes.push(trozo.trim());
        return;
      }
      if (actual.nodeType !== 1) return;
      var tag = actual.tagName.toLowerCase();
      if (
        actual.hidden ||
        actual.getAttribute("aria-hidden") === "true" ||
        tag === "svg" ||
        tag === "script" ||
        tag === "style"
      ) {
        return;
      }
      for (var i = 0; i < actual.childNodes.length; i++) {
        recorrer(actual.childNodes[i]);
      }
    }
    recorrer(nodo);
    return partes.join(" ").replace(/\s+/g, " ").trim();
  }

  function nombreDe(elemento) {
    if (!elemento) return "";
    if (elemento.dataset && elemento.dataset.voz) {
      return elemento.dataset.voz.trim();
    }
    if (elemento.classList.contains("tarjeta")) {
      var tituloTarjeta = elemento.querySelector(".tarjeta__nombre");
      if (tituloTarjeta && tituloTarjeta.textContent.trim()) {
        return tituloTarjeta.textContent.replace(/\s+/g, " ").trim();
      }
    }
    var etiqueta = elemento.getAttribute("aria-label");
    if (etiqueta && etiqueta.trim()) {
      return etiqueta.replace(/\s+/g, " ").trim();
    }
    var ref = elemento.getAttribute("aria-labelledby");
    if (ref) {
      var textosRef = ref
        .split(/\s+/)
        .map(function (id) {
          var el = document.getElementById(id);
          return el ? textoAccesibleSinOcultos(el) : "";
        })
        .filter(Boolean);
      if (textosRef.length) {
        return textosRef.join(" ");
      }
    }
    return textoAccesibleSinOcultos(elemento);
  }

  // --- 1. Modo «Escuchar» de la barra (HU-04-03) ---
  var botonModo = document.querySelector("[data-modo-voz]");
  var textoModo = botonModo && botonModo.querySelector("[data-modo-voz-texto]");
  var estadoVoz = document.querySelector("[data-voz-estado]");
  var escuchando = false;

  function actualizarEstadoModo(activo) {
    escuchando = Boolean(activo);
    if (!botonModo) return;
    botonModo.setAttribute("aria-pressed", escuchando ? "true" : "false");
    if (textoModo) {
      textoModo.textContent = escuchando ? "Parar" : "Escuchar";
    }
    if (escuchando) {
      document.documentElement.setAttribute("data-escuchando", "");
      if (estadoVoz) {
        estadoVoz.textContent = "Modo escuchar activado. Toca un botón o una tarea para oír su nombre.";
      }
    } else {
      document.documentElement.removeAttribute("data-escuchando");
      if (estadoVoz) {
        estadoVoz.textContent = "";
      }
    }
  }

  function desactivarModoEscucha() {
    if (escuchando) {
      parar();
      actualizarEstadoModo(false);
    }
  }

  if (botonModo) {
    botonModo.hidden = false;
    botonModo.addEventListener("click", function () {
      if (escuchando) {
        desactivarModoEscucha();
      } else {
        parar();
        actualizarEstadoModo(true);
      }
    });
  }

  // En fase de captura: con el modo activo, tocar un botón o una tarea dice su nombre sin
  // ejecutar la acción ni cambiar de pantalla (PA1, PA2, PA3).
  document.addEventListener(
    "click",
    function (evento) {
      if (!escuchando) return;
      if (evento.target.closest("[data-modo-voz]")) return;
      var objetivo = evento.target.closest("button, .boton, .tarjeta, a[href]");
      if (!objetivo) return;
      evento.preventDefault();
      evento.stopPropagation();
      var nombre = nombreDe(objetivo);
      if (nombre) {
        if (estadoVoz) {
          estadoVoz.textContent = nombre;
        }
        hablar(nombre);
      }
    },
    true
  );

  document.addEventListener("keydown", function (evento) {
    if (evento.key === "Escape" && escuchando) {
      desactivarModoEscucha();
      if (botonModo) botonModo.focus();
    }
  });

  // --- 2. Botón «Escuchar» de la descripción de una tarea (HU-02-02) ---
  var botonTareaSonando = null;

  function mostrarBotonesTarea() {
    document.querySelectorAll("[data-escuchar]").forEach(function (b) {
      if (!b.dataset.etiquetaInicial) {
        b.dataset.etiquetaInicial = b.innerHTML;
      }
      b.hidden = false;
    });
  }

  mostrarBotonesTarea();
  document.addEventListener("htmx:afterSettle", mostrarBotonesTarea);

  document.addEventListener("click", function (evento) {
    var boton = evento.target.closest("[data-escuchar]");
    if (!boton || escuchando) return;
    if (botonTareaSonando === boton) {
      parar();
      return;
    }
    var etiquetaInicial = boton.dataset.etiquetaInicial || boton.innerHTML;
    botonTareaSonando = boton;
    boton.textContent = boton.dataset.parar || "Parar";
    hablar(boton.dataset.texto, function () {
      if (botonTareaSonando === boton) {
        botonTareaSonando = null;
      }
      boton.innerHTML = etiquetaInicial;
    });
  });

  window.addEventListener("pagehide", parar);

  window.Despega = window.Despega || {};
  window.Despega.voz = {
    hablar: hablar,
    parar: parar,
    nombreDe: nombreDe,
  };
})();
