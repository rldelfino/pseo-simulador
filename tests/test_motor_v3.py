"""Motor v3 (31/out/2026): projeção anual, série por banco, páginas mensais,
metodologia, resposta direta nas páginas de banco e a regra de indexação."""
import json
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gerador import (
    MESES_INDEXAVEIS_MENSAL, SLUG_INDICE_MENSAL, VALORES_INDEXAVEIS, calcular_sac_price, carregar_historico,
    pagina_indexavel, posicao_no_mercado, projecao_anual, serie_do_banco, slug_mes,
)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "paginas_seo")
gerada = os.path.isdir(PASTA)


def _ler(nome):
    return open(os.path.join(PASTA, nome), encoding="utf-8").read()


def test_projecao_anual_fecha_com_o_calculo_principal():
    proj = projecao_anual(400_000, 360, 11.5)
    ref = calcular_sac_price(400_000, 360, 11.5)
    ultimo = proj["linhas"][-1]
    assert ultimo["ano"] == 30
    assert ultimo["saldo_sac"] < 1 and ultimo["saldo_price"] < 1
    assert ultimo["juros_sac"] == pytest.approx(ref["total_sac"] - 400_000, rel=1e-6)
    assert ultimo["juros_price"] == pytest.approx(ref["total_price"] - 400_000, rel=1e-6)
    assert proj["pmt_price"] == pytest.approx(ref["p1_price"], rel=1e-9)
    assert [x["ano"] for x in proj["linhas"]][:3] == [1, 2, 3]


def test_grade_valor_prazo_fica_fora_do_indice():
    import gerador
    assert gerador.GRADE_VALOR_PRAZO_NO_INDICE is False
    assert not pagina_indexavel(500_000, 360) and not pagina_indexavel(150_000, 420)


def test_indexabilidade_exige_prazo_e_valor_redondo(monkeypatch):
    import gerador
    monkeypatch.setattr(gerador, "GRADE_VALOR_PRAZO_NO_INDICE", True)
    assert pagina_indexavel(500_000, 360) and pagina_indexavel(150_000, 420)
    assert not pagina_indexavel(500_000, 240)
    assert not pagina_indexavel(1_450_000, 360) and not pagina_indexavel(450_000, 360)
    assert 500_000 in VALORES_INDEXAVEIS and 1_000_000 in VALORES_INDEXAVEIS


def test_posicao_no_mercado_nao_cita_concorrente():
    ranking = [{"banco": b, "cet": c} for b, c in (("A", 10.0), ("B", 11.0), ("C", 12.0), ("D", 13.0))]
    frase = posicao_no_mercado(ranking, "B", 11.0)
    assert "2ª posição entre 4 bancos" in frase and "mediana" in frase
    assert not re.search(r"\b[ABCD]\b", frase.replace("A ", ""))  # sem nomes de banco
    assert posicao_no_mercado(ranking[:2], "A", 10.0) == ""


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_grade_banco_valor_prazo_nao_existe_mais():
    """Enxugamento (20/nov/2026): a grade `simulador-<banco>-<valor>-<prazo>` (~1.680 páginas, noindex, 0 tráfego) saiu; as URLs têm 301."""
    import glob
    assert not glob.glob(os.path.join(PASTA, "simulador-*.html"))
    assert not gerador.GERAR_GRADE_SIMULADOR


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_paginas_mensais_existem_com_indexacao_certa():
    historico = carregar_historico()
    meses = sorted({r["inicio_periodo"] for r in historico})
    assert len(meses) >= 12
    sitemap = _ler("sitemap.xml")
    for k, mes in enumerate(meses):
        recente = mes in meses[-MESES_INDEXAVEIS_MENSAL:]
        # os meses antigos saíram (301 para o índice); só os MESES_INDEXAVEIS_MENSAL mais recentes existem, todos indexáveis
        assert os.path.exists(os.path.join(PASTA, slug_mes(mes) + ".html")) == recente, mes
        assert (f"/{slug_mes(mes)}</loc>" in sitemap) == recente, mes
        if recente:
            html = _ler(slug_mes(mes) + ".html")
            assert 'name="robots" content="noindex' not in html
            assert "Taxa de financiamento imobiliário em" in html and "<table" in html
    assert f"/{SLUG_INDICE_MENSAL}</loc>" in sitemap


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_pagina_mensal_faq_visivel_igual_ao_json_ld():
    html = _ler(slug_mes(sorted({r["inicio_periodo"] for r in carregar_historico()})[-1]) + ".html")
    blocos = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    faq = next(json.loads(b) for b in blocos if '"FAQPage"' in b)
    visivel = html
    for q in faq["mainEntity"]:
        assert q["name"] in visivel
        assert q["acceptedAnswer"]["text"] in visivel


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_metodologia_hub_e_footer():
    met = _ler("metodologia.html")
    assert "903201" in met and "TIR" in met and "contato@datalabglobal.com" in met
    assert "/metodologia</loc>" in _ler("sitemap.xml")
    hub = _ler("banco-itau.html")
    assert re.search(r"Taxa do Itaú: \d+,\d{2}% ao ano \(\d+,\d{2}% ao mês\), média contratada em [a-zç]+ de \d{4}, segundo o Banco Central", hub)
    assert 'href="/metodologia"' in _ler("index.html")
    assert "taxas-financiamento-imobiliario" in _ler("llms.txt")


