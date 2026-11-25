import re
import requests
from bs4 import BeautifulSoup
from config import FONTES_RSS, HEADERS, PALAVRAS_CHAVE


def _contem_palavra_chave(texto: str, palavras: list[str]) -> bool:
    for palavra in palavras:
        termo = palavra.strip()
        if not termo:
            continue
        padrao = r"\b" + re.escape(termo.lower()) + r"\b"
        if re.search(padrao, texto.lower()):
            return True
    return False


def _extrair_veiculo_e_manchete(item, titulo_bruto: str, veiculo_padrao: str) -> tuple[str, str]:
    """Identifica o veículo real (especialmente em feeds do Google News) e limpa a manchete."""
    tag_source = item.find("source")
    veiculo_source = tag_source.get_text(strip=True) if tag_source else ""

    manchete_limpa = titulo_bruto.strip()
    veiculo_final = veiculo_source or veiculo_padrao

    if "google news" in veiculo_padrao.lower() or veiculo_source:
        if " - " in manchete_limpa:
            partes = manchete_limpa.rsplit(" - ", 1)
            possivel_manchete = partes[0].strip()
            possivel_veiculo = partes[1].strip()
            if possivel_manchete and possivel_veiculo:
                manchete_limpa = possivel_manchete
                if not veiculo_source:
                    veiculo_final = possivel_veiculo

    return veiculo_final, manchete_limpa


def coletar_noticias_rss() -> list[dict]:
    noticias_encontradas = []
    urls_vistas = set()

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
                conteudo_busca = f"{manchete} {descricao}"

                if _contem_palavra_chave(conteudo_busca, PALAVRAS_CHAVE):
                    urls_vistas.add(link)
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