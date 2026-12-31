"""Checagens feitas antes de publicar. Dado suspeito não chega ao painel."""

from datetime import date

from indicadores.coleta import Observacao
from indicadores.series import Serie


def _mes_seguinte(dia: date) -> date:
    return date(dia.year + dia.month // 12, dia.month % 12 + 1, 1)


def conferir(serie: Serie, observacoes: list[Observacao], hoje: date) -> list[str]:
    if not observacoes:
        return [f"{serie.id}: nenhum dado"]
    problemas = []

    fora = [data for data, valor in observacoes if not serie.minimo <= valor <= serie.maximo]
    if fora:
        problemas.append(
            f"{serie.id}: {len(fora)} valor(es) implausível(is), o primeiro em {fora[0]}"
        )

    ultima = observacoes[-1][0]
    if ultima > hoje:
        problemas.append(f"{serie.id}: data no futuro ({ultima})")
    elif (atraso := (hoje - ultima).days) > serie.atraso_maximo:
        problemas.append(f"{serie.id}: sem dado novo há {atraso} dias")

    if serie.frequencia == "mensal":
        datas = [data for data, _ in observacoes]
        for anterior, atual in zip(datas, datas[1:], strict=False):
            if atual != _mes_seguinte(anterior):
                problemas.append(f"{serie.id}: falta mês entre {anterior} e {atual}")
    return problemas
