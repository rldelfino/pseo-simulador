/* Mini simulador das páginas internas. O HTML já vem com a conta feita (mini.py); aqui ela é refeita quando a pessoa
   muda um campo, com a mesma conta da home (/calculo_home.js). */
(function (raiz) {
  'use strict';
  var IMOVEL_MIN = 100000, IMOVEL_MAX = 3000000, ENTRADA_MAX = 0.9, PRAZO_MIN = 5;

  function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
  function lerNumero(texto) {
    var t = String(texto).replace(/[^\d.,]/g, '');
    if (t.indexOf(',') >= 0) t = t.replace(/\./g, '').replace(',', '.');
    else if (/\.\d{3}(\.|$)/.test(t)) t = t.replace(/\./g, '');
    var n = Number(t);
    return isFinite(n) ? n : 0;
  }
  function limitesEntrada(imovel, ltv) {
    return { min: Math.ceil(Math.round(imovel * (1 - ltv) * 100) / 100000) * 1000, max: Math.floor(imovel * ENTRADA_MAX / 1000) * 1000 };
  }
  /* Valores digitados -> valores usados na conta (dentro dos limites do banco). */
  function ajustar(banco, imovel, entrada, anos) {
    var v = clamp(imovel || IMOVEL_MIN, IMOVEL_MIN, IMOVEL_MAX), lim = limitesEntrada(v, banco.l);
    return { imovel: v, entrada: clamp(entrada, lim.min, lim.max), anos: clamp(Math.round(anos) || PRAZO_MIN, PRAZO_MIN, Math.floor(banco.p / 12)), min: lim.min, max: lim.max };
  }
  function entradaAutomatica(banco, imovel, base) {
    return limitesEntrada(imovel, 1 - Math.max(base, 1 - banco.l)).min;
  }
  function endereco(chave, e, sistema) {
    return '/?v=' + Math.round(e.imovel) + '&e=' + Math.round(e.entrada) + '&p=' + e.anos + '&b=' + encodeURIComponent(chave) + '&s=' + sistema + '#simulador';
  }

  var api = { lerNumero: lerNumero, ajustar: ajustar, entradaAutomatica: entradaAutomatica, endereco: endereco };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (!raiz.document) return;

  var H = raiz.DatalabImovel;
  var inteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });

  function iniciar(caixa) {
    /* enquanto a pessoa não digita a entrada, ela segue o percentual da página (ou o mínimo do banco, se maior) */
    var form = caixa.querySelector('form'), campos = form.elements, entradaMexida = false, base = Number(caixa.getAttribute('data-entrada-pct')) || 0;
    function no(nome) { return caixa.querySelector('[data-m="' + nome + '"]'); }
    function banco() {
      var s = campos.banco, o = s.options ? s.options[s.selectedIndex] : s;
      return { k: o.value, n: o.getAttribute('data-n'), t: Number(o.getAttribute('data-t')), l: Number(o.getAttribute('data-l')), p: Number(o.getAttribute('data-p')), f: o.getAttribute('data-f') };
    }
    function sistema() { return form.querySelector('input[name="sistema"]:checked').value; }
    function fonte(b) {
      var ref = caixa.getAttribute('data-ref');
      return b.f === 'bcb' ? 'média contratada, Banco Central, ' + ref : b.f === 'media' ? 'mediana dos bancos, ' + ref : 'estimativa de mercado';
    }

    function desenhar(corrigirCampos) {
      var b = banco(), imovel = lerNumero(campos.imovel.value), entrada = lerNumero(campos.entrada.value);
      var e = ajustar(b, imovel, entrada, lerNumero(campos.anos.value));
      var sis = sistema(), r = H.simular(e.imovel, e.entrada, e.anos, b.t, sis, false);
      var porRenda = caixa.getAttribute('data-destaque') === 'renda';
      no('grande').textContent = porRenda ? H.brl(r.renda) + ' por mês' : H.brl(r.p1);
      no('terceiro').textContent = porRenda ? H.brl(r.p1) : H.brl(r.renda);
      no('kicker').textContent = porRenda ? 'Renda familiar de referência' : sis === 'sac' ? '1ª parcela estimada' : 'Parcela fixa estimada';
      no('sub').textContent = 'em ' + r.meses + ' meses, ' + (sis === 'sac' ? 'no SAC; a parcela cai até ' + H.brl(r.pu) : 'na Price; parcela fixa');
      no('total').textContent = H.brl(r.total);
      no('cet').textContent = H.pct(r.cet);
      no('taxa').textContent = H.pct(b.t) + ' ao ano (' + fonte(b) + ')';
      no('entrada-dica').textContent = (entrada && Math.round(entrada) !== e.entrada ? 'a conta usa ' + H.brl(e.entrada) + ' · ' : '') +
        'mínima: ' + H.brl(e.min) + ' (' + Math.round((1 - b.l) * 100) + '%)';
      no('imovel-dica').textContent = (imovel && imovel !== e.imovel ? 'a conta usa ' + H.brl(e.imovel) + ' · ' : '') + 'de R$ 100 mil a R$ 3 milhões';
      var anos = lerNumero(campos.anos.value);
      no('anos-dica').textContent = (anos && anos !== e.anos ? 'a conta usa ' + e.anos + ' anos · ' : '') + 'de 5 a ' + Math.floor(b.p / 12) + ' anos';
      no('link').setAttribute('href', endereco(b.k, e, sis));
      if (corrigirCampos) {
        campos.imovel.value = inteiro.format(e.imovel);
        campos.entrada.value = inteiro.format(e.entrada);
        campos.anos.value = String(e.anos);
      }
    }

    function seguirEntrada() {
      var v = lerNumero(campos.imovel.value);
      if (!entradaMexida && v >= IMOVEL_MIN) campos.entrada.value = inteiro.format(entradaAutomatica(banco(), v, base));
    }
    form.addEventListener('submit', function (ev) { ev.preventDefault(); desenhar(true); });
    form.addEventListener('input', function (ev) {
      if (ev.target.name === 'entrada') entradaMexida = true;
      if (ev.target.name === 'imovel' || ev.target.name === 'banco') seguirEntrada();
      desenhar(false);
    });
    form.addEventListener('change', function (ev) {
      if (ev.target.name === 'banco') seguirEntrada();
      desenhar(true);
    });
  }

  if (H) Array.prototype.forEach.call(raiz.document.querySelectorAll('[data-mini]'), iniciar);
})(typeof window !== 'undefined' ? window : globalThis);
