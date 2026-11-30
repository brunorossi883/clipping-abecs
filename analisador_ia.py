import json
import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types
from config import (
    BLOCOS_TEMATICOS,
    CRITERIOS_CLIPPING,
    CRITERIOS_TEMATICOS,
    MODELOS_GEMINI,
    PALAVRAS_CHAVE,
)

load_dotenv()

PROMPT_SISTEMA = (
    "Você é um editor sênior de clipping corporativo. "
    "Você receberá uma lista de notícias coletadas. Avalie cada uma delas, "
    "classifique em um dos blocos temáticos permitidos e retorne exclusivamente "
    "um objeto JSON válido contendo apenas as notícias relevantes, sem markdown ou texto extra."
)


def _obter_cliente_gemini() -> genai.Client:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip().strip('"').strip("'")
    if not api_key or api_key == "cole-sua-chave-aqui":
        raise ValueError("GEMINI_API_KEY não configurada corretamente no arquivo .env.")
    return genai.Client(api_key=api_key)


def _limpar_json(texto: str) -> dict:
    texto_limpo = texto.strip()
    if texto_limpo.startswith("```"):
        linhas = texto_limpo.splitlines()
        linhas = [linha for linha in linhas if not linha.strip().startswith("```")]
        texto_limpo = "\n".join(linhas).strip()
    return json.loads(texto_limpo)


def _normalizar_tema(tema_bruto: str | None, item: dict) -> str:
    """Garante que o tema retornado pertença exatamente a BLOCOS_TEMATICOS."""
    mapa_exato = {bloco.lower(): bloco for bloco in BLOCOS_TEMATICOS}
    if tema_bruto:
        chave = tema_bruto.strip().lower()
        if chave in mapa_exato:
            return mapa_exato[chave]
        for bloco_lower, bloco_oficial in mapa_exato.items():
            if bloco_lower in chave:
                return bloco_oficial

    texto_base = f"{item.get('manchete', '')} {item.get('resumo', '')}".lower()
    if "abecs" in texto_base:
        return "Abecs"
    if any(p in texto_base for p in ("golpe", "fraude", "cibernét", "engenharia social", "phishing", "vazamento")):
        return "Segurança"
    if any(p in texto_base for p in ("dívida", "endividamento", "inadimplência", "educação financeira")):
        return "Educação financeira"
    if any(p in texto_base for p in ("varejo", "e-commerce", "comércio eletrônico", "vendas no varejo")):
        return "Varejo"
    if any(p in texto_base for p in ("pix", "cartão", "banco central", "open finance", "adquirente", "pagamento")):
        return "Meios de pagamento"
    return "Cenário econômico"


