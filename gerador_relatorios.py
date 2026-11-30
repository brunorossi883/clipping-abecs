from datetime import datetime
from html import escape
import os
from tkinter import font
import pandas as pd
from xhtml2pdf import pisa
from config import BLOCOS_TEMATICOS
from historico import (
    carregar_historico,
    construir_arvore_historico,
    registrar_edicao,
    salvar_historico,
)

PASTA_RELATORIOS = "relatorios"
PASTA_ASSETS = "assets"

# Paleta institucional Abecs
COR_PRIMARIA = "#047c46"
COR_VERDE_ESCURO = "#225334"
COR_DESTAQUE_AMARELO = "#ffde0c"
COR_OLIVA = "#9c9b52"
COR_CINZA_TEXTO = "#575756"
COR_FUNDO_HTML = "#f4f7f5"
COR_FUNDO_PDF = "#f7f9f8"
COR_BRANCO = "#ffffff"
COR_BORDA = "#dfe6e2"


def _garantir_pasta_saida(pasta: str = PASTA_RELATORIOS) -> str:
    os.makedirs(pasta, exist_ok=True)
    return pasta


def _encontrar_logo() -> str | None:
    extensoes = (".png", ".jpg", ".jpeg", ".webp")
    for ext in extensoes:
        caminho = os.path.join(PASTA_ASSETS, f"logo_abecs{ext}")
        if os.path.exists(caminho):
            return os.path.abspath(caminho).replace("\\", "/")
    return None


def _obter_tag_logo(altura_px: int = 42, estilo_extra: str = "") -> str:
    caminho_logo = _encontrar_logo()
    if caminho_logo:
        return (
            f'<img src="file:///{caminho_logo}" alt="Logo Abecs" '
            f'style="height: {altura_px}px; width: auto; {estilo_extra}" />'
        )
    return (
        f'<span style="display: inline-block; font-size: 11px; font-weight: 700; '
        f'letter-spacing: 0.8px; background-color: {COR_DESTAQUE_AMARELO}; '
        f'color: {COR_VERDE_ESCURO}; padding: 5px 10px; border-radius: 4px;">'
        f"ABECS • CLIPPING</span>"
    )


def _agrupar_por_bloco(noticias: list[dict]) -> list[tuple[str, list[dict]]]:
    grupos = {bloco: [] for bloco in BLOCOS_TEMATICOS}
    outros = []

    for item in noticias:
        tema = (item.get("tema") or "").strip()
        if tema in grupos:
            grupos[tema].append(item)
        else:
            outros.append(item)

    resultado = [(bloco, grupos[bloco]) for bloco in BLOCOS_TEMATICOS if grupos[bloco]]
    if outros:
        resultado.append(("Outros", outros))
    return resultado


def _renderizar_menu_lateral_html(arvore: dict, arquivo_atual: str) -> str:
    if not arvore:
        return '<p class="menu-vazio">Nenhuma edição anterior registrada ainda.</p>'

    html_anos = []
    for ano in sorted(arvore.keys(), reverse=True):
        meses_dict = arvore[ano]
        html_meses = []

        for chave_mes in sorted(meses_dict.keys(), reverse=True):
            dias_dict = meses_dict[chave_mes]
            html_dias = []

            for data_br in sorted(dias_dict.keys(), reverse=True):
                lista_relatorios = dias_dict[data_br]
                links_html = []

                for rel in lista_relatorios:
                    nome_arq = escape(rel.get("arquivo_html", ""), quote=True)
                    hora = escape(rel.get("hora_br", ""))
                    qtd = rel.get("total_materias", 0)
                    classe_ativa = " ativo" if nome_arq == escape(arquivo_atual, quote=True) else ""
                    links_html.append(
                        f'<a class="link-edicao{classe_ativa}" href="{nome_arq}">'
                        f'Edição {hora} <span class="qtd-mini">({qtd})</span></a>'
                    )

                html_dias.append(f"""
                <details class="grupo-dia" open>
                    <summary class="rotulo-dia">{escape(data_br)}</summary>
                    <div class="lista-edicoes">
                        {''.join(links_html)}
                    </div>
                </details>
                """)

            html_meses.append(f"""
            <details class="grupo-mes" open>
                <summary class="rotulo-mes">{escape(chave_mes)}</summary>
                <div class="conteudo-mes">
                    {''.join(html_dias)}
                </div>
            </details>
            """)

        html_anos.append(f"""
        <details class="grupo-ano" open>
            <summary class="rotulo-ano">{escape(ano)}</summary>
            <div class="conteudo-ano">
                {''.join(html_meses)}
            </div>
        </details>
        """)

    return "\n".join(html_anos)


