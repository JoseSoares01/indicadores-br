import { escalaY, filtrar, maisProximo, marcasDeTempo } from "./calculo.js";

const SVG = "http://www.w3.org/2000/svg";
const MARGEM = { topo: 12, direita: 12, base: 24, esquerda: 44 };
const ALTURA = 220;
const LIMITE_DA_TABELA = 60;

const $ = (seletor) => document.querySelector(seletor);

function criar(nome, atributos = {}, ...filhos) {
  const elemento = document.createElement(nome);
  for (const [chave, valor] of Object.entries(atributos)) elemento.setAttribute(chave, valor);
  elemento.append(...filhos);
  return elemento;
}
function desenhar(pai, nome, atributos, texto) {
  const elemento = document.createElementNS(SVG, nome);
  for (const [chave, valor] of Object.entries(atributos)) elemento.setAttribute(chave, valor);
  if (texto !== undefined) elemento.textContent = texto;
  pai.append(elemento);
  return elemento;
}

const formatarData = (serie, iso) =>
  new Date(iso).toLocaleDateString("pt-BR", {
    timeZone: "UTC",
    ...(serie.frequencia === "mensal"
      ? { month: "short", year: "numeric" }
      : { day: "2-digit", month: "2-digit", year: "numeric" }),
  });

function formatarValor(serie, valor) {
  const numero = valor.toLocaleString("pt-BR", {
    minimumFractionDigits: serie.casas,
    maximumFractionDigits: serie.casas,
  });
  return serie.unidade === "R$" ? `R$ ${numero}` : `${numero}%`;
}

class Grafico {
  constructor(serie) {
    this.serie = serie;
    this.pontos = [];
    this.indice = null;
    this.dica = criar("div", { class: "dica", hidden: "" });
    this.svg = document.createElementNS(SVG, "svg");
    this.svg.setAttribute("aria-hidden", "true");
    this.area = criar(
      "div",
      { class: "grafico", tabindex: "0", role: "slider", "aria-label": `${serie.nome}: use as setas para percorrer` },
      this.svg,
      this.dica,
    );
    this.corpo = criar("tbody");
    this.legenda = criar("summary");
    const ultimo = serie.pontos.at(-1);
    const complemento = serie.unidade === "% ao ano" ? "ao ano, " : "";
    this.elemento = criar(
      "article",
      {},
      criar("h2", {}, serie.nome),
      criar(
        "p",
        { class: "valor" },
        `${formatarValor(serie, ultimo[1])} `,
        criar("small", {}, `${complemento}${formatarData(serie, ultimo[0])}`),
      ),
      this.area,
      criar(
        "details",
        {},
        this.legenda,
        criar(
          "div",
          { class: "rolagem" },
          criar("table", {}, criar("thead", {}, criar("tr", {}, criar("th", {}, "Data"), criar("th", {}, "Valor"))), this.corpo),
        ),
      ),
    );

    this.area.addEventListener("pointermove", (e) => this.apontar(e.clientX));
    this.area.addEventListener("pointerdown", (e) => this.apontar(e.clientX));
    this.area.addEventListener("pointerleave", () => this.destacar(null));
    this.area.addEventListener("blur", () => this.destacar(null));
    this.area.addEventListener("focus", () => this.destacar(this.pontos.length - 1));
    this.area.addEventListener("keydown", (e) => {
      const ultimoIndice = this.pontos.length - 1;
      const passo = Math.max(1, Math.round(this.pontos.length / 60));
      const atual = this.indice ?? ultimoIndice;
      const destino = { ArrowLeft: atual - passo, ArrowRight: atual + passo, Home: 0, End: ultimoIndice }[e.key];
      if (destino === undefined) return;
      e.preventDefault();
      this.destacar(Math.min(ultimoIndice, Math.max(0, destino)));
    });
  }

  atualizar(anos) {
    this.pontos = filtrar(this.serie.pontos, anos);
    const recentes = this.pontos.slice(-LIMITE_DA_TABELA).reverse();
    this.legenda.textContent =
      recentes.length < this.pontos.length ? `Ver os últimos ${recentes.length} valores` : "Ver como tabela";
    this.corpo.replaceChildren(
      ...recentes.map(([data, valor]) =>
        criar("tr", {}, criar("td", {}, formatarData(this.serie, data)), criar("td", {}, formatarValor(this.serie, valor))),
      ),
    );
    this.renderizar();
  }