def _chamar_modelo_com_retry(
    client: genai.Client,
    modelo: str,
    prompt_usuario: str,
    max_tentativas: int = 3,
) -> dict:
    for tentativa in range(1, max_tentativas + 1):
        try:
            resposta = client.models.generate_content(
                model=modelo,
                contents=prompt_usuario,
                config=types.GenerateContentConfig(
                    system_instruction=PROMPT_SISTEMA,
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )
            return _limpar_json(resposta.text or "{}")
        except Exception as erro:
            mensagem = str(erro)
            erro_temporario = any(
                trecho in mensagem for trecho in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")
            )
            if erro_temporario and tentativa < max_tentativas:
                espera = 4 * tentativa
                print(f"      [RETRY] {modelo} (tentativa {tentativa}/{max_tentativas}) em {espera}s...")
                time.sleep(espera)
                continue
            raise


def _processar_bloco(cliente: genai.Client, bloco: list[dict], numero_bloco: int, total_blocos: int) -> list[dict]:
    lista_entrada_json = json.dumps(bloco, ensure_ascii=False, indent=2)
    blocos_json = json.dumps(BLOCOS_TEMATICOS, ensure_ascii=False)

    prompt_usuario = f"""
Palavras-chave / Temas monitorados: {PALAVRAS_CHAVE}
Critérios de relevância: {CRITERIOS_CLIPPING}

Blocos temáticos permitidos (use exatamente um destes valores no campo "tema"):
{blocos_json}

Regras de classificação temática:
{CRITERIOS_TEMATICOS}

Analise a lista de notícias abaixo e selecione APENAS as que forem relevantes:
{lista_entrada_json}

Responda estritamente neste formato JSON:
{{
  "noticias_aprovadas": [
    {{
      "tema": "um dos blocos temáticos permitidos",
      "manchete": "string",
      "veiculo": "string",
      "data": "string",
      "resumo": "resumo objetivo de até 2 frases em português",
      "link": "string"
    }}
  ]
}}
"""

    dados: dict | None = None
    ultimo_erro: Exception | None = None

    for modelo in MODELOS_GEMINI:
        try:
            print(f"   Bloco {numero_bloco}/{total_blocos} ({len(bloco)} notícias) -> modelo '{modelo}'...")
            dados = _chamar_modelo_com_retry(cliente, modelo, prompt_usuario)
            break
        except Exception as erro:
            ultimo_erro = erro
            print(f"   [FALLBACK] Bloco {numero_bloco} falhou com '{modelo}': {erro}")

    if dados is None:
        print(f"   [AVISO] Bloco {numero_bloco} não pôde ser processado. Último erro: {ultimo_erro}")
        return []

    aprovadas = dados.get("noticias_aprovadas", [])
    if not isinstance(aprovadas, list):
        return []

    resultado_normalizado = []
    for item in aprovadas:
        manchete = (item.get("manchete") or "").strip()
        link = (item.get("link") or "").strip()
        if not manchete or not link:
            continue

        item_dict = {
            "tema": "",
            "manchete": manchete,
            "veiculo": (item.get("veiculo") or "").strip(),
            "data": (item.get("data") or "").strip(),
            "resumo": (item.get("resumo") or "").strip(),
            "link": link,
        }
        item_dict["tema"] = _normalizar_tema(item.get("tema"), item_dict)
        resultado_normalizado.append(item_dict)

    return resultado_normalizado


def filtrar_e_estruturar_noticias(noticias: list[dict], tamanho_bloco: int = 5) -> list[dict]:
    """Divide as notícias em blocos menores e consolida as aprovadas pela IA com tema."""
    if not noticias:
        return []

    cliente = _obter_cliente_gemini()
    aprovadas_totais: list[dict] = []

    blocos = [noticias[i : i + tamanho_bloco] for i in range(0, len(noticias), tamanho_bloco)]
    total_blocos = len(blocos)

    for indice, bloco in enumerate(blocos, start=1):
        resultado_bloco = _processar_bloco(cliente, bloco, indice, total_blocos)
        aprovadas_totais.extend(resultado_bloco)
        if indice < total_blocos:
            time.sleep(2)

    return _deduplicar_aprovadas_mesmo_veiculo(aprovadas_totais)

import re
import unicodedata


def _tokens_manchete(texto: str) -> set[str]:
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    palavras = re.findall(r"[a-z0-9]{4,}", sem_acento.lower())
    # Padroniza siglas comuns para detectar variação "BC" vs "Banco Central"
    normalizadas = set()
    for p in palavras:
        if p in ("banco", "central"):
            normalizadas.add("bancocentral")
        else:
            normalizadas.add(p)
    return normalizadas


def _deduplicar_aprovadas_mesmo_veiculo(noticias: list[dict], limiar: float = 0.75) -> list[dict]:
    """Remove matérias quase idênticas do mesmo veículo dentro da mesma rodada."""
    filtradas: list[dict] = []
    por_veiculo: dict[str, list[set[str]]] = {}

    for item in noticias:
        veiculo_chave = (item.get("veiculo") or "").strip().lower()
        tokens_atual = _tokens_manchete(item.get("manchete", ""))

        ja_existe = False
        for tokens_existentes in por_veiculo.get(veiculo_chave, []):
            if not tokens_atual or not tokens_existentes:
                continue
            intersecao = len(tokens_atual & tokens_existentes)
            menor_tamanho = min(len(tokens_atual), len(tokens_existentes))
            if menor_tamanho > 0 and (intersecao / menor_tamanho) >= limiar:
                ja_existe = True
                break

        if not ja_existe:
            por_veiculo.setdefault(veiculo_chave, []).append(tokens_atual)
            filtradas.append(item)

    return filtradas