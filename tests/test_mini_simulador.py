"""Mini simulador das páginas internas (dez/2026): bancos, valor x prazo, renda, taxas, guias e comparador têm campos de
verdade; os números do HTML são os da conta da home; o JavaScript usa os mesmos limites do Python."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

import calculo_home as C  # noqa: E402
import mini  # noqa: E402

PASTA = os.path.join(RAIZ, "paginas_seo")
precisa_node = pytest.mark.skipif(not shutil.which("node"), reason="node não instalado")
BANCO = {"k": "Teste", "n": "Banco Teste", "t": 11.0, "l": 0.8, "p": 360, "f": "bcb"}


def _paginas():
    nomes = [os.path.basename(p) for p in glob.glob(os.path.join(PASTA, "*.html"))]
    return sorted(n for n in nomes if re.match(r"(banco-|financiamento-imobiliario|renda-para-financiar-imovel|taxas-financiamento-imobiliario|aprenda-|comparador-bancos)", n))


def _ler(nome):
    with open(os.path.join(PASTA, nome), encoding="utf-8") as f:
        return f.read()


def _bloco(html):
    return html[html.index('<section class="mini"'):html.index("</section>", html.index('<section class="mini"'))]


def test_paginas_de_busca_tem_simulador():
    paginas = _paginas()
    assert len(paginas) >= 47  # 5 páginas de valor (eram 10 valor x prazo)
    for nome in paginas:
        html = _ler(nome)
        assert html.count('<section class="mini"') == 1, nome
        for campo in ('name="imovel"', 'name="entrada"', 'name="anos"', 'name="sistema"', 'name="banco"'):
            assert campo in _bloco(html), (nome, campo)
        assert "/mini.js?v=" in html and "/calculo_home.js?v=" in html and "/mini.css?v=" in html, nome
        assert html.index("/calculo_home.js?v=") < html.index("/mini.js?v="), nome
        assert "style=" not in _bloco(html) and "onclick" not in _bloco(html), nome


def test_numeros_escritos_no_html_sao_os_da_conta():
    for nome in _paginas():
        b = _bloco(_ler(nome))

        def valor(campo):
            return int(re.search(r'name="%s" inputmode="numeric" value="([\d.]+)"' % campo, b).group(1).replace(".", ""))

        sel = re.search(r'name="banco" value="[^"]*" [^>]*>', b) or re.search(r'<option value="mercado" [^>]*>', b)
        taxa = float(re.search(r'data-t="([\d.]+)"', sel.group(0)).group(1))
        r = C.simular(valor("imovel"), valor("entrada"), valor("anos"), taxa, "sac")
        grande = re.search(r'data-m="grande"[^>]*>R\$ ([\d.]+)', b).group(1)
        esperado = r["renda"] if 'data-destaque="renda"' in b else r["p1"]
        assert int(grande.replace(".", "")) == int(esperado + 0.5), nome
        ltv = float(re.search(r'data-l="([\d.]+)"', sel.group(0)).group(1))
        assert valor("entrada") >= mini.entrada_limites(valor("imovel"), ltv)[0], nome


def test_renda_do_simulador_bate_com_o_texto_da_pagina():
    for nome in glob.glob(os.path.join(PASTA, "renda-para-financiar-imovel-*.html")):
        html = _ler(os.path.basename(nome))
        grande = re.search(r'data-m="grande"[^>]*>R\$ ([\d.]+)', html).group(1)
        assert "renda familiar mínima, considerando o limite de 30% da renda, é de R$ " + grande + ",00" in html, nome


def test_pagina_de_banco_leva_o_banco_dela_para_a_home():
    link = re.search(r'data-m="link" href="([^"]+)"', _ler("banco-caixa.html")).group(1)
    assert re.fullmatch(r"/\?v=500000&amp;e=\d+&amp;p=\d+&amp;b=Caixa&amp;s=sac#simulador", link), link


def test_limites_de_entrada_e_prazo():
    assert mini.entrada_limites(500_000, 0.8) == (100_000, 450_000)
    assert mini.entrada_limites(333_333, 0.7) == (100_000, 299_000)
    e = mini.estado_inicial(BANCO, 5_000_000, 40)
    assert e["imovel"] == 3_000_000 and e["anos"] == 30 and e["entrada"] == e["min"] == 600_000
    assert mini.estado_inicial(dict(BANCO, l=0.9), 500_000, 30, 0.2)["entrada"] == 100_000
    assert mini.estado_inicial(dict(BANCO, l=0.7), 500_000, 30, 0.2)["entrada"] == 150_000


@precisa_node
def test_js_usa_os_mesmos_limites_do_python():
    js = os.path.join(RAIZ, "src", "mini.js").replace("\\", "/")
    casos = [(v, l) for v in (100_000, 250_000, 333_333, 500_000, 701_000, 3_000_000) for l in (0.7, 0.75, 0.8, 0.82, 0.9)]
    code = ("const M=require(%s);console.log(JSON.stringify(%s.map(c=>{const e=M.ajustar({l:c[1],p:360},c[0],0,99);"
            "return [e.min,e.max,e.entrada,e.anos,M.entradaAutomatica({l:c[1]},c[0],0.2)]})))") % (json.dumps(js), json.dumps(casos))
    res = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    for (v, l), (emin, emax, entrada, anos, auto) in zip(casos, res):
        assert (emin, emax) == mini.entrada_limites(v, l), (v, l)
        assert entrada == emin and anos == 30
        assert auto == mini.estado_inicial(dict(BANCO, l=l), v, 30, 0.2)["entrada"], (v, l)


@precisa_node
def test_js_monta_o_mesmo_link_do_python():
    js = os.path.join(RAIZ, "src", "mini.js").replace("\\", "/")
    code = "const M=require(%s);console.log(M.endereco('Banco do Brasil',{imovel:500000,entrada:100000,anos:30},'sac'))" % json.dumps(js)
    saida = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout.strip()
    assert saida == mini.endereco("Banco do Brasil", {"imovel": 500000, "entrada": 100000, "anos": 30})
