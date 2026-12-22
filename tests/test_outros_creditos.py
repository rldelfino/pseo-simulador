"""Bloco "Outros créditos para o seu caso": links no corpo (fora do rodapé) para os outros simuladores, em toda página com rodapé."""
import glob
import os
import re

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINAS = [p for p in glob.glob(os.path.join(RAIZ, "paginas_seo", "**", "*.html"), recursive=True) if "<footer" in open(p, encoding="utf-8").read()]
PRODUTOS = ["homeequity","condominio","emprestimo"]
# Teste de 22/12/2026: as páginas de banco ficam sem o bloco (só o rodapé leva aos outros). Voltar: git revert deste commit.
BANCOS = [p for p in PAGINAS if os.path.basename(p).startswith("banco-")]
PAGINAS = [p for p in PAGINAS if p not in BANCOS]


@pytest.mark.skipif(not PAGINAS, reason="paginas_seo/ não gerada")
def test_toda_pagina_tem_os_links_no_corpo():
    for caminho in PAGINAS:
        html = open(caminho, encoding="utf-8").read()
        assert html.count('id="t-outros"') == 1, caminho
        corpo = html[:html.index("<footer")]
        for produto in PRODUTOS:
            assert 'href="https://%s.datalabglobal.com/"' % produto in corpo, (caminho, produto)
            assert 'data-umami-event-produto="%s"' % produto in corpo, (caminho, produto)


@pytest.mark.skipif(not BANCOS, reason="paginas_seo/ não gerada")
def test_paginas_de_banco_sem_o_bloco_mas_com_rodape():
    for caminho in BANCOS:
        html = open(caminho, encoding="utf-8").read()
        assert 'id="t-outros"' not in html, caminho
        for produto in PRODUTOS:
            assert 'href="https://%s.datalabglobal.com/"' % produto in html[html.index("<footer"):], (caminho, produto)


@pytest.mark.skipif(not PAGINAS, reason="paginas_seo/ não gerada")
def test_links_do_rodape_quebram_linha_no_celular():
    for caminho in PAGINAS + BANCOS:
        html = open(caminho, encoding="utf-8").read()
        rodape = html[html.index("<footer"):]
        assert not re.search(r'<div class="flex items-center justify-center gap-4">', rodape), caminho
