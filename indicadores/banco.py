"""Armazenamento em SQLite, com histórico do que o Banco Central revisou."""

import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from indicadores.coleta import Observacao

ESQUEMA = """
CREATE TABLE IF NOT EXISTS observacoes (
    serie TEXT NOT NULL,
    data TEXT NOT NULL,
    valor TEXT NOT NULL,  -- texto para guardar o decimal exato
    PRIMARY KEY (serie, data)
) STRICT, WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS revisoes (
    serie TEXT NOT NULL,
    data TEXT NOT NULL,
    anterior TEXT NOT NULL,
    novo TEXT NOT NULL,
    percebida_em TEXT NOT NULL
) STRICT;
"""


@dataclass(frozen=True)
class Carga:
    novas: int = 0
    revisadas: int = 0


class Banco:
    def __init__(self, caminho: str | Path):
        self._conexao = sqlite3.connect(caminho)
        self._conexao.executescript(ESQUEMA)

    def fechar(self) -> None:
        self._conexao.close()

    def ultima_data(self, serie: str) -> date | None:
        (texto,) = self._conexao.execute(
            "SELECT max(data) FROM observacoes WHERE serie = ?", (serie,)
        ).fetchone()
        return date.fromisoformat(texto) if texto else None

    def gravar(self, serie: str, observacoes: Iterable[Observacao]) -> Carga:
        """Grava tudo ou nada. Repetir a mesma carga não muda o banco."""
        novas = revisadas = 0
        agora = datetime.now(UTC).isoformat(timespec="seconds")
        with self._conexao:
            for data, valor in observacoes:
                chave = (serie, data.isoformat())
                atual = self._conexao.execute(
                    "SELECT valor FROM observacoes WHERE serie = ? AND data = ?", chave
                ).fetchone()
                if atual is None:
                    novas += 1
                elif Decimal(atual[0]) != valor:
                    revisadas += 1
                    self._conexao.execute(
                        "INSERT INTO revisoes VALUES (?, ?, ?, ?, ?)",
                        (*chave, atual[0], str(valor), agora),
                    )
                else:
                    continue
                self._conexao.execute(
                    "INSERT OR REPLACE INTO observacoes VALUES (?, ?, ?)", (*chave, str(valor))
                )
        return Carga(novas, revisadas)

    def ler(self, serie: str) -> list[Observacao]:
        linhas = self._conexao.execute(
            "SELECT data, valor FROM observacoes WHERE serie = ? ORDER BY data", (serie,)
        )
        return [(date.fromisoformat(data), Decimal(valor)) for data, valor in linhas]


@contextmanager
def abrir(caminho: str | Path) -> Iterator[Banco]:
    banco = Banco(caminho)
    try:
        yield banco
    finally:
        banco.fechar()
