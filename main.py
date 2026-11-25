from analisador_ia import filtrar_e_estruturar_noticias
from coletor import coletar_noticias_rss
from gerador_relatorios import gerar_todos_relatorios


def main():
    print("1. Coletando notícias nas fontes...")
    coletadas = coletar_noticias_rss()
    from historico import carregar_historico, filtrar_nao_duplicadas
    print(f"   Matérias pré-filtradas por palavra-chave: {len(coletadas)}")

    historico = carregar_historico()
    coletadas = filtrar_nao_duplicadas(coletadas, historico)
    print(f"   Matérias inéditas (por veículo/matéria): {len(coletadas)}")

    print("2. Analisando relevância e gerando resumos com Gemini...")
    aprovadas = filtrar_e_estruturar_noticias(coletadas, tamanho_bloco=5)
    for indice, item in enumerate(aprovadas, start=1):
        print(f"   {indice}. [{item.get('tema')}] {item.get('manchete')} ({item.get('veiculo')})")

    print("3. Gerando relatórios (Excel, HTML e PDF)...")
    arquivos = gerar_todos_relatorios(aprovadas)
    for tipo, caminho in arquivos.items():
        print(f"   - {tipo.upper()}: {caminho}")


if __name__ == "__main__":
    main()