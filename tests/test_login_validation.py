import unittest
from unittest.mock import Mock, patch

from src.browser.automation import fazer_login


class FakeLoginPage:
    def __init__(self, senha_visivel, erros=()):
        self.url = "https://gdoor.test/cadastros/produtos/lista"
        self.campo_email = Mock()
        self.campo_senha = Mock()
        self.campo_senha.is_visible.side_effect = list(senha_visivel)
        self.erros = Mock()
        self.erros.count.return_value = len(erros)
        itens = []
        for texto in erros:
            item = Mock()
            item.is_visible.return_value = True
            item.inner_text.return_value = texto
            itens.append(item)
        self.erros.nth.side_effect = lambda indice: itens[indice]
        self.click = Mock()
        self.type = Mock()
        self.get_by_role = Mock()
        self.wait_for_load_state = Mock()
        self.wait_for_timeout = Mock()

    def locator(self, seletor):
        if seletor == 'input[name="email"]':
            return self.campo_email
        if seletor == 'input[name="password"]':
            return self.campo_senha
        return self.erros


class LoginValidationTests(unittest.TestCase):
    def test_login_succeeds_when_password_screen_disappears(self):
        page = FakeLoginPage(senha_visivel=[True, True, False])

        fazer_login(page, "usuario@teste.com", "senha")

        page.get_by_role.assert_called_once_with("button", name="Entrar")
        page.wait_for_load_state.assert_called_once_with("networkidle")

    def test_reports_error_message_shown_by_gdoor(self):
        page = FakeLoginPage(
            senha_visivel=[True, True, True],
            erros=["Senha inválida"],
        )

        with self.assertRaisesRegex(RuntimeError, "Senha inválida"):
            fazer_login(page, "usuario@teste.com", "errada")

        page.wait_for_load_state.assert_not_called()

    def test_fails_when_password_screen_never_disappears(self):
        page = FakeLoginPage(senha_visivel=[True] + [True] * 100)

        with patch(
            "src.browser.automation.TEMPO_LIMITE_LOGIN_SEGUNDOS",
            0,
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Verifique o email e a senha",
            ):
                fazer_login(page, "usuario@teste.com", "errada")

        page.wait_for_load_state.assert_not_called()

    def test_fails_when_password_is_never_requested(self):
        page = FakeLoginPage(senha_visivel=[False] * 100)

        with patch(
            "src.browser.automation.TEMPO_LIMITE_LOGIN_SEGUNDOS",
            0,
        ):
            with self.assertRaisesRegex(RuntimeError, "email informado"):
                fazer_login(page, "naoexiste@teste.com", "senha")

        page.get_by_role.assert_not_called()


if __name__ == "__main__":
    unittest.main()
