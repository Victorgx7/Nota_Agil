import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.browser.automation import (
    abrir_consulta_produtos,
    consultar_produtos_no_sistema,
)

CONFIGURACAO = {
    "base_url": "https://gdoor.test",
    "products_url": "https://gdoor.test/cadastros/produtos/lista",
}


class OpenProductListTests(unittest.TestCase):
    def test_navigates_to_product_list(self):
        page = Mock()
        page.url = "https://gdoor.test/cadastros/produtos/lista/"

        with patch(
            "src.browser.automation.carregar_configuracao",
            return_value=CONFIGURACAO,
        ):
            self.assertTrue(abrir_consulta_produtos(page))

        page.goto.assert_called_once_with(
            CONFIGURACAO["products_url"],
            wait_until="domcontentloaded",
        )

    def test_raises_when_redirected_away_from_product_list(self):
        page = Mock()
        page.url = "https://gdoor.test/login"

        with patch(
            "src.browser.automation.carregar_configuracao",
            return_value=CONFIGURACAO,
        ):
            with self.assertRaisesRegex(RuntimeError, "lista de produtos"):
                abrir_consulta_produtos(page)


class ProductQueryNavigationTests(unittest.TestCase):
    def test_opens_product_list_before_searching(self):
        eventos = []
        page = Mock()

        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value=CONFIGURACAO,
            ),
            patch(
                "src.browser.automation.ler_produtos_xml",
                return_value=[{"codigo": "1", "nome": "Produto"}],
            ),
            patch(
                "src.browser.automation.abrir_consulta_produtos",
                side_effect=lambda _page: eventos.append("abrir"),
            ),
            patch(
                "src.browser.automation.consultar_produto_na_lista",
                side_effect=lambda *_a, **_k: eventos.append("consultar") or 1,
            ),
        ):
            consultar_produtos_no_sistema([Path("nota.xml")], page=page)

        self.assertEqual(eventos, ["abrir", "consultar"])

    def test_does_not_navigate_without_products(self):
        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value=CONFIGURACAO,
            ),
            patch(
                "src.browser.automation.ler_produtos_xml",
                return_value=[],
            ),
            patch(
                "src.browser.automation.abrir_consulta_produtos",
            ) as abrir_lista,
        ):
            consultar_produtos_no_sistema([Path("nota.xml")], page=Mock())

        abrir_lista.assert_not_called()


if __name__ == "__main__":
    unittest.main()