# ---- motor v3b: renda, llms-full, ItemList/Dataset, medição ----
import gerador  # noqa: E402


def test_renda_minima_cai_com_mais_entrada_e_prazo_maior():
    taxas = {b: 11.5 for b in gerador.BANCOS}
    r20 = gerador.renda_minima(500_000, 0.20, 30, taxas)
    r50 = gerador.renda_minima(500_000, 0.50, 30, taxas)
    r35 = gerador.renda_minima(500_000, 0.20, 35, taxas)
    assert r50["renda_sac"] < r20["renda_sac"]
    if r35:
        assert r35["renda_sac"] < r20["renda_sac"]
    assert r20["renda_sac"] >= r20["p1_sac"] / 0.30 - 50
    assert r20["renda_price"] < r20["renda_sac"]


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_paginas_de_renda_existem_no_sitemap_e_com_faq_igual_ao_json_ld():
    sitemap = _ler("sitemap.xml")
    for v in gerador.VALORES_RENDA:
        slug = gerador.slug_renda(v)
        html = _ler(slug + ".html")
        assert f"/{slug}</loc>" in sitemap and 'content="noindex' not in html
        blocos = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        faq = next(json.loads(b) for b in blocos if '"FAQPage"' in b)
        for q in faq["mainEntity"]:
            assert q["name"] in html and q["acceptedAnswer"]["text"] in html
    assert f"/{gerador.SLUG_INDICE_RENDA}</loc>" in sitemap
    a, b = _ler(gerador.slug_renda(300_000) + ".html"), _ler(gerador.slug_renda(500_000) + ".html")
    assert re.search(r"<tbody>(.*?)</tbody>", a, re.S).group(1) != re.search(r"<tbody>(.*?)</tbody>", b, re.S).group(1)


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_llms_full_itemlist_dataset_e_medicao_desligada():
    full = _ler("llms-full.txt")
    assert "Taxas usadas nas simulações (média do último mês fechado" in full and "% ao ano" in full and "CC BY 4.0" in full
    comp = _ler("financiamento-imobiliario-500-mil.html")
    assert '"ItemList"' in comp
    mensal = _ler(slug_mes(sorted({r["inicio_periodo"] for r in carregar_historico()})[-1]) + ".html")
    assert '"Dataset"' in mensal and "temporalCoverage" in mensal
    assert gerador.UMAMI_WEBSITE_ID
    home = _ler("index.html")
    assert f'data-website-id="{gerador.UMAMI_WEBSITE_ID}"' in home and 'data-domains="simulador.datalabglobal.com"' in home
    assert "/medicao.js" in home and os.path.exists(os.path.join(PASTA, "medicao.js"))
    assert "financiatudo" in _ler("medicao.js") and "cta-financiatudo" in _ler("medicao.js")
    assert "cloud.umami.is" in _ler("_headers") and "gateway.umami.is" in _ler("_headers")  # CSP libera o Umami


