<div align="center">

<img src="imagens/banner.svg" width="100%" alt="Detector de Fake News em Português. Projeto de portfólio de Rafaella Borges, feito com Python, scikit-learn, FastAPI, uma extensão do Chrome e pytest.">

[Objetivo](#objetivo) · [Arquitetura](#arquitetura) · [Como rodar](#como-rodar-passo-a-passo) · [A extensão](#como-a-extensão-funciona) · [A API](#a-api) · [Dados](#dados) · [Modelo](#modelo) · [Resultados](#resultados) · [Limitações](#limitações) · [Testes](#testes-automatizados)

</div>

Projeto de portfólio que estima se o texto de uma notícia em português se parece mais com as notícias falsas ou com as verdadeiras de um corpus de pesquisa, o [Fake.br Corpus](https://github.com/roneysco/Fake.br-Corpus). São três partes:

- um modelo de aprendizado de máquina (Regressão Logística com TF-IDF, com probabilidades calibradas);
- uma API local feita com FastAPI;
- uma extensão do Chrome que lê a notícia aberta no navegador e mostra o resultado.

> **Importante:** o modelo não verifica fatos. Ele só reconhece padrões de escrita parecidos com os das notícias com que foi treinado, publicadas sobretudo entre 2016 e 2018. Um resultado "verdadeira" não prova que a notícia é verdadeira, e um resultado "falsa" não prova que é falsa. Para checar uma notícia, use agências de checagem.

**Resultados em poucas linhas** (detalhes em [Resultados](#resultados)):

- No conjunto de teste (1.054 notícias do Fake.br que não participaram de nenhuma escolha do modelo), o modelo acerta **90,6%** quando responde tudo. Com o limiar de confiança, ele responde **83,5%** das notícias e acerta **95,6%** delas. As outras ficam como "não verificado".
- Em 15 notícias reais de jornais, lidas pela extensão em 07/12/2026, o modelo chamou de verdadeiras 12 das 13 páginas em que havia texto e errou 1. Nas outras 2 páginas, só para assinantes, a extensão não encontrou o texto da notícia.

## Objetivo

Estudar, de ponta a ponta, como um classificador de texto vai do dado bruto até uma ferramenta usável, com cuidado para:

- não deixar o modelo aprender atalhos óbvios, como o tamanho do texto ou o título;
- medir o desempenho de forma honesta, num conjunto de teste usado uma única vez;
- dar probabilidades que querem dizer o que dizem (calibração) e responder "não verificado" quando o modelo não tem segurança;
- deixar claros, na própria interface, os limites do que o modelo consegue dizer.

## Arquitetura

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#FFF4EA", "primaryTextColor": "#1B1740", "primaryBorderColor": "#1B1740", "lineColor": "#FF5FAE", "textColor": "#1B1740", "clusterBkg": "#F5B8DC", "clusterBorder": "#1B1740", "titleColor": "#1B1740", "edgeLabelBackground": "#FFF4EA"}}}%%
flowchart LR
    subgraph treino["Treino (feito uma vez)"]
        A["scripts/baixar_dados.py"] --> B["dados/Fake.br-Corpus"]
        B --> C["scripts/treinar_modelo.py"]
        C --> D["modelos/modelo_final.joblib<br>modelos/modelo_final.json"]
    end
    subgraph uso["Uso no navegador"]
        E["Página de notícia"] -->|"trecho selecionado<br>ou parágrafos da página"| F["Extensão do Chrome<br>extensao/"]
        F -->|"POST /analisar"| G["API FastAPI<br>api/main.py"]
        G --> H["src/predict.py"]
        G -->|"classificação, confiança e aviso"| F
    end
    D --> H
    classDef default fill:#FFF4EA,stroke:#1B1740,stroke-width:2px,color:#1B1740
    style treino fill:#F5B8DC,stroke:#1B1740,stroke-width:2px
    style uso fill:#D4EC80,stroke:#1B1740,stroke-width:2px
    linkStyle default stroke:#FF5FAE,stroke-width:2.5px
```

| Parte | O que faz |
|---|---|
| `scripts/baixar_dados.py` | Baixa o Fake.br Corpus do repositório oficial para a pasta `dados/` (fora do git). |
| `src/dados.py` | Carrega o corpus, tira o título e o subtítulo de cada texto, descarta textos curtos e repetidos e divide os dados por par. |
| `src/preprocessamento.py` | Limpeza do texto: minúsculas, sem links e sem números. |
| `src/treino.py` | Pipeline do modelo, calibração, escolha do limiar de confiança e métricas. |
| `scripts/treinar_modelo.py` | Treina o modelo final e salva o modelo (`.joblib`) e as métricas (`.json`) em `modelos/`. |
| `src/predict.py` | Função `analisar_texto`: recebe um texto e devolve a classificação. |
| `api/main.py` | API local com as rotas `POST /analisar` e `GET /saude`. |
| `extensao/` | Extensão do Chrome (Manifest V3) que lê a notícia e chama a API. |
| `notebooks/` | Exploração dos dados (01), comparação de modelos (02) e escolha do limiar (03). |
| `tests/` | Testes automatizados com pytest. |

O modelo e a API rodam no seu computador: o texto da notícia só é enviado para a API em `http://127.0.0.1:8000`. As exceções são dois botões, e só quando você clica neles: **Ver checagens** abre uma busca do Google com o título da notícia, e **Reportar erro** abre uma issue no GitHub com o endereço da página e o resultado.

## Como rodar (passo a passo)

O projeto foi testado com **Python 3.11.9 no Windows 11** e no Google Chrome. Os comandos abaixo são para o PowerShell. No macOS ou no Linux, o projeto não foi testado; lá, a ativação do ambiente virtual seria `source .venv/bin/activate`.

**1. Baixe o projeto** e entre na pasta dele:

```powershell
git clone https://github.com/rafaellaborges137-lang/detector-fake-news-ptb.git
cd detector-fake-news-ptb
```

Sem o Git instalado, use o botão **Code** e depois **Download ZIP** no GitHub, extraia o zip e abra o PowerShell na pasta extraída.

**2. Crie o ambiente virtual e instale as bibliotecas:**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Se o PowerShell bloquear o `Activate.ps1`, rode antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`. Isso vale só para aquela janela do PowerShell.

**3. Baixe os dados:**

```powershell
python scripts/baixar_dados.py
```

**4. Treine o modelo:**

```powershell
python scripts/treinar_modelo.py
```

O script gera `modelos/modelo_final.joblib` (o modelo, que fica fora do git) e atualiza `modelos/modelo_final.json` (limiar de confiança e métricas). No fim, ele mostra as métricas no terminal.

**5. (Opcional) Rode os testes:**

```powershell
python -m pytest
```

**6. Ligue a API** e deixe essa janela do PowerShell aberta enquanto usa a extensão:

```powershell
uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Para conferir, abra http://127.0.0.1:8000/saude no navegador. A resposta deve começar com `{"status":"ok"`.

**7. Instale a extensão:**

1. No Chrome, abra `chrome://extensions` (no Edge, `edge://extensions`; no Brave, `brave://extensions`).
2. Ative o **Modo do desenvolvedor**.
3. Clique em **Carregar sem compactação** e escolha a pasta `extensao` deste projeto. Escolha a própria pasta `extensao`, sem entrar nas pastas `icones` ou `fontes` que ficam dentro dela. É normal a janela de escolha mostrar só as pastas, sem os arquivos.

**8. Use:** abra uma notícia e clique no ícone da extensão, ou use o atalho `Alt + Shift + F`.

**Notebooks (opcional).** Com o ambiente virtual ativado, rode `jupyter notebook notebooks`. Ative o ambiente antes de abrir o Jupyter: sem isso, ele pode usar o Python do sistema, com outras versões das bibliotecas.

## Como a extensão funciona

- **Qual texto ela analisa.** Se houver um trecho selecionado na página (pelo menos 20 palavras do corpo da notícia), a extensão analisa esse trecho. Se não houver, ela pega sozinha os parágrafos da notícia, sem o título e sem os avisos do site (assinatura, "siga nosso canal", legendas de foto e chamadas para outras matérias).
- **Título fora da análise.** O modelo foi treinado só com o corpo das notícias. Se o trecho selecionado incluir o título ou o subtítulo, a extensão tira os dois antes de enviar.
- **O resultado.** O popup mostra **Falso** (alta probabilidade de desinformação), **Confiável** (baixa probabilidade de desinformação) ou **Não verificado** (evidências insuficientes), com a confiança do modelo. "Confiável" quer dizer apenas que o texto se parece com as notícias verdadeiras do corpus.
- **Detalhes da análise.** A lista mostra o que foi analisado (trecho selecionado ou texto da página), quantas palavras, a probabilidade de ser falsa e o período das notícias de treino.
- **Trechos curtos.** Se um trecho selecionado com menos de 100 palavras der "Não verificado", o popup sugere analisar a notícia inteira, porque trechos curtos dão menos certeza (veja [Notícias reais](#notícias-reais-07122026)).
- **Ver checagens.** O botão abre uma busca do Google pelo título da notícia em agências de checagem: Agência Lupa, Aos Fatos, Estadão Verifica, Fato ou Fake (g1), UOL Confere e Projeto Comprova.
- **Reportar erro.** O botão abre uma [issue](https://github.com/rafaellaborges137-lang/detector-fake-news-ptb/issues) neste repositório já preenchida com o endereço da página, o resultado e a confiança. Nada é enviado sozinho: a issue só é criada se você revisar e clicar para enviar, com a sua conta do GitHub.
- **Permissões.** A extensão só lê a aba quando você clica no ícone ou usa o atalho (permissões `activeTab` e `scripting`), e só pode enviar dados para a API local.
- **Acessibilidade.** Tema claro e escuro automático, navegação por teclado e resultado anunciado para leitores de tela.

Em sites só para assinantes, o texto pode não estar na página. Nesse caso, selecione o trecho que você consegue ler. O navegador também não deixa extensões lerem páginas internas (como `chrome://`), a loja de extensões e alguns PDFs.

## A API

A documentação interativa fica em http://127.0.0.1:8000/docs, onde dá para testar as rotas pelo navegador.

**`POST /analisar`** recebe `{"text": "..."}` com pelo menos 20 palavras e no máximo 50.000 caracteres. Resposta real para um texto de exemplo:

```json
{
  "classification": "verdadeira",
  "confidence": 0.99,
  "fake_probability": 0.01,
  "disclaimer": "Este resultado vem de um modelo estatístico treinado com notícias brasileiras publicadas principalmente entre 2016 e 2018 (Fake.br Corpus), em sua maioria sobre política. O modelo reconhece padrões de escrita; ele não verifica fatos. Não use este resultado como prova: confira a notícia em agências de checagem e em fontes confiáveis."
}
```

| Campo | Significado |
|---|---|
| `classification` | `"falsa"`, `"verdadeira"` ou `"nao_verificado"` (quando a confiança fica abaixo do limiar de 0,80). |
| `confidence` | Probabilidade da classe mais provável, de 0,5 a 0,99. |
| `fake_probability` | Probabilidade de a notícia ser falsa, de 0,01 a 0,99. A API nunca mostra 0% nem 100%. |
| `disclaimer` | Aviso sobre os limites do modelo. |

Os erros sempre voltam com o código 422 e uma frase em português, por exemplo `{"detail": "O texto tem 3 palavras. Selecione pelo menos 20 palavras."}`.

**`GET /saude`** diz se a API está no ar e mostra o limiar e a data de treino do modelo.

O CORS só libera extensões do Chrome (`chrome-extension://`). Uma página qualquer da internet não consegue ler as respostas da API.

## Dados

O [Fake.br Corpus](https://github.com/roneysco/Fake.br-Corpus) tem 7.200 notícias em português: 3.600 falsas e 3.600 verdadeiras, organizadas em pares. Cada notícia falsa tem uma verdadeira sobre o mesmo assunto, com o mesmo número de arquivo.

Preparação (notebook 01 e `src/dados.py`):

1. **Versão normalizada por tamanho.** No corpus completo, as falsas são bem mais curtas (mediana de 157 palavras, contra 918 nas verdadeiras), e um modelo poderia aprender "texto curto, então é falso". Na versão normalizada, o texto mais longo de cada par foi cortado, e as medianas ficam em 157 e 158 palavras.
2. **Sem título e sem subtítulo.** O corpus não separa o título do corpo. A função `remover_titulo` corta o cabeçalho com a mesma regra nas duas classes. Conferindo com o endereço de cada notícia, os textos que começavam com as palavras do título caíram de 91,5% para 0,2% nas falsas e de 58,6% para 0,3% nas verdadeiras.
3. **Textos curtos e repetidos.** 176 textos ficaram com menos de 20 palavras no corpo e foram descartados. Também saiu uma cópia de um corpo repetido. Sobraram 7.023 notícias.
4. **Divisão por par.** As duas notícias de um par ficam sempre no mesmo conjunto, para o modelo não ver no treino o assunto de uma notícia de teste. A divisão também é estratificada e usa semente fixa (42).

| Conjunto | Notícias | Uso |
|---|---|---|
| Treino (70%) | 4.916 | O modelo aprende com estas notícias. |
| Validação (15%) | 1.053 | Todas as escolhas: hiperparâmetros, calibração, modelo e limiar. |
| Teste (15%) | 1.054 | Usado uma única vez, no fim, para medir o desempenho. |

## Modelo

O pipeline tem três passos, salvos juntos num único arquivo:

1. **Limpeza:** minúsculas, sem links e sem números. Os números saem porque as classes são de anos diferentes, e o modelo poderia usar "2016" ou "2018" como atalho.
2. **TF-IDF** de palavras e pares de palavras: transforma cada texto num vetor de números.
3. **Regressão Logística** (C = 100), com as probabilidades **calibradas pelo método sigmoid**. A calibração usa 5 dobras do treino, também separadas por par.

**Por que este modelo.** O projeto começou com um Naive Bayes Multinomial calibrado, comparado com uma Regressão Logística como referência (notebook 02). A Regressão Logística foi melhor em todas as métricas, na validação e no teste, e virou o modelo final. A validação preferia a calibração isotonic, mas ela dava probabilidade exatamente 0 ou 1 para cerca de 25% das notícias do teste. A sigmoid nunca chega a esses extremos, com Brier quase igual na validação (0,0467 contra 0,0461).

**Limiar de confiança (notebook 03).** Na validação, o modelo foi avaliado em cada faixa de confiança. Ele só responde nas faixas em que acertou pelo menos 80% das notícias (4 de cada 5). Abaixo disso, a resposta é "não verificado". As faixas abaixo de 0,8 ficaram entre 65% e 75% de acerto, e as faixas a partir de 0,8 passaram de 86%. Por isso o limiar ficou em **0,80**.

## Resultados

Todos os números abaixo vêm de execuções reais, registradas nos notebooks e em [`modelos/modelo_final.json`](modelos/modelo_final.json). O teste `python -m pytest -m lento` confere se o modelo salvo reproduz exatamente as métricas desse arquivo.

### Modelo final no conjunto de teste

| | Sem limiar (responde tudo) | Com limiar de 0,80 |
|---|---|---|
| Notícias respondidas | 1.054 de 1.054 (100%) | 880 de 1.054 (83,5%) |
| Acurácia | 90,6% | 95,6% |
| Precisão (falsa) | 89,5% | 96,4% |
| Recall (falsa) | 92,1% | 94,9% |
| F1 (falsa) | 0,908 | 0,957 |
| Brier score (quanto menor, melhor) | 0,068 | |

A classe positiva é "falsa": a precisão diz quantas das notícias chamadas de falsas eram falsas, e o recall diz quantas das falsas o modelo encontrou.

Respostas do modelo no teste, com o limiar:

| Classe real | Respondeu "falsa" | Respondeu "verdadeira" | "Não verificado" |
|---|---|---|---|
| Falsa (530) | 431 | 23 | 76 |
| Verdadeira (524) | 16 | 410 | 98 |

Ou seja, 16 das 524 notícias verdadeiras (3,1%) foram chamadas de falsas, e 23 das 530 falsas (4,3%) foram chamadas de verdadeiras.

Na validação, o modelo tinha acertado 94,0% respondendo tudo. A queda para 90,6% no teste é esperada, porque todas as escolhas foram feitas olhando a validação. A estimativa honesta é a do teste.

### Acerto por faixa de confiança

| Faixa de confiança | Validação: notícias | Validação: acerto | Teste: notícias | Teste: acerto |
|---|---|---|---|---|
| 0,5 a 0,6 | 43 | 65,1% | 59 | 55,9% |
| 0,6 a 0,7 | 48 | 75,0% | 45 | 57,8% |
| 0,7 a 0,8 | 57 | 70,2% | 70 | 78,6% |
| 0,8 a 0,9 | 98 | 86,7% | 96 | 85,4% |
| 0,9 a 1,0 | 807 | 99,3% | 784 | 96,8% |

O limiar foi escolhido na validação, e o mesmo padrão se manteve no teste: abaixo de 0,8, o acerto fica longe dos 80%.

### Comparação de modelos no conjunto de teste (notebook 02)

| Modelo | Acurácia | F1 (falsa) | Brier |
|---|---|---|---|
| Só o tamanho do texto (referência) | 54,1% | 0,555 | 0,247 |
| Naive Bayes, sem calibração | 88,2% | 0,883 | 0,109 |
| Naive Bayes, calibrado (isotonic) | 88,4% | 0,885 | 0,089 |
| Regressão Logística, sem calibração | 90,6% | 0,908 | 0,068 |
| Regressão Logística, calibrada (isotonic) | 91,2% | 0,912 | 0,067 |
| **Modelo final:** Regressão Logística, calibrada (sigmoid) | 90,6% | 0,908 | 0,068 |

A linha "só o tamanho do texto" mostra que o tamanho sozinho acerta pouco mais que um chute, então os modelos usam o conteúdo. A calibração foi essencial para o Naive Bayes: sem ela, 95,4% das previsões no teste ficavam abaixo de 5% ou acima de 95%.

### Notícias reais (07/12/2026)

Para ver o comportamento fora do corpus, a extensão leu 15 notícias recentes de cinco sites (Agência Brasil, CNN Brasil, Folha de S.Paulo, g1 e Metrópoles), com a mesma função de leitura que usa no navegador. Todas eram notícias de veículos jornalísticos.

- **Página inteira:** em 13 páginas havia texto. O modelo respondeu "verdadeira" em 12 e "falsa" em 1: uma notícia de celebridades do Metrópoles, de 127 palavras, com 85,7% de confiança. É um erro do modelo.
- **Sites de assinante:** nas 2 notícias da Folha, o texto não estava na página. Nesse caso, a extensão não analisa nada e pede para a pessoa selecionar o trecho que consegue ler.
- **Avisos do site:** numa primeira versão, avisos como "siga nosso canal" e legendas de foto entravam no texto e faziam notícias verdadeiras parecerem falsas. A leitura da página passou a ignorar esses avisos.

Trechos menores, simulando o que a pessoa seleciona nessas mesmas notícias:

| Trecho analisado | Trechos | Mediana de palavras | "Verdadeira" | "Não verificado" | "Falsa" (erro) |
|---|---|---|---|---|---|
| 1 parágrafo (com pelo menos 20 palavras) | 93 | 36 | 62,4% | 31,2% | 6,5% |
| 3 parágrafos seguidos | 73 | 108 | 72,6% | 24,7% | 2,7% |
| Página inteira | 13 | 232 | 92,3% | 0,0% | 7,7% |

Quanto menor o trecho, mais "não verificado" e mais erros. Por isso a extensão analisa a página inteira quando nada está selecionado, e sugere isso quando um trecho curto não dá resultado.

Esse teste foi feito uma única vez e não faz parte dos testes automáticos, porque as páginas de notícia mudam com o tempo. A amostra é pequena e só tinha notícias de jornais: ela não mede se o modelo reconhece as fake news que circulam hoje.

## Limitações

- **O modelo não verifica fatos.** Ele compara o jeito de escrever com o das notícias do corpus. Uma frase inventada para este README, sem nenhum fato real ("A prefeitura informou nesta segunda-feira que as obras de recuperação da avenida principal devem terminar em março..."), recebe 99% de chance de ser verdadeira.
- **Viés do corpus e atalhos de fonte.** As falsas e as verdadeiras vêm de sites diferentes, e o modelo aprende marcas desses sites, e não só padrões de escrita. Exemplos no corpus preparado: "eldorado" aparece em 134 verdadeiras e 3 falsas; "principais notícias", em 107 verdadeiras e nenhuma falsa; "diário do brasil", em 123 falsas e nenhuma verdadeira; "leia também", em 205 falsas e 8 verdadeiras. Na prática, o modelo separa em parte o "estilo de grande jornal" do "estilo de site partidário". Uma notícia falsa escrita no estilo de jornal tende a passar como verdadeira.
- **Temas concentrados em política.** Política é 58,2% do corpus, seguida de TV e celebridades (21,2%) e sociedade e cotidiano (17,8%). Ciência e tecnologia, economia e religião somam menos de 3%. Em outros temas, o modelo tem pouca base.
- **Período de 2016 a 2018.** 95,7% das notícias são desses três anos, e as classes têm períodos diferentes: 89,0% das falsas são de 2016 e 2017, e 89,9% das verdadeiras são de 2017 e 2018. A limpeza tira os números, mas nomes e acontecimentos de cada época continuam no texto, e o modelo pode usá-los como atalho. Assuntos e jeitos de escrever mais recentes não estão no treino.
- **Pequena diferença de tamanho.** Tirar o cabeçalho remove mais palavras das verdadeiras, que costumam ter subtítulo. Sem o cabeçalho, a mediana ficou em 143 palavras nas falsas e 126 nas verdadeiras. O efeito medido é pequeno: só o tamanho acerta 54,1% no teste.
- **A remoção do título é uma regra aproximada.** Alguns subtítulos sem separador continuam no corpo, e as notícias sem título perdem a primeira frase.
- **Divisão por par.** Ela evita que o assunto de uma notícia de teste apareça no treino, mas muda a tarefa. Compare estes números com outros trabalhos sobre o Fake.br com cuidado, porque eles podem ter usado outra divisão e outra preparação dos textos.
- **Calibração sigmoid.** Ela custou um pouco de acurácia no teste (90,6%, contra 91,2% com a isotonic), em troca de nunca responder 0% ou 100%.
- **Trechos curtos dão menos certeza,** e sites só para assinantes podem não ter o texto na página (veja [Notícias reais](#notícias-reais-07122026)).
- **Só português do Brasil e só no computador local.** A API não foi feita para rodar num servidor público.
- **Licença do corpus.** Não encontrei licença no repositório do Fake.br Corpus: não há arquivo de licença, e o README do corpus só pede a citação dos artigos. Por isso, os dados não são copiados para este repositório; o script baixa o corpus direto do repositório oficial.

## Testes automatizados

Com o ambiente virtual ativado, na raiz do projeto:

```powershell
python -m pytest
```

São 60 testes rápidos: validação do texto, regras de classificação (limiar de confiança e probabilidades entre 1% e 99%), mensagens de erro, limite de tamanho e CORS da API, além da escolha do limiar e da leitura dos metadados do corpus. A maioria usa um modelo falso, então roda mesmo sem o modelo treinado. Os testes com o modelo real são pulados se `modelos/modelo_final.joblib` não existir.

Um teste extra refaz a divisão dos dados e confere se o modelo salvo reproduz as métricas gravadas em `modelos/modelo_final.json`. Ele lê o corpus inteiro e pode levar alguns minutos, por isso fica fora da rodada normal:

```powershell
python -m pytest -m lento
```

## Estrutura do repositório

| Caminho | Conteúdo |
|---|---|
| `notebooks/` | Exploração dos dados, comparação de modelos e escolha do limiar |
| `src/` | Carga e preparação dos dados, limpeza, treino e predição |
| `scripts/` | Download dos dados e treino do modelo final |
| `modelos/` | `modelo_final.json` (métricas e limiar); o `.joblib` é gerado localmente |
| `api/` | API em FastAPI |
| `extensao/` | Extensão do Chrome (Manifest V3) |
| `tests/` | Testes automatizados com pytest |
| `dados/` | Criada pelo script de download; fica fora do git |
| `imagens/` | Banner, cartão final e botões deste README |

## Créditos

**Fake.br Corpus.** Este projeto usa o [Fake.br Corpus](https://github.com/roneysco/Fake.br-Corpus). Os autores pedem a citação dos artigos:

- Monteiro R.A., Santos R.L.S., Pardo T.A.S., de Almeida T.A., Ruiz E.E.S., Vale O.A. (2018). *Contributions to the Study of Fake News in Portuguese: New Corpus and Automatic Detection Results.* In: Villavicencio A. et al. (eds) Computational Processing of the Portuguese Language. PROPOR 2018. Lecture Notes in Computer Science, vol 11122. Springer, Cham.
- Silva, Renato M., Santos R.L.S., Almeida T.A., Pardo T.A.S. (2020). *Towards Automatically Filtering Fake News in Portuguese.* Expert Systems with Applications, vol 146, p. 113199. https://doi.org/10.1016/j.eswa.2020.113199

**Fonte Inter.** A extensão usa a fonte [Inter](https://github.com/rsms/inter), distribuída sob a SIL Open Font License 1.1 (licença em `extensao/fontes/LICENSE-Inter.txt`).

**Imagens do README.** O banner, o cartão final e os botões seguem a identidade visual do [meu portfólio](https://rafaellaborges137-lang.github.io) e usam as fontes [Bungee](https://fonts.google.com/specimen/Bungee), [Pinyon Script](https://fonts.google.com/specimen/Pinyon+Script) e [Poppins](https://fonts.google.com/specimen/Poppins), distribuídas sob a SIL Open Font License 1.1. O texto das imagens foi convertido em contornos, então elas aparecem iguais em qualquer computador.

## Origem

Este projeto nasceu no desafio em grupo de Fake News (Grupo 2) da Residência em IA, no qual a autora desenvolveu o modelo Naive Bayes calibrado. Esta é uma versão individual, com todo o código escrito do zero.

<br>

<div align="center">

<img src="imagens/contato.svg" width="100%" alt="Vamos conversar? Este projeto faz parte do meu portfólio de IA aplicada.">

<a href="https://rafaellaborges137-lang.github.io"><img src="imagens/botao-portfolio.svg" height="52" alt="Ver portfólio"></a>&nbsp;&nbsp;<a href="https://www.linkedin.com/in/rafaella-borges-031603211"><img src="imagens/botao-linkedin.svg" height="52" alt="LinkedIn"></a>&nbsp;&nbsp;<a href="https://github.com/rafaellaborges137-lang"><img src="imagens/botao-github.svg" height="52" alt="GitHub"></a>

</div>
