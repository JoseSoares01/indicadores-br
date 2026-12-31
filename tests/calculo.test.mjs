import assert from "node:assert/strict";
import { test } from "node:test";
import { escalaY, filtrar, maisProximo, marcasDeTempo } from "../site/calculo.js";

test("filtra por período e mantém o valor vigente na borda", () => {
  const pontos = [["2020-01-01", 1], ["2025-03-01", 2], ["2026-01-01", 3]];
  assert.deepEqual(filtrar(pontos, null), pontos);
  assert.deepEqual(filtrar(pontos, 1), [["2025-01-01", 1], ["2025-03-01", 2], ["2026-01-01", 3]]);
});

test("escala usa passos redondos e cobre todos os valores", () => {
  assert.deepEqual(escalaY([4.9, 6.2]).marcas, [4.5, 5, 5.5, 6, 6.5]);
  assert.deepEqual(escalaY([-0.4, 1.3]).marcas, [-0.5, 0, 0.5, 1, 1.5]);
  for (const valores of [[3, 3], [0, 0], [0.01, 0.02], [2, 14.25]]) {
    const { minimo, maximo, marcas } = escalaY(valores);
    assert.ok(minimo <= Math.min(...valores) && maximo >= Math.max(...valores));
    assert.ok(marcas.length >= 3 && marcas.length <= 7, String(marcas));
  }
});

test("marcas de tempo cabem na largura", () => {
  const marcas = marcasDeTempo(Date.UTC(2016, 0, 1), Date.UTC(2026, 11, 31), 420);
  assert.ok(marcas.length >= 2 && marcas.length <= 6);
  assert.equal(marcas[0].rotulo, "2016");
});

test("acha o ponto mais próximo", () => {
  assert.deepEqual([-5, 4, 6, 14, 99].map((t) => maisProximo([0, 10, 20], t)), [0, 0, 1, 1, 2]);
});
