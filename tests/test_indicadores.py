import json
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

from indicadores import cli, coleta
from indicadores.banco import Banco, Carga
from indicadores.publicacao import juro_real, publicar
from indicadores.qualidade import conferir
from indicadores.series import SERIES

D = Decimal
HOJE = date(2026, 6, 15)
POR_ID = {serie.id: serie for serie in SERIES}


def resposta(*pares):
    return json.dumps([{"data": d, "valor": v} for d, v in pares]).encode()


class TestColeta(unittest.TestCase):
    def test_periodo_e_dividido_sem_lacuna_nem_sobreposicao(self):
        blocos = list(coleta.dividir_periodo(date(2010, 1, 1), date(2026, 6, 15)))
        self.assertEqual((blocos[0][0], blocos[-1][1]), (date(2010, 1, 1), date(2026, 6, 15)))
        for (_, fim), (inicio, _) in zip(blocos, blocos[1:], strict=False):
            self.assertEqual(inicio, fim + timedelta(days=1))
        self.assertTrue(all((fim - inicio).days < 3650 for inicio, fim in blocos))

    def test_interpreta_e_ignora_valor_vazio(self):
        dados = resposta(("01/02/2026", "5.10"), ("02/02/2026", ""))
        self.assertEqual(coleta.interpretar(dados), [(date(2026, 2, 1), D("5.10"))])

    def test_resposta_estranha_vira_erro(self):
        for dados in (
            b"<html>",
            b'{"error": 1}',
            resposta(("x", "1")),
            resposta(("01/01/2026", "NaN")),
        ):
            with self.subTest(dados), self.assertRaises(coleta.ErroDeColeta):
                coleta.interpretar(dados)

    def test_repete_so_falha_temporaria(self):
        def http(codigo):
            return HTTPError("u", codigo, "", {}, None)

        esperas = []
        with patch.object(coleta, "urlopen", side_effect=[http(503), URLError("x"), http(404)]):
            self.assertEqual(coleta.baixar("http://x", esperar=esperas.append), b"[]")
        self.assertEqual(esperas, [2, 4])
        with patch.object(coleta, "urlopen", side_effect=http(400)) as urlopen:
            self.assertRaises(coleta.ErroDeColeta, coleta.baixar, "http://x")
            self.assertEqual(urlopen.call_count, 1)
        with patch.object(coleta, "urlopen", side_effect=URLError("x")) as urlopen:
            self.assertRaises(
                coleta.ErroDeColeta, coleta.baixar, "http://x", esperar=esperas.append
            )
            self.assertEqual(urlopen.call_count, coleta.TENTATIVAS)


class ComBanco(unittest.TestCase):
    def setUp(self):
        self.banco = Banco(":memory:")
        self.addCleanup(self.banco.fechar)


class TestBanco(ComBanco):
    def test_carga_repetida_nao_muda_nada_e_revisao_fica_registrada(self):
        dia = date(2026, 1, 1)
        self.assertEqual(self.banco.gravar("x", [(dia, D("1.0"))]), Carga(1, 0))
        self.assertEqual(self.banco.gravar("x", [(dia, D("1.00"))]), Carga(0, 0))
        self.assertEqual(self.banco.gravar("x", [(dia, D("1.2"))]), Carga(0, 1))
        self.assertEqual(self.banco.ler("x"), [(dia, D("1.2"))])
        revisoes = self.banco._conexao.execute("SELECT anterior, novo FROM revisoes").fetchall()
        self.assertEqual(revisoes, [("1.0", "1.2")])

    def test_falha_no_meio_desfaz_a_carga(self):
        def com_erro():
            yield date(2026, 1, 1), D(1)
            raise RuntimeError

        self.assertRaises(RuntimeError, self.banco.gravar, "x", com_erro())
        self.assertEqual(self.banco.ler("x"), [])


