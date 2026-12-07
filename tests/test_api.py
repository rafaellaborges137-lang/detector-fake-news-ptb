"""
Testes da API (api/main.py).

O TestClient do FastAPI conversa com a API direto na memória, sem ligar o servidor.
O "with TestClient(app)" faz a API passar pelo ciclo de vida: ligar (carregar o modelo)
e desligar.
"""

import pytest
from fastapi.testclient import TestClient

from api.main import AVISO, MAXIMO_CARACTERES, app
from src.predict import analisar_texto
from tests.auxiliares import TEXTO_EXEMPLO, TREINADO_EM_FALSO, precisa_do_modelo, texto_com, texto_de_tamanho

# Endereço de uma extensão do Chrome: "chrome-extension://" + id de 32 letras de "a" a "p"
ORIGEM_EXTENSAO = "chrome-extension://" + "abcdefghijklmnop" * 2

MENSAGEM_FORMATO = 'Envie um JSON no formato {"text": "..."}, com o texto da notícia.'


@pytest.fixture
def cliente(usar_modelo_falso):
    """API ligada com o modelo falso (95% de probabilidade de ser falsa, salvo troca no teste)."""
    usar_modelo_falso(0.95)
    with TestClient(app) as cliente:
        yield cliente


def preflight(cliente, origem):
    """Pergunta prévia que o navegador faz antes de um POST vindo de outra origem (CORS)."""
    return cliente.options(
        "/analisar",
        headers={
            "Origin": origem,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


# ---------------------------------------------------------------------------
# Respostas de sucesso
# ---------------------------------------------------------------------------


def test_saude_diz_que_a_api_esta_no_ar(cliente):
    resposta = cliente.get("/saude")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok", "limiar_confianca": 0.8, "modelo_treinado_em": TREINADO_EM_FALSO}


def test_analisar_devolve_classificacao_confianca_e_aviso(cliente):
    resposta = cliente.post("/analisar", json={"text": texto_com(20)})
    assert resposta.status_code == 200
    assert resposta.json() == {
        "classification": "falsa",
        "confidence": 0.95,
        "fake_probability": 0.95,
        "disclaimer": AVISO,
    }


def test_analisar_devolve_nao_verificado_abaixo_do_limiar(cliente, usar_modelo_falso):
    usar_modelo_falso(0.6)
    resposta = cliente.post("/analisar", json={"text": texto_com(20)})
    assert resposta.status_code == 200
    assert resposta.json()["classification"] == "nao_verificado"
    assert resposta.json()["confidence"] == 0.6


def test_o_texto_chega_inteiro_ao_modelo(cliente, usar_modelo_falso):
    modelo = usar_modelo_falso(0.1)
    texto = "Título não entra aqui.\n\n" + texto_com(25) + " ação, preço e notícia."
    cliente.post("/analisar", json={"text": texto})
    assert modelo.textos_recebidos == [texto]


def test_texto_com_exatamente_o_maximo_de_caracteres_e_aceito(cliente):
    resposta = cliente.post("/analisar", json={"text": texto_de_tamanho(MAXIMO_CARACTERES)})
    assert resposta.status_code == 200


# ---------------------------------------------------------------------------
# Erros: sempre 422 e sempre {"detail": "<frase em português>"}
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("corpo", "mensagem"),
    [
        ({"text": ""}, "O texto está vazio."),
        ({"text": "   \n  "}, "O texto está vazio."),
        ({"text": texto_com(19)}, "O texto tem 19 palavras. Selecione pelo menos 20 palavras."),
        (
            {"text": texto_de_tamanho(MAXIMO_CARACTERES + 1)},
            "O texto tem mais de 50.000 caracteres. Selecione um trecho menor.",
        ),
        ({}, MENSAGEM_FORMATO),
        ({"texto": texto_com(20)}, MENSAGEM_FORMATO),
        ({"text": None}, MENSAGEM_FORMATO),
        ({"text": 123}, MENSAGEM_FORMATO),
        ({"text": ["uma", "lista"]}, MENSAGEM_FORMATO),
    ],
)
def test_pedido_invalido_recebe_422_com_frase_em_portugues(cliente, corpo, mensagem):
    resposta = cliente.post("/analisar", json=corpo)
    assert resposta.status_code == 422
    assert resposta.json() == {"detail": mensagem}


def test_corpo_que_nao_e_json_recebe_a_mesma_frase(cliente):
    resposta = cliente.post(
        "/analisar",
        content="isto não é um JSON".encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    assert resposta.status_code == 422
    assert resposta.json() == {"detail": MENSAGEM_FORMATO}


def test_api_nao_liga_sem_o_modelo(sem_arquivos_do_modelo):
    with pytest.raises(FileNotFoundError, match="python scripts/treinar_modelo.py"):
        with TestClient(app):
            pass


# ---------------------------------------------------------------------------
# CORS: só extensões do Chrome podem ler as respostas no navegador
# ---------------------------------------------------------------------------


def test_cors_libera_a_extensao_do_chrome(cliente):
    resposta = preflight(cliente, ORIGEM_EXTENSAO)
    assert resposta.status_code == 200
    assert resposta.headers["access-control-allow-origin"] == ORIGEM_EXTENSAO

    resposta = cliente.post("/analisar", json={"text": texto_com(20)}, headers={"Origin": ORIGEM_EXTENSAO})
    assert resposta.headers["access-control-allow-origin"] == ORIGEM_EXTENSAO


@pytest.mark.parametrize(
    "origem",
    [
        "https://www.site-qualquer.com.br",
        "http://localhost:3000",
        "chrome-extension://" + "q" * 32,  # letras fora de "a" a "p"
        "chrome-extension://" + "a" * 31,  # id curto demais
        "chrome-extension://" + "a" * 33,  # id longo demais
        "moz-extension://" + "a" * 32,  # extensão de outro navegador
    ],
)
def test_cors_bloqueia_outras_origens(cliente, origem):
    assert preflight(cliente, origem).status_code == 400

    # O servidor ainda responde, mas sem o cabeçalho de permissão o navegador
    # não deixa a página ler a resposta
    resposta = cliente.post("/analisar", json={"text": texto_com(20)}, headers={"Origin": origem})
    assert "access-control-allow-origin" not in resposta.headers


# ---------------------------------------------------------------------------
# API com o modelo real (pulado se o modelo não foi treinado neste computador)
# ---------------------------------------------------------------------------


@precisa_do_modelo
def test_api_com_o_modelo_real_da_o_mesmo_resultado_que_o_predict(cache_limpo):
    with TestClient(app) as cliente:
        saude = cliente.get("/saude")
        resposta = cliente.post("/analisar", json={"text": TEXTO_EXEMPLO})

    assert saude.status_code == 200
    assert saude.json()["status"] == "ok"
    assert resposta.status_code == 200
    assert resposta.json() == {**analisar_texto(TEXTO_EXEMPLO), "disclaimer": AVISO}
