import time
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from src.browser.automation import (
    consultar_produto_na_lista,
    consultar_produtos_no_sistema,
    produto_ja_cadastrado,
)


class ProductQueryTimeoutTests(unittest.TestCase):
    def setUp(self):
        self.campo_busca = Mock()
        self.linhas = Mock()
        self.linhas.evaluate.return_value = 0
        self.dialogos = Mock()
        self.dialogos.count.return_value = 0
        self.page = Mock()
        self.page.locator.side_effect = lambda seletor: (
            self.dialogos
            if seletor.startswith(".cdk-overlay-container")
            else self.linhas
        )
        self.botao_pesquisa = Mock()
        self.botao_pesquisa.count.return_value = 0
        self.cabecalhos = Mock()
        self.cabecalhos.count.return_value = 0
        self.page.get_by_role.side_effect = lambda role, **_kwargs: (
            self.cabecalhos
            if role == "heading"
            else self.botao_pesquisa
        )
        self.page.wait_for_timeout.side_effect = (
            lambda _tempo: time.sleep(0.06)
        )

    def consultar(self, timeout_segundos=0.05):
        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=self.campo_busca,
        ):
            return consultar_produto_na_lista(
                self.page,
                "Produto igual",
                timeout_segundos=timeout_segundos,
            )

    def test_timeout_without_related_rows_is_inconclusive(self):
        self.linhas.evaluate_all.return_value = [["Outro produto"]]

        self.assertIsNone(self.consultar())

    def test_timeout_with_related_rows_means_not_found(self):
        self.linhas.evaluate_all.return_value = [["Produto igual premium"]]

        self.assertEqual(self.consultar(), 0)

    def test_timeout_before_search_is_inconclusive(self):
        self.assertIsNone(self.consultar(timeout_segundos=0))

    def test_missing_search_field_is_inconclusive(self):
        with patch(
            "src.browser.automation.encontrar_campo_busca",
            return_value=None,
        ):
            self.assertIsNone(
                consultar_produto_na_lista(self.page, "Produto igual")
            )


class ProductAlreadyRegisteredTimeoutTests(unittest.TestCase):
    def test_retries_and_raises_when_query_is_inconclusive(self):
        produto = {"codigo": "100", "nome": "Produto teste"}
        page = object()

        with (
            patch(
                "src.browser.automation.encontrar_campo_busca",
                return_value=Mock(),
            ),
            patch(
                "src.browser.automation.consultar_produto_na_lista",
                return_value=None,
            ) as consultar,
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Nenhum produto foi enviado para cadastro",
            ):
                produto_ja_cadastrado(page, produto)

        self.assertEqual(
            consultar.call_args_list,
            [
                call(page, "Produto teste", timeout_segundos=10),
                call(page, "Produto teste", timeout_segundos=20),
            ],
        )

    def test_uses_retry_result_when_second_query_succeeds(self):
        produto = {"codigo": "100", "nome": "Produto teste"}

        with (
            patch(
                "src.browser.automation.encontrar_campo_busca",
                return_value=Mock(),
            ),
            patch(
                "src.browser.automation.consultar_produto_na_lista",
                side_effect=[None, 1],
            ),
        ):
            self.assertTrue(produto_ja_cadastrado(object(), produto))


class ProductQueryInconclusiveReportTests(unittest.TestCase):
    def test_inconclusive_result_is_not_reported_as_missing(self):
        produtos = [{"codigo": "100", "nome": "Produto lento"}]
        progresso = []

        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value={},
            ),
            patch(
                "src.browser.automation.abrir_consulta_produtos",
                create=True,
            ),
            patch(
                "src.browser.automation.ler_produtos_xml",
                return_value=produtos,
            ),
            patch(
                "src.browser.automation.consultar_produto_na_lista",
                return_value=None,
            ),
        ):
            resultados = consultar_produtos_no_sistema(
                [Path("nota.xml")],
                page=Mock(),
                progress_callback=lambda *evento: progresso.append(evento),
            )

        self.assertTrue(resultados[0]["indeterminado"])
        self.assertFalse(resultados[0]["existe"])
        self.assertIn("NÃO CONFIRMADO", resultados[0]["texto"])
        self.assertEqual(progresso[-1], (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
