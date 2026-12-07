/* =========================================================
   Verificador de notícias: lógica do popup

   1. Ao abrir, lê a aba atual: endereço, título da notícia, texto
      selecionado e parágrafos do corpo.
   2. Envia o texto para a API local (POST /analisar). Se houver
      texto selecionado, ele é usado (sem o título e o subtítulo);
      se não, os parágrafos da página.
   3. Passa a resposta por adaptarRespostaApi() e depois por renderizar(),
      com a lista "Detalhes da análise" montada por montarDetalhes().

   A API precisa estar ligada no computador:
       uvicorn api.main:app --host 127.0.0.1 --port 8000
   ========================================================= */
"use strict";

const ENDERECO_API = "http://127.0.0.1:8000";
const TEMPO_LIMITE_MS = 15000;      // desiste se a API não responder em 15 segundos
const MAXIMO_CARACTERES = 50000;    // o mesmo limite da API
const MINIMO_PALAVRAS = 20;         // o mesmo mínimo da API
// Abaixo disso, um trecho selecionado é "curto". Em notícias reais (teste de
// 07/12/2026), trechos de 1 ou 2 parágrafos ficaram "Não verificado" bem mais
// vezes do que a notícia inteira.
const PALAVRAS_TRECHO_CURTO = 100;
const PALAVRAS_NA_BUSCA = 12;       // quantas palavras do título vão para a busca de checagens
const MINIMO_PALAVRAS_CABECALHO = 4; // cabeçalhos mais curtos (ex.: nome do site) não são tirados da seleção

// Endereço do repositório do projeto no GitHub, usado pelo botão "Reportar erro".
// Enquanto estiver vazio, o botão fica escondido.
// Exemplo: "https://github.com/seu-usuario/nome-do-repositorio"
const ENDERECO_REPOSITORIO = "";

// Sites usados no botão "Ver checagens" (endereços conferidos em 07/12/2026)
const SITES_DE_CHECAGEM = [
  "agencialupa.org",                 // Agência Lupa
  "aosfatos.org",                    // Aos Fatos
  "estadao.com.br/estadao-verifica", // Estadão Verifica
  "g1.globo.com/fato-ou-fake",       // Fato ou Fake (g1)
  "noticias.uol.com.br/confere",     // UOL Confere
  "projetocomprova.com.br",          // Projeto Comprova
];

/* Textos e ícones de cada status (iguais ao Figma).
   "carregando" e "erro" usam o mesmo cartão, com as cores neutras. */
const STATUS = {
  "falso": {
    rotulo: "Falso",
    icone: "status-falso",
    titulo: "Alta probabilidade de desinformação",
    botaoPrincipal: "Ver checagens",
  },
  "suspeito": {
    // Faz parte do design, mas o modelo atual não tem essa categoria
    rotulo: "Suspeito",
    icone: "status-suspeito",
    titulo: "Indícios de possível desinformação",
    botaoPrincipal: "Ver checagens",
  },
  "nao-verificado": {
    rotulo: "Não verificado",
    icone: "status-nao-verificado",
    titulo: "Evidências insuficientes para avaliar",
    botaoPrincipal: "Ver checagens",
  },
  "confiavel": {
    rotulo: "Confiável",
    icone: "status-confiavel",
    titulo: "Baixa probabilidade de desinformação",
    // A API não devolve fontes, então o botão também leva às checagens
    botaoPrincipal: "Ver checagens",
  },
  "carregando": {
    rotulo: "Analisando",
    icone: null,
    titulo: "Lendo o texto da página",
    semConfianca: true,
  },
  "erro": {
    rotulo: "Erro",
    icone: "informacao",
    titulo: "Não foi possível analisar",
    semConfianca: true,
  },
};

/* Ícones disponíveis para a lista de detalhes (arquivos da pasta icones/). */
const ICONES_SINAIS = [
  "megafone", "usuario-ausente", "historico", "link",
  "busca", "documento", "usuario", "check-circulo",
];

const $ = (id) => document.getElementById(id);

// Guarda o que foi lido da aba e a última resposta, para os botões usarem
const pagina = { url: "", titulo: "", texto: "" };
let ultimoResultado = null;

