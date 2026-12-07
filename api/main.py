"""
API do detector de fake news.

Como rodar (na raiz do projeto, com o ambiente virtual ativado):
    uvicorn api.main:app --host 127.0.0.1 --port 8000

Documentação interativa (para testar no navegador): http://127.0.0.1:8000/docs

Rotas:
    GET  /saude     diz se a API está no ar e qual limiar o modelo usa
    POST /analisar  recebe {"text": "..."} e devolve a classificação
"""

from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.dados import MINIMO_PALAVRAS
from src.predict import TextoInvalido, analisar_texto, carregar_modelo

# Limite de tamanho do texto, para a API não travar com textos gigantes
MAXIMO_CARACTERES = 50_000

# Aviso que acompanha toda resposta
AVISO = (
    "Este resultado vem de um modelo estatístico treinado com notícias brasileiras "
    "publicadas principalmente entre 2016 e 2018 (Fake.br Corpus), em sua maioria sobre política. "
    "O modelo reconhece padrões de escrita; ele não verifica fatos. "
    "Não use este resultado como prova: confira a notícia em agências de checagem e em fontes confiáveis."
)

# CORS: só extensões do Chrome podem ler as respostas da API.
# O endereço de uma extensão é "chrome-extension://" seguido de um id de 32 letras (de "a" a "p").
ORIGENS_PERMITIDAS = r"chrome-extension://[a-p]{32}"


class PedidoAnalise(BaseModel):
    """Corpo do pedido para POST /analisar."""

    text: str = Field(
        description=f"Trecho do corpo da notícia, com pelo menos {MINIMO_PALAVRAS} palavras.",
        examples=["Cole aqui um trecho do corpo da notícia, com pelo menos vinte palavras, para o modelo analisar."],
    )


class RespostaAnalise(BaseModel):
    """Resposta de POST /analisar."""

    classification: Literal["falsa", "verdadeira", "nao_verificado"] = Field(
        description='"nao_verificado" quando a confiança fica abaixo do limiar do modelo.'
    )
    confidence: float = Field(description="Probabilidade da classe mais provável, de 0,5 a 0,99.")
    fake_probability: float = Field(description="Probabilidade de a notícia ser falsa, de 0,01 a 0,99.")
    disclaimer: str = Field(description="Aviso sobre os limites do modelo.")


class RespostaErro(BaseModel):
    """Formato das mensagens de erro de validação do texto."""

    detail: str


@asynccontextmanager
async def ciclo_de_vida(app):
    """Carrega o modelo uma vez, quando a API sobe. Se o arquivo não existir, a API nem inicia."""
    carregar_modelo()
    yield


app = FastAPI(
    title="Detector de Fake News em Português",
    description="Classifica trechos de notícias como possivelmente falsos ou verdadeiros, a partir de padrões de escrita.",
    version="1.0.0",
    lifespan=ciclo_de_vida,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=ORIGENS_PERMITIDAS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(RequestValidationError)
def pedido_mal_formado(request: Request, erro: RequestValidationError):
    """
    JSON fora do formato esperado (sem o campo "text", ou "text" que não é texto).
    Troca a lista técnica de erros do FastAPI por uma frase em português,
    no mesmo formato dos outros erros: {"detail": "..."}.
    """
    return JSONResponse(
        status_code=422,
        content={"detail": 'Envie um JSON no formato {"text": "..."}, com o texto da notícia.'},
    )


@app.get("/saude")
def saude():
    """Confirma que a API está no ar e mostra informações básicas do modelo."""
    _, info = carregar_modelo()
    return {
        "status": "ok",
        "limiar_confianca": info["limiar_confianca"],
        "modelo_treinado_em": info["treinado_em"],
    }


@app.post(
    "/analisar",
    response_model=RespostaAnalise,
    responses={422: {"model": RespostaErro, "description": "Texto vazio, curto ou longo demais."}},
)
def analisar(pedido: PedidoAnalise):
    """Analisa um trecho de notícia e devolve a classificação, a confiança e um aviso."""
    if len(pedido.text) > MAXIMO_CARACTERES:
        limite = f"{MAXIMO_CARACTERES:,}".replace(",", ".")  # 50000 vira "50.000"
        raise HTTPException(
            status_code=422,
            detail=f"O texto tem mais de {limite} caracteres. Selecione um trecho menor.",
        )

    try:
        resultado = analisar_texto(pedido.text)
    except TextoInvalido as erro:
        raise HTTPException(status_code=422, detail=str(erro))

    return RespostaAnalise(**resultado, disclaimer=AVISO)
