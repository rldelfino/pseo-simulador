"""Toda página com rodapé liga, no corpo, a TODAS as páginas de banco.

Antes de apagar páginas ou mexer em navegação, este teste impede que as páginas de banco percam links internos
sem ninguém ver (foi o que aconteceu no corte de 21/11/2026). Também trava o rel="nofollow" do código do widget.
"""
import glob
import html
import os
import re

import pytest

from bancos import BANCOS
from gerador import slug_hub_banco

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINAS = [p for p in glob.glob(os.path.join(RAIZ, "paginas_seo", "**", "*.html"), recursive=True) if "<footer" in open(p, encoding="utf-8").read()]
INCORPORAR = os.path.join(RAIZ, "paginas_seo", "incorporar.html")


@pytest.mark.skipif(not PAGINAS, reason="paginas_seo/ não gerada")
def test_toda_pagina_liga_a_todos_os_bancos():
    for caminho in PAGINAS:
        pagina = open(caminho, encoding="utf-8").read()
        assert pagina.count('id="t-bancos"') == 1, caminho
        corpo = pagina[:pagina.index("<footer")]
        for banco in BANCOS:
            assert 'href="/%s"' % slug_hub_banco(banco) in corpo, (caminho, banco)


@pytest.mark.skipif(not PAGINAS, reason="paginas_seo/ não gerada")
def test_todo_banco_ligado_tem_pagina():
    for banco in BANCOS:
        assert os.path.exists(os.path.join(RAIZ, "paginas_seo", slug_hub_banco(banco) + ".html")), banco


@pytest.mark.skipif(not os.path.exists(INCORPORAR), reason="paginas_seo/ não gerada")
def test_codigo_do_widget_leva_link_de_marca_com_nofollow():
    pagina = html.unescape(open(INCORPORAR, encoding="utf-8").read())
    codigo = pagina[pagina.index('<iframe src="'):]
    link = re.search(r"Simulador por (<a [^>]*>)Datalab Global</a>", codigo).group(1)
    assert 'rel="nofollow"' in link