class TestAtualizacao(ComBanco):
    def setUp(self):
        super().setUp()
        silencio = patch("builtins.print")
        silencio.start()
        self.addCleanup(silencio.stop)

    def test_incremental_reler_so_a_janela_de_revisao(self):
        inicios = []

        def baixar(url):
            inicios.append(parse_qs(urlparse(url).query)["dataInicial"][0])
            return resposta(("01/06/2026", "5"))

        self.assertEqual(cli.atualizar(self.banco, HOJE, 1, baixar=baixar), [])
        self.assertEqual(set(inicios), {"01/01/2025"})
        inicios.clear()
        cli.atualizar(self.banco, HOJE, 1, baixar=baixar)
        self.assertEqual(set(inicios), {"01/02/2026"})

    def test_uma_serie_com_erro_nao_derruba_as_outras(self):
        def baixar(url):
            if "sgs.1/" in url:
                raise coleta.ErroDeColeta("fora do ar")
            return resposta(("01/06/2026", "5"))

        self.assertEqual(cli.atualizar(self.banco, HOJE, 1, baixar=baixar), ["dolar: fora do ar"])
        self.assertEqual(len(self.banco.ler("selic")), 1)


class TestQualidade(unittest.TestCase):
    def test_dados_bons_passam(self):
        meses = [(date(2025, 12, 1), D(4)), (date(2026, 1, 1), D(4))]
        self.assertEqual(conferir(POR_ID["ipca_12m"], meses, date(2026, 2, 10)), [])

    def test_cada_problema_e_apontado(self):
        ipca, dolar = POR_ID["ipca_12m"], POR_ID["dolar"]
        casos = [
            (ipca, [], "nenhum dado"),
            (ipca, [(date(2026, 3, 1), D(4)), (date(2026, 5, 1), D(4))], "falta mês"),
            (dolar, [(HOJE, D(500))], "implausível"),
            (dolar, [(HOJE - timedelta(days=11), D(5))], "sem dado novo"),
            (dolar, [(HOJE + timedelta(days=1), D(5))], "futuro"),
        ]
        for serie, dados, esperado in casos:
            with self.subTest(esperado):
                (problema,) = conferir(serie, dados, HOJE)
                self.assertIn(esperado, problema)


class TestPublicacao(ComBanco):
    def test_juro_real_usa_fisher_e_a_selic_do_fim_do_mes(self):
        selic = [(date(2026, 1, 1), D(10)), (date(2026, 1, 31), D(15)), (date(2026, 2, 1), D(9))]
        ipca = [(date(2025, 12, 1), D(5)), (date(2026, 1, 1), D(5))]
        self.assertEqual(juro_real(selic, ipca), [(date(2026, 1, 1), D("9.52"))])

    def test_selic_e_resumida_no_json_mas_completa_no_csv(self):
        taxas = [10, 10, 10, 11, 11]
        self.banco.gravar("selic", [(date(2026, 1, i + 1), D(t)) for i, t in enumerate(taxas)])
        with tempfile.TemporaryDirectory() as pasta:
            destino = publicar(self.banco, Path(pasta), datetime(2026, 1, 5, tzinfo=UTC))
            selic = next(s for s in json.loads(destino.read_text())["series"] if s["id"] == "selic")
            self.assertEqual(
                selic["pontos"],
                [["2026-01-01", 10], ["2026-01-03", 10], ["2026-01-04", 11], ["2026-01-05", 11]],
            )
            self.assertEqual((Path(pasta) / "dados.csv").read_text().count("selic"), 5)


class TestCli(unittest.TestCase):
    def test_nao_publica_quando_ha_problema(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(
            cli, "coletar", return_value=[(date.today(), D(9999))]
        ), patch("builtins.print"):  # fmt: skip
            saida = Path(pasta) / "site"
            codigo = cli.main(["--banco", str(Path(pasta) / "x.db"), "--saida", str(saida)])
            self.assertEqual(codigo, 1)
            self.assertFalse(saida.exists())


if __name__ == "__main__":
    unittest.main()
