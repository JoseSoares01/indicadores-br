/** Contas do painel, separadas da tela para poderem ser testadas. */

export function filtrar(pontos, anos) {
  if (!anos) return pontos;
  const corte = new Date(pontos.at(-1)[0]);
  corte.setUTCFullYear(corte.getUTCFullYear() - anos);
  const limite = corte.toISOString().slice(0, 10);
  const dentro = pontos.filter(([data]) => data >= limite);
  // Séries em degraus guardam só as mudanças: leva o valor vigente até a borda.
  const anterior = pontos.findLast(([data]) => data < limite);
  return anterior && dentro[0][0] > limite ? [[limite, anterior[1]], ...dentro] : dentro;
}

export function escalaY(valores) {
  let [minimo, maximo] = [Infinity, -Infinity];
  for (const valor of valores) {
    minimo = Math.min(minimo, valor);
    maximo = Math.max(maximo, valor);
  }
  if (minimo === maximo) [minimo, maximo] = [minimo - 1, maximo + 1];
  const bruto = (maximo - minimo) / 4;
  const potencia = 10 ** Math.floor(Math.log10(bruto));
  const passo = [1, 2, 5, 10].find((m) => m * potencia >= bruto) * potencia;
  const [de, ate] = [Math.floor(minimo / passo + 1e-9), Math.ceil(maximo / passo - 1e-9)];
  const casas = Math.max(0, -Math.floor(Math.log10(passo) + 1e-9));
  const marcas = Array.from({ length: ate - de + 1 }, (_, i) => Number(((de + i) * passo).toFixed(casas)));
  return { minimo: marcas[0], maximo: marcas.at(-1), marcas, casas };
}

export function marcasDeTempo(inicio, fim, largura) {
  const meses = (fim - inicio) / 2_629_800_000;
  const cabem = Math.max(2, Math.floor(largura / 80));
  const passo = [1, 2, 3, 6, 12, 24, 36, 60, 120].find((p) => meses / p <= cabem) ?? 240;
  const marcas = [];
  const data = new Date(inicio);
  for (let mes = 0; ; mes += passo) {
    const tempo = Date.UTC(data.getUTCFullYear(), mes, 1);
    if (tempo > fim) return marcas;
    if (tempo < inicio) continue;
    const opcoes = passo >= 12 ? { year: "numeric" } : { month: "short", year: "2-digit" };
    marcas.push({ tempo, rotulo: new Date(tempo).toLocaleDateString("pt-BR", { timeZone: "UTC", ...opcoes }) });
  }
}

/** Busca binária do índice cujo instante está mais perto. */
export function maisProximo(tempos, alvo) {
  let [de, ate] = [0, tempos.length - 1];
  while (de < ate) {
    const meio = (de + ate) >> 1;
    if (tempos[meio] < alvo) de = meio + 1;
    else ate = meio;
  }
  return de > 0 && alvo - tempos[de - 1] < tempos[de] - alvo ? de - 1 : de;
}