def test_tags_de_medicao_so_com_id(monkeypatch):
    monkeypatch.setattr(gerador, "UMAMI_WEBSITE_ID", "")
    assert len(gerador.tags_medicao()) == 1 and "/prefiltro.js" in gerador.tags_medicao()[0]  # sem ID fica só o pré-filtro
    monkeypatch.setattr(gerador, "UMAMI_WEBSITE_ID", "abc-123")
    tags = "".join(gerador.tags_medicao())
    assert 'data-website-id="abc-123"' in tags and 'data-do-not-track="true"' in tags and "/medicao.js" in tags


@pytest.mark.skipif(not gerada or not __import__("shutil").which("node"), reason="paginas_seo/ não gerada ou sem node")
def test_cet_do_calculo_js_bate_com_o_python():
    import subprocess
    js = _ler("calculo.js")
    i = js.index("function calcularCET")
    depth, j = 0, js.index("{", i)
    for k in range(j, len(js)):
        depth += (js[k] == "{") - (js[k] == "}")
        if depth == 0:
            fn = js[i:k + 1]
            break
    casos = [(400_000, 360, 0.0098, 500_000, "SAC"), (250_000, 240, 0.0121, 300_000, "PRICE"),
             (800_000, 420, 0.0105, 1_000_000, "SAC"), (120_000, 120, 0.0135, 150_000, "PRICE")]
    code = fn + f"\nconst c={json.dumps(casos)};console.log(JSON.stringify(c.map(x=>calcularCET(x[0],x[1],x[2],x[3],x[4]))));"
    res = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    for c, r in zip(casos, res):
        assert round(r, 2) == gerador.calcular_cet_real(c[0], c[1], ((1 + c[2]) ** 12 - 1) * 100, c[3], c[4])  # taxa mensal -> anual efetiva (a conta usa (1+aa)^(1/12)-1)


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_titulos_dentro_do_limite_e_hub_aprenda_com_json_ld():
    for nome in ("sobre.html", "aprenda.html"):
        html = _ler(nome)
        assert len(re.search(r"<title>(.*?)</title>", html).group(1)) <= 60, nome
    assert '"CollectionPage"' in _ler("aprenda.html")


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_titulos_dos_hubs_de_banco_e_do_comparador():
    import glob
    hubs = glob.glob(os.path.join(PASTA, "banco-*.html"))
    assert len(hubs) >= 10
    for f in hubs:
        t = re.search(r"<title>(.*?)</title>", open(f, encoding="utf-8").read()).group(1)
        assert len(t) <= 60 and "taxa de juros" in t.lower() and "simulador" in t.lower(), (f, t)
    comp = re.search(r"<title>(.*?)</title>", _ler("comparador-bancos.html")).group(1)
    assert comp.startswith("Comparar taxas") and len(comp) <= 70


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_hub_e_comparador_com_webpage_mais_sobre_e_resposta_direta():
    for nome in ("banco-bradesco.html", "comparador-bancos.html"):
        html = _ler(nome)
        blocos = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        tipos = [json.loads(b).get("@type") for b in blocos]
        assert "WebPage" in tipos and "FAQPage" in tipos, (nome, tipos)
        wp = next(json.loads(b) for b in blocos if '"WebPage"' in b)
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", wp["dateModified"])
    hub = _ler("banco-bradesco.html")
    secao = hub[hub.index("Mais sobre Bradesco"):]
    for href in re.findall(r'<li><a href="([^"]+)"', secao[:2500]):
        assert os.path.exists(os.path.join(PASTA, href + ".html")), href
    comp = _ler("comparador-bancos.html")
    frase = re.search(r'font-medium max-w-3xl mx-auto px-4 mb-4">(.*?)</p>', comp, re.S).group(1)
    # o banco da frase é o primeiro da tabela, ordenada por CET
    menor = re.search(r"o menor CET .*? é o do (.+?) \(", frase).group(1)
    assert comp.index(f">{menor}<") < comp.index(">Banco do Brasil<") or menor == "Banco do Brasil"


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_feed_atom_valido_com_entradas_e_link_no_head():
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom"}
    raiz = ET.parse(os.path.join(PASTA, "feed.xml")).getroot()
    entradas = raiz.findall("a:entry", ns)
    assert len(entradas) == MESES_INDEXAVEIS_MENSAL
    meses = sorted({r["inicio_periodo"] for r in carregar_historico()})
    assert entradas[0].find("a:id", ns).text.endswith("/" + slug_mes(meses[-1]))
    for e in entradas:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00Z", e.find("a:updated", ns).text)
        assert os.path.exists(os.path.join(PASTA, e.find("a:id", ns).text.rsplit("/", 1)[1] + ".html"))
    assert 'rel="alternate" type="application/atom+xml"' in _ler("index.html")
    assert "/feed.xml" in _ler("imprensa.html") and "/feed.xml" in _ler("llms.txt")
    assert "feed.xml" not in _ler("sitemap.xml")


