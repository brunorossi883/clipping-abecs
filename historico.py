from datetime import datetime
import json
import os
import re
import unicodedata

PASTA_DADOS = "data"
ARQUIVO_HISTORICO = os.path.join(PASTA_DADOS, "historico_clipping.json")

NOMES_MESES = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}


def _normalizar_texto(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    limpo = re.sub(r"[^a-z0-9\s]", " ", sem_acento.lower())
    return re.sub(r"\s+", " ", limpo).strip()


def _chave_materia_veiculo(item: dict) -> str:
    """Identifica a matéria no veículo específico, permitindo o mesmo assunto/título em outro veículo."""
    veiculo = _normalizar_texto(item.get("veiculo", ""))
    manchete = _normalizar_texto(item.get("manchete", ""))
    if veiculo and manchete:
        return f"{veiculo}||{manchete}"
    return (item.get("link") or "").strip().lower()


def carregar_historico() -> dict:
    os.makedirs(PASTA_DADOS, exist_ok=True)
    if not os.path.exists(ARQUIVO_HISTORICO):
        return {"chaves_capturadas": [], "urls_vistas": [], "edicoes": []}
    with open(ARQUIVO_HISTORICO, "r", encoding="utf-8") as f:
        dados = json.load(f)
    dados.setdefault("chaves_capturadas", [])
    dados.setdefault("urls_vistas", [])
    dados.setdefault("edicoes", [])
    return dados


def salvar_historico(historico: dict) -> None:
    os.makedirs(PASTA_DADOS, exist_ok=True)
    with open(ARQUIVO_HISTORICO, "w", encoding="utf-8") as f:
        json.dump(historico, f, ensure_ascii=False, indent=2)


def filtrar_nao_duplicadas(noticias: list[dict], historico: dict) -> list[dict]:
    """Descarta apenas a mesma matéria no mesmo veículo (ou mesma URL), mantendo outros veículos."""
    chaves_vistas = set(historico.get("chaves_capturadas", []))
    urls_vistas = set(historico.get("urls_vistas", []))
    novas = []

    for item in noticias:
        chave = _chave_materia_veiculo(item)
        url = (item.get("link") or "").strip().lower()

        if chave and chave in chaves_vistas:
            continue
        if url and url in urls_vistas:
            continue

        novas.append(item)
    return novas


def registrar_edicao(
    historico: dict,
    noticias_aprovadas: list[dict],
    arquivo_html_edicao: str,
    data_hora_geracao: datetime,
) -> dict:
    chaves_vistas = set(historico.get("chaves_capturadas", []))
    urls_vistas = set(historico.get("urls_vistas", []))

    for item in noticias_aprovadas:
        chave = _chave_materia_veiculo(item)
        url = (item.get("link") or "").strip().lower()
        if chave:
            chaves_vistas.add(chave)
        if url:
            urls_vistas.add(url)

    ano = data_hora_geracao.strftime("%Y")
    mes_num = data_hora_geracao.month
    mes_nome = NOMES_MESES.get(mes_num, data_hora_geracao.strftime("%m"))
    data_iso = data_hora_geracao.strftime("%Y-%m-%d")
    data_br = data_hora_geracao.strftime("%d/%m/%Y")
    hora_br = data_hora_geracao.strftime("%H:%M")

    edicoes = historico.get("edicoes", [])
    edicoes.insert(0, {
        "id": data_hora_geracao.strftime("%Y%m%d_%H%M"),
        "ano": ano,
        "mes_num": f"{mes_num:02d}",
        "mes_nome": mes_nome,
        "data_iso": data_iso,
        "data_br": data_br,
        "hora_br": hora_br,
        "gerado_em": f"{data_br} às {hora_br}",
        "total_materias": len(noticias_aprovadas),
        "arquivo_html": os.path.basename(arquivo_html_edicao),
    })

    historico["chaves_capturadas"] = list(chaves_vistas)
    historico["urls_vistas"] = list(urls_vistas)
    historico["edicoes"] = edicoes
    return historico


def construir_arvore_historico(edicoes: list[dict]) -> dict:
    """Organiza edições em estrutura Ano -> Mês -> Dia -> lista de relatórios."""
    arvore: dict = {}

    for ed in edicoes:
        ano = ed.get("ano") or (ed.get("data_iso", "2026")[:4])
        mes_num = ed.get("mes_num") or (ed.get("data_iso", "2026-01")[5:7])
        mes_nome = ed.get("mes_nome") or mes_num
        chave_mes = f"{mes_num} - {mes_nome}"
        data_br = ed.get("data_br") or ed.get("data_iso", "")

        arvore.setdefault(ano, {})
        arvore[ano].setdefault(chave_mes, {})
        arvore[ano][chave_mes].setdefault(data_br, [])
        arvore[ano][chave_mes][data_br].append(ed)

    return arvore