"""
Limpeza do texto antes de virar números para o modelo.

Estas funções fazem parte do pipeline salvo. Por isso precisam ficar num módulo
importável (e não dentro do notebook): o joblib guarda só o nome da função e a
importa de novo quando o modelo é carregado pela API.
"""

import re

# Endereços de sites (http://..., https://..., www....)
URL = re.compile(r"https?://\S+|www\.\S+")

# Números, inclusive com ponto ou vírgula (2018, 1.500, 3,7)
NUMERO = re.compile(r"\d+(?:[.,]\d+)*")

# Espaços repetidos, quebras de linha e tabulações
ESPACOS = re.compile(r"\s+")


def limpar_texto(texto):
    """
    Deixa o texto em minúsculas, tira links e números e junta espaços repetidos.

    Por que tirar números? As falsas e as verdadeiras do corpus são de anos
    diferentes. Sem os números, o modelo não consegue usar "2016" ou "2018"
    como atalho para adivinhar a classe.
    """
    texto = texto.lower()
    texto = URL.sub(" ", texto)
    texto = NUMERO.sub(" ", texto)
    texto = ESPACOS.sub(" ", texto)
    return texto.strip()


def limpar_textos(textos):
    """Aplica limpar_texto a uma lista de textos (formato que o pipeline usa)."""
    return [limpar_texto(texto) for texto in textos]
