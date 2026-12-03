"""
Validação de integridade das páginas HTML geradas: 100% dos links
internos resolvem, 100% dos blocos JSON-LD são JSON válido, HTML sem
tags desbalanceadas, domínio/URL sem ".html" em canonical/sitemap/
links (achado real de 06/set/2026 — ver commit "URLs públicas sem
.html"), e a estrutura de erro (404.html) existe. Espelha
tests/test_paginas_geradas.py do projeto irmão (pseo-simulador-veiculo),
que tinha essa rede de segurança e este projeto nunca teve.

Depende de 'paginas_seo/' já ter sido gerado (python gerador.py). Não
roda por padrão se a pasta não existir (skip), pra não quebrar CI num
checkout limpo sem build.
"""
import html.parser
import json
import os
import re

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_SAIDA = os.path.join(RAIZ, "paginas_seo")
DOMINIO_ESPERADO = "https://simulador.datalabglobal.com"

pytestmark = pytest.mark.skipif(not os.path.isdir(PASTA_SAIDA), reason="paginas_seo/ não gerada — rode python gerador.py antes")


def _arquivos_html():
    # arquivos de verificação de propriedade (yandex_<código>.html) não são páginas do site
    return sorted(f for f in os.listdir(PASTA_SAIDA) if f.endswith(".html") and not f.startswith("yandex_"))


def _slugs_validos():
    """Slugs sem a extensão .html — é assim que toda URL pública (canonical,
    sitemap, href) deveria referenciar uma página, desde a migração de
    URL de 06/set/2026. index.html vira "" (raiz)."""
    slugs = set()
    for nome in _arquivos_html():
        base = nome[:-5]  # remove ".html"
        slugs.add("" if base == "index" else base)
    return slugs


class VerificadorBalanceamento(html.parser.HTMLParser):
    """Confere que toda tag aberta (não voidelement) tem seu fechamento
    correspondente, na ordem certa."""
    VOID = {"meta", "link", "img", "br", "hr", "input", "area", "base", "col", "embed", "source", "track", "wbr"}

    def __init__(self):
        super().__init__()
        self.pilha = []
        self.erros = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VOID:
            self.pilha.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if not self.pilha or self.pilha[-1] != tag:
            self.erros.append(f"fechamento inesperado de </{tag}> (topo da pilha: {self.pilha[-1] if self.pilha else 'vazio'})")
            return
        self.pilha.pop()


def test_todo_link_interno_resolve_para_pagina_existente():
    """href="slug" (sem .html) precisa bater com um arquivo real slug.html
    no disco — ou ser "/" (raiz), "styles.css", "logo.svg", "sitemap.xml",
    externo (http/https), ou um dos arquivos estáticos conhecidos."""
    slugs_validos = _slugs_validos()
    arquivos_estaticos = {"styles.css", "logo-full.png", "sitemap.xml", "robots.txt", "llms.txt", "feed.xml", "/", "404.html",
                          "favicon-32.png", "favicon-192.png", "favicon.ico", "favicon.svg", "home.css", "home.js", "calculo_home.js", "menu.js", "mini.js", "mini.css", "#simulador", "apple-touch-icon.png", "og-image.png", "logo-schema.png"}
    faltando = []
    for nome_arquivo in _arquivos_html():
        with open(os.path.join(PASTA_SAIDA, nome_arquivo), encoding="utf-8") as f:
            # Remove os blocos <script>: o JS ao vivo monta HTML via
            # template literal (`href="${hrefFinanciaTudo}"`), e isso não
            # é um atributo href real do DOM estático — é string dentro
            # de código JS, o regex abaixo pegaria como falso-positivo.
            conteudo = re.sub(r'<script\b[^>]*>.*?</script>', '', f.read(), flags=re.DOTALL)
        for href in re.findall(r'href="([^"]+)"', conteudo):
            if href.startswith(("http://", "https://", "#", "mailto:")):
                continue
            if href == "/#simulador":  # âncora do simulador da home
                continue
            if href.startswith("/fonts/") and os.path.isfile(os.path.join(PASTA_SAIDA, href.lstrip("/"))):  # fontes da home
                continue
            href = href.split("#", 1)[0] or href  # âncora de seção (#prazo-30-anos): vale a página
            href = href.split("?", 1)[0]  # 12/10: icones versionados (favicon.ico?v=...) para furar o cache de favicon do navegador
            href_normalizado = href.lstrip("/")  # "/comparador-bancos" == "comparador-bancos"
            if href in arquivos_estaticos or href_normalizado in arquivos_estaticos or href_normalizado in slugs_validos or href in slugs_validos:
                continue
            # arquivos de dados abertos publicados em dados/ (csv, json, md)
            if href_normalizado.startswith("dados/") and os.path.isfile(os.path.join(PASTA_SAIDA, href_normalizado)):
                continue
            faltando.append(f"{nome_arquivo} -> {href}")
    assert not faltando, f"{len(faltando)} link(s) interno(s) quebrado(s): {faltando[:20]}"