def gerar_excel(noticias: list[dict], caminho_arquivo: str) -> str:
    linhas = [
        {
            "Tema": item.get("tema", ""),
            "Manchete": item.get("manchete", ""),
            "Veículo": item.get("veiculo", ""),
            "Data/Hora": item.get("data", ""),
            "Resumo": item.get("resumo", ""),
            "Link": item.get("link", ""),
        }
        for item in noticias
    ]
    df = pd.DataFrame(linhas, columns=["Tema", "Manchete", "Veículo", "Data/Hora", "Resumo", "Link"])

    with pd.ExcelWriter(caminho_arquivo, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Clipping")
        planilha = writer.sheets["Clipping"]

        larguras = {"A": 24, "B": 52, "C": 26, "D": 22, "E": 62, "F": 45}
        for coluna, largura in larguras.items():
            planilha.column_dimensions[coluna].width = largura

    return caminho_arquivo


def _montar_html_moderno(
    noticias: list[dict],
    data_geracao: str,
    arvore_historico: dict,
    arquivo_atual: str = "index.html",
    eh_home: bool = True,
) -> str:
    tag_logo = _obter_tag_logo(altura_px=42, estilo_extra="display: block;")
    grupos = _agrupar_por_bloco(noticias)
    menu_lateral = _renderizar_menu_lateral_html(arvore_historico, arquivo_atual)

    secoes_html = []
    contador_global = 0

    for nome_bloco, itens_bloco in grupos:
        cards_html = []
        for item in itens_bloco:
            contador_global += 1
            manchete = escape(item.get("manchete", ""))
            veiculo = escape(item.get("veiculo", ""))
            data = escape(item.get("data", ""))
            resumo = escape(item.get("resumo", ""))
            link = escape(item.get("link", "#"), quote=True)

            cards_html.append(f"""
            <article class="card">
                <h3 class="manchete">
                    <span class="indice">#{contador_global:02d}</span>
                    <a href="{link}" target="_blank" rel="noopener noreferrer">{manchete}</a>
                </h3>
                <div class="meta-linha">
                    <span class="veiculo">{veiculo}</span>
                    <span class="separador">•</span>
                    <span class="data">{data}</span>
                </div>
                <p class="resumo">{resumo}</p>
                <div class="card-rodape">
                    <a class="link-materia" href="{link}" target="_blank" rel="noopener noreferrer">Acessar matéria completa →</a>
                </div>
            </article>
            """)

        secoes_html.append(f"""
        <section class="bloco-tema">
            <div class="bloco-cabecalho">
                <h2>{escape(nome_bloco)}</h2>
                <span class="qtd-badge">{len(itens_bloco)} matéria(s)</span>
            </div>
            {''.join(cards_html)}
        </section>
        """)

    conteudo_principal = (
        "\n".join(secoes_html)
        if secoes_html
        else '<div class="vazio">Nenhuma matéria nova identificada nesta edição do clipping.</div>'
    )

    aviso_edicao = (
        '<div class="aviso-topo">Exibindo a edição mais recente na íntegra. <a href="index.html">Ir para a Home</a></div>'
        if not eh_home
        else '<div class="aviso-topo">Edição mais recente na íntegra — navegue no menu lateral por Ano, Mês e Dia para abrir edições anteriores.</div>'
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Clipping Executivo — Abecs</title>
    <style>
        body {{
            font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            background-color: {COR_FUNDO_HTML};
            color: {COR_CINZA_TEXTO};
            margin: 0;
            padding: 28px 16px;
            line-height: 1.65;
        }}
        .layout-geral {{
            max-width: 1180px;
            margin: 0 auto;
            display: flex;
            gap: 24px;
            align-items: flex-start;
        }}
        .sidebar {{
            width: 280px;
            flex-shrink: 0;
            background-color: {COR_BRANCO};
            border: 1px solid {COR_BORDA};
            border-top: 4px solid {COR_VERDE_ESCURO};
            border-radius: 10px;
            padding: 18px;
        }}
        .sidebar-titulo {{
            margin: 0 0 12px 0;
            font-size: 15px;
            font-weight: 700;
            color: {COR_VERDE_ESCURO};
            border-bottom: 1px solid {COR_BORDA};
            padding-bottom: 8px;
        }}
        .grupo-ano > summary,
        .grupo-mes > summary,
        .grupo-dia > summary {{
            cursor: pointer;
            list-style: none;
            user-select: none;
        }}
        .rotulo-ano {{
            font-weight: 700;
            font-size: 14px;
            color: {COR_VERDE_ESCURO};
            padding: 6px 4px;
        }}
        .conteudo-ano {{
            padding-left: 10px;
            border-left: 2px solid {COR_BORDA};
            margin-bottom: 8px;
        }}
        .rotulo-mes {{
            font-weight: 700;
            font-size: 13px;
            color: {COR_PRIMARIA};
            padding: 5px 4px;
        }}
        .conteudo-mes {{
            padding-left: 10px;
            margin-bottom: 6px;
        }}
        .rotulo-dia {{
            font-weight: 600;
            font-size: 12.5px;
            color: {COR_CINZA_TEXTO};
            padding: 4px 2px;
        }}
        .lista-edicoes {{
            padding-left: 10px;
            margin: 4px 0 8px 0;
            display: flex;
            flex-direction: column;
            gap: 4px;
        }}
        .link-edicao {{
            font-size: 12px;
            color: {COR_CINZA_TEXTO};
            text-decoration: none;
            padding: 4px 8px;
            border-radius: 5px;
            background-color: #f8faf9;
        }}
        .link-edicao:hover,
        .link-edicao.ativo {{
            background-color: {COR_DESTAQUE_AMARELO};
            color: {COR_VERDE_ESCURO};
            font-weight: 700;
        }}
        .qtd-mini {{
            opacity: 0.8;
        }}
        .conteudo-principal {{
            flex: 1;
            min-width: 0;
        }}
        .cabecalho {{
            background-color: {COR_BRANCO};
            border: 1px solid {COR_BORDA};
            border-top: 5px solid {COR_PRIMARIA};
            border-radius: 10px;
            padding: 24px 28px;
            margin-bottom: 18px;
        }}
        .barra-logo {{
            margin-bottom: 14px;
            padding-bottom: 12px;
            border-bottom: 2px solid {COR_DESTAQUE_AMARELO};
        }}
        .cabecalho h1 {{
            margin: 0 0 6px 0;
            font-size: 21px;
            font-weight: 700;
            line-height: 1.35;
            color: {COR_VERDE_ESCURO};
        }}
        .subtitulo {{
            margin: 0;
            font-size: 13px;
            color: {COR_CINZA_TEXTO};
        }}
        .aviso-topo {{
            font-size: 12.5px;
            background-color: {COR_BRANCO};
            border: 1px solid {COR_BORDA};
            border-left: 4px solid {COR_OLIVA};
            border-radius: 8px;
            padding: 10px 16px;
            margin-bottom: 24px;
        }}
        .aviso-topo a {{
            color: {COR_PRIMARIA};
            font-weight: 700;
            text-decoration: none;
        }}
        .bloco-tema {{
            margin-bottom: 32px;
        }}
        .bloco-cabecalho {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 2px solid {COR_PRIMARIA};
            padding-bottom: 8px;
            margin-bottom: 18px;
        }}
        .bloco-cabecalho h2 {{
            margin: 0;
            font-size: 18px;
            color: {COR_VERDE_ESCURO};
        }}
        .qtd-badge {{
            font-size: 12px;
            font-weight: 700;
            background-color: {COR_DESTAQUE_AMARELO};
            color: {COR_VERDE_ESCURO};
            padding: 3px 10px;
            border-radius: 999px;
        }}
        .card {{
            background-color: {COR_BRANCO};
            border: 1px solid {COR_BORDA};
            border-left: 5px solid {COR_PRIMARIA};
            border-radius: 8px;
            padding: 20px 24px;
            margin-bottom: 18px;
        }}
        .manchete {{
            margin: 0 0 8px 0;
            font-size: 17px;
            font-weight: 700;
            line-height: 1.42;
        }}
        .manchete a {{
            color: {COR_VERDE_ESCURO};
            text-decoration: none;
        }}
        .indice {{
            font-size: 12px;
            font-weight: 700;
            color: {COR_VERDE_ESCURO};
            background-color: {COR_DESTAQUE_AMARELO};
            padding: 2px 7px;
            border-radius: 4px;
            margin-right: 8px;
            vertical-align: middle;
        }}
        .meta-linha {{
            font-size: 12.5px;
            color: {COR_CINZA_TEXTO};
            margin-bottom: 12px;
            line-height: 1.4;
        }}
        .veiculo {{
            font-weight: 700;
            color: {COR_PRIMARIA};
        }}
        .separador {{
            color: {COR_OLIVA};
            margin: 0 6px;
        }}
        .resumo {{
            margin: 0 0 14px 0;
            font-size: 14px;
            line-height: 1.68;
            color: {COR_CINZA_TEXTO};
        }}
        .card-rodape {{
            padding-top: 10px;
            border-top: 1px solid {COR_BORDA};
        }}
        .link-materia {{
            font-size: 13px;
            font-weight: 700;
            color: {COR_PRIMARIA};
            text-decoration: none;
        }}
        .vazio {{
            background-color: {COR_BRANCO};
            border: 1px solid {COR_BORDA};
            border-radius: 8px;
            padding: 28px;
            text-align: center;
            color: {COR_CINZA_TEXTO};
        }}
        .rodape-pagina {{
            margin-top: 28px;
            padding-top: 14px;
            border-top: 1px solid {COR_BORDA};
            text-align: center;
            font-size: 12px;
            color: {COR_CINZA_TEXTO};
        }}
        @media (max-width: 900px) {{
            .layout-geral {{
                flex-direction: column;
            }}
            .sidebar {{
                width: 100%;
                box-sizing: border-box;
            }}
        }}
    </style>
</head>
<body>
    <div class="layout-geral">
        <aside class="sidebar">
            <h2 class="sidebar-titulo">Histórico de Edições</h2>
            {menu_lateral}
        </aside>

        <div class="conteudo-principal">
            <header class="cabecalho">
                <div class="barra-logo">{tag_logo}</div>
                <h1>Clipping Executivo — Meios de Pagamento e Setor</h1>
                <p class="subtitulo">Gerado em {escape(data_geracao)} &nbsp;•&nbsp; {len(noticias)} matéria(s) nesta edição</p>
            </header>

            {aviso_edicao}

            <main>{conteudo_principal}</main>

            <footer class="rodape-pagina">Monitoramento automatizado de imprensa • Abecs</footer>
        </div>
    </div>
</body>
</html>
"""


def _montar_html_pdf(noticias: list[dict], data_geracao: str) -> str:
    tag_logo = _obter_tag_logo(altura_px=38)
    grupos = _agrupar_por_bloco(noticias)

    secoes_pdf = []
    contador_global = 0

    for nome_bloco, itens_bloco in grupos:
        blocos_itens = []
        for item in itens_bloco:
            contador_global += 1
            manchete = escape(item.get("manchete", ""))
            veiculo = escape(item.get("veiculo", ""))
            data = escape(item.get("data", ""))
            resumo = escape(item.get("resumo", ""))
            link = escape(item.get("link", "#"), quote=True)

            blocos_itens.append(f"""
            <table class="card-table" cellspacing="0" cellpadding="0">
                <tr>
                    <td class="card-barra"></td>
                    <td class="card-corpo">
                        <div class="manchete-txt">
                            <span class="tag-num">#{contador_global:02d}</span>
                            <a href="{link}" class="link-titulo">{manchete}</a>
                        </div>
                        <div class="meta-linha">
                            <span class="veiculo-txt">{veiculo}</span>
                            <span class="sep-txt"> | </span>
                            <span class="data-txt">{data}</span>
                        </div>
                        <div class="resumo-txt">{resumo}</div>
                        <div class="rodape-card">
                            <a href="{link}" class="link-url">{link}</a>
                        </div>
                    </td>
                </tr>
            </table>
            <div class="espacador-card"></div>
            """)

        secoes_pdf.append(f"""
        <div class="titulo-bloco-pdf">{escape(nome_bloco)} ({len(itens_bloco)})</div>
        {''.join(blocos_itens)}
        """)

    conteudo_pdf = (
        "\n".join(secoes_pdf)
        if secoes_pdf
        else '<div class="vazio-pdf">Nenhuma matéria relevante identificada nesta edição do clipping.</div>'
    )

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <style>
        @page {{
            size: A4;
            margin: 16mm 15mm 16mm 15mm;
        }}
        
        @font-face {
            font-family: "AbecsArial";
            src: url("file:///C:/Windows/Fonts/arial.ttf");
            font-weight: normal;
            font-style: normal;
        }
        @font-face {
            font-family: "AbecsArial";
            src: url("file:///C:/Windows/Fonts/arialbd.ttf");
            font-weight: bold;
            font-style: normal;
        }
        body {
            font-family: "AbecsArial", Arial, sans-serif;
            ...
        }
        
        body {{
            font-family: Helvetica, Arial, sans-serif;
            background-color: {COR_FUNDO_PDF};
            color: {COR_CINZA_TEXTO};
            font-size: 10.5pt;
            line-height: 15pt;
            margin: 0;
            padding: 0;
        }}
        .header-table {{
            width: 100%;
            background-color: {COR_BRANCO};
            border-top: 4pt solid {COR_PRIMARIA};
            border-bottom: 1.5pt solid {COR_DESTAQUE_AMARELO};
            margin-bottom: 14pt;
        }}
        .header-celula {{
            padding: 14pt 16pt;
        }}
        .logo-linha {{
            margin-bottom: 8pt;
        }}
        .titulo-principal {{
            font-size: 15.5pt;
            font-weight: bold;
            color: {COR_VERDE_ESCURO};
            line-height: 20pt;
            margin-bottom: 4pt;
        }}
        .subtitulo-pdf {{
            font-size: 9.5pt;
            color: {COR_CINZA_TEXTO};
            line-height: 13pt;
        }}
        .titulo-bloco-pdf {{
            font-size: 12.5pt;
            font-weight: bold;
            color: {COR_VERDE_ESCURO};
            border-bottom: 1.5pt solid {COR_PRIMARIA};
            padding-bottom: 4pt;
            margin-top: 10pt;
            margin-bottom: 10pt;
        }}
        .card-table {{
            width: 100%;
            background-color: {COR_BRANCO};
            border: 0.5pt solid {COR_BORDA};
        }}
        .card-barra {{
            width: 5pt;
            background-color: {COR_PRIMARIA};
        }}
        .card-corpo {{
            padding: 12pt 14pt;
        }}
        .manchete-txt {{
            margin-bottom: 5pt;
            line-height: 16pt;
        }}
        .tag-num {{
            background-color: {COR_DESTAQUE_AMARELO};
            color: {COR_VERDE_ESCURO};
            font-weight: bold;
            font-size: 8.5pt;
            padding: 1.5pt 5pt;
            margin-right: 5pt;
        }}
        .link-titulo {{
            font-size: 12pt;
            font-weight: bold;
            color: {COR_VERDE_ESCURO};
            text-decoration: none;
            line-height: 16pt;
        }}
        .meta-linha {{
            font-size: 8.5pt;
            line-height: 12pt;
            margin-bottom: 7pt;
        }}
        .veiculo-txt {{
            color: {COR_PRIMARIA};
            font-weight: bold;
        }}
        .sep-txt {{
            color: {COR_OLIVA};
        }}
        .data-txt {{
            color: {COR_CINZA_TEXTO};
        }}
        .resumo-txt {{
            font-size: 10pt;
            color: {COR_CINZA_TEXTO};
            line-height: 15.5pt;
            margin-bottom: 8pt;
        }}
        .rodape-card {{
            border-top: 0.5pt solid {COR_BORDA};
            padding-top: 6pt;
            line-height: 12pt;
        }}
        .link-url {{
            font-size: 8pt;
            color: {COR_PRIMARIA};
            text-decoration: none;
        }}
        .espacador-card {{
            height: 12pt;
            line-height: 12pt;
        }}
        .vazio-pdf {{
            background-color: {COR_BRANCO};
            padding: 18pt;
            text-align: center;
            color: {COR_CINZA_TEXTO};
        }}
        .rodape-pdf {{
            margin-top: 14pt;
            padding-top: 8pt;
            border-top: 0.5pt solid {COR_BORDA};
            text-align: center;
            font-size: 8.5pt;
            color: {COR_CINZA_TEXTO};
        }}
    </style>
</head>
<body>
    <table class="header-table" cellspacing="0" cellpadding="0">
        <tr>
            <td class="header-celula">
                <div class="logo-linha">{tag_logo}</div>
                <div class="titulo-principal">Clipping Executivo — Meios de Pagamento e Setor</div>
                <div class="subtitulo-pdf">Gerado em {escape(data_geracao)} &nbsp;|&nbsp; {len(noticias)} matéria(s) nesta edição</div>
            </td>
        </tr>
    </table>

    {conteudo_pdf}

    <div class="rodape-pdf">
        Monitoramento automatizado de imprensa • Abecs
    </div>
</body>
</html>
"""


def gerar_todos_relatorios(noticias: list[dict]) -> dict[str, str]:
    """Atualiza histórico (ano/mês/dia + anti-duplicidade) e gera Excel, HTMLs e PDF."""
    pasta = _garantir_pasta_saida()
    agora = datetime.now()
    carimbo = agora.strftime("%Y-%m-%d_%H-%M")
    data_legivel = agora.strftime("%d/%m/%Y às %H:%M")

    nome_html_edicao = f"clipping_{carimbo}.html"
    caminho_excel = os.path.join(pasta, f"clipping_{carimbo}.xlsx")
    caminho_html_edicao = os.path.join(pasta, nome_html_edicao)
    caminho_html_unico = os.path.join(pasta, "index.html")
    caminho_pdf = os.path.join(pasta, f"clipping_{carimbo}.pdf")

    historico = carregar_historico()
    historico = registrar_edicao(historico, noticias, caminho_html_edicao, agora)
    salvar_historico(historico)

    arvore = construir_arvore_historico(historico.get("edicoes", []))

    gerar_excel(noticias, caminho_excel)

    html_edicao = _montar_html_moderno(
        noticias, data_legivel, arvore, arquivo_atual=nome_html_edicao, eh_home=False
    )
    with open(caminho_html_edicao, "w", encoding="utf-8") as f:
        f.write(html_edicao)

    html_home = _montar_html_moderno(
        noticias, data_legivel, arvore, arquivo_atual="index.html", eh_home=True
    )
    with open(caminho_html_unico, "w", encoding="utf-8") as f:
        f.write(html_home)

    html_pdf = _montar_html_pdf(noticias, data_legivel)
    with open(caminho_pdf, "wb") as f_pdf:
        status = pisa.CreatePDF(html_pdf, dest=f_pdf, encoding="utf-8")
    if status.err:
        raise RuntimeError(f"Erro ao gerar PDF (código {status.err}).")

    return {
        "excel": caminho_excel,
        "html_edicao": caminho_html_edicao,
        "html_unico": caminho_html_unico,
        "pdf": caminho_pdf,
    }