"""Cliente da API do SGS."""

import json
import time
from collections.abc import Callable, Iterator
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

Observacao = tuple[date, Decimal]
Baixar = Callable[[str], bytes]

URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?{parametros}"
TENTATIVAS = 4


class ErroDeColeta(RuntimeError):
    """A API falhou ou respondeu algo que não dá para interpretar."""


def baixar(url: str, *, esperar: Callable[[float], None] = time.sleep) -> bytes:
    pedido = Request(
        url, headers={"Accept": "application/json", "User-Agent": "indicadores-br/0.1"}
    )
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            with urlopen(pedido, timeout=30) as resposta:
                return resposta.read()
        except HTTPError as erro:
            if erro.code == 404:
                return b"[]"  # é assim que o SGS diz "não há valores no período"
            if erro.code < 500 and erro.code != 429:
                raise ErroDeColeta(f"a API respondeu {erro.code}") from erro
            motivo: Exception = erro
        except (URLError, HTTPException, TimeoutError, ConnectionError) as erro:
            motivo = erro
        if tentativa < TENTATIVAS:
            esperar(2**tentativa)
    raise ErroDeColeta(f"sem resposta após {TENTATIVAS} tentativas: {motivo}") from motivo


def dividir_periodo(inicio: date, fim: date) -> Iterator[tuple[date, date]]:
    """A API limita séries diárias a 10 anos por consulta; usa blocos de 5."""
    while inicio <= fim:
        parada = min(inicio + timedelta(days=5 * 365), fim)
        yield inicio, parada
        inicio = parada + timedelta(days=1)


def interpretar(dados: bytes) -> list[Observacao]:
    try:
        itens = json.loads(dados)
        observacoes = [
            (datetime.strptime(item["data"], "%d/%m/%Y").date(), Decimal(item["valor"]))
            for item in itens
            if item["valor"] not in (None, "")
        ]
    except (ValueError, KeyError, TypeError, InvalidOperation) as erro:
        # Na instabilidade a API devolve uma página HTML com status 200.
        raise ErroDeColeta("resposta em formato inesperado") from erro
    if not all(valor.is_finite() for _, valor in observacoes):
        raise ErroDeColeta("a API devolveu um valor não numérico")
    return observacoes


def coletar(codigo: int, inicio: date, fim: date, *, baixar: Baixar = baixar) -> list[Observacao]:
    resultado: dict[date, Decimal] = {}
    for de, ate in dividir_periodo(inicio, fim):
        parametros = urlencode(
            {
                "formato": "json",
                "dataInicial": de.strftime("%d/%m/%Y"),
                "dataFinal": ate.strftime("%d/%m/%Y"),
            }
        )
        resultado.update(interpretar(baixar(URL.format(codigo=codigo, parametros=parametros))))
    return sorted(resultado.items())
