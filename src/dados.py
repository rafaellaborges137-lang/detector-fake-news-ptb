"""
Funções para carregar o Fake.br Corpus e separar o corpo da notícia do título.

O corpus não traz o título num campo separado: ele vem colado no começo do texto,
por exemplo "Título da notícia. .  Primeira frase do corpo...". Por isso removemos o
cabeçalho (título e, se houver, subtítulo) de TODOS os textos, das duas classes, com
a mesma regra. Assim o tratamento é igual para falsas e verdadeiras, e o modelo não
aprende "começa com manchete".
"""

import re
from pathlib import Path

import pandas as pd

# Caminho padrão do corpus (criado pelo scripts/baixar_dados.py)
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
PASTA_CORPUS = RAIZ_PROJETO / "dados" / "Fake.br-Corpus"

# Nome da pasta no corpus -> rótulo usado neste projeto
CLASSES = {"fake": "falsa", "true": "verdadeira"}

# Tamanho mínimo do corpo da notícia, em palavras. Textos menores são descartados
# no treino (alguns textos do corpus são só um título) e recusados pela API.
MINIMO_PALAVRAS = 20

# Abreviações comuns: um ponto depois delas NÃO termina a frase (ex.: "Dr. Ray")
ABREVIACOES = {
    "dr", "dra", "sr", "sra", "srta", "prof", "profa", "gov", "dep", "sen",
    "min", "pres", "gen", "cel", "cap", "sto", "sta", "av", "jr", "mr", "mrs", "ms",
}

# Um fim de frase é: pontuação final (com possíveis aspas ou parênteses depois)
# seguida de espaço, OU uma linha em branco (título sem ponto final).
FIM_DE_FRASE = re.compile(r"[.!?…]+[\"”’')]*\s+|\n\s*\n")

# No corpus, o cabeçalho costuma terminar com dois pontos seguidos, com ou sem espaço
# entre eles, por exemplo: "Título. .  Corpo" ou "Título. Subtítulo.. Corpo".
# Reticências ("...") não contam. Só confiamos nesse separador quando ele aparece
# no começo do texto (até LIMITE_CABECALHO palavras).
SEPARADOR_CABECALHO = re.compile(r"(?<!\.)[.!?…][\"”’')]*\s*\.(?!\.)")
LIMITE_CABECALHO = 60


def ler_texto(caminho):
    """Lê um arquivo de texto do corpus (alguns começam com BOM, por isso utf-8-sig)."""
    return Path(caminho).read_text(encoding="utf-8-sig").replace("\r", "")


def ponto_de_abreviacao(texto, posicao):
    """Diz se o ponto que começa em `posicao` vem logo depois de uma abreviação ou inicial."""
    if texto[posicao] != ".":
        return False
    ultima_palavra = re.search(r"(\w+)$", texto[:posicao])
    if ultima_palavra is None:
        return False
    palavra = ultima_palavra.group(1)
    # "Dr." ou uma inicial maiúscula sozinha, como em "Jair M. Bolsonaro"
    return palavra.lower() in ABREVIACOES or (len(palavra) == 1 and palavra.isupper())


def limpar_inicio(texto):
    """Tira espaços e sobras de pontuação do começo do texto (ex.: ". .  Corpo")."""
    return re.sub(r"^[\s.!?…]+", "", texto)


def remover_primeira_frase(texto):
    """
    Remove a primeira frase do texto (onde normalmente está o título).
    Se não encontrar nenhum fim de frase, devolve o texto sem mudanças.
    """
    for fim in FIM_DE_FRASE.finditer(texto):
        if ponto_de_abreviacao(texto, fim.start()):
            continue  # falso fim de frase, procura o próximo
        return limpar_inicio(texto[fim.end():])
    return texto


def remover_titulo(texto):
    """
    Remove o cabeçalho da notícia, com a mesma regra para as duas classes:
    1. se houver o separador (". ." ou "..") nas primeiras LIMITE_CABECALHO palavras,
       corta tudo até ele (título e subtítulo);
    2. senão, corta a primeira frase.
    """
    separador = SEPARADOR_CABECALHO.search(texto)
    if separador and contar_palavras(texto[:separador.start()]) <= LIMITE_CABECALHO:
        return limpar_inicio(texto[separador.end():])
    return remover_primeira_frase(texto)


def contar_palavras(texto):
    """Conta as palavras de um texto, separando por espaços."""
    return len(texto.split())


def ler_metadados(caminho):
    """Lê as 4 primeiras linhas do arquivo de metadados: autor, link, categoria e data."""
    caminho = Path(caminho)
    if not caminho.exists():
        return {"link": None, "categoria": None, "ano": None}
    linhas = ler_texto(caminho).split("\n")
    # As datas aparecem em formatos diferentes ("2017-11-30" e "12/1/2018"),
    # então guardamos só o ano, que é o único pedaço sem ambiguidade.
    # Algumas datas do corpus têm erro (ex.: "14/12/0201"): nesses casos o ano fica vazio.
    ano = re.search(r"(19|20)\d{2}", linhas[3])
    return {
        "link": linhas[1].strip(),
        "categoria": linhas[2].strip(),
        "ano": int(ano.group()) if ano else None,
    }


def carregar_corpus(pasta_corpus=PASTA_CORPUS, versao="size_normalized_texts", tirar_cabecalho=True):
    """
    Carrega o corpus numa tabela (DataFrame) com uma linha por notícia.

    Colunas:
        id              número do arquivo (o mesmo número forma um par falsa/verdadeira)
        classe          "falsa" ou "verdadeira"
        alvo            1 para falsa, 0 para verdadeira (é o que o modelo prevê)
        texto_original  texto como está no corpus
        texto           corpo da notícia (sem o cabeçalho, se tirar_cabecalho=True)
        link, categoria, ano   vindos dos metadados
    """
    pasta_corpus = Path(pasta_corpus)
    registros = []

    for pasta_classe, rotulo in CLASSES.items():
        pasta_textos = pasta_corpus / versao / pasta_classe
        pasta_meta = pasta_corpus / "full_texts" / f"{pasta_classe}-meta-information"

        if not pasta_textos.exists():
            raise FileNotFoundError(
                f"Pasta não encontrada: {pasta_textos}. Rode antes: python scripts/baixar_dados.py"
            )

        # Ordena pelo número do arquivo (1, 2, 3... e não 1, 10, 100...)
        for arquivo in sorted(pasta_textos.glob("*.txt"), key=lambda p: int(p.stem)):
            metadados = ler_metadados(pasta_meta / f"{arquivo.stem}-meta.txt")
            registros.append({
                "id": int(arquivo.stem),
                "classe": rotulo,
                "alvo": 1 if rotulo == "falsa" else 0,
                "texto_original": ler_texto(arquivo),
                **metadados,
            })

    tabela = pd.DataFrame(registros)
    if tirar_cabecalho:
        tabela["texto"] = tabela["texto_original"].apply(remover_titulo)
    else:
        tabela["texto"] = tabela["texto_original"]
    return tabela