/**
 * Atualiza o popup com um resultado.
 * @param {{status: string, confianca: number|null, url: string,
 *          sinais: {icone: string, texto: string}[],
 *          titulo?: string, detalhe?: string}} resultado
 *   status: "falso" | "suspeito" | "nao-verificado" | "confiavel" | "carregando" | "erro"
 *   confianca: de 0 a 100, ou null quando não houver
 *   titulo e detalhe: textos próprios (usados nos erros)
 */
function renderizar(resultado) {
  const status = STATUS[resultado.status] ? resultado.status : "erro";
  const config = STATUS[status];

  $("popup").dataset.status = status;

  // URL: textContent evita que um texto da página vire código
  const url = resultado.url || "";
  $("url-pagina").textContent = url;
  $("url-pagina").title = url;

  // Selo e título
  const iconeStatus = $("icone-status");
  iconeStatus.className = config.icone ? `icone icone-14 icone-${config.icone}` : "icone icone-14";
  iconeStatus.hidden = !config.icone;
  $("rotulo-status").textContent = config.rotulo;
  $("titulo-veredito").textContent = resultado.titulo || config.titulo;

  const detalhe = $("detalhe-veredito");
  detalhe.textContent = resultado.detalhe || "";
  detalhe.hidden = !resultado.detalhe;

  // Confiança e barra
  const temConfianca = typeof resultado.confianca === "number" && !config.semConfianca;
  const barra = $("barra");
  if (temConfianca) {
    const pct = Math.round(Math.min(100, Math.max(0, resultado.confianca)));
    $("texto-confianca").textContent = `Confiança ${pct}%`;
    barra.hidden = false;
    barra.setAttribute("aria-valuenow", String(pct));
    $("barra-preenchimento").style.setProperty("--confianca", `${pct}%`);
  } else {
    $("texto-confianca").textContent = config.semConfianca ? "" : "Confiança indisponível";
    barra.hidden = true;
  }

  // Botões: só aparecem quando há um resultado do modelo
  $("acoes").hidden = !config.botaoPrincipal;
  if (config.botaoPrincipal) {
    $("botao-principal").textContent = config.botaoPrincipal;
  }

  // Lista "Detalhes da análise" (usa o visual dos "sinais" do Figma); some quando está vazia
  const itens = (resultado.sinais || []).map((sinal) => {
    const li = document.createElement("li");
    li.className = "sinal";

    const icone = document.createElement("span");
    const nomeIcone = ICONES_SINAIS.includes(sinal.icone) ? sinal.icone : "documento";
    icone.className = `icone icone-16 icone-${nomeIcone}`;
    icone.setAttribute("aria-hidden", "true");

    const texto = document.createElement("span");
    texto.textContent = String(sinal.texto ?? "");

    li.append(icone, texto);
    return li;
  });
  $("lista-sinais").replaceChildren(...itens);
  $("secao-sinais").hidden = itens.length === 0;
}

/**
 * Converte a resposta da API para o formato de renderizar().
 * A API devolve:
 *   classification: "falsa" | "verdadeira" | "nao_verificado"
 *   confidence: de 0 a 1 (probabilidade da classe mais provável)
 *   fake_probability: de 0 a 1
 *   disclaimer: aviso sobre os limites do modelo
 * Devolve null se a resposta não tiver esse formato.
 */
function adaptarRespostaApi(resposta, url) {
  const mapaClassificacao = {
    falsa: "falso",
    verdadeira: "confiavel",
    nao_verificado: "nao-verificado",
  };

  const status = mapaClassificacao[resposta && resposta.classification];
  if (!status || typeof resposta.confidence !== "number") {
    return null;
  }

  let confianca = resposta.confidence * 100; // a API manda de 0 a 1; o popup mostra de 0 a 100
  let probabilidadeFalsa = typeof resposta.fake_probability === "number" ? resposta.fake_probability * 100 : null;

  // "Não verificado" quer dizer confiança abaixo do limiar (80%). Arredondar 79,96%
  // daria "80%", então aqui os valores são arredondados para baixo
  if (status === "nao-verificado") {
    confianca = Math.floor(confianca);
    if (probabilidadeFalsa !== null) {
      probabilidadeFalsa = probabilidadeFalsa >= 50 ? confianca : 100 - confianca;
    }
  }

  return {
    status,
    confianca,
    probabilidadeFalsa,
    url,
    sinais: [], // a API não devolve sinais; o popup preenche com montarDetalhes()
  };
}

