"""Atualiza o banco, confere os dados e publica o painel."""

import argparse
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from indicadores.banco import Banco, abrir
from indicadores.coleta import Baixar, ErroDeColeta, baixar, coletar
from indicadores.publicacao import inicio_da_janela, publicar
from indicadores.qualidade import conferir
from indicadores.series import SERIES

JANELA_DE_REVISAO = timedelta(days=120)


def atualizar(banco: Banco, hoje: date, anos: int, *, baixar: Baixar = baixar) -> list[str]:
    """Busca só o que falta, relendo os últimos meses para captar revisões."""
    falhas = []
    for serie in SERIES:
        inicio = inicio_da_janela(hoje, anos)
        if ultima := banco.ultima_data(serie.id):
            inicio = max(inicio, ultima - JANELA_DE_REVISAO)
        try:
            carga = banco.gravar(serie.id, coletar(serie.codigo, inicio, hoje, baixar=baixar))
        except ErroDeColeta as erro:
            # Uma série fora do ar não impede as outras.
            falhas.append(f"{serie.id}: {erro}")
            continue
        print(f"{serie.id}: {carga.novas} nova(s), {carga.revisadas} revisada(s)")
    return falhas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="indicadores", description=__doc__)
    parser.add_argument("--banco", type=Path, default=Path("indicadores.db"))
    parser.add_argument("--saida", type=Path, default=Path("site"))
    parser.add_argument("--anos", type=int, default=10, help="histórico a manter (padrão: 10)")
    args = parser.parse_args(argv)
    if args.anos < 1:
        parser.error("--anos precisa ser ao menos 1")

    hoje = date.today()
    with abrir(args.banco) as banco:
        problemas = atualizar(banco, hoje, args.anos)
        for serie in SERIES:
            problemas += conferir(serie, banco.ler(serie.id), hoje)
        if problemas:
            print("Nada foi publicado:", *problemas, sep="\n  - ", file=sys.stderr)
            return 1
        print(f"Publicado em {publicar(banco, args.saida, datetime.now(UTC))}")
    return 0
