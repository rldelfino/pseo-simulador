"""Mini simulador dentro das páginas (dez/2026): bancos, valor x prazo, renda, índice e comparador.

Até aqui só a home tinha campos: as páginas que apareciam na busca com a palavra "simulador" não simulavam nada.
O HTML sai com a conta já feita (calculo_home.simular, a mesma da home), então quem busca e quem rastreia vê números;
src/mini.js refaz a conta no navegador com /calculo_home.js. Sem script ou estilo inline. Python 3.10.
"""
from html import escape
from urllib.parse import quote

import calculo_home as C

IMOVEL_MIN, IMOVEL_MAX = 100_000, 3_000_000
ENTRADA_MAX = 0.9
PRAZO_MIN = 5


def _milhar(v):
    return format(int(v + 0.5), ",").replace(",", ".")


def _brl(v):
    return "R$ " + _milhar(v)


def _pct(v):
    return format(v, ".2f").replace(".", ",") + "%"


def entrada_limites(imovel, ltv):
    """(mínima, máxima) em reais, em múltiplos de mil, como no simulador da home."""
    minima = -(-int(round(imovel * (1 - ltv) * 100)) // 100_000) * 1000
    maxima = int(imovel * ENTRADA_MAX) // 1000 * 1000
    return minima, maxima


def estado_inicial(banco, imovel, anos, entrada_pct=None):
    """Valores com que a página abre, já dentro dos limites do banco."""
    imovel = min(max(imovel, IMOVEL_MIN), IMOVEL_MAX)
    anos = min(max(anos, PRAZO_MIN), banco["p"] // 12)
    minima, maxima = entrada_limites(imovel, banco["l"])
    entrada = minima if entrada_pct is None else min(max(entrada_limites(imovel, 1 - entrada_pct)[0], minima), maxima)
    return {"imovel": imovel, "entrada": entrada, "anos": anos, "min": minima, "max": maxima}


def endereco(chave, e, sistema="sac"):
    """Link para a home com a mesma simulação (formato lido por src/home.js)."""
    return "/?v=%d&e=%d&p=%d&b=%s&s=%s#simulador" % (e["imovel"], e["entrada"], e["anos"], quote(chave), sistema)


def bloco(bancos, mercado, ref, imovel=500_000, anos=30, entrada_pct=None, fixo=None, destaque="parcela", titulo=None, versao=""):
    """`bancos`: lista no formato da home ({k, n, t, l, p, f}); `fixo`: chave do banco (sem lista de escolha);
    `destaque`: "parcela" ou "renda" (o número grande)."""
    opcoes = [{"k": "mercado", "n": "Média dos bancos", "t": mercado["t"], "l": mercado["l"], "p": mercado["p"], "f": "media"}] + list(bancos)
    banco = next((b for b in opcoes if b["k"] == fixo), opcoes[0])
    e = estado_inicial(banco, imovel, anos, entrada_pct)
    r = C.simular(e["imovel"], e["entrada"], e["anos"], banco["t"], "sac")
    titulo = titulo or ("Simule agora: " + banco["n"] if fixo else "Simule agora, com os seus números")

    def attrs(b):
        return 'data-n="%s" data-t="%s" data-l="%s" data-p="%d" data-f="%s"' % (escape(b["n"], quote=True), b["t"], b["l"], b["p"], b["f"])

    if fixo:
        escolha = '<input type="hidden" name="banco" value="%s" %s>' % (escape(banco["k"], quote=True), attrs(banco))
    else:
        itens = "".join('<option value="%s" %s>%s (%s a.a.)</option>' % (escape(b["k"], quote=True), attrs(b), escape(b["n"]), _pct(b["t"])) for b in opcoes)
        escolha = '<label class="mini-campo mini-largo"><span>Banco</span><select name="banco">%s</select></label>' % itens

    renda_grande = destaque == "renda"
    kicker = "Renda familiar de referência" if renda_grande else "1ª parcela estimada"
    grande = _brl(r["renda"]) + " por mês" if renda_grande else _brl(r["p1"])
    terceiro_rotulo = "1ª parcela" if renda_grande else "Renda de referência"
    terceiro = _brl(r["p1"]) if renda_grande else _brl(r["renda"])
    sub = "em %d meses, no SAC; a parcela cai até %s" % (r["meses"], _brl(r["pu"]))
    return (
        '<link rel="stylesheet" href="/mini.css?v=%(v)s">\n'
        '<section class="mini" id="simule" aria-labelledby="mini-titulo" data-mini data-destaque="%(destaque)s" data-entrada-pct="%(base)s" data-ref="%(ref)s">\n'
        '<h2 id="mini-titulo">%(titulo)s</h2>\n'
        '<p class="mini-lead">Sem CPF e sem cadastro: a conta é feita no seu navegador.</p>\n'
        '<div class="mini-corpo">\n'
        '<form class="mini-campos" autocomplete="off">\n'
        '%(escolha)s\n'
        '<label class="mini-campo"><span>Valor do imóvel (R$)</span><input name="imovel" inputmode="numeric" value="%(imovel)s">'
        '<small data-m="imovel-dica">de R$ 100 mil a R$ 3 milhões</small></label>\n'
        '<label class="mini-campo"><span>Entrada (R$)</span><input name="entrada" inputmode="numeric" value="%(entrada)s">'
        '<small data-m="entrada-dica">mínima: %(emin)s (%(pmin)d%%)</small></label>\n'
        '<label class="mini-campo"><span>Prazo (anos)</span><input name="anos" inputmode="numeric" value="%(anos)d">'
        '<small data-m="anos-dica">de 5 a %(amax)d anos</small></label>\n'
        '<fieldset class="mini-campo mini-sistema"><legend>Sistema</legend>'
        '<label><input type="radio" name="sistema" value="sac" checked> SAC</label>'
        '<label><input type="radio" name="sistema" value="price"> Price</label></fieldset>\n'
        '</form>\n'
        '<div class="mini-res">\n'
        '<p class="mini-kicker" data-m="kicker">%(kicker)s</p>\n'
        '<p class="mini-grande" data-m="grande" aria-live="polite">%(grande)s</p>\n'
        '<p class="mini-sub" data-m="sub">%(sub)s</p>\n'
        '<dl>'
        '<div><dt>Total estimado ao final</dt><dd data-m="total">%(total)s</dd></div>'
        '<div><dt>CET estimado ao ano</dt><dd data-m="cet">%(cet)s</dd></div>'
        '<div><dt>%(rot3)s</dt><dd data-m="terceiro">%(terceiro)s</dd></div>'
        '</dl>\n'
        '<a class="mini-link" data-m="link" href="%(link)s">Abrir a simulação completa (amortização e outros bancos) →</a>\n'
        '</div>\n'
        '</div>\n'
        '<p class="mini-nota">Taxa usada: <span data-m="taxa">%(taxa)s ao ano (%(fonte)s)</span>. Estimativa, não é oferta nem análise de crédito. '
        'A conta não inclui a TR; o CET considera seguros e tarifa estimados; a renda é a 1ª parcela dividida por 30%%. '
        '<a href="/metodologia">Como calculamos</a>.</p>\n'
        '</section>\n'
        '<script defer src="/calculo_home.js?v=%(v)s"></script>\n'
        '<script defer src="/mini.js?v=%(v)s"></script>'
    ) % {
        "v": versao, "destaque": destaque, "base": entrada_pct or "", "ref": escape(ref, quote=True), "titulo": escape(titulo), "escolha": escolha,
        "imovel": _milhar(e["imovel"]), "entrada": _milhar(e["entrada"]), "emin": _brl(e["min"]),
        "pmin": round((1 - banco["l"]) * 100), "anos": e["anos"], "amax": banco["p"] // 12,
        "kicker": kicker, "grande": grande, "sub": sub, "total": _brl(r["total"]), "cet": _pct(r["cet"]),
        "rot3": terceiro_rotulo, "terceiro": terceiro, "link": escape(endereco(banco["k"], e), quote=True),
        "taxa": _pct(banco["t"]), "fonte": texto_fonte(banco, ref),
    }


def texto_fonte(banco, ref):
    if banco["f"] == "bcb":
        return "média contratada, Banco Central, " + ref
    if banco["f"] == "media":
        return "mediana dos bancos, " + ref
    return "estimativa de mercado"
