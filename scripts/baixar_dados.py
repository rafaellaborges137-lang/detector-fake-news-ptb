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


def main():
    if PASTA_CORPUS.exists():
        print(f"O corpus já existe em {PASTA_CORPUS}. Apague a pasta se quiser baixar de novo.")
    else:
        conteudo = baixar_zip(URL_CORPUS)
        PASTA_CORPUS.mkdir(parents=True, exist_ok=True)
        extrair_zip(conteudo, PASTA_CORPUS)
        print(f"Corpus extraído em {PASTA_CORPUS}")

    # Conferência rápida: o corpus tem 3.600 notícias falsas e 3.600 verdadeiras
    for versao in ["full_texts", "size_normalized_texts"]:
        for classe in ["fake", "true"]:
            pasta = PASTA_CORPUS / versao / classe
            print(f"{versao}/{classe}: {contar_txt(pasta)} arquivos")


if __name__ == "__main__":
    main()