/* Tema: segue o claro ou escuro do sistema. */
function aplicarTema() {
  const escuro = window.matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.dataset.tema = escuro ? "escuro" : "claro";
}

/* ---------- Leitura da página ---------- */

/**
 * Roda DENTRO da página da notícia, por isso não usa nada de fora desta função.
 * Devolve o texto selecionado, o título e os parágrafos do corpo da notícia.
 */
function extrairDaPagina() {
  const limpar = (texto) => (texto || "").replace(/\s+/g, " ").trim();
  const contarPalavras = (texto) => texto.split(" ").filter(Boolean).length;
  const lerMeta = (seletor) => {
    const elemento = document.querySelector(seletor);
    return elemento ? limpar(elemento.getAttribute("content")) : "";
  };

  const selecao = window.getSelection().toString().trim();

  const h1 = document.querySelector("h1");
  const tituloH1 = h1 ? limpar(h1.innerText) : "";
  const titulo = tituloH1 || lerMeta('meta[property="og:title"]') || limpar(document.title);

  // Título e subtítulo da notícia, em todas as formas que a página oferece
  // (muitos sites colocam o subtítulo na descrição da página).
  // Eles ficam fora da análise, porque o modelo foi treinado só com o corpo.
  const cabecalhos = [
    tituloH1,
    lerMeta('meta[property="og:title"]'),
    lerMeta('meta[property="og:description"]'),
    lerMeta('meta[name="description"]'),
  ].filter((texto, posicao, lista) => texto && lista.indexOf(texto) === posicao);

  // Partes da página que não são o corpo da notícia: fotos e legendas, caixas
  // laterais, menus, rodapés, listas ("entenda o caso", outras notícias),
  // "leia também", newsletter e comentários
  const FORA_DO_CORPO = [
    "figure", "figcaption", "aside", "nav", "footer", "li", "a",
    "[class*='relacionad']", "[class*='related']", "[class*='newsletter']",
    "[class*='comment']", "[class*='coment']",
  ].join(", ");

  // O parágrafo está dentro de uma dessas partes? Só contam as partes que ficam
  // DENTRO da raiz (o <article>, o <main> ou o <body>): uma classe como
  // "has-comments" no <body> ou no próprio <article> não pode esconder a notícia inteira.
  const estaForaDoCorpo = (p, raiz) => {
    const parte = p.closest(FORA_DO_CORPO);
    return parte !== null && parte !== raiz && raiz.contains(parte);
  };

  // Parágrafo que é quase todo link costuma ser título de outra notícia
  const quaseTodoLink = (p) => {
    const total = limpar(p.innerText).length;
    const emLinks = Array.from(p.querySelectorAll("a")).reduce((soma, a) => soma + limpar(a.innerText).length, 0);
    return total > 0 && emLinks / total >= 0.5;
  };

  // Avisos do site que aparecem no meio do texto. Eles não fazem parte da
  // notícia e, nos testes com notícias reais, faziam o modelo errar.
  // São frases inteiras de aviso, e não palavras soltas como "WhatsApp",
  // porque notícias (inclusive falsas) também falam de WhatsApp e redes sociais.
  const AVISO_DO_SITE = new RegExp([
    "acesse o canal", "seguir o canal", "siga o canal", "siga o perfil",
    "fique por dentro de tudo", "fique por dentro do que acontece", "para ficar por dentro",
    "receba (as )?notícias", "sugira uma reportagem", "fonte preferida",
    "acessos por dia", "assinantes podem", "ser assinante", "os comentários não representam",
    "fala\\.br", "ouvidoria d[ao]", "sua opinião ajuda", "veja mais notícias",
    "todos os direitos reservados", "(—|-)\\s*foto:", "^foto:",
  ].join("|"), "i");

  // Parágrafos com um mínimo de palavras: pula legendas, créditos e links soltos
  const paragrafosDe = (raiz, minimoDePalavras) => Array.from(raiz.querySelectorAll("p"))
    .filter((p) => !estaForaDoCorpo(p, raiz) && !quaseTodoLink(p))
    .map((p) => limpar(p.innerText))
    .filter((texto) => contarPalavras(texto) >= minimoDePalavras && !cabecalhos.includes(texto) && !AVISO_DO_SITE.test(texto));
  const totalDePalavras = (lista) => contarPalavras(lista.join(" "));

  // Procura o <article> com mais texto (páginas costumam ter outros, como "leia também")
  let paragrafos = [];
  for (const artigo of document.querySelectorAll("article")) {
    const candidatos = paragrafosDe(artigo, 8);
    if (totalDePalavras(candidatos) > totalDePalavras(paragrafos)) {
      paragrafos = candidatos;
    }
  }
  // Sem <article> com texto suficiente: usa o <main> ou a página inteira, mas só
  // com parágrafos de 15 palavras ou mais, porque fora do <article> há muitas
  // frases curtas de propaganda e chamadas para outras matérias
  if (totalDePalavras(paragrafos) < 20) {
    paragrafos = paragrafosDe(document.querySelector("main") || document.body, 15);
  }

  return { selecao, titulo, cabecalhos, paragrafos };
}

