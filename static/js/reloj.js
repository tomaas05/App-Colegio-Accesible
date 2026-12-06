/*
 * Despega · El reloj de agujas, en grande (visita al colegio, decisión 0008).
 * Cada reloj ampliable (templates/_reloj.html, data-reloj-ampliable: en «Mi horario» y dentro
 * de una tarea; no dentro de un enlace) pasa a ser un botón. Al pulsarlo se abre una ventana
 * con el mismo reloj muy grande, el nombre de la clase o la tarea y, si el perfil también la
 * enseña, la hora escrita. «Cerrar» (con el foco) o Esc la cierran y el foco vuelve al reloj.
 * Sin JavaScript el reloj se ve igual, solo que no se amplía.
 */
(function () {
  "use strict";

  var relojes = document.querySelectorAll("[data-reloj-ampliable]");
  if (!relojes.length || typeof HTMLDialogElement === "undefined") return;

  var NS = "http://www.w3.org/2000/svg";
  var ventana = null;
  var origen = null;

  // «De 10:00 a 11:00» (el nombre del dibujo) → «10:00 – 11:00» (como se escribe a la vista).
  function escrita(nombre) {
    var m = /(\d{1,2}:\d{2})\D+(\d{1,2}:\d{2})/.exec(nombre || "");
    return m ? m[1] + " – " + m[2] : "";
  }

  // El aspa de «Cerrar», el mismo dibujo que templates/_icono.html («x»).
  function aspa() {
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("class", "icono");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    ["M18 6 6 18", "m6 6 12 12"].forEach(function (d) {
      var trazo = document.createElementNS(NS, "path");
      trazo.setAttribute("d", d);
      svg.appendChild(trazo);
    });
    return svg;
  }

  function crearVentana() {
    var d = document.createElement("dialog");
    d.className = "reloj-grande";
    d.setAttribute("aria-labelledby", "reloj-grande-titulo");
    var titulo = document.createElement("h2");
    titulo.id = "reloj-grande-titulo";
    titulo.className = "reloj-grande__titulo";
    var dibujo = document.createElement("div");
    dibujo.className = "reloj-grande__dibujo";
    var hora = document.createElement("p");
    hora.className = "reloj-grande__hora";
    var form = document.createElement("form");
    form.method = "dialog";
    var cerrar = document.createElement("button");
    cerrar.type = "submit";
    cerrar.className = "boton boton--principal reloj-grande__cerrar";
    var icono = document.createElement("span");
    icono.className = "icono-boton";
    icono.setAttribute("aria-hidden", "true");
    icono.appendChild(aspa());
    cerrar.append(icono, " Cerrar");
    form.appendChild(cerrar);
    d.append(titulo, dibujo, hora, form);
    d.addEventListener("close", function () {
      if (origen) origen.focus();
    });
    document.body.appendChild(d);
    return d;
  }

  function abrir(reloj, boton) {
    ventana = ventana || crearVentana();
    origen = boton;
    var dibujo = reloj.querySelector(".reloj-agujas__dibujo");
    var texto = reloj.querySelector(".reloj-agujas__texto");
    ventana.querySelector(".reloj-grande__titulo").textContent =
      reloj.dataset.relojTitulo || "La hora";
    // En la ventana, el reloj vuelve a ser una imagen con su nombre («De 10:00 a 11:00»).
    var copia = dibujo.cloneNode(true);
    copia.removeAttribute("aria-hidden");
    copia.setAttribute("role", "img");
    copia.setAttribute("aria-label", boton.dataset.hora);
    ventana.querySelector(".reloj-grande__dibujo").replaceChildren(copia);
    var hora = ventana.querySelector(".reloj-grande__hora");
    hora.textContent = texto ? escrita(boton.dataset.hora) : "";
    hora.hidden = !texto;
    hora.setAttribute("aria-hidden", "true"); // ya lo dice el nombre del reloj
    ventana.showModal();
  }

  Array.prototype.forEach.call(relojes, function (reloj) {
    var dibujo = reloj.querySelector(".reloj-agujas__dibujo");
    if (!dibujo) return;
    var boton = document.createElement("button");
    boton.type = "button";
    // Las clases de colocación (tarjeta__reloj, ficha__reloj) pasan al botón.
    var extra = Array.prototype.filter.call(reloj.classList, function (c) {
      return c.indexOf("reloj-agujas") !== 0;
    });
    extra.forEach(function (c) {
      reloj.classList.remove(c);
    });
    boton.className = ["reloj-boton"].concat(extra).join(" ");
    var hora = dibujo.getAttribute("aria-label") || "";
    var texto = reloj.querySelector(".reloj-agujas__texto");
    // Dentro del botón, el dibujo es decorativo: el nombre lo lleva el botón. Si no, los
    // números de la esfera (12, 3, 6, 9) contarían como su texto visible (WCAG 2.5.3).
    boton.dataset.hora = hora;
    dibujo.removeAttribute("role");
    dibujo.removeAttribute("aria-label");
    dibujo.setAttribute("aria-hidden", "true");
    // El nombre, en un texto oculto a la vista (no en aria-label: así no compite con lo que
    // se ve). Empieza por lo que se ve (WCAG 2.5.3): la hora escrita, si la hay.
    var nombre = document.createElement("span");
    nombre.className = "visualmente-oculto";
    nombre.textContent = texto
      ? escrita(hora) + ". Ver la hora en grande"
      : "Ver la hora en grande: " + hora;
    reloj.parentNode.insertBefore(boton, reloj);
    boton.append(reloj, nombre);
    boton.addEventListener("click", function () {
      abrir(reloj, boton);
    });
  });
})();
