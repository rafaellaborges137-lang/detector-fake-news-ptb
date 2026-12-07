"""
Fixtures do pytest: preparações que os testes pedem pelo nome, como argumento.
O pytest lê este arquivo sozinho, antes de rodar os testes da pasta.
"""

import pytest

import api.main
from src import predict
from tests.auxiliares import LIMIAR_FALSO, TREINADO_EM_FALSO, ModeloFalso


@pytest.fixture
def usar_modelo_falso(monkeypatch):
    """
    Troca o modelo real por um modelo falso durante um teste.

    Uso dentro do teste:  modelo = usar_modelo_falso(0.95)
    A partir daí, todo texto analisado recebe 95% de probabilidade de ser falso.
    O monkeypatch desfaz a troca sozinho quando o teste termina.
    """

    def trocar(prob_falsa):
        modelo = ModeloFalso(prob_falsa)
        info = {"limiar_confianca": LIMIAR_FALSO, "treinado_em": TREINADO_EM_FALSO}

        def carregar_modelo_falso():
            return modelo, info

        # A troca é feita nos dois lugares que chamam carregar_modelo:
        # src/predict.py (na análise) e api/main.py (ao ligar a API e em /saude)
        monkeypatch.setattr(predict, "carregar_modelo", carregar_modelo_falso)
        monkeypatch.setattr(api.main, "carregar_modelo", carregar_modelo_falso)
        return modelo

    return trocar


@pytest.fixture
def cache_limpo():
    """
    Esvazia a memória do carregar_modelo antes e depois do teste.
    Sem isso, um teste poderia receber o modelo guardado por outro teste.
    """
    predict.carregar_modelo.cache_clear()
    yield
    predict.carregar_modelo.cache_clear()


@pytest.fixture
def sem_arquivos_do_modelo(monkeypatch, tmp_path, cache_limpo):
    """Aponta os caminhos do modelo para uma pasta vazia, como se o modelo nunca tivesse sido treinado."""
    monkeypatch.setattr(predict, "CAMINHO_MODELO", tmp_path / "modelo_final.joblib")
    monkeypatch.setattr(predict, "CAMINHO_INFO", tmp_path / "modelo_final.json")
    return tmp_path
