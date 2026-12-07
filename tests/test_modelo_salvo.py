"""
Confere se o modelo salvo reproduz as métricas gravadas em modelos/modelo_final.json.

São essas métricas que vão para o README. O teste refaz a divisão por par com a mesma
semente, passa o conjunto de teste pelo modelo salvo e compara cada número com o JSON.

Precisa dos dados (python scripts/baixar_dados.py) e do modelo treinado
(python scripts/treinar_modelo.py). Sem eles, o teste é pulado.

Como lê os 7.200 arquivos do corpus, fica fora da rodada normal. Para rodar:
    python -m pytest -m lento
"""

import pytest

from src.dados import dividir_por_par, preparar_corpus
from src.predict import carregar_modelo
from src.treino import metricas_com_limiar, metricas_sem_limiar
from tests.auxiliares import precisa_do_modelo, precisa_dos_dados


@pytest.mark.lento
@precisa_do_modelo
@precisa_dos_dados
def test_modelo_salvo_reproduz_as_metricas_do_json():
    modelo, info = carregar_modelo()
    treino, validacao, teste = dividir_por_par(preparar_corpus(), semente=info["hiperparametros"]["semente"])

    # A divisão tem que ser a mesma do treino
    assert {"treino": len(treino), "validacao": len(validacao), "teste": len(teste)} == info["tamanhos"]

    for nome, conjunto in [("validacao", validacao), ("teste", teste)]:
        y_real = conjunto["alvo"].to_numpy()
        prob_falsa = modelo.predict_proba(conjunto["texto"].to_numpy())[:, 1]
        assert metricas_sem_limiar(y_real, prob_falsa) == info["metricas"][f"{nome}_sem_limiar"]
        assert metricas_com_limiar(y_real, prob_falsa, info["limiar_confianca"]) == info["metricas"][f"{nome}_com_limiar"]