def test_nenhum_html_sobrando_em_url_publica():
    """Achado real (06/set/2026): canonical/sitemap/links com '.html'
    causavam 1,49 mil páginas em 'Página com redirecionamento' no Google
    Search Console (Cloudflare Pages remove a extensão via 308, e o
    canonical apontava pra versão que redireciona). Trava de regressão
    pra essa classe específica de bug nunca voltar."""
    problemas = []
    for nome_arquivo in _arquivos_html():
        with open(os.path.join(PASTA_SAIDA, nome_arquivo), encoding="utf-8") as f:
            conteudo = f.read()
        m = re.search(r'rel="canonical" href="([^"]+)"', conteudo)
        if m and m.group(1).endswith(".html"):
            problemas.append(f"{nome_arquivo}: canonical com .html ({m.group(1)})")
        for href in re.findall(r'href="([^"]+\.html)"', conteudo):
            problemas.append(f"{nome_arquivo}: link interno com .html ({href})")
    assert not problemas, f"{len(problemas)} URL(s) pública(s) ainda com .html: {problemas[:15]}"


def test_todo_bloco_json_ld_e_json_valido():
    invalidos = []
    for nome_arquivo in _arquivos_html():
        with open(os.path.join(PASTA_SAIDA, nome_arquivo), encoding="utf-8") as f:
            conteudo = f.read()
        for bloco in re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', conteudo, re.DOTALL):
            try:
                json.loads(bloco)
            except json.JSONDecodeError as e:
                invalidos.append(f"{nome_arquivo}: {e}")
    assert not invalidos, f"{len(invalidos)} bloco(s) JSON-LD inválido(s): {invalidos[:10]}"


def test_html_sem_tags_desbalanceadas():
    quebradas = {}
    for nome_arquivo in _arquivos_html():
        with open(os.path.join(PASTA_SAIDA, nome_arquivo), encoding="utf-8") as f:
            conteudo = f.read()
        v = VerificadorBalanceamento()
        v.feed(conteudo)
        if v.erros or v.pilha:
            quebradas[nome_arquivo] = v.erros + [f"não fechada: <{t}>" for t in v.pilha]
    assert not quebradas, f"{len(quebradas)} página(s) com HTML desbalanceado: {dict(list(quebradas.items())[:5])}"


def test_dominio_correto_em_todas_as_paginas():
    """Trava a lição #1 original do projeto: canonical precisa bater com
    simulador.datalabglobal.com em toda página — nunca o domínio raiz
    (datalabglobal.com), que já causou uma queda de indexação real
    antes desta sessão."""
    problemas = []
    for nome_arquivo in _arquivos_html():
        if nome_arquivo == "404.html":
            continue  # página de erro, de propósito sem canonical (tem noindex)
        with open(os.path.join(PASTA_SAIDA, nome_arquivo), encoding="utf-8") as f:
            conteudo = f.read()
        m = re.search(r'rel="canonical" href="([^"]+)"', conteudo)
        if not m or not m.group(1).startswith(DOMINIO_ESPERADO):
            problemas.append(f"{nome_arquivo}: canonical={m.group(1) if m else None}")
    assert not problemas, f"{len(problemas)} página(s) com domínio incorreto: {problemas[:10]}"


def test_sitemap_lista_todas_as_paginas_e_sem_html():
    with open(os.path.join(PASTA_SAIDA, "sitemap.xml"), encoding="utf-8") as f:
        sitemap = f.read()
    assert ".html</loc>" not in sitemap, "sitemap ainda tem alguma URL terminando em .html"
    urls_no_sitemap = set(re.findall(r"<loc>(.*?)</loc>", sitemap))
    # páginas com <meta robots noindex> (prazos curtos, ver PRAZOS_INDEXAVEIS em
    # gerador.py) NÃO entram no sitemap de propósito.
    def _indexavel(slug):
        with open(os.path.join(PASTA_SAIDA, (slug or "index") + ".html"), encoding="utf-8") as f:
            return 'name="robots" content="noindex' not in f.read()
    esperadas = {f"{DOMINIO_ESPERADO}/"} | {f"{DOMINIO_ESPERADO}/{s}" for s in _slugs_validos() if s and s != "404" and _indexavel(s)}
    faltando = esperadas - urls_no_sitemap
    assert not faltando, f"{len(faltando)} página(s) gerada(s) mas ausente(s) do sitemap: {list(faltando)[:10]}"
    # e o inverso: nenhuma página noindex pode estar no sitemap
    noindex_no_sitemap = [u for u in urls_no_sitemap if u != f"{DOMINIO_ESPERADO}/" and not _indexavel(u.replace(DOMINIO_ESPERADO + "/", ""))]
    assert not noindex_no_sitemap, f"página(s) noindex listada(s) no sitemap: {noindex_no_sitemap[:10]}"


def test_arquivos_de_infraestrutura_existem():
    for nome in ("sitemap.xml", "robots.txt", "llms.txt", "_headers", "_redirects", "404.html", "styles.css", "logo-full.png", "favicon.ico", "favicon-32.png", "favicon-192.png", "apple-touch-icon.png", "logo-schema.png", "og-image.png"):
        assert os.path.isfile(os.path.join(PASTA_SAIDA, nome)), f"{nome} não existe em paginas_seo/"


