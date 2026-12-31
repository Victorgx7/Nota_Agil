import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from src.gui.app import NFeAutoEntry


def criar_app():
    app = NFeAutoEntry.__new__(NFeAutoEntry)
    app.root = Mock()
    app._encerrando = False
    app.consulta_cancelada = Event()
    app.importacao_cancelada = Event()
    app.importacao_nota_cancelada = Event()
    app.sessao_gdoor = Mock()
    for nome in (
        "btn_produtos",
        "btn_importar_produtos",
        "btn_notas",
        "btn_adicionar_xml",
        "btn_remover_xml",
        "btn_consultar",
        "btn_abrir_consulta",
        "barra_progresso_consulta",
        "label_progresso_consulta",
        "resultado_consulta",
        "status_importacao",
        "btn_iniciar",
        "campo_id",
        "checkbox_ibscbs",
        "btn_selecionar_xml_sessao",
        "btn_limpar_xml_sessao",
    ):
        setattr(app, nome, Mock())
    return app


def estado_menu(app):
    return [
        botao.configure.call_args.kwargs.get("state")
        for botao in (
            app.btn_produtos,
            app.btn_importar_produtos,
            app.btn_notas,
        )
    ]


class GuiMenuLockTests(unittest.TestCase):
    def test_product_query_locks_and_unlocks_menu(self):
        app = criar_app()

        with patch("src.gui.app.threading.Thread"):
            app.iniciar_consulta_produtos()
        self.assertEqual(estado_menu(app), ["disabled"] * 3)

        app.finalizar_consulta("fim")
        self.assertEqual(estado_menu(app), ["normal"] * 3)

    def test_note_import_locks_and_unlocks_menu(self):
        app = criar_app()
        app.campo_id.get.return_value = "123"
        app.checkbox_ibscbs.get.return_value = 0
        app.xml_sessao = {
            "caminho": Path("nota.xml"),
            "nome_arquivo": "nota.xml",
            "dados_nota": {"numero_nota": "1", "produtos": [{"codigo": "1"}]},
            "produtos": [{"codigo": "1", "nome": "Produto"}],
        }

        with patch("src.gui.app.threading.Thread"):
            app.iniciar_importacao()
        self.assertEqual(estado_menu(app), ["disabled"] * 3)
        self.assertEqual(
            app.btn_selecionar_xml_sessao.configure.call_args.kwargs.get("state"),
            "disabled",
        )
        self.assertEqual(
            app.btn_limpar_xml_sessao.configure.call_args.kwargs.get("state"),
            "disabled",
        )

        app.finalizar_importacao("fim")
        self.assertEqual(estado_menu(app), ["normal"] * 3)
        self.assertEqual(
            app.btn_selecionar_xml_sessao.configure.call_args.kwargs.get("state"),
            "normal",
        )
        self.assertEqual(
            app.btn_limpar_xml_sessao.configure.call_args.kwargs.get("state"),
            "normal",
        )


if __name__ == "__main__":
    unittest.main()