/* Lê a aba ativa. A permissão "activeTab" só vale depois do clique no ícone (ou do atalho). */
async function lerAbaAtual() {
  const [aba] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!aba || aba.id === undefined) {
    return null;
  }

  let conteudo = null;
  try {
    const [execucao] = await chrome.scripting.executeScript({
      target: { tabId: aba.id },
      func: extrairDaPagina,
    });
    conteudo = execucao ? execucao.result : null;
  } catch (erro) {
    // Páginas internas do navegador, a loja de extensões e alguns PDFs não deixam extensões lerem o conteúdo
    conteudo = null;
  }
  return { aba, conteudo };
}

function contarPalavras(texto) {
  return texto.split(/\s+/).filter(Boolean).length;
}

/* Tira da seleção o título e o subtítulo da notícia, se estiverem nela. */
function tirarCabecalhos(selecao, cabecalhos) {
  let texto = selecao.replace(/\s+/g, " ").trim();
  let tirou = false;
  for (const cabecalho of cabecalhos) {
    // Cabeçalhos muito curtos costumam ser o nome ou a logo do site (ex.: "G1"),
    // que também aparece no meio do texto da notícia: esses ficam
    if (contarPalavras(cabecalho) < MINIMO_PALAVRAS_CABECALHO) {
      continue;
    }
    const posicao = texto.indexOf(cabecalho);
    if (posicao === -1) {
      continue;
    }
    // Só tira se for o cabeçalho inteiro, e não o pedaço de uma palavra maior
    const letraAntes = /[\p{L}\p{N}]/u.test(texto.charAt(posicao - 1));
    const letraDepois = /[\p{L}\p{N}]/u.test(texto.charAt(posicao + cabecalho.length));
    if (letraAntes || letraDepois) {
      continue;
    }
    texto = `${texto.slice(0, posicao)} ${texto.slice(posicao + cabecalho.length)}`;
    tirou = true;
  }
  // Limpa os espaços e a pontuação que sobram no começo
  texto = texto.replace(/\s+/g, " ").replace(/^[\s.!?…:;,]+/, "").trim();
  return { texto, tirou };
}

/**
 * Escolhe o texto que vai para o modelo.
 * Usa a seleção (sem título e subtítulo), se houver; se não, junta os
 * parágrafos da página até o limite da API.
 * Devolve { texto, origem: "selecao" | "pagina", tirouCabecalho }.
 */
