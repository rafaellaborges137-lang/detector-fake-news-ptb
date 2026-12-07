"""Testes de partes do preparo e do treino que não precisam do corpus: escolha do limiar e metadados."""

import numpy as np
import pandas as pd
import pytest

from src.dados import ler_metadados
from src.treino import escolher_limiar

# ---------------------------------------------------------------------------
# Escolha do limiar de confiança
# ---------------------------------------------------------------------------


def faixas(acuracias_e_textos):
    """Monta uma tabela no formato da tabela_por_faixa: faixas 0,5 a 0,6 ... 0,9 a 1,0."""
    inicios = [0.5, 0.6, 0.7, 0.8, 0.9]
    return pd.DataFrame(
        [
            {"início": inicio, "textos": textos, "acurácia": acuracia}
            for inicio, (acuracia, textos) in zip(inicios, acuracias_e_textos)
        ]
    )


def test_limiar_e_o_inicio_da_ultima_faixa_com_80_por_cento():
    tabela = faixas([(0.65, 43), (0.75, 48), (0.70, 57), (0.87, 98), (0.99, 807)])
    assert escolher_limiar(tabela) == 0.8


def test_faixa_vazia_no_meio_nao_interrompe_a_escolha():
    tabela = faixas([(0.65, 43), (0.85, 48), (np.nan, 0), (0.87, 98), (0.99, 807)])
    assert escolher_limiar(tabela) == 0.6


def test_faixa_mais_alta_vazia_nao_impede_o_treino():
    tabela = faixas([(0.65, 43), (0.75, 48), (0.70, 57), (0.87, 98), (np.nan, 0)])
    assert escolher_limiar(tabela) == 0.8


def test_sem_nenhuma_faixa_boa_o_erro_explica():
    tabela = faixas([(0.6, 10)] * 5)
    with pytest.raises(ValueError, match="Nem a faixa de confiança mais alta"):
        escolher_limiar(tabela)


# ---------------------------------------------------------------------------
# Metadados das notícias
# ---------------------------------------------------------------------------


def test_metadados_completos(tmp_path):
    arquivo = tmp_path / "1-meta.txt"
    arquivo.write_text("autor\nhttps://exemplo.com.br/noticia\npolitica\n12/1/2018\n150\n", encoding="utf-8")
    assert ler_metadados(arquivo) == {"link": "https://exemplo.com.br/noticia", "categoria": "politica", "ano": 2018}


def test_metadados_sem_arquivo_ficam_vazios(tmp_path):
    assert ler_metadados(tmp_path / "nao-existe-meta.txt") == {"link": None, "categoria": None, "ano": None}


def test_metadados_cortados_dao_erro_com_o_nome_do_arquivo(tmp_path):
    arquivo = tmp_path / "7-meta.txt"
    arquivo.write_text("autor\nhttps://exemplo.com.br\n", encoding="utf-8")
    with pytest.raises(ValueError, match="7-meta.txt"):
        ler_metadados(arquivo)