@pytest.mark.skipif(not gerada, reason="paginas_seo/ não gerada")
def test_hubs_tem_bloco_como_citar():
    import glob
    hubs = glob.glob(os.path.join(PASTA, "banco-*.html"))
    assert len(hubs) >= 10
    for f in hubs:
        h = open(f, encoding="utf-8").read()
        assert "Como citar este dado" in h and "CC BY 4.0" in h and 'onclick="this.select()"' in h, f


def test_bloco_requisitos_de_aprovacao_e_honesto_e_sem_marca_concorrente():
    from gerador import html_requisitos_aprovacao
    h = html_requisitos_aprovacao("Sicredi", 20)
    assert "O Sicredi costuma limitar a prestação" in h and "entrada mínima usada na simulação é de 20%" in h
    assert "Registrato" in h and "Nenhuma simulação garante aprovação" in h
    g = html_requisitos_aprovacao()
    assert "Os bancos costumam limitar a prestação" in g
    assert "garantido" not in (h + g).lower() and "aprovação garantida" not in (h + g).lower()


@pytest.mark.skipif(not os.path.isdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paginas_seo")), reason="paginas_seo/ não gerada")
def test_hubs_e_comparador_trazem_o_bloco_de_requisitos():
    pasta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "paginas_seo")
    for nome in ("banco-sicredi.html", "banco-itau.html", "comparador-bancos.html"):
        assert "Antes de pedir a proposta" in open(os.path.join(pasta, nome), encoding="utf-8").read(), nome


def test_llms_marca_estimativa_e_aponta_para_os_outros_simuladores():
    import gerador as g
    do_bacen = g._taxas_bacen_atuais()
    linhas = [ln for ln in _ler("llms-full.txt").splitlines() if ": taxa de " in ln]
    assert len(linhas) == len(g.BANCOS)
    for banco in g.BANCOS:
        linha = next(ln for ln in linhas if ln.startswith("- %s:" % g.nome_exibicao(banco)))
        assert ("não vem do Banco Central" in linha) == (banco not in do_bacen), linha
    for nome in ("llms.txt", "llms-full.txt"):
        for host in ("veiculos", "emprestimo", "homeequity", "autoequity", "condominio"):
            assert "https://%s.datalabglobal.com/" % host in _ler(nome), (nome, host)
