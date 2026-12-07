"""
Peças usadas por vários arquivos de teste.

A maioria dos testes usa um modelo falso, que devolve a probabilidade escolhida pelo
próprio teste. Assim eles rodam sem o modelo treinado (que fica fora do git) e dá para
conferir cada regra (limiar, limites de 1% e 99%) com valores exatos.

Os testes que usam o modelo de verdade, ou os dados do Fake.br Corpus, são pulados
quando esses arquivos não existem no computador.
"""

import numpy as np
import pytest

from src.dados import PASTA_CORPUS
from src.predict import CAMINHO_INFO, CAMINHO_MODELO

# Informações que o modelo falso finge ter
LIMIAR_FALSO = 0.8
TREINADO_EM_FALSO = "2000-01-01"

# Texto de exemplo para os testes com o modelo real. Foi escrito para os testes:
# os testes só conferem o formato da resposta, não qual classe o modelo escolhe.
TEXTO_EXEMPLO = (
    "A prefeitura informou nesta segunda-feira que as obras de recuperação da avenida "
    "principal devem terminar em março, segundo o cronograma apresentado aos moradores "
    "durante a reunião do conselho do bairro."
)

precisa_do_modelo = pytest.mark.skipif(
    not (CAMINHO_MODELO.exists() and CAMINHO_INFO.exists()),
    reason="modelo treinado não encontrado; rode antes: python scripts/treinar_modelo.py",
)

precisa_dos_dados = pytest.mark.skipif(
    not PASTA_CORPUS.exists(),
    reason="Fake.br Corpus não encontrado; rode antes: python scripts/baixar_dados.py",
)


class ModeloFalso:
    """Imita o modelo: devolve sempre a mesma probabilidade de ser falsa e guarda os textos recebidos."""

    def __init__(self, prob_falsa):
        self.prob_falsa = prob_falsa
        self.textos_recebidos = []

    def predict_proba(self, textos):
        self.textos_recebidos.extend(textos)
        # Coluna 0: verdadeira; coluna 1: falsa (a mesma ordem do modelo real)
        return np.array([[1 - self.prob_falsa, self.prob_falsa] for _ in textos])


def texto_com(palavras):
    """Monta um texto com exatamente esse número de palavras."""
    return " ".join(["palavra"] * palavras)


def texto_de_tamanho(caracteres):
    """Monta um texto com muitas palavras e exatamente esse número de caracteres."""
    return ("palavra " * (caracteres // 8 + 1))[:caracteres]
