/*
  Lógica do popup da extensão.

  1. Ao abrir, lê o texto selecionado na aba atual.
  2. Se houver texto suficiente, envia para a API local e mostra o resultado.
  3. A caixa de texto permite colar ou editar o texto e analisar de novo.

  A API precisa estar ligada no computador:
      uvicorn api.main:app --host 127.0.0.1 --port 8000
*/

const ENDERECO_API = "http://127.0.0.1:8000";
const MINIMO_PALAVRAS = 20; // o mesmo mínimo da API
const TEMPO_LIMITE_MS = 15000; // desiste se a API não responder em 15 segundos

// Como mostrar cada resposta da API. O símbolo e o rótulo garantem que o
// resultado não dependa só da cor.
const RESULTADOS = {
  falsa: {
    rotulo: "Possivelmente falsa",
    icone: "⚠",
    classe: "falsa",
    explicacao: "A escrita deste texto se parece com a das notícias falsas usadas no treino do modelo.",
  },
  verdadeira: {
    rotulo: "Possivelmente verdadeira",
    icone: "✓",
    classe: "verdadeira",
    explicacao: "A escrita deste texto se parece com a das notícias verdadeiras usadas no treino do modelo.",
  },
  nao_verificado: {
    rotulo: "Não verificado",
    icone: "?",
    classe: "nao-verificado",
    explicacao: "O modelo não teve confiança suficiente para opinar sobre este texto.",
  },
};

// Elementos da página
const status = document.getElementById("status");
const resultado = document.getElementById("resultado");
const resultadoIcone = document.getElementById("resultado-icone");
const resultadoRotulo = document.getElementById("resultado-rotulo");
const resultadoExplicacao = document.getElementById("resultado-explicacao");
const confianca = document.getElementById("confianca");
const probFalsa = document.getElementById("prob-falsa");
const aviso = document.getElementById("aviso");
const formulario = document.getElementById("formulario");
const caixaTexto = document.getElementById("texto");
const contador = document.getElementById("contador");
const botao = document.getElementById("botao");

function contarPalavras(texto) {
  return texto.trim().split(/\s+/).filter(Boolean).length;
}

function emPorcentagem(valor) {
  return `${Math.round(valor * 100)}%`;
}

function atualizarContador() {
  const quantidade = contarPalavras(caixaTexto.value);
  contador.textContent = quantidade === 1 ? "1 palavra" : `${quantidade} palavras`;
}

function mostrarStatus(mensagem, tipo = "info") {
  status.textContent = mensagem;
  status.dataset.tipo = tipo;
}

// Lê o texto selecionado na aba atual.
// A permissão "activeTab" só vale depois que a usuária clica no ícone (ou usa o atalho).
async function lerTextoSelecionado() {
  try {
    const [aba] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!aba || aba.id === undefined) {
      return "";
    }
    const [execucao] = await chrome.scripting.executeScript({
      target: { tabId: aba.id },
      func: () => window.getSelection().toString(),
    });
    return (execucao && execucao.result ? execucao.result : "").trim();
  } catch (erro) {
    // Algumas páginas não deixam extensões lerem o conteúdo (ex.: páginas internas do navegador e PDFs)
    return "";
  }
}

// Coloca a resposta da API na tela. Usa textContent (e não innerHTML) para nunca
// interpretar o conteúdo como código.
function mostrarResultado(dados) {
  const info = RESULTADOS[dados.classification];
  if (!info) {
    mostrarStatus("A API devolveu uma resposta inesperada.", "erro");
    return;
  }

  resultado.className = `resultado ${info.classe}`;
  resultadoIcone.textContent = info.icone;
  resultadoRotulo.textContent = info.rotulo;
  resultadoExplicacao.textContent = info.explicacao;
  confianca.textContent = emPorcentagem(dados.confidence);
  probFalsa.textContent = emPorcentagem(dados.fake_probability);
  aviso.textContent = dados.disclaimer;
  resultado.hidden = false;

  // Frase para o leitor de tela anunciar (fica escondida visualmente, pois o cartão já mostra tudo)
  mostrarStatus(`Resultado: ${info.rotulo}. Confiança do modelo: ${emPorcentagem(dados.confidence)}.`, "sucesso");
  // Leva o foco ao resultado, para quem usa teclado ou leitor de tela
  resultado.focus();
}

async function analisar(texto) {
  resultado.hidden = true;

  const quantidade = contarPalavras(texto);
  if (quantidade < MINIMO_PALAVRAS) {
    mostrarStatus(
      `O texto tem ${quantidade} ${quantidade === 1 ? "palavra" : "palavras"}. Selecione ou cole pelo menos ${MINIMO_PALAVRAS}.`,
      "erro"
    );
    caixaTexto.focus();
    return;
  }

  botao.disabled = true;
  botao.textContent = "Analisando...";
  mostrarStatus("Analisando o texto...");

  const controle = new AbortController();
  const cronometro = setTimeout(() => controle.abort(), TEMPO_LIMITE_MS);

  try {
    const resposta = await fetch(`${ENDERECO_API}/analisar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: texto }),
      signal: controle.signal,
    });
    const dados = await resposta.json().catch(() => ({}));

    if (!resposta.ok) {
      // A API sempre manda o motivo do erro como frase em "detail"
      const motivo = typeof dados.detail === "string" ? dados.detail : `A API respondeu com erro ${resposta.status}.`;
      mostrarStatus(motivo, "erro");
      return;
    }
    mostrarResultado(dados);
  } catch (erro) {
    mostrarStatus(
      "Não foi possível falar com a API local. Confira se ela está ligada: " +
        "uvicorn api.main:app --host 127.0.0.1 --port 8000",
      "erro"
    );
  } finally {
    clearTimeout(cronometro);
    botao.disabled = false;
    botao.textContent = "Analisar";
    // O botão perde o foco enquanto fica desativado; devolve o foco a ele se ninguém mais o recebeu
    if (document.activeElement === document.body) {
      botao.focus();
    }
  }
}

// Eventos do formulário
formulario.addEventListener("submit", (evento) => {
  evento.preventDefault();
  analisar(caixaTexto.value);
});

caixaTexto.addEventListener("input", atualizarContador);

caixaTexto.addEventListener("keydown", (evento) => {
  if (evento.key === "Enter" && (evento.ctrlKey || evento.metaKey)) {
    evento.preventDefault();
    formulario.requestSubmit();
  }
});

// Ao abrir o popup: pega a seleção e já analisa
async function iniciar() {
  const selecionado = await lerTextoSelecionado();
  caixaTexto.value = selecionado;
  atualizarContador();

  if (selecionado) {
    await analisar(selecionado);
  } else {
    mostrarStatus("Nenhum texto selecionado. Selecione um trecho na página ou cole o texto abaixo.");
    caixaTexto.focus();
  }
}

iniciar();
