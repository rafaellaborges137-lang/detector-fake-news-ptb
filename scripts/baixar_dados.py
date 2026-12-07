"""
Baixa o Fake.br Corpus do GitHub e extrai os textos para a pasta dados/.

Como usar (na raiz do projeto):
    python scripts/baixar_dados.py

Resultado esperado:
    dados/Fake.br-Corpus/full_texts/...
    dados/Fake.br-Corpus/size_normalized_texts/...
    dados/Fake.br-Corpus/preprocessed/...

A pasta dados/ está no .gitignore, então os textos nunca vão para o repositório.
"""

import io
import shutil
import urllib.request
import zipfile
from pathlib import Path

# Endereço do zip do repositório oficial (ramo master)
URL_CORPUS = "https://codeload.github.com/roneysco/Fake.br-Corpus/zip/refs/heads/master"

# Pastas de destino, sempre relativas à raiz do projeto
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
PASTA_DADOS = RAIZ_PROJETO / "dados"
PASTA_CORPUS = PASTA_DADOS / "Fake.br-Corpus"

# Nome da pasta que vem dentro do zip do GitHub
PREFIXO_NO_ZIP = "Fake.br-Corpus-master/"

# Pastas usadas pelo projeto e quantos arquivos cada uma tem no corpus original
# (3.600 notícias falsas e 3.600 verdadeiras)
PASTAS_CONFERIDAS = [
    "full_texts/fake",
    "full_texts/true",
    "full_texts/fake-meta-information",
    "full_texts/true-meta-information",
    "size_normalized_texts/fake",
    "size_normalized_texts/true",
]
ARQUIVOS_POR_PASTA = 3600


def baixar_zip(url):
    """Baixa o arquivo zip e devolve os bytes em memória."""
    print(f"Baixando o corpus de {url} ...")
    with urllib.request.urlopen(url, timeout=120) as resposta:
        conteudo = resposta.read()
    print(f"Download concluído: {len(conteudo) / 1_000_000:.1f} MB")
    return conteudo


def extrair_zip(conteudo, destino):
    """Extrai o zip na pasta de destino, sem a pasta 'Fake.br-Corpus-master' do topo."""
    with zipfile.ZipFile(io.BytesIO(conteudo)) as arquivo_zip:
        for item in arquivo_zip.infolist():
            # Ignora pastas e qualquer coisa fora do prefixo esperado
            if item.is_dir() or not item.filename.startswith(PREFIXO_NO_ZIP):
                continue

            caminho_relativo = item.filename[len(PREFIXO_NO_ZIP):]
            caminho_final = (destino / caminho_relativo).resolve()

            # Proteção simples: não deixa nenhum arquivo sair da pasta de destino
            if destino.resolve() not in caminho_final.parents:
                print(f"Ignorando caminho suspeito: {item.filename}")
                continue

            caminho_final.parent.mkdir(parents=True, exist_ok=True)
            with arquivo_zip.open(item) as origem, open(caminho_final, "wb") as saida:
                shutil.copyfileobj(origem, saida)


def contar_txt(pasta):
    """Conta quantos arquivos .txt existem numa pasta."""
    return len(list(pasta.glob("*.txt")))


def corpus_completo():
    """Diz se todas as pastas usadas pelo projeto têm os 3.600 arquivos esperados."""
    return all(contar_txt(PASTA_CORPUS / pasta) == ARQUIVOS_POR_PASTA for pasta in PASTAS_CONFERIDAS)


def main():
    if corpus_completo():
        print(f"O corpus já existe em {PASTA_CORPUS}. Apague a pasta se quiser baixar de novo.")
    elif PASTA_CORPUS.exists():
        # Pasta pela metade (download ou extração interrompidos): não usa e não apaga sozinho
        raise SystemExit(
            f"A pasta {PASTA_CORPUS} está incompleta. Apague essa pasta e rode o script de novo."
        )
    else:
        conteudo = baixar_zip(URL_CORPUS)
        PASTA_CORPUS.mkdir(parents=True, exist_ok=True)
        extrair_zip(conteudo, PASTA_CORPUS)
        print(f"Corpus extraído em {PASTA_CORPUS}")

    # Conferência: cada pasta deve ter 3.600 arquivos (uma notícia por arquivo)
    for pasta in PASTAS_CONFERIDAS:
        print(f"{pasta}: {contar_txt(PASTA_CORPUS / pasta)} arquivos")
    if not corpus_completo():
        raise SystemExit("O corpus ficou incompleto. Apague a pasta dados/Fake.br-Corpus e rode o script de novo.")


if __name__ == "__main__":
    main()
