// Tema do ambiente Horas Extras: segue o claro/escuro escolhido no site (localStorage "tema-medidas" e o atributo da página que abre este módulo).
(function () {
  var raiz = document.documentElement;
  function aplicar(t) { if (t === "escuro") raiz.setAttribute("data-tema", "escuro"); else raiz.removeAttribute("data-tema"); }
  function lerPai() { try { return window.parent !== window ? window.parent.document.documentElement.getAttribute("data-tema") : null; } catch (e) { return null; } }
  var t = lerPai(); if (!t) { try { t = localStorage.getItem("tema-medidas"); } catch (e) {} }
  aplicar(t);
  window.addEventListener("storage", function (e) { if (e.key === "tema-medidas") aplicar(e.newValue); });
  try { if (window.parent !== window) new MutationObserver(function () { aplicar(lerPai()); }).observe(window.parent.document.documentElement, { attributes: true, attributeFilter: ["data-tema"] }); } catch (e) {}
})();
