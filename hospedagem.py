from datetime import datetime
import os
import subprocess
from dotenv import load_dotenv

load_dotenv()


def publicar_pagina_unica(caminho_html_unico: str) -> str:
    """Envia os HTMLs gerados em relatorios/ para o GitHub Pages e retorna a URL pública."""
    pasta_projeto = os.path.dirname(os.path.dirname(os.path.abspath(caminho_html_unico)))
    url_publica = (os.getenv("URL_PAGINA_CLIPPING") or "").strip()
    publicar_git = (os.getenv("PUBLICAR_VIA_GIT") or "false").strip().lower() == "true"

    if publicar_git:
        try:
            subprocess.run(
                ["git", "add", "relatorios/*.html"],
                cwd=pasta_projeto,
                check=True,
            )

            pasta_assets_relatorios = os.path.join(pasta_projeto, "relatorios", "assets")
            if os.path.isdir(pasta_assets_relatorios):
                subprocess.run(
                    ["git", "add", "relatorios/assets"],
                    cwd=pasta_projeto,
                    check=False,
                )

            status = subprocess.run(
                ["git", "diff", "--cached", "--quiet"],
                cwd=pasta_projeto,
            )

            if status.returncode != 0:
                carimbo = datetime.now().strftime("%d/%m/%Y %H:%M")
                subprocess.run(
                    ["git", "commit", "-m", f"Atualiza clipping ({carimbo})"],
                    cwd=pasta_projeto,
                    check=True,
                )
                subprocess.run(
                    ["git", "push", "origin", "main"],
                    cwd=pasta_projeto,
                    check=True,
                )
                print("   HTMLs enviados ao GitHub Pages com sucesso.")
            else:
                print("   Nenhuma alteração nova nos arquivos HTML para publicar.")

        except subprocess.CalledProcessError as erro:
            print(f"   [AVISO] Falha ao publicar no GitHub: {erro}")

    if url_publica:
        print(f"   URL pública do clipping: {url_publica}")
        return url_publica

    return os.path.abspath(caminho_html_unico)