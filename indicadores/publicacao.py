"""Transforma o banco nos arquivos que o painel lê."""

import csv
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from indicadores.banco import Banco
from indicadores.coleta import Observacao
from indicadores.series import SERIES


def juro_real(selic: list[Observacao], ipca_12m: list[Observacao]) -> list[Observacao]:
    """Juro real ex-post: Selic no fim do mês descontada da inflação de 12 meses.

    Usa a fórmula de Fisher, e não a subtração simples, que superestima o resultado.
    """
    no_mes: dict[tuple[int, int], Decimal] = {}
    for data, taxa in selic:  # em ordem: fica a última do mês
        no_mes[data.year, data.month] = taxa
    return [
        (data, (((1 + no_mes[mes] / 100) / (1 + ipca / 100) - 1) * 100).quantize(Decimal("0.01")))
        for data, ipca in ipca_12m
        if (mes := (data.year, data.month)) in no_mes
    ]


def _so_mudancas(observacoes: list[Observacao]) -> list[Observacao]:
    """A Selic repete o valor por semanas; bastam o início e o fim de cada patamar."""
    return [
        item
        for i, item in enumerate(observacoes)
        if i in (0, len(observacoes) - 1)
        or not (observacoes[i - 1][1] == item[1] == observacoes[i + 1][1])
    ]


def publicar(banco: Banco, pasta: Path, agora: datetime) -> Path:
    dados = {serie.id: banco.ler(serie.id) for serie in SERIES}
    series = [
        {
            "id": serie.id,
            "nome": serie.nome,
            "unidade": serie.unidade,
            "casas": serie.casas,
            "frequencia": serie.frequencia,
            "fonte": f"BCB/SGS {serie.codigo}",
            "pontos": dados[serie.id],
        }
        for serie in SERIES
    ]
    series.append(
        {
            "id": "juro_real",
            "nome": "Juro real",
            "unidade": "% ao ano",
            "casas": 2,
            "frequencia": "mensal",
            "fonte": "calculado: Selic do fim do mês descontada do IPCA de 12 meses",
            "pontos": juro_real(dados["selic"], dados["ipca_12m"]),
        }
    )

    pasta.mkdir(parents=True, exist_ok=True)
    with (pasta / "dados.csv").open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["serie", "data", "valor"])
        for serie in series:
            escritor.writerows([serie["id"], d.isoformat(), v] for d, v in serie["pontos"])

    for serie in series:
        pontos = _so_mudancas(serie["pontos"]) if serie["id"] == "selic" else serie["pontos"]
        serie["pontos"] = [[data.isoformat(), float(valor)] for data, valor in pontos]
    destino = pasta / "dados.json"
    conteudo = {"atualizadoEm": agora.isoformat(timespec="seconds"), "series": series}
    destino.write_text(json.dumps(conteudo, ensure_ascii=False, separators=(",", ":")), "utf-8")
    return destino


def inicio_da_janela(hoje: date, anos: int) -> date:
    return date(hoje.year - anos, 1, 1)
