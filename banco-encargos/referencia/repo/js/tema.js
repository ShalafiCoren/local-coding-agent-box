// El modo oscuro se guarda en este navegador. La clase se pone ya en el <head>, para que no parpadee.
(function () {
  var raiz = document.documentElement, boton = document.getElementById("tema");
  function pinta() {
    var oscuro = raiz.className === "oscuro";
    boton.textContent = oscuro ? "Modo claro" : "Modo oscuro";
    boton.setAttribute("aria-pressed", String(oscuro));
  }
  boton.addEventListener("click", function () {
    raiz.className = raiz.className === "oscuro" ? "" : "oscuro";
    try { localStorage.setItem("tema", raiz.className || "claro"); } catch (e) {}
    pinta();
  });
  pinta();
}());
