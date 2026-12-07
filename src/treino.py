"""
Treino do modelo final e escolha do limiar de confiança.

O modelo final foi escolhido no notebook 02:
Regressão Logística com TF-IDF (C = 100), calibrada com o método sigmoid.

Por que sigmoid, se a validação preferiu isotonic? A calibração isotonic dava
probabilidade exatamente 0 ou 1 para cerca de 25% das notícias. Uma ferramenta que
responde "100% falsa" passa uma certeza que nenhum modelo tem. A sigmoid nunca
chega a 0 ou 1, e o Brier na validação ficou quase igual (0,0467 contra 0,0461).
"""

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, f1_score, precision_score, recall_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from src.preprocessamento import limpar_textos

# Semente fixa: as dobras da calibração saem sempre iguais
SEMENTE = 42

# Hiperparâmetros escolhidos na validação (notebook 02)
C_REGRESSAO = 100
METODO_CALIBRACAO = "sigmoid"

# Limiar de confiança: o modelo só responde nas faixas de confiança em que, na
# validação, acertou pelo menos 80% dos textos (4 de cada 5). Abaixo disso, a
# resposta fica perto de um chute e o resultado vira "não verificado".
FAIXAS_DE_CONFIANCA = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
ACURACIA_MINIMA_POR_FAIXA = 0.80

# Limiares usados só para mostrar o efeito de cada corte (tabela e gráfico)
LIMIARES_TESTADOS = np.round(np.arange(0.50, 0.951, 0.01), 2)


def criar_pipeline():
    """Limpeza do texto -> TF-IDF -> Regressão Logística."""
    return Pipeline([
        ("limpeza", FunctionTransformer(limpar_textos)),
        ("vetorizador", TfidfVectorizer(ngram_range=(1, 2), min_df=2, max_df=0.95, sublinear_tf=True)),
        ("modelo", LogisticRegression(C=C_REGRESSAO, max_iter=5000)),
    ])


def treinar_modelo(treino):
    """
    Treina o pipeline e calibra as probabilidades.

    As 5 dobras da calibração são feitas por par (as duas notícias de um par na
    mesma dobra), como no notebook 02. Com ensemble=False, o pipeline final é
    treinado com o treino inteiro e a calibração é aplicada por cima.
    O resultado é um único objeto: recebe texto puro e devolve probabilidades.
    """
    X = treino["texto"].to_numpy()
    y = treino["alvo"].to_numpy()
    divisor = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEMENTE)
    dobras = list(divisor.split(X, y, groups=treino["id"]))

    modelo = CalibratedClassifierCV(criar_pipeline(), method=METODO_CALIBRACAO, cv=dobras, ensemble=False)
    return modelo.fit(X, y)


def calcular_confianca(prob_falsa):
    """Confiança = probabilidade da classe escolhida (a maior entre falsa e verdadeira)."""
    return np.maximum(prob_falsa, 1 - prob_falsa)


def tabela_de_limiares(y_real, prob_falsa, limiares=LIMIARES_TESTADOS):
    """
    Para cada limiar, mostra o que aconteceria se o modelo só respondesse quando a
    confiança é maior ou igual ao limiar (e dissesse "não verificado" no resto).
    """
    y_real = np.asarray(y_real)
    confianca = calcular_confianca(prob_falsa)
    previsto = (prob_falsa >= 0.5).astype(int)

    linhas = []
    for limiar in limiares:
        respondidos = confianca >= limiar
        acertos = previsto[respondidos] == y_real[respondidos]
        linhas.append({
            "limiar": limiar,
            "cobertura": respondidos.mean(),
            "acurácia nos respondidos": acertos.mean() if respondidos.any() else np.nan,
            "respondidos": int(respondidos.sum()),
            "não verificados": int((~respondidos).sum()),
            "erros nos respondidos": int((~acertos).sum()),
        })
    return pd.DataFrame(linhas)


def tabela_por_faixa(y_real, prob_falsa, faixas=FAIXAS_DE_CONFIANCA):
    """
    Acurácia do modelo em cada faixa de confiança (0,5 a 0,6; 0,6 a 0,7; ...).
    Diferente da tabela_de_limiares, aqui cada faixa é olhada sozinha, sem
    misturar com os textos fáceis de confiança alta.
    """
    y_real = np.asarray(y_real)
    confianca = calcular_confianca(prob_falsa)
    previsto = (prob_falsa >= 0.5).astype(int)

    linhas = []
    for inicio, fim in zip(faixas[:-1], faixas[1:]):
        # A última faixa inclui a confiança 1,0
        na_faixa = (confianca >= inicio) & ((confianca < fim) | (fim == faixas[-1]))
        acertos = previsto[na_faixa] == y_real[na_faixa]
        linhas.append({
            "faixa": f"{inicio:.1f} a {fim:.1f}",
            "início": inicio,
            "textos": int(na_faixa.sum()),
            "acurácia": acertos.mean() if na_faixa.any() else np.nan,
            "confiança média": confianca[na_faixa].mean() if na_faixa.any() else np.nan,
        })
    return pd.DataFrame(linhas)


def escolher_limiar(tabela_faixas, acuracia_minima=ACURACIA_MINIMA_POR_FAIXA):
    """
    Percorre as faixas da mais confiante para a menos confiante e para na primeira
    que fica abaixo da meta. O limiar é o início da última faixa que passou.
    Assim, todas as faixas respondidas têm pelo menos `acuracia_minima` de acerto.
    """
    limiar = None
    for _, faixa in tabela_faixas.sort_values("início", ascending=False).iterrows():
        if faixa["textos"] == 0:
            continue  # faixa vazia: não dá para medir o acerto, então ela não decide nada
        if faixa["acurácia"] < acuracia_minima:
            break
        limiar = float(faixa["início"])
    if limiar is None:
        raise ValueError(f"Nem a faixa de confiança mais alta atinge {acuracia_minima:.0%} de acurácia.")
    return limiar


def metricas_sem_limiar(y_real, prob_falsa):
    """Métricas clássicas, respondendo todos os textos (corte em 0,5)."""
    previsto = (prob_falsa >= 0.5).astype(int)
    return {
        "acuracia": round(accuracy_score(y_real, previsto), 4),
        "precisao": round(precision_score(y_real, previsto), 4),
        "recall": round(recall_score(y_real, previsto), 4),
        "f1": round(f1_score(y_real, previsto), 4),
        "brier": round(brier_score_loss(y_real, prob_falsa), 4),
    }


def metricas_com_limiar(y_real, prob_falsa, limiar):
    """O que acontece quando textos com confiança abaixo do limiar viram "não verificado"."""
    respondidos = calcular_confianca(prob_falsa) >= limiar
    previsto = (prob_falsa >= 0.5).astype(int)
    y_resp, prev_resp = y_real[respondidos], previsto[respondidos]
    return {
        "cobertura": round(float(respondidos.mean()), 4),
        "nao_verificados": int((~respondidos).sum()),
        "respondidos": int(respondidos.sum()),
        "acuracia_nos_respondidos": round(accuracy_score(y_resp, prev_resp), 4),
        "precisao_nos_respondidos": round(precision_score(y_resp, prev_resp), 4),
        "recall_nos_respondidos": round(recall_score(y_resp, prev_resp), 4),
        "f1_nos_respondidos": round(f1_score(y_resp, prev_resp), 4),
    }