  renderizar() {
    const largura = this.area.clientWidth;
    if (!largura) return;
    this.svg.replaceChildren();
    this.svg.setAttribute("viewBox", `0 0 ${largura} ${ALTURA}`);
    const { topo, direita, base, esquerda } = MARGEM;
    const tempos = this.pontos.map(([data]) => Date.parse(data));
    const [inicio, fim] = [tempos[0], tempos.at(-1)];
    const { minimo, maximo, marcas, casas } = escalaY(this.pontos.map(([, valor]) => valor));
    this.x = (t) => esquerda + ((t - inicio) / (fim - inicio || 1)) * (largura - esquerda - direita);
    this.y = (v) => ALTURA - base - ((v - minimo) / (maximo - minimo)) * (ALTURA - topo - base);
    this.tempos = tempos;

    for (const marca of marcas) {
      const y = this.y(marca);
      desenhar(this.svg, "line", { class: "grade", x1: esquerda, x2: largura - direita, y1: y, y2: y });
      const texto = marca.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
      desenhar(this.svg, "text", { x: esquerda - 8, y: y + 4, "text-anchor": "end" }, texto);
    }
    for (const { tempo, rotulo } of marcasDeTempo(inicio, fim, largura)) {
      desenhar(this.svg, "text", { x: this.x(tempo), y: ALTURA - 4, "text-anchor": "middle" }, rotulo);
    }

    // A Selic vale até a próxima decisão: a linha anda em degraus, não em rampa.
    const degrau = this.serie.id === "selic";
    let caminho = "";
    this.pontos.forEach(([, valor], i) => {
      const [x, y] = [this.x(tempos[i]).toFixed(1), this.y(valor).toFixed(1)];
      caminho += i === 0 ? `M${x},${y}` : degrau ? `H${x}V${y}` : `L${x},${y}`;
    });
    desenhar(this.svg, "path", { class: "linha", d: caminho });
    this.mira = desenhar(this.svg, "line", { class: "mira", y1: topo, y2: ALTURA - base });
    this.ponto = desenhar(this.svg, "circle", { class: "ponto", r: 5 });
    this.destacar(null);
  }

  apontar(clienteX) {
    const { left } = this.svg.getBoundingClientRect();
    const [inicio, fim] = [this.tempos[0], this.tempos.at(-1)];
    const util = this.x(fim) - this.x(inicio) || 1;
    const tempo = inicio + ((clienteX - left - this.x(inicio)) / util) * (fim - inicio);
    this.destacar(maisProximo(this.tempos, tempo));
  }

  /** Sem destaque, o ponto marca o valor mais recente. */
  destacar(indice) {
    this.indice = indice;
    const i = indice ?? this.pontos.length - 1;
    const [data, valor] = this.pontos[i];
    const x = this.x(this.tempos[i]);
    this.ponto.setAttribute("cx", x);
    this.ponto.setAttribute("cy", this.y(valor));
    this.mira.setAttribute("x1", x);
    this.mira.setAttribute("x2", x);
    this.mira.style.display = indice === null ? "none" : "";
    this.dica.hidden = indice === null;
    this.dica.replaceChildren(criar("strong", {}, formatarValor(this.serie, valor)), formatarData(this.serie, data));
    const espaco = this.area.clientWidth - this.dica.offsetWidth;
    this.dica.style.left = `${Math.max(0, Math.min(espaco, x + (x > espaco - 12 ? -this.dica.offsetWidth - 10 : 10)))}px`;
    this.area.setAttribute("aria-valuemin", 0);
    this.area.setAttribute("aria-valuemax", this.pontos.length - 1);
    this.area.setAttribute("aria-valuenow", i);
    this.area.setAttribute("aria-valuetext", `${formatarData(this.serie, data)}: ${formatarValor(this.serie, valor)}`);
  }
}

async function iniciar() {
  const resposta = await fetch("dados.json");
  if (!resposta.ok) throw new Error(`dados.json respondeu ${resposta.status}`);
  const { atualizadoEm, series } = await resposta.json();
  const ultimo = Object.fromEntries(series.map((serie) => [serie.id, serie.pontos.at(-1)[1]]));
  const n = (valor) => valor.toLocaleString("pt-BR", { minimumFractionDigits: 2 });
  $("#resumo").textContent =
    `Com a Selic em ${n(ultimo.selic)}% e a inflação de 12 meses em ${n(ultimo.ipca_12m)}%, o juro real está em ` +
    `${n(ultimo.juro_real)}% ao ano. Atualizado em ${new Date(atualizadoEm).toLocaleDateString("pt-BR")}.`;

  const graficos = series.map((serie) => new Grafico(serie));
  $("#graficos").append(...graficos.map((grafico) => grafico.elemento));
  const atualizar = () => {
    const anos = Number($("#periodo input:checked").value) || null;
    for (const grafico of graficos) grafico.atualizar(anos);
  };
  $("#periodo").addEventListener("change", atualizar);
  atualizar();
  let largura = innerWidth;
  addEventListener("resize", () => {
    if (innerWidth === largura) return;
    largura = innerWidth;
    for (const grafico of graficos) grafico.renderizar();
  });
}

iniciar().catch((erro) => {
  console.error(erro);
  $("#resumo").textContent = "Não foi possível carregar os dados. Tente atualizar a página.";
});
