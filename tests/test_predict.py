"""Testes de src/predict.py: validação do texto, regras de classificação e carregamento do modelo."""

import json

import joblib
import pytest

from src import predict
from src.predict import FALSA, NAO_VERIFICADO, VERDADEIRA, TextoInvalido, analisar_texto, validar_texto
from tests.auxiliares import TEXTO_EXEMPLO, precisa_do_modelo, texto_com

# ---------------------------------------------------------------------------
# Validação do texto
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("texto", ["", "   ", "\n\t ", None, 123])
def test_texto_vazio_ou_que_nao_e_texto_e_recusado(texto):
    with pytest.raises(TextoInvalido) as erro:
        validar_texto(texto)
    assert str(erro.value) == "O texto está vazio."


def test_texto_com_19_palavras_e_recusado_e_a_mensagem_diz_quantas_tem():
    with pytest.raises(TextoInvalido) as erro:
        validar_texto(texto_com(19))
    assert str(erro.value) == "O texto tem 19 palavras. Selecione pelo menos 20 palavras."


def test_texto_com_20_palavras_e_aceito():
    validar_texto(texto_com(20))  # não pode dar erro


def test_quebras_de_linha_e_espacos_repetidos_nao_contam_como_palavras():
    validar_texto("\n\n".join(["palavra"] * 20))
    with pytest.raises(TextoInvalido):
        validar_texto("   ".join(["palavra"] * 19))


def test_texto_invalido_nem_carrega_o_modelo(monkeypatch):
    def carregar_e_reclamar():
        raise AssertionError("o modelo não deveria ser carregado para um texto inválido")

    monkeypatch.setattr(predict, "carregar_modelo", carregar_e_reclamar)
    with pytest.raises(TextoInvalido):
        analisar_texto("curto demais")


# ---------------------------------------------------------------------------
# Regras de classificação (com o modelo falso, limiar de 0,80)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("prob_falsa", "esperado"),
    [
        (0.95, FALSA),
        (0.05, VERDADEIRA),
        (0.80, FALSA),  # confiança igual ao limiar: o modelo responde
        (0.20, VERDADEIRA),  # o mesmo, do lado das verdadeiras
        (0.79, NAO_VERIFICADO),  # logo abaixo do limiar
        (0.21, NAO_VERIFICADO),
        (0.50, NAO_VERIFICADO),
    ],
)
def test_classificacao_respeita_o_limiar_de_confianca(usar_modelo_falso, prob_falsa, esperado):
    usar_modelo_falso(prob_falsa)
    assert analisar_texto(texto_com(20))["classification"] == esperado


@pytest.mark.parametrize(
    ("prob_falsa", "prob_exibida", "classificacao"),
    [
        (1.0, 0.99, FALSA),
        (0.9999, 0.99, FALSA),
        (0.0, 0.01, VERDADEIRA),
        (0.0001, 0.01, VERDADEIRA),
    ],
)
def test_resposta_nunca_mostra_0_nem_100_por_cento(usar_modelo_falso, prob_falsa, prob_exibida, classificacao):
    usar_modelo_falso(prob_falsa)
    resultado = analisar_texto(texto_com(20))
    assert resultado == {
        "classification": classificacao,
        "confidence": 0.99,
        "fake_probability": prob_exibida,
    }


def test_valores_sao_arredondados_em_4_casas(usar_modelo_falso):
    usar_modelo_falso(0.123456)
    assert analisar_texto(texto_com(20)) == {
        "classification": VERDADEIRA,
        "confidence": 0.8765,
        "fake_probability": 0.1235,
    }


def test_o_modelo_recebe_o_texto_sem_mudancas(usar_modelo_falso):
    modelo = usar_modelo_falso(0.9)
    texto = "Primeiro parágrafo da notícia.\n\n" + texto_com(20)
    analisar_texto(texto)
    assert modelo.textos_recebidos == [texto]


# ---------------------------------------------------------------------------
# Carregamento do modelo
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("arquivo_que_existe", [None, "modelo_final.joblib", "modelo_final.json"])
def test_sem_os_dois_arquivos_do_modelo_o_erro_explica_o_que_fazer(sem_arquivos_do_modelo, arquivo_que_existe):
    if arquivo_que_existe:
        (sem_arquivos_do_modelo / arquivo_que_existe).write_text("conteúdo qualquer", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="python scripts/treinar_modelo.py"):
        predict.carregar_modelo()


def test_modelo_e_lido_do_disco_uma_vez_so(sem_arquivos_do_modelo):
    pasta = sem_arquivos_do_modelo
    joblib.dump({"modelo": "de teste"}, pasta / "modelo_final.joblib")
    (pasta / "modelo_final.json").write_text(json.dumps({"limiar_confianca": 0.7}), encoding="utf-8")

    modelo, info = predict.carregar_modelo()
    assert modelo == {"modelo": "de teste"}
    assert info == {"limiar_confianca": 0.7}

    # Mesmo sem o arquivo, a segunda chamada funciona: ela usa o que já está na memória
    (pasta / "modelo_final.joblib").unlink()
    assert predict.carregar_modelo()[0] is modelo


# ---------------------------------------------------------------------------
# Modelo real (pulados se o modelo não foi treinado neste computador)
# ---------------------------------------------------------------------------


@precisa_do_modelo
def test_modelo_real_responde_no_formato_combinado():
    resultado = analisar_texto(TEXTO_EXEMPLO)
    assert set(resultado) == {"classification", "confidence", "fake_probability"}
    assert resultado["classification"] in {FALSA, VERDADEIRA, NAO_VERIFICADO}
    assert 0.01 <= resultado["fake_probability"] <= 0.99
    assert 0.5 <= resultado["confidence"] <= 0.99
    prob = resultado["fake_probability"]
    assert resultado["confidence"] == pytest.approx(max(prob, 1 - prob), abs=1e-4)


@precisa_do_modelo
def test_modelo_real_da_sempre_a_mesma_resposta_para_o_mesmo_texto():
    assert analisar_texto(TEXTO_EXEMPLO) == analisar_texto(TEXTO_EXEMPLO)


@precisa_do_modelo
def test_modelo_real_tem_a_classe_falsa_na_coluna_1():
    modelo, info = predict.carregar_modelo()
    assert list(modelo.classes_) == [0, 1]  # 0 = verdadeira, 1 = falsa (ver src/dados.py)
    assert info["classe_positiva"] == "falsa"
    assert 0.5 < info["limiar_confianca"] < 1