function escolherTexto(conteudo) {
  if (conteudo.selecao) {
    const { texto, tirou } = tirarCabecalhos(conteudo.selecao, conteudo.cabecalhos);
    return { texto, origem: "selecao", tirouCabecalho: tirou };
  }
  let texto = "";
  for (const paragrafo of conteudo.paragrafos) {
    const proximo = texto ? `${texto}\n\n${paragrafo}` : paragrafo;
    if (proximo.length > MAXIMO_CARACTERES) {
      // Se nem o primeiro parágrafo cabe, usa o começo dele, cortado no fim de uma palavra
      if (!texto) {
        texto = paragrafo.slice(0, MAXIMO_CARACTERES).replace(/\s+\S*$/, "");
      }
      break;
    }
    texto = proximo;
  }
  return { texto, origem: "pagina", tirouCabecalho: false };
}

/* Lista "Detalhes da análise": só informações reais sobre o texto e o modelo. */
function montarDetalhes(escolha, resultado) {
  const palavras = contarPalavras(escolha.texto).toLocaleString("pt-BR");
  const origem = escolha.origem === "selecao" ? "Trecho selecionado" : "Texto da página";
  // Os parágrafos da página nunca incluem o título; a seleção, só quando ele foi tirado
  const semTitulo = escolha.origem === "pagina" || escolha.tirouCabecalho ? ", sem o título" : "";

  const detalhes = [{ icone: "documento", texto: `${origem}${semTitulo}: ${palavras} palavras` }];
  if (resultado.probabilidadeFalsa !== null) {
    detalhes.push({ icone: "busca", texto: `Probabilidade de ser falsa: ${Math.round(resultado.probabilidadeFalsa)}%` });
  }
  detalhes.push({ icone: "historico", texto: "Treinado sobretudo com notícias de 2016 a 2018" });
  return detalhes;
}

/* Mostra o endereço sem "https://" (ex.: exemplo.com.br/noticia/abc). */
function enderecoParaExibir(endereco) {
  try {
    const url = new URL(endereco);
    if (url.protocol === "http:" || url.protocol === "https:") {
      return url.host + (url.pathname === "/" ? "" : url.pathname);
    }
  } catch (erro) {
    // endereço vazio ou estranho: mostra como veio
  }
  return endereco || "";
}

/* ---------- Chamada à API ---------- */

/**
 * Envia o texto para a API.
 * Devolve { dados } quando dá certo, ou { erro: { titulo, detalhe } } quando falha.
 */
async function chamarApi(texto) {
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
      const motivo = typeof dados.detail === "string" ? dados.detail : `A API respondeu com o erro ${resposta.status}.`;
      return { erro: { titulo: "Não foi possível analisar o texto", detalhe: motivo } };
    }
    return { dados };
  } catch (erro) {
    return {
      erro: {
        titulo: "A API local não respondeu",
        detalhe: "Confira se ela está ligada: uvicorn api.main:app --host 127.0.0.1 --port 8000",
      },
    };
  } finally {
    clearTimeout(cronometro);
  }
}

/* ---------- Ações dos botões ---------- */

/* "Ver checagens": busca o título da notícia só nos sites de checagem, numa aba nova. */
function aoClicarPrincipal() {
  const base = pagina.titulo || pagina.texto;
  const palavras = base.split(/\s+/).filter(Boolean).slice(0, PALAVRAS_NA_BUSCA).join(" ");
  const sites = SITES_DE_CHECAGEM.map((site) => `site:${site}`).join(" OR ");
  const parametros = new URLSearchParams({ q: `${palavras} (${sites})` });
  chrome.tabs.create({ url: `https://www.google.com/search?${parametros}` });
}

/* "Reportar erro": abre uma issue no GitHub já preenchida; a pessoa revisa antes de enviar. */
function aoClicarReportar() {
  if (!ENDERECO_REPOSITORIO || !ultimoResultado) {
    return;
  }
  const rotulo = STATUS[ultimoResultado.status].rotulo;
  const linhas = [
    "Relato enviado pela extensão Verificador de notícias.",
    "",
    `Página: ${pagina.url}`,
    `Resultado do modelo: ${rotulo}`,
    `Confiança: ${Math.round(ultimoResultado.confianca)}%`,
  ];
  if (ultimoResultado.probabilidadeFalsa !== null) {
    linhas.push(`Probabilidade de ser falsa: ${Math.round(ultimoResultado.probabilidadeFalsa)}%`);
  }
  linhas.push("", "O que está errado (descreva aqui):", "");

  const parametros = new URLSearchParams({
    title: `Resultado possivelmente errado: ${rotulo}`,
    body: linhas.join("\n"),
  });
  chrome.tabs.create({ url: `${ENDERECO_REPOSITORIO}/issues/new?${parametros}` });
}