def test_site_nao_carrega_adsense_nem_dominios_de_anuncio():
    """AdSense removido em 29/out/2026: custava ~450 ms de bloqueio e 250 KB por página no
    mobile e rendia quase nada com o tráfego atual. Trava pra não voltar sem querer."""
    proibidos = ("adsbygoogle", "googlesyndication", "doubleclick", "adtrafficquality", "googletagservices")
    for nome in _arquivos_html():
        with open(os.path.join(PASTA_SAIDA, nome), encoding="utf-8") as f:
            html = f.read()
        achados = [p for p in proibidos if p in html]
        assert not achados, f"{nome} ainda referencia anúncios: {achados}"
    with open(os.path.join(PASTA_SAIDA, "_headers"), encoding="utf-8") as f:
        headers = f.read()
    assert not [p for p in proibidos if p in headers], "CSP em _headers ainda libera domínios de anúncio"
    assert not os.path.exists(os.path.join(PASTA_SAIDA, "ads.txt")), "ads.txt sem AdSense não faz sentido"


def test_pagina_404_tem_noindex():
    with open(os.path.join(PASTA_SAIDA, "404.html"), encoding="utf-8") as f:
        conteudo = f.read()
    assert 'name="robots" content="noindex"' in conteudo, "404.html sem noindex — Google poderia tentar indexar a página de erro"


def test_toda_pagina_tem_favicon():
    """Achado real (06/set/2026, print do usuário): o site nunca teve
    NENHUM <link rel="icon">, e o Google mostrava o domínio cru
    (datalabglobal.com) com ícone genérico em vez do nome amigável +
    ícone da marca. Trava de regressão pra essa classe de bug nunca
    voltar — toda página HTML (menos 404, que é intencionalmente sem
    boilerplate de indexação) precisa declarar o favicon SVG."""
    faltando = []
    for nome_arquivo in _arquivos_html():
        with open(os.path.join(PASTA_SAIDA, nome_arquivo), encoding="utf-8") as f:
            conteudo = f.read()
        if 'rel="icon"' not in conteudo:
            faltando.append(nome_arquivo)
    assert not faltando, f"{len(faltando)} página(s) sem <link rel=\"icon\">: {faltando[:10]}"


def test_home_tem_schema_organization_com_logo():
    """Achado real (06/set/2026): o Google recomenda um schema.org
    Organization com "logo" (imagem raster real, não SVG) pra decidir
    qual ícone/nome de marca mostrar nos resultados de busca — sem
    isso, o card mostrava só o domínio cru. Trava que a home continua
    declarando isso depois de qualquer refactor futuro."""
    with open(os.path.join(PASTA_SAIDA, "index.html"), encoding="utf-8") as f:
        conteudo = f.read()
    assert '"@type": "Organization"' in conteudo, "home sem schema.org Organization"
    assert '"logo": "https://simulador.datalabglobal.com/logo-schema.png"' in conteudo, "schema Organization sem logo raster apontando pro domínio certo"


def test_headers_tem_hsts_e_libera_beacon_do_cloudflare_analytics():
    """Achado real (21/set/2026, auditoria do site no ar): faltava Strict-Transport-Security e o CSP bloqueava o beacon
    do Cloudflare Web Analytics (static.cloudflareinsights.com), que o Pages injeta sozinho."""
    with open(os.path.join(PASTA_SAIDA, "_headers"), encoding="utf-8") as f:
        conteudo = f.read()
    assert "Strict-Transport-Security: max-age=31536000" in conteudo
    assert "https://static.cloudflareinsights.com" in conteudo.split("script-src", 1)[1].split(";", 1)[0]
    assert "https://cloudflareinsights.com" in conteudo.split("connect-src", 1)[1].split(";", 1)[0]


def test_home_e_hubs_nao_linkam_a_grade_que_saiu_e_os_hubs_levam_a_home_preenchida():
    """A grade `simulador-*` saiu (enxugamento de 20/nov/2026). Home e hubs não podem linkar para ela; os hubs trazem de 1 a 12 links
    para a home já preenchida (`/?v=&e=&p=&b=&s=`), no lugar dos antigos links para a grade."""
    import re

    def links(nome):
        with open(os.path.join(PASTA_SAIDA, nome), encoding="utf-8") as f:
            html = f.read()
        return html, re.findall(r'<a [^>]*href="([^"#]+)', html)

    html_home, hrefs_home = links("index.html")
    assert not [h for h in hrefs_home if h.startswith(("simulador-", "/simulador-"))]
    assert len(html_home) < 120_000, f"home com {len(html_home) // 1024} KB"
    hubs = [n for n in os.listdir(PASTA_SAIDA) if n.startswith("banco-") and n.endswith(".html")]
    assert len(hubs) >= 10
    for nome in hubs:
        _, hrefs = links(nome)
        assert not [h for h in hrefs if h.startswith(("simulador-", "/simulador-"))], nome
        para_home = [h for h in hrefs if h.startswith("/?v=")]
        assert 1 <= len(para_home) <= 12, f"{nome}: {len(para_home)} links para a home preenchida"