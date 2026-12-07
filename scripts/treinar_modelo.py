"""
Treina o modelo final, escolhe o limiar de confiança e salva tudo em modelos/.

Como usar (na raiz do projeto, com o ambiente virtual ativado):
    python scripts/treinar_modelo.py

Gera:
    modelos/modelo_final.joblib   pipeline completo (limpeza + TF-IDF + modelo + calibração)
    modelos/modelo_final.json     limiar de confiança, métricas e versões usadas

Passos:
    1. carrega o corpus preparado e divide em treino, validação e teste (por par);
    2. treina o modelo só com o treino;
    3. escolhe o limiar de confiança na validação;
    4. mede o desempenho final no teste (usado só aqui);
    5. salva o modelo e as informações.
"""

import json
import platform
import sys
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import sklearn

# Permite importar o código da pasta src/
RAIZ_PROJETO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ_PROJETO))

from src.dados import dividir_por_par, preparar_corpus  # noqa: E402
from src.predict import CAMINHO_INFO, CAMINHO_MODELO  # noqa: E402
from src.treino import (  # noqa: E402
    ACURACIA_MINIMA_POR_FAIXA,
    C_REGRESSAO,
    METODO_CALIBRACAO,
    SEMENTE,
    escolher_limiar,
    metricas_com_limiar,
    metricas_sem_limiar,
    tabela_por_faixa,
    treinar_modelo,
)


def main():
    print("1. Carregando e dividindo os dados...")
    treino, validacao, teste = dividir_por_par(preparar_corpus(), semente=SEMENTE)
    print(f"   treino: {len(treino)} | validação: {len(validacao)} | teste: {len(teste)}")

    print("2. Treinando o modelo (Regressão Logística calibrada)...")
    modelo = treinar_modelo(treino)

    print("3. Escolhendo o limiar de confiança na validação...")
    y_validacao = validacao["alvo"].to_numpy()
    prob_validacao = modelo.predict_proba(validacao["texto"].to_numpy())[:, 1]
    faixas_validacao = tabela_por_faixa(y_validacao, prob_validacao)
    print(faixas_validacao.round(3).to_string(index=False))
    limiar = escolher_limiar(faixas_validacao)
    print(f"   limiar escolhido: {limiar:.2f} (meta: {ACURACIA_MINIMA_POR_FAIXA:.0%} de acurácia em cada faixa respondida)")

    print("4. Avaliando no teste...")
    y_teste = teste["alvo"].to_numpy()
    prob_teste = modelo.predict_proba(teste["texto"].to_numpy())[:, 1]

    info = {
        "modelo": "Regressão Logística (TF-IDF de palavras e pares de palavras) calibrada",
        "hiperparametros": {"C": C_REGRESSAO, "calibracao": METODO_CALIBRACAO, "semente": SEMENTE},
        "limiar_confianca": limiar,
        "criterio_do_limiar": (
            "Na validação, o modelo só responde nas faixas de confiança (de 0,1 em 0,1) "
            f"com pelo menos {ACURACIA_MINIMA_POR_FAIXA:.0%} de acerto; abaixo do limiar, 'nao_verificado'."
        ),
        # Faixa sem nenhum texto fica com acurácia null (o JSON não aceita NaN)
        "acuracia_por_faixa_na_validacao": [
            {
                "faixa": linha["faixa"],
                "textos": int(linha["textos"]),
                "acuracia": round(float(linha["acurácia"]), 4) if linha["textos"] > 0 else None,
            }
            for _, linha in faixas_validacao.iterrows()
        ],
        "classe_positiva": "falsa",
        "metricas": {
            "validacao_sem_limiar": metricas_sem_limiar(y_validacao, prob_validacao),
            "validacao_com_limiar": metricas_com_limiar(y_validacao, prob_validacao, limiar),
            "teste_sem_limiar": metricas_sem_limiar(y_teste, prob_teste),
            "teste_com_limiar": metricas_com_limiar(y_teste, prob_teste, limiar),
        },
        "tamanhos": {"treino": len(treino), "validacao": len(validacao), "teste": len(teste)},
        "faixa_de_probabilidades_no_teste": {
            "minima": round(float(np.min(prob_teste)), 6),
            "maxima": round(float(np.max(prob_teste)), 6),
        },
        "versoes": {"python": platform.python_version(), "scikit-learn": sklearn.__version__},
        "treinado_em": date.today().isoformat(),
    }

    print("5. Salvando...")
    CAMINHO_MODELO.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(modelo, CAMINHO_MODELO, compress=3)
    CAMINHO_INFO.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    tamanho_mb = CAMINHO_MODELO.stat().st_size / 1_000_000
    print(f"   {CAMINHO_MODELO} ({tamanho_mb:.1f} MB)")
    print(f"   {CAMINHO_INFO}")

    print("\nResumo:")
    print(json.dumps(info["metricas"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
