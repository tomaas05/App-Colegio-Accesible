/*
 * Despega · Buscar en las listas de los adultos (visita al colegio, decisión 0008).
 *  1. Buscador de una página (templates/_buscador.html): cuántos resultados hay está en
 *     role="status"; se vuelve a escribir al cargar para que el lector de pantalla lo diga.
 *  2. Buscar dentro de un formulario (templates/_filtrar.html, data-filtrar="id"): al
 *     escribir, el desplegable (o la lista de casillas) se queda con lo que coincide: sin
 *     tildes ni mayúsculas y cada palabra en algún sitio del texto. No se envía nada ni se
 *     cambia de página (WCAG 3.2.2). La opción vacía («Todos», «Elige…») y lo ya elegido se
 *     quedan siempre. Se dice cuántas coinciden. Intro en el campo no envía el formulario.
 *  Sin JavaScript, el campo de buscar no se ve y la lista está entera.
 */
(function () {
  "use strict";

  function sinTildes(texto) {
    return String(texto || "")
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase();
  }

  function palabrasDe(texto) {
    return sinTildes(texto).split(/\s+/).filter(Boolean).slice(0, 6);
  }

  function coincide(texto, palabras) {
    var donde = sinTildes(texto);
    return palabras.every(function (p) {
      return donde.indexOf(p) !== -1;
    });
  }

  function anunciar(estado, cuantas, palabras) {
    if (!estado) return;
    window.clearTimeout(estado._espera);
    estado._espera = window.setTimeout(function () {
      if (!palabras.length) estado.textContent = "";
      else if (cuantas === 0) estado.textContent = "Ninguna coincide.";
      else if (cuantas === 1) estado.textContent = "Coincide 1.";
      else estado.textContent = "Coinciden " + cuantas + ".";
    }, 500);
  }

  // 1. El número de resultados del buscador de la página, para el lector de pantalla.
  document.querySelectorAll("[data-buscador-cuantos]").forEach(function (p) {
    var texto = p.textContent;
    p.textContent = "";
    window.setTimeout(function () {
      p.textContent = texto;
    }, 500);
  });

  // 2a. Un desplegable: se rehace con las opciones que coinciden (ocultar una <option> no
  //     funciona en Safari del iPad).
  function filtrarDesplegable(campo, lista, estado) {
    var original = Array.prototype.map.call(lista.children, function (n) {
      return n.cloneNode(true);
    });
    return function () {
      var palabras = palabrasDe(campo.value);
      var elegidos = Array.prototype.filter
        .call(lista.options, function (o) {
          return o.selected && o.value;
        })
        .map(function (o) {
          return o.value;
        });
      var cuantas = 0;
      var queda = function (o) {
        var si = !o.value || elegidos.indexOf(o.value) !== -1 || coincide(o.textContent, palabras);
        if (si && o.value) cuantas += 1;
        return si;
      };
      lista.replaceChildren();
      original.forEach(function (nodo) {
        if (nodo.tagName === "OPTGROUP") {
          var opciones = Array.prototype.filter.call(nodo.children, queda);
          if (!opciones.length) return;
          var grupo = nodo.cloneNode(false);
          opciones.forEach(function (o) {
            grupo.append(o.cloneNode(true));
          });
          lista.append(grupo);
        } else if (queda(nodo)) {
          lista.append(nodo.cloneNode(true));
        }
      });
      Array.prototype.forEach.call(lista.options, function (o) {
        o.selected = o.value ? elegidos.indexOf(o.value) !== -1 : !elegidos.length && o.selected;
      });
      anunciar(estado, cuantas, palabras);
    };
  }

  // 2b. Una lista de casillas: se esconden las que no coinciden (nunca una marcada).
  function filtrarCasillas(campo, lista, estado) {
    return function () {
      var palabras = palabrasDe(campo.value);
      var cuantas = 0;
      Array.prototype.forEach.call(lista.children, function (item) {
        var marcada = item.querySelector("input:checked");
        var si = Boolean(marcada) || coincide(item.textContent, palabras);
        item.hidden = !si;
        if (si) cuantas += 1;
      });
      anunciar(estado, cuantas, palabras);
    };
  }

  document.querySelectorAll("[data-filtrar]").forEach(function (campo) {
    var lista = document.getElementById(campo.dataset.filtrar);
    if (!lista) return;
    var hueco = campo.closest("[data-filtrar-hueco]");
    if (hueco) hueco.hidden = false;
    var estado = document.querySelector('[data-filtrar-estado="' + lista.id + '"]');
    var filtrar =
      lista.tagName === "SELECT"
        ? filtrarDesplegable(campo, lista, estado)
        : filtrarCasillas(campo, lista, estado);
    campo.addEventListener("input", filtrar);
    campo.addEventListener("keydown", function (evento) {
      if (evento.key === "Enter") evento.preventDefault();
    });
  });
})();
