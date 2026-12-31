import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from src.gui.app import NFeAutoEntry


XML_EXEMPLO = """\
<NFe>
  <infNFe>
    <ide><nNF>42</nNF></ide>
    <emit><CNPJ>12345678000199</CNPJ></emit>
    <det>
      <prod>
        <cProd>100</cProd>
        <xProd>Produto teste</xProd>
        <cEAN>SEM GTIN</cEAN>
        <NCM>12345678</NCM>
        <uCom>UN</uCom>
        <qCom>2</qCom>
        <vUnCom>15.00</vUnCom>
        <CFOP>5102</CFOP>
      </prod>
      <imposto />
    </det>
    <total><ICMSTot><vNF>30.00</vNF></ICMSTot></total>
  </infNFe>
</NFe>
"""


class NotaXmlImportSelectionTests(unittest.TestCase):
    def setUp(self):
        self.app = NFeAutoEntry.__new__(NFeAutoEntry)
        self.app.root = Mock()
        self.app.xml_sessao = None
        self.app.aba_atual = "nota"
        self.app.id_nota_digitado = ""
        self.app.label_xml_sessao = Mock()
        self.app.btn_selecionar_xml_sessao = Mock()
        self.app.btn_limpar_xml_sessao = Mock()
        self.app.label_xml_nota = Mock()
        self.app.campo_id = Mock()
        self.app.status_importacao = Mock()
        self.app.btn_iniciar = Mock()
        self.app.importacao_nota_cancelada = Event()

    def test_selects_session_xml_and_enables_note_import(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho_xml = Path(pasta) / "nota.xml"
            caminho_xml.write_text(XML_EXEMPLO, encoding="utf-8")

            with patch(
                "src.gui.app.filedialog.askopenfilename",
                return_value=str(caminho_xml),
            ) as selecionar_arquivo:
                self.app.selecionar_xml_sessao()

        selecionar_arquivo.assert_called_once()
        self.assertIsNotNone(self.app.xml_sessao)
        self.assertEqual(self.app.xml_sessao["caminho"], caminho_xml)
        self.app.btn_iniciar.configure.assert_called_with(state="normal")
        self.assertIn(
            "NF-e nº 42",
            self.app.label_xml_nota.configure.call_args.kwargs["text"],
        )

    def test_starts_import_using_cached_session_xml_data(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho_xml = Path(pasta) / "nota.xml"
            caminho_xml.write_text(XML_EXEMPLO, encoding="utf-8")
            with patch(
                "src.gui.app.filedialog.askopenfilename",
                return_value=str(caminho_xml),
            ):
                self.app.selecionar_xml_sessao()

        self.app.sessao_gdoor = Mock()
        self.app.sessao_gdoor.page = Mock()
        self.app.campo_id.get.return_value = "123"
        self.app.checkbox_ibscbs = Mock()
        self.app.checkbox_ibscbs.get.return_value = False
        self.app.btn_produtos = Mock()
        self.app.btn_importar_produtos = Mock()
        self.app.btn_notas = Mock()

        with patch("src.gui.app.threading.Thread") as thread_class:
            self.app.iniciar_importacao()

        thread_class.assert_called_once()
        thread_class.return_value.start.assert_called_once_with()
        self.assertEqual(
            thread_class.call_args.kwargs["args"],
            ("123", self.app.xml_sessao["dados_nota"], False),
        )


if __name__ == "__main__":
    unittest.main()
