"""Catálogo das séries do SGS (Sistema Gerenciador de Séries Temporais)."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal


@dataclass(frozen=True)
class Serie:
    id: str
    codigo: int
    nome: str
    unidade: str
    casas: int
    frequencia: Literal["diaria", "mensal"]
    minimo: Decimal
    maximo: Decimal
    """Limites de plausibilidade: fora deles é mais provável erro do que notícia."""
    atraso_maximo: int
    """Dias corridos sem dado novo até considerar a série parada."""


SERIES = (
    Serie("dolar", 1, "Dólar comercial (venda)", "R$", 4, "diaria",
          Decimal("0.5"), Decimal(20), 10),
    Serie("selic", 432, "Meta da taxa Selic", "% ao ano", 2, "diaria",
          Decimal(0), Decimal(50), 10),
    Serie("ipca_mensal", 433, "IPCA no mês", "%", 2, "mensal",
          Decimal(-5), Decimal(10), 75),
    Serie("ipca_12m", 13522, "IPCA em 12 meses", "%", 2, "mensal",
          Decimal(-5), Decimal(50), 75),
    Serie("desemprego", 24369, "Taxa de desocupação", "%", 1, "mensal",
          Decimal(0), Decimal(40), 100),
)  # fmt: skip
