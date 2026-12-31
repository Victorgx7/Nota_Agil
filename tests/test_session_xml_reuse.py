import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from src.browser.automation import (
    consultar_produtos_no_sistema,
    importar_produtos_no_sistema,
)
from src.gui.app import NFeAutoEntry
from src.nfe.parser import carregar_xml_sessao


XML_DOIS_PRODUTOS = """\
<NFe>
  <infNFe>
    <ide><nNF>99</nNF></ide>
    <emit><CNPJ>12345678000199</CNPJ></emit>
    <det>
      <prod>
        <cProd>10</cProd>
        <xProd>Produto Existente</xProd>
        <cEAN>SEM GTIN</cEAN>
        <NCM>12345678</NCM>
        <uCom>UN</uCom>
        <qCom>1</qCom>
        <vUnCom>10.00</vUnCom>
        <CFOP>5102</CFOP>
      </prod>
      <imposto />
    </det>
    <det>
      <prod>
        <cProd>20</cProd>
        <xProd>Produto Faltante</xProd>
        <cEAN>SEM GTIN</cEAN>
        <NCM>12345678</NCM>
        <uCom>UN</uCom>
        <qCom>3</qCom>
        <vUnCom>25.00</vUnCom>
        <CFOP>5102</CFOP>
      </prod>
      <imposto />
    </det>
    <total><ICMSTot><vNF>85.00</vNF></ICMSTot></total>
  </infNFe>
</NFe>
"""


def criar_app_base():
    app = NFeAutoEntry.__new__(NFeAutoEntry)
    app.root = Mock()
    app.root.after.side_effect = lambda _atraso, callback: callback()
    app._encerrando = False
    app.xml_sessao = None
    app.aba_atual = "consulta"
    app.id_nota_digitado = ""
    app.consulta_cancelada = Event()
    app.importacao_cancelada = Event()
    app.importacao_nota_cancelada = Event()
    app.evento_continuar_cadastro = None
    app.thread_abertura_gdoor = None
    app.sessao_gdoor = Mock()
    app.sessao_gdoor.page = Mock()
    app.sessao_gdoor.ativa = False
    for nome in (
        "label_xml_sessao",
        "btn_selecionar_xml_sessao",
        "btn_limpar_xml_sessao",
        "btn_produtos",
        "btn_importar_produtos",
        "btn_notas",
        "btn_consultar",
        "btn_abrir_consulta",
        "barra_progresso_consulta",
        "label_progresso_consulta",
        "resultado_consulta",
        "btn_iniciar_cadastro",
        "btn_parar_cadastro",
        "label_xml_cadastro",
        "barra_progresso_cadastro",
        "status_cadastro",
        "lista_cadastro",
        "label_xml_nota",
        "campo_id",
        "checkbox_ibscbs",
        "status_importacao",
        "btn_iniciar",
    ):
        setattr(app, nome, Mock())
    return app