/* ---------- Início ---------- */
async function iniciar() {
  aplicarTema();
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", aplicarTema);

  $("botao-principal").addEventListener("click", aoClicarPrincipal);
  $("botao-reportar").addEventListener("click", aoClicarReportar);
  $("botao-reportar").hidden = !ENDERECO_REPOSITORIO;

  renderizar({ status: "carregando", url: "", sinais: [] });

  // 1. Lê a aba
  const leitura = await lerAbaAtual();
  if (!leitura) {
    renderizar({ status: "erro", url: "", titulo: "Não encontrei a aba atual", detalhe: "Feche o popup e clique no ícone de novo." });
    return;
  }
  pagina.url = leitura.aba.url || "";
  const enderecoExibido = enderecoParaExibir(pagina.url);

  if (!leitura.conteudo) {
    renderizar({
      status: "erro",
      url: enderecoExibido,
      titulo: "Não foi possível ler esta página",
      detalhe: "O navegador não deixa extensões lerem páginas internas, a loja de extensões e alguns PDFs. Abra a notícia num site comum.",
    });
    return;
  }

  pagina.titulo = leitura.conteudo.titulo || leitura.aba.title || "";
  const escolha = escolherTexto(leitura.conteudo);
  pagina.texto = escolha.texto;

  // A seleção era quase só o título e o subtítulo
  const palavrasQueSobraram = contarPalavras(pagina.texto);
  if (escolha.tirouCabecalho && palavrasQueSobraram < MINIMO_PALAVRAS) {
    renderizar({
      status: "erro",
      url: enderecoExibido,
      titulo: "Selecione o corpo da notícia",
      detalhe: `Sem o título e o subtítulo, o trecho selecionado ficou com ${palavrasQueSobraram} ` +
        `${palavrasQueSobraram === 1 ? "palavra" : "palavras"}, e o mínimo é ${MINIMO_PALAVRAS}. ` +
        "Selecione alguns parágrafos do texto, ou clique no ícone sem selecionar nada para analisar a página inteira.",
    });
    return;
  }

  if (!pagina.texto) {
    renderizar({
      status: "erro",
      url: enderecoExibido,
      titulo: "Não encontrei o texto da notícia",
      detalhe: "Selecione pelo menos 20 palavras do corpo da notícia, sem o título, e clique no ícone de novo. " +
        "Em sites só para assinantes, o texto pode não estar disponível na página.",
    });
    return;
  }

  // 2. Chama a API
  renderizar({ status: "carregando", url: enderecoExibido, titulo: "Analisando o texto", sinais: [] });
  const { dados, erro } = await chamarApi(pagina.texto);
  if (erro) {
    renderizar({ status: "erro", url: enderecoExibido, titulo: erro.titulo, detalhe: erro.detalhe });
    return;
  }

  // 3. Mostra o resultado
  const resultado = adaptarRespostaApi(dados, enderecoExibido);
  if (!resultado) {
    renderizar({
      status: "erro",
      url: enderecoExibido,
      titulo: "A API devolveu uma resposta inesperada",
      detalhe: "Confira se a API e a extensão são da mesma versão do projeto.",
    });
    return;
  }
  resultado.sinais = montarDetalhes(escolha, resultado);

  // Trecho curto sem resultado conclusivo: sugere analisar a notícia inteira
  if (resultado.status === "nao-verificado" && escolha.origem === "selecao" && palavrasQueSobraram < PALAVRAS_TRECHO_CURTO) {
    resultado.detalhe = "Trechos curtos dão menos certeza. Clique no ícone sem selecionar nada para analisar a notícia inteira.";
  }
  ultimoResultado = resultado;
  renderizar(resultado);
}

document.addEventListener("DOMContentLoaded", iniciar);
