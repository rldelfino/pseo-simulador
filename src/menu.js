/* Menu do celular da home (um <details>): toque fora, num link ou Esc fecham. Sem JavaScript o menu continua abrindo e fechando. */
(function () {
  'use strict';
  var d = document.querySelector('header details');
  if (!d) return;
  document.addEventListener('click', function (e) {
    if (!d.open) return;
    // toque num link também fecha (um link para a própria página, como /#simulador, não recarrega e deixaria o menu aberto)
    if (!d.contains(e.target) || (e.target.closest && e.target.closest('nav a'))) d.open = false;
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape' || !d.open) return;
    d.open = false;
    var s = d.querySelector('summary');
    if (s) s.focus();
  });
})();

/* Link para um trecho recolhido abre o bloco antes de rolar até ele. */
(function () {
  function abrirAlvo(hash) {
    var el = hash && hash.length > 1 && document.getElementById(hash.slice(1));
    if (!el) return;
    var p = el, abriu = false;
    for (; p; p = p.parentElement) if (p.tagName === 'DETAILS' && !p.open) { p.open = true; abriu = true; }
    if (abriu) el.scrollIntoView();
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"], a[href^="/#"]');
    if (a) abrirAlvo(a.hash);
  });
  window.addEventListener('hashchange', function () { abrirAlvo(location.hash); });
  abrirAlvo(location.hash);
})();
