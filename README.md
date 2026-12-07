# Detector de Fake News em Português

> README provisório. A versão final, com resultados reais e instruções completas, será escrita na última etapa do projeto.

Projeto de portfólio que classifica textos de notícias em português como possivelmente falsos ou verdadeiros, a partir de padrões de escrita. É composto por:

- um modelo de aprendizado de máquina (Naive Bayes Multinomial calibrado, comparado com Regressão Logística);
- uma API local feita com FastAPI;
- uma extensão do Chrome que envia um trecho selecionado para a API e mostra o resultado.

**Importante:** o modelo não verifica fatos. Ele só reconhece padrões de escrita parecidos com os do corpus de treino.

## Estrutura do repositório

| Pasta | Conteúdo |
|---|---|
| `notebooks/` | Exploração dos dados e comparação de modelos |
| `src/` | Código de predição reutilizado pela API |
| `api/` | API em FastAPI |
| `extensao/` | Extensão do Chrome (Manifest V3) |
| `scripts/` | Scripts auxiliares, como o download dos dados |
| `tests/` | Testes automatizados com pytest |

## Dados

Este projeto usa o [Fake.br Corpus](https://github.com/roneysco/Fake.br-Corpus). Os dados não ficam neste repositório. Para baixá-los:

```bash
python scripts/baixar_dados.py
```

## Como rodar (provisório)

No Windows (PowerShell), na raiz do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/baixar_dados.py
python scripts/treinar_modelo.py
jupyter notebook notebooks
```

O `treinar_modelo.py` gera `modelos/modelo_final.joblib` (o modelo, fora do git) e `modelos/modelo_final.json` (limiar de confiança e métricas).

Para ligar a API (depois de treinar o modelo):

```powershell
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

A documentação interativa fica em http://127.0.0.1:8000/docs. A rota principal é `POST /analisar`, que recebe `{"text": "..."}`.

Para instalar a extensão (com a API ligada):

1. No Chrome, abra `chrome://extensions` (no Edge, `edge://extensions`; no Brave, `brave://extensions`).
2. Ative o **Modo do desenvolvedor**.
3. Clique em **Carregar sem compactação** e escolha a pasta `extensao` deste projeto (a própria pasta `extensao`, sem entrar na pasta `icones` que fica dentro dela).
4. Numa página de notícia, clique no ícone da extensão ou use o atalho `Alt + Shift + F`. Se houver um trecho selecionado (pelo menos 20 palavras do corpo do texto), a extensão analisa esse trecho. Se não houver, ela pega sozinha os parágrafos da notícia, sem o título e sem os avisos do site (assinatura, "siga nosso canal", legendas de foto e chamadas para outras matérias). Em sites só para assinantes, o texto pode não estar disponível na página; nesse caso, selecione o trecho que você consegue ler.

O botão **Ver checagens** abre uma busca do Google pelo título da notícia em agências de checagem: Agência Lupa, Aos Fatos, Estadão Verifica, Fato ou Fake (g1), UOL Confere e Projeto Comprova.

Se o trecho selecionado incluir o título ou o subtítulo da notícia, a extensão tira os dois antes da análise, porque o modelo foi treinado só com o corpo das notícias. A lista **Detalhes da análise** mostra o que foi analisado, quantas palavras, a probabilidade de ser falsa e o período das notícias de treino.

A extensão usa a fonte [Inter](https://github.com/rsms/inter), distribuída sob a SIL Open Font License 1.1 (licença em `extensao/fontes/LICENSE-Inter.txt`).

Ative o ambiente virtual antes de abrir o Jupyter. Sem isso, o Jupyter pode usar o Python do sistema, com outras versões das bibliotecas.

## Testes

Com o ambiente virtual ativado, na raiz do projeto:

```powershell
python -m pytest
```

Os testes conferem a validação do texto, as regras de classificação (limiar de confiança e probabilidades entre 1% e 99%), as mensagens de erro e o CORS da API. A maioria usa um modelo falso, então roda mesmo sem o modelo treinado. Os testes com o modelo real são pulados se `modelos/modelo_final.joblib` não existir.

Um teste extra refaz a divisão dos dados e confere se o modelo salvo reproduz as métricas gravadas em `modelos/modelo_final.json`. Ele lê o corpus inteiro e pode levar alguns minutos, por isso fica fora da rodada normal:

```powershell
python -m pytest -m lento
```

## Origem

Este projeto nasceu no desafio em grupo de Fake News (Grupo 2) da Residência em IA, no qual a autora desenvolveu o modelo Naive Bayes calibrado. Esta é uma versão individual, com todo o código escrito do zero.
