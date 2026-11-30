import re
import unicodedata
import requests
from bs4 import BeautifulSoup
from config import FONTES_RSS, HEADERS, PALAVRAS_CHAVE

MAPA_VEICULOS = {
    "folha.uol.com.br": "Folha de S.Paulo",
    "estadao.com.br": "Estadão",
    "valor.globo.com": "Valor Econômico",
    "oglobo.globo.com": "O GLOBO",
    "g1.globo.com": "G1",
    "uol.com.br": "UOL",
    "cnnbrasil.com.br": "CNN Brasil",
    "correiobraziliense.com.br": "Correio Braziliense",
    "terra.com.br": "Terra",
    "exame.com": "Exame",
    "infomoney.com.br": "InfoMoney",
}

VEICULOS_BLOQUEADOS = ("google play", "app store")

def _normalizar_texto(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    limpo = re.sub(r"[^a-z0-9\s]", " ", sem_acento.lower())
    return re.sub(r"\s+", " ", limpo).strip()


def _contem_palavra_chave(texto: str, palavras: list[str]) -> bool:
    for palavra in palavras:
        termo = palavra.strip()
        if not termo:
            continue
        padrao = r"\b" + re.escape(termo.lower()) + r"\b"
        if re.search(padrao, texto.lower()):
            return True
    return False


def _normalizar_nome_veiculo(veiculo: str) -> str:
    limpo = (veiculo or "").strip()
    lower = limpo.lower()
    for dominio, nome_oficial in MAPA_VEICULOS.items():
        if dominio in lower:
            return nome_oficial
    return limpo


def _limpar_sufixos_manchete(manchete: str) -> str:
    """Remove datas e editorias no fim da manchete (ex: ' - 19/11/2026 - Finanças')."""
    texto = (manchete or "").strip()
    # Remove padrões como " - 19/11/2026 - Finanças" ou " - 26/11/2026"
    texto = re.sub(r"\s+[-–—]\s+\d{2}/\d{2}/\d{4}(?:\s+[-–—]\s+[^-–—]+)?$", "", texto)
    # Remove separadores duplicados residuais no fim
    texto = re.sub(r"\s+[-–—]\s*$", "", texto)
    return texto.strip()


def _extrair_veiculo_e_manchete(item, titulo_bruto: str, veiculo_padrao: str) -> tuple[str, str]:
    """Identifica o veículo real, normaliza o nome e limpa datas/seções da manchete."""
    tag_source = item.find("source")
    veiculo_source = tag_source.get_text(strip=True) if tag_source else ""

    manchete_limpa = titulo_bruto.strip()
    veiculo_final = veiculo_source or veiculo_padrao

    if "google news" in veiculo_padrao.lower() or "portais" in veiculo_padrao.lower() or veiculo_source:
        if " - " in manchete_limpa:
            partes = manchete_limpa.rsplit(" - ", 1)
            possivel_manchete = partes[0].strip()
            possivel_veiculo = partes[1].strip()
            if possivel_manchete and possivel_veiculo:
                manchete_limpa = possivel_manchete
                if not veiculo_source:
                    veiculo_final = possivel_veiculo

    manchete_limpa = _limpar_sufixos_manchete(manchete_limpa)
    veiculo_final = _normalizar_nome_veiculo(veiculo_final)
    return veiculo_final, manchete_limpa


def coletar_noticias_rss() -> list[dict]:
    noticias_encontradas = []
    urls_vistas = set()
    chaves_vistas_execucao = set()

    for fonte in FONTES_RSS:
        veiculo_padrao = fonte["veiculo"]
        url = fonte["url"]

        try:
            resposta = requests.get(url, headers=HEADERS, timeout=15)
            resposta.raise_for_status()

            soup = BeautifulSoup(resposta.content, "xml")
            itens = soup.find_all("item")

            for item in itens:
                titulo_bruto = item.title.get_text(strip=True) if item.title else ""
                link = item.link.get_text(strip=True) if item.link else ""
                data = item.pubDate.get_text(strip=True) if item.pubDate else "Data não informada"
                descricao = item.description.get_text(" ", strip=True) if item.description else ""

                if not link or link in urls_vistas:
                    continue

                veiculo, manchete = _extrair_veiculo_e_manchete(item, titulo_bruto, veiculo_padrao)
                chave_execucao = f"{_normalizar_texto(veiculo)}||{_normalizar_texto(manchete)}"

                if any(bloqueado in veiculo.lower() or bloqueado in link.lower() for bloqueado in VEICULOS_BLOQUEADOS):
                    continue

                if chave_execucao in chaves_vistas_execucao:
                    continue

                conteudo_busca = f"{manchete} {descricao}"

                if _contem_palavra_chave(conteudo_busca, PALAVRAS_CHAVE):
                    urls_vistas.add(link)
                    chaves_vistas_execucao.add(chave_execucao)
                    noticias_encontradas.append({
                        "manchete": manchete,
                        "veiculo": veiculo,
                        "data": data,
                        "link": link,
                    })

        except requests.RequestException as erro:
            print(f"[AVISO] Falha ao acessar {veiculo_padrao} ({url}): {erro}")
        except Exception as erro:
            print(f"[ERRO] Falha ao processar feed de {veiculo_padrao}: {erro}")

    return noticias_encontradas