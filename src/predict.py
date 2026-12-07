"""
Previsão: recebe o texto de uma notícia e devolve a classificação.

É esta função que a API usa. Antes de usar, gere o modelo com:
    python scripts/treinar_modelo.py

Exemplo:
    from src.predict import analisar_texto
    analisar_texto("Texto da notícia com pelo menos 20 palavras ...")
    # {"classification": "verdadeira", "confidence": 0.93, "fake_probability": 0.07}
"""

import json
from functools import lru_cache
from pathlib import Path

import joblib

from src.dados import MINIMO_PALAVRAS, contar_palavras

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
CAMINHO_MODELO = RAIZ_PROJETO / "modelos" / "modelo_final.joblib"
CAMINHO_INFO = RAIZ_PROJETO / "modelos" / "modelo_final.json"

# Limites das probabilidades mostradas: nenhum modelo tem certeza absoluta, então
# a resposta nunca diz 0% nem 100% (a classificação usa o valor sem limite).
PROBABILIDADE_MINIMA_EXIBIDA = 0.01
PROBABILIDADE_MAXIMA_EXIBIDA = 0.99

# Rótulos devolvidos (os mesmos que a API devolve)
FALSA = "falsa"
VERDADEIRA = "verdadeira"
NAO_VERIFICADO = "nao_verificado"


class TextoInvalido(ValueError):
    """O texto está vazio ou é curto demais para ser analisado."""


@lru_cache(maxsize=1)
def carregar_modelo():
    """
    Carrega o modelo e as informações dele (limiar, métricas, versões).
    O lru_cache guarda o resultado: o arquivo só é lido do disco na primeira chamada.
    """
    if not CAMINHO_MODELO.exists() or not CAMINHO_INFO.exists():
        raise FileNotFoundError(
            f"Modelo não encontrado em {CAMINHO_MODELO.parent}. Rode antes: python scripts/treinar_modelo.py"
        )
    modelo = joblib.load(CAMINHO_MODELO)
    info = json.loads(CAMINHO_INFO.read_text(encoding="utf-8"))
    return modelo, info


def validar_texto(texto):
    """Recusa texto vazio ou com menos de MINIMO_PALAVRAS palavras."""
    if not isinstance(texto, str) or not texto.strip():
        raise TextoInvalido("O texto está vazio.")
    quantidade = contar_palavras(texto)
    if quantidade < MINIMO_PALAVRAS:
        raise TextoInvalido(
            f"O texto tem {quantidade} palavras. Selecione pelo menos {MINIMO_PALAVRAS} palavras."
        )


def analisar_texto(texto):
    """
    Classifica um texto como "falsa", "verdadeira" ou "nao_verificado".

    Devolve um dicionário com:
        classification    "falsa", "verdadeira" ou "nao_verificado"
        confidence        probabilidade da classe mais provável (de 0,5 a 0,99)
        fake_probability  probabilidade de a notícia ser falsa (de 0,01 a 0,99)

    Quando a confiança fica abaixo do limiar escolhido na validação, a resposta é
    "nao_verificado": o modelo não tem segurança suficiente para opinar.
    """
    validar_texto(texto)
    modelo, info = carregar_modelo()

    # A coluna 1 é a classe 1 (falsa); a coluna 0 é a classe 0 (verdadeira)
    prob_falsa = float(modelo.predict_proba([texto])[0, 1])
    confianca = max(prob_falsa, 1 - prob_falsa)

    if confianca < info["limiar_confianca"]:
        classificacao = NAO_VERIFICADO
    elif prob_falsa >= 0.5:
        classificacao = FALSA
    else:
        classificacao = VERDADEIRA

    # Valores mostrados ao usuário, sem 0% nem 100%
    prob_exibida = min(max(prob_falsa, PROBABILIDADE_MINIMA_EXIBIDA), PROBABILIDADE_MAXIMA_EXIBIDA)
    confianca_exibida = max(prob_exibida, 1 - prob_exibida)

    return {
        "classification": classificacao,
        "confidence": round(confianca_exibida, 4),
        "fake_probability": round(prob_exibida, 4),
    }