class SessionXmlReuseTests(unittest.TestCase):
    def test_parses_session_xml_once_and_works_even_after_source_removed(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho_xml = Path(pasta) / "nota.xml"
            caminho_xml.write_text(XML_DOIS_PRODUTOS, encoding="utf-8")
            dados = carregar_xml_sessao(caminho_xml)
            caminho_xml.unlink()

        self.assertEqual(dados["nome_arquivo"], "nota.xml")
        self.assertEqual(dados["dados_nota"]["numero_nota"], "99")
        self.assertEqual(len(dados["dados_nota"]["produtos"]), 2)
        self.assertEqual(len(dados["produtos"]), 2)

    def test_invalid_xml_does_not_clear_previous_session_xml(self):
        app = criar_app_base()
        with tempfile.TemporaryDirectory() as pasta:
            valido = Path(pasta) / "valido.xml"
            invalido = Path(pasta) / "invalido.xml"
            valido.write_text(XML_DOIS_PRODUTOS, encoding="utf-8")
            invalido.write_text("<NFe>", encoding="utf-8")

            with patch(
                "src.gui.app.filedialog.askopenfilename",
                return_value=str(valido),
            ):
                app.selecionar_xml_sessao()

            xml_original = app.xml_sessao
            with (
                patch(
                    "src.gui.app.filedialog.askopenfilename",
                    return_value=str(invalido),
                ),
                patch("src.gui.app.messagebox.showerror") as mostrar_erro,
            ):
                app.selecionar_xml_sessao()

        mostrar_erro.assert_called_once()
        self.assertIs(app.xml_sessao, xml_original)

    def test_reuses_xml_and_consultation_cache_across_all_operations(self):
        app = criar_app_base()
        with tempfile.TemporaryDirectory() as pasta:
            caminho_xml = Path(pasta) / "nota.xml"
            caminho_xml.write_text(XML_DOIS_PRODUTOS, encoding="utf-8")
            with patch(
                "src.gui.app.filedialog.askopenfilename",
                return_value=str(caminho_xml),
            ):
                app.selecionar_xml_sessao()
            # Mesmo sem o arquivo em disco após a leitura inicial, toda a
            # sessão opera a partir dos dados já carregados em memória.
            caminho_xml.unlink()

        app.sessao_gdoor.executar.side_effect = (
            lambda funcao, *args, **kwargs: funcao(*args, page=Mock(), **kwargs)
        )

        # 1) Consulta usa os produtos em memória (não relê o XML do disco)
        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value={},
            ),
            patch("src.browser.automation.abrir_consulta_produtos"),
            patch(
                "src.browser.automation.ler_produtos_xml",
                side_effect=AssertionError("não deveria reler o XML"),
            ),
            patch(
                "src.browser.automation.consultar_produto_na_lista",
                side_effect=[1, 0],
            ),
        ):
            app.executar_consulta_produtos()

        self.assertTrue(app.xml_sessao["consulta_concluida"])
        self.assertEqual(app.xml_sessao["produtos_existentes_qtd"], 1)
        self.assertEqual(
            [p["codigo"] for p in app.xml_sessao["produtos_faltantes"]],
            ["20"],
        )

        # 2) Cadastro reaproveita o resultado da consulta sem reconsultar no GDOOR
        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value={},
            ),
            patch(
                "src.browser.automation.abrir_consulta_produtos",
            ) as abrir_lista,
            patch(
                "src.browser.automation.produto_ja_cadastrado",
            ) as ja_cadastrado,
            patch(
                "src.browser.automation.preencher_campos_iniciais_produto",
            ) as cadastrar,
            patch("src.gui.app.messagebox.showinfo"),
        ):
            app.executar_importacao_produtos(app.xml_sessao)

        abrir_lista.assert_not_called()
        ja_cadastrado.assert_not_called()
        cadastrar.assert_called_once()
        self.assertEqual(cadastrar.call_args.args[1]["codigo"], "20")
        self.assertEqual(app.xml_sessao["produtos_faltantes"], [])
        self.assertEqual(app.xml_sessao["produtos_existentes_qtd"], 2)

        # 3) Importação da nota usa dados_nota em memória
        with patch("src.gui.app.lancar_no_sistema") as lancar:
            app.executar_importacao_nota(
                "777",
                app.xml_sessao["dados_nota"],
                False,
            )

        lancar.assert_called_once()
        self.assertEqual(lancar.call_args.args[0]["numero_nota"], "99")

        # 4) Encerrar a sessão descarta o XML da memória
        app.fechar_aplicacao()
        self.assertIsNone(app.xml_sessao)

    def test_importar_produtos_skips_query_when_missing_list_provided(self):
        produtos_xml = [
            {"codigo": "10", "nome": "Existente"},
            {"codigo": "20", "nome": "Faltante"},
        ]
        progresso = []

        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value={},
            ),
            patch(
                "src.browser.automation.abrir_consulta_produtos",
            ) as abrir_lista,
            patch(
                "src.browser.automation.preencher_campos_iniciais_produto",
            ) as cadastrar,
        ):
            enviados = importar_produtos_no_sistema(
                Path("nota.xml"),
                page=Mock(),
                progress_callback=lambda *ev: progresso.append(ev),
                produtos_xml=produtos_xml,
                produtos_para_cadastrar=[produtos_xml[1]],
            )

        abrir_lista.assert_not_called()
        cadastrar.assert_called_once()
        self.assertEqual(enviados, [produtos_xml[1]])
        self.assertEqual(
            progresso,
            [
                (0, 1, None, "preparando"),
                (1, 1, produtos_xml[1], "processando"),
                (1, 1, produtos_xml[1], "enviado"),
            ],
        )

    def test_consultar_produtos_uses_preloaded_items_without_disk_read(self):
        produtos = [{"codigo": "10", "nome": "Produto em memória"}]

        with (
            patch(
                "src.browser.automation.carregar_configuracao",
                return_value={},
            ),
            patch("src.browser.automation.abrir_consulta_produtos"),
            patch(
                "src.browser.automation.ler_produtos_xml",
                side_effect=AssertionError("não deveria ler do disco"),
            ),
            patch(
                "src.browser.automation.consultar_produto_na_lista",
                return_value=1,
            ),
        ):
            resultados = consultar_produtos_no_sistema(
                [Path("nota.xml")],
                page=Mock(),
                produtos_por_arquivo=[(Path("nota.xml"), produtos)],
            )

        self.assertEqual(len(resultados), 1)
        self.assertTrue(resultados[0]["existe"])


if __name__ == "__main__":
    unittest.main()
