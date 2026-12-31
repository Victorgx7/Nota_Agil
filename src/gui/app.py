"""Ponto de entrada da interface gráfica."""
import threading
from tkinter import filedialog, messagebox
from xml.parsers.expat import ExpatError

import customtkinter as ctk

from src.browser.automation import (
    GDoorSession,
    consultar_produtos_no_sistema,
    importar_produtos_no_sistema,
    lancar_no_sistema,
)
from src.nfe.parser import carregar_xml_sessao


class NFeAutoEntry:

    def __init__(self, root):

        self.root = root
        self.sessao_gdoor = None
        self.xml_sessao = None
        self.aba_atual = None
        self.id_nota_digitado = ""
        self.consulta_cancelada = threading.Event()
        self.importacao_cancelada = threading.Event()
        self.importacao_nota_cancelada = threading.Event()
        self.evento_continuar_cadastro = None
        self._encerrando = False
        self.thread_abertura_gdoor = None
        self.root.title("NotaÁgil")
        self.root.geometry("900x600")
        self.root.minsize(750, 500)
        self.root.protocol("WM_DELETE_WINDOW", self.fechar_aplicacao)

        # Configurações visuais
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # Tela inicial de autenticação
        self.criar_tela_login()

    def criar_tela_login(self):
        self.container = ctk.CTkFrame(self.root)
        self.container.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=25
        )

        frame_login = ctk.CTkFrame(self.container)
        frame_login.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(
            frame_login,
            text="Acesso ao Gdoor",
            font=("Arial", 24, "bold")
        ).pack(pady=(25, 20), padx=40)

        self.campo_email_login = ctk.CTkEntry(
            frame_login,
            width=320,
            height=40,
            placeholder_text="Email"
        )
        self.campo_email_login.pack(pady=8)

        self.campo_senha_login = ctk.CTkEntry(
            frame_login,
            width=320,
            height=40,
            placeholder_text="Senha",
            show="*"
        )
        self.campo_senha_login.pack(pady=8)

        self.mensagem_login = ctk.CTkLabel(
            frame_login,
            text=""
        )
        self.mensagem_login.pack(pady=(8, 0))

        self.btn_abrir_gdoor = ctk.CTkButton(
            frame_login,
            text="Abrir Gdoor",
            width=320,
            height=45,
            command=self.abrir_gdoor
        )
        self.btn_abrir_gdoor.pack(pady=(15, 25))

    def abrir_gdoor(self):
        email = self.campo_email_login.get().strip()
        senha = self.campo_senha_login.get()

        if not email or not senha:
            self.mensagem_login.configure(
                text="Informe o email e a senha."
            )
            return

        self.btn_abrir_gdoor.configure(
            state="disabled",
            text="Abrindo Gdoor..."
        )
        self.mensagem_login.configure(text="")

        self.thread_abertura_gdoor = threading.Thread(
            target=self.executar_abertura_gdoor,
            args=(email, senha),
            daemon=True,
        )
        self.thread_abertura_gdoor.start()

    def executar_abertura_gdoor(self, email, senha):
        try:
            self.sessao_gdoor = GDoorSession(
                email,
                senha
            )
            if self._encerrando:
                self.sessao_gdoor.fechar()
                return
            self.sessao_gdoor.abrir()
            if not self._encerrando:
                self.root.after(0, self.criar_interface)
        except Exception as exc:
            if self._encerrando:
                return
            mensagem_erro = str(exc)
            self.root.after(
                0,
                lambda: self.mostrar_erro_login(mensagem_erro)
            )

    def fechar_aplicacao(self):
        if self._encerrando:
            return

        self._encerrando = True
        self.xml_sessao = None
        self.consulta_cancelada.set()
        self.importacao_cancelada.set()
        self.importacao_nota_cancelada.set()
        for nome_evento in (
            "evento_continuar_cadastro",
            "evento_continuar_importacao",
        ):
            evento = getattr(self, nome_evento, None)
            if evento is not None:
                evento.set()

        if self.sessao_gdoor:
            self.sessao_gdoor.fechar()
        self._aguardar_fechamento()

    def _aguardar_fechamento(self):
        thread_abertura_ativa = (
            self.thread_abertura_gdoor is not None
            and self.thread_abertura_gdoor.is_alive()
        )
        sessao_ativa = (
            self.sessao_gdoor is not None
            and self.sessao_gdoor.ativa
        )
        if thread_abertura_ativa or sessao_ativa:
            self.root.after(100, self._aguardar_fechamento)
            return
        self.root.destroy()

    def mostrar_erro_login(self, mensagem):
        self.mensagem_login.configure(
            text=f"Falha ao abrir o Gdoor: {mensagem}"
        )
        self.btn_abrir_gdoor.configure(
            state="normal",
            text="Abrir Gdoor"
        )

    def obter_xml_sessao(self):
        return getattr(self, "xml_sessao", None)

    def criar_interface(self):

        if hasattr(self, "container"):
            self.container.destroy()

        # Container principal
        self.container = ctk.CTkFrame(self.root)
        self.container.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=20
        )

        # Título
        self.titulo = ctk.CTkLabel(
            self.container,
            text="NotaÁgil",
            font=("Arial", 26, "bold")
        )
        self.titulo.pack(pady=(14, 2))

        self.subtitulo = ctk.CTkLabel(
            self.container,
            text="Selecione um XML para reutilizá-lo durante toda a sessão"
        )
        self.subtitulo.pack(pady=(0, 10))

        # Barra fixa do XML da sessão
        self.barra_xml_sessao = ctk.CTkFrame(self.container)
        self.barra_xml_sessao.pack(fill="x", padx=25, pady=(0, 12))

        self.label_xml_sessao = ctk.CTkLabel(
            self.barra_xml_sessao,
            text="",
            anchor="w",
        )
        self.label_xml_sessao.pack(
            side="left",
            fill="x",
            expand=True,
            padx=(15, 10),
            pady=10,
        )

        self.btn_limpar_xml_sessao = ctk.CTkButton(
            self.barra_xml_sessao,
            text="Limpar",
            width=80,
            height=34,
            fg_color="#5A6268",
            hover_color="#495057",
            command=self.limpar_xml_sessao,
            state="disabled",
        )
        self.btn_limpar_xml_sessao.pack(
            side="right",
            padx=(0, 12),
            pady=8,
        )

        self.btn_selecionar_xml_sessao = ctk.CTkButton(
            self.barra_xml_sessao,
            text="Selecionar XML",
            width=140,
            height=34,
            command=self.selecionar_xml_sessao,
        )
        self.btn_selecionar_xml_sessao.pack(
            side="right",
            padx=(0, 8),
            pady=8,
        )

        # Área das opções
        self.opcoes = ctk.CTkFrame(
            self.container,
            fg_color="transparent"
        )
        self.opcoes.pack(fill="x", padx=15)

        self.btn_produtos = ctk.CTkButton(
            self.opcoes,
            text="Consultar produtos",
            height=46,
            command=self.selecionar_produtos
        )
        self.btn_produtos.pack(
            side="left",
            expand=True,
            fill="x",
            padx=10
        )

        self.btn_importar_produtos = ctk.CTkButton(
            self.opcoes,
            text="Cadastrar produtos",
            height=46,
            command=self.selecionar_cadastro_produtos
        )
        self.btn_importar_produtos.pack(
            side="left",
            expand=True,
            fill="x",
            padx=10
        )

        self.btn_notas = ctk.CTkButton(
            self.opcoes,
            text="Importar nota",
            height=46,
            command=self.selecionar_nota
        )
        self.btn_notas.pack(
            side="left",
            expand=True,
            fill="x",
            padx=10
        )

        # Área de conteúdo
        self.conteudo = ctk.CTkFrame(self.container)
        self.conteudo.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=(12, 20)
        )

        self.atualizar_barra_xml_sessao()
        self.selecionar_produtos()

    def selecionar_xml_sessao(self):
        caminho_arquivo = filedialog.askopenfilename(
            parent=self.root,
            title="Selecione um XML de NF-e",
            filetypes=[("Arquivos XML", "*.xml")],
        )
        if not caminho_arquivo:
            return

        try:
            dados_xml = carregar_xml_sessao(caminho_arquivo)
        except (
            AttributeError,
            ExpatError,
            KeyError,
            OSError,
            TypeError,
            ValueError,
        ) as exc:
            messagebox.showerror(
                "Falha ao carregar XML",
                f"Não foi possível carregar o arquivo:\n{exc}",
                parent=self.root,
            )
            return

        self.xml_sessao = {
            **dados_xml,
            "consulta_concluida": False,
            "produtos_faltantes": None,
            "produtos_existentes_qtd": 0,
            "resultados_consulta": None,
            "resumo_consulta": "",
        }
        self.id_nota_digitado = ""
        self.atualizar_barra_xml_sessao()
        self.sincronizar_aba_com_xml_sessao(novo_xml=True)

    def limpar_xml_sessao(self):
        self.xml_sessao = None
        self.id_nota_digitado = ""
        self.atualizar_barra_xml_sessao()
        self.sincronizar_aba_com_xml_sessao(novo_xml=True)

    def atualizar_barra_xml_sessao(self):
        label = getattr(self, "label_xml_sessao", None)
        btn_selecionar = getattr(self, "btn_selecionar_xml_sessao", None)
        btn_limpar = getattr(self, "btn_limpar_xml_sessao", None)
        if label is None:
            return

        xml_sessao = self.obter_xml_sessao()
        if xml_sessao is None:
            label.configure(
                text="XML da sessão: nenhum arquivo selecionado"
            )
            if btn_selecionar is not None:
                btn_selecionar.configure(text="Selecionar XML")
            if btn_limpar is not None:
                btn_limpar.configure(state="disabled")
            return

        numero_nota = xml_sessao["dados_nota"].get("numero_nota", "-")
        total_produtos = len(xml_sessao["produtos"])
        resumo = (
            f"XML ativo: {xml_sessao['nome_arquivo']}  •  "
            f"NF-e nº {numero_nota}  •  {total_produtos} produto(s)"
        )
        if (
            xml_sessao.get("consulta_concluida")
            and xml_sessao.get("produtos_faltantes") is not None
        ):
            faltantes = len(xml_sessao["produtos_faltantes"])
            resumo += f" ({faltantes} faltante(s))"

        label.configure(text=resumo)
        if btn_selecionar is not None:
            btn_selecionar.configure(text="Trocar XML")
        if btn_limpar is not None:
            btn_limpar.configure(state="normal")

    def sincronizar_aba_com_xml_sessao(self, novo_xml=False):
        aba = getattr(self, "aba_atual", None)
        if aba == "consulta":
            self.sincronizar_aba_consulta(novo_xml=novo_xml)
        elif aba == "cadastro":
            self.sincronizar_aba_cadastro(novo_xml=novo_xml)
        elif aba == "nota":
            self.sincronizar_aba_nota(novo_xml=novo_xml)

    def _salvar_id_nota_temporario(self):
        if getattr(self, "aba_atual", None) == "nota":
            campo = getattr(self, "campo_id", None)
            if campo is not None:
                self.id_nota_digitado = campo.get().strip()

    def selecionar_cadastro_produtos(self):
        self._salvar_id_nota_temporario()
        self.limpar_conteudo()
        self.aba_atual = "cadastro"

        ctk.CTkLabel(
            self.conteudo,
            text="Cadastro de produtos",
            font=("Arial", 20, "bold"),
        ).pack(pady=(16, 4))
        ctk.CTkLabel(
            self.conteudo,
            text="Cadastra no GDOOR os produtos faltantes do XML ativo na sessão.",
        ).pack(pady=(0, 10))

        botoes_cadastro = ctk.CTkFrame(
            self.conteudo,
            fg_color="transparent",
        )
        botoes_cadastro.pack(pady=5)

        self.btn_iniciar_cadastro = ctk.CTkButton(
            botoes_cadastro,
            text="Iniciar cadastro",
            command=self.iniciar_importacao_produtos,
            state="disabled",
        )
        self.btn_iniciar_cadastro.pack(side="left", padx=5)

        self.btn_parar_cadastro = ctk.CTkButton(
            botoes_cadastro,
            text="Parar cadastro",
            fg_color="#C62828",
            hover_color="#A31616",
            command=self.parar_importacao_produtos,
            state="disabled",
        )
        self.btn_parar_cadastro.pack(side="left", padx=5)

        self.label_xml_cadastro = ctk.CTkLabel(
            self.conteudo,
            text="Nenhum XML selecionado.",
        )
        self.label_xml_cadastro.pack(pady=(5, 6))

        self.barra_progresso_cadastro = ctk.CTkProgressBar(
            self.conteudo,
            width=650,
        )
        self.barra_progresso_cadastro.set(0)
        self.barra_progresso_cadastro.pack(
            padx=20,
            pady=(4, 0),
            fill="x",
        )
        self.status_cadastro = ctk.CTkLabel(
            self.conteudo,
            text="Aguardando XML.",
        )
        self.status_cadastro.pack(pady=(0, 6))

        self.lista_cadastro = ctk.CTkTextbox(
            self.conteudo,
            width=650,
            height=250,
        )
        self.lista_cadastro.pack(
            padx=20,
            pady=(4, 12),
            fill="both",
            expand=True,
        )

        self.sincronizar_aba_cadastro()

    def sincronizar_aba_cadastro(self, novo_xml=False):
        xml_sessao = self.obter_xml_sessao()
        if novo_xml:
            self.barra_progresso_cadastro.set(0)
            self.lista_cadastro.delete("1.0", "end")

        if xml_sessao is None:
            self.label_xml_cadastro.configure(
                text="Nenhum XML selecionado na sessão."
            )
            self.status_cadastro.configure(
                text="Selecione um XML no topo da janela."
            )
            self.btn_iniciar_cadastro.configure(state="disabled")
            return

        total_produtos = len(xml_sessao["produtos"])
        self.label_xml_cadastro.configure(
            text=(
                f"XML da sessão: {xml_sessao['nome_arquivo']} "
                f"({total_produtos} produto(s))"
            )
        )
        if (
            xml_sessao.get("consulta_concluida")
            and xml_sessao.get("produtos_faltantes") is not None
        ):
            faltantes = len(xml_sessao["produtos_faltantes"])
            existentes = xml_sessao.get("produtos_existentes_qtd", 0)
            if faltantes == 0:
                self.status_cadastro.configure(
                    text=(
                        f"Todos os {total_produtos} produto(s) deste XML "
                        "já estão cadastrados no GDOOR."
                    )
                )
            else:
                self.status_cadastro.configure(
                    text=(
                        f"Pronto para cadastrar {faltantes} produto(s) "
                        f"faltante(s) ({existentes} já existente(s))."
                    )
                )
        else:
            self.status_cadastro.configure(
                text=(
                    "Pronto para iniciar o cadastro "
                    "(os itens serão consultados antes do envio)."
                )
            )
        self.btn_iniciar_cadastro.configure(state="normal")

    def iniciar_importacao_produtos(self):
        if not self.sessao_gdoor or not self.sessao_gdoor.page:
            self.mostrar_aviso_sessao()
            return

        xml_sessao = self.obter_xml_sessao()
        if not xml_sessao:
            messagebox.showerror(
                "XML não selecionado",
                "Selecione um arquivo XML no topo da janela antes de iniciar.",
                parent=self.root,
            )
            return

        self.importacao_cancelada.clear()
        self.btn_iniciar_cadastro.configure(state="disabled")
        self.btn_parar_cadastro.configure(
            state="normal",
            text="Parar cadastro",
        )
        self.barra_progresso_cadastro.set(0)
        self.status_cadastro.configure(text="Preparando cadastro...")
        self.lista_cadastro.delete("1.0", "end")
        self.btn_importar_produtos.configure(
            state="disabled",
            text="Cadastrando..."
        )
        self.definir_menu_habilitado(False)
        threading.Thread(
            target=self.executar_importacao_produtos,
            args=(xml_sessao,),
            daemon=True
        ).start()

    def parar_importacao_produtos(self):
        self.importacao_cancelada.set()
        if self.evento_continuar_cadastro is not None:
            self.evento_continuar_cadastro.set()
        self.btn_parar_cadastro.configure(
            state="disabled",
            text="Parando após o produto atual...",
        )
        self.status_cadastro.configure(
            text="O cadastro será interrompido após o produto atual."
        )

    def executar_importacao_produtos(self, xml_sessao):
        usar_cache_consulta = bool(
            xml_sessao.get("consulta_concluida")
            and xml_sessao.get("produtos_faltantes") is not None
        )
        produtos_pre_consultados = (
            list(xml_sessao["produtos_faltantes"])
            if usar_cache_consulta
            else None
        )
        ausentes_detectados = (
            list(produtos_pre_consultados)
            if usar_cache_consulta
            else []
        )

        try:
            self.total_cadastro = 0
            self.total_produtos_xml = (
                len(xml_sessao["produtos"]) if usar_cache_consulta else 0
            )
            self.produtos_existentes = (
                xml_sessao.get("produtos_existentes_qtd", 0)
                if usar_cache_consulta
                else 0
            )
            self.consulta_cadastro_interrompida = False

            def informar_progresso(indice, total, produto, estado):
                if estado == "consultando":
                    self.total_produtos_xml = total
                    self.produtos_existentes = 0
                elif estado == "existente":
                    self.produtos_existentes += 1
                elif estado == "ausente" and produto is not None:
                    ausentes_detectados.append(produto)
                elif estado == "preparando":
                    self.total_cadastro = total
                elif estado == "consulta_interrompida":
                    self.consulta_cadastro_interrompida = True
                self.root.after(
                    0,
                    lambda i=indice, t=total, p=produto, s=estado: (
                        self.atualizar_progresso_cadastro(
                            i,
                            t,
                            p,
                            s,
                        )
                    ),
                )

            produtos = self.sessao_gdoor.executar(
                importar_produtos_no_sistema,
                xml_sessao["caminho"],
                aguardar=False,
                progress_callback=informar_progresso,
                stop_event=self.importacao_cancelada,
                aguardar_correcao_manual=self.aguardar_correcao_cadastro,
                produtos_xml=xml_sessao["produtos"],
                produtos_para_cadastrar=produtos_pre_consultados,
            )
            produtos = produtos or []

            if not self.consulta_cadastro_interrompida:
                codigos_enviados = {
                    item["codigo"] for item in produtos
                }
                restantes = [
                    item
                    for item in ausentes_detectados
                    if item["codigo"] not in codigos_enviados
                ]
                xml_sessao["consulta_concluida"] = True
                xml_sessao["produtos_faltantes"] = restantes
                xml_sessao["produtos_existentes_qtd"] = (
                    len(xml_sessao["produtos"]) - len(restantes)
                )

            if self.consulta_cadastro_interrompida:
                mensagem = (
                    "Consulta interrompida antes do cadastro. "
                    f"{self.produtos_existentes} produto(s) já existente(s); "
                    "nenhum produto novo foi enviado."
                )
            elif (
                self.importacao_cancelada.is_set()
                and len(produtos) < self.total_cadastro
            ):
                mensagem = (
                    f"Cadastro interrompido: {len(produtos)}/"
                    f"{self.total_cadastro} produto(s) novo(s) enviado(s) "
                    f"ao GDOOR; {self.produtos_existentes} já existente(s)."
                )
            elif self.total_produtos_xml and not self.total_cadastro:
                mensagem = (
                    f"Todos os {self.total_produtos_xml} produto(s) do XML "
                    "já estão cadastrados. Nenhum cadastro foi iniciado."
                )
            elif not produtos:
                mensagem = "O XML não contém produtos para cadastrar."
            else:
                mensagem = (
                    f"{len(produtos)} produto(s) novo(s) enviado(s) ao "
                    f"GDOOR; {self.produtos_existentes} já existente(s). "
                    "Confira os cadastros no sistema."
                )
            erro = False
        except Exception as exc:
            xml_sessao["consulta_concluida"] = False
            xml_sessao["produtos_faltantes"] = None
            mensagem = f"Erro ao processar o XML: {exc}"
            erro = True

        self.root.after(
            0,
            lambda texto=mensagem, falhou=erro: (
                self.finalizar_importacao_produtos(texto, falhou)
            )
        )

    def aguardar_correcao_cadastro(self, produto, erro):
        evento = threading.Event()
        self.evento_continuar_cadastro = evento
        self.root.after(
            0,
            lambda p=produto, e=str(erro): (
                self.solicitar_correcao_cadastro(p, e)
            ),
        )
        evento.wait()
        self.evento_continuar_cadastro = None
        return not self.importacao_cancelada.is_set()

    def solicitar_correcao_cadastro(self, produto, erro):
        mensagem = (
            f"Cadastro pausado em {produto['codigo']} - {produto['nome']}. "
            f"Corrija os campos no GDOOR e clique em Continuar; o programa "
            f"salvará o produto. Erro: {erro}"
        )
        self.status_cadastro.configure(text=mensagem)
        self.lista_cadastro.insert("end", f"{mensagem}\n")
        self.lista_cadastro.see("end")
        self.btn_iniciar_cadastro.configure(
            state="normal",
            text="Continuar",
            command=self.continuar_cadastro_produto,
        )

    def continuar_cadastro_produto(self):
        evento = self.evento_continuar_cadastro
        if evento is None:
            return
        self.btn_iniciar_cadastro.configure(
            state="disabled",
            text="Continuando...",
            command=self.iniciar_importacao_produtos,
        )
        self.status_cadastro.configure(
            text="Correção concluída. Salvando o produto..."
        )
        evento.set()

    def finalizar_importacao_produtos(self, mensagem, erro):
        self.btn_importar_produtos.configure(
            text="Cadastrar produtos"
        )
        self.btn_iniciar_cadastro.configure(
            state=(
                "normal"
                if self.obter_xml_sessao() is not None
                else "disabled"
            ),
            text="Iniciar cadastro",
            command=self.iniciar_importacao_produtos,
        )
        self.definir_menu_habilitado(True)
        self.atualizar_barra_xml_sessao()
        self.btn_parar_cadastro.configure(
            state="disabled",
            text="Parar cadastro",
        )
        self.status_cadastro.configure(text=mensagem)
        self.lista_cadastro.insert("end", f"\n{mensagem}\n")
        self.lista_cadastro.see("end")
        if erro:
            messagebox.showerror("Falha no processamento", mensagem)
        else:
            messagebox.showinfo("Processamento concluído", mensagem)

    def atualizar_progresso_cadastro(
        self,
        indice,
        total,
        produto,
        estado,
    ):
        progresso = indice / total if total else 0
        if estado == "consultando":
            self.barra_progresso_cadastro.set(0)
            self.status_cadastro.configure(
                text=f"Consultando {total} produto(s) antes do cadastro..."
            )
            return
        if estado in ("existente", "ausente"):
            self.barra_progresso_cadastro.set(progresso)
            nome_produto = f"{produto['codigo']} - {produto['nome']}"
            if estado == "existente":
                texto = f"Já cadastrado: {nome_produto}"
                self.status_cadastro.configure(
                    text=f"Consulta {indice}/{total} | Produto já cadastrado"
                )
            else:
                texto = f"Não encontrado; será cadastrado: {nome_produto}"
                self.status_cadastro.configure(
                    text=f"Consulta {indice}/{total} | Produto novo"
                )
            self.lista_cadastro.insert("end", f"{texto}\n")
            self.lista_cadastro.see("end")
            return
        if estado == "consulta_interrompida":
            self.status_cadastro.configure(
                text=(
                    "Consulta interrompida. Nenhum produto novo foi "
                    "enviado para cadastro."
                )
            )
            return
        if estado == "preparando":
            self.status_cadastro.configure(
                text=(
                    f"{self.produtos_existentes} já cadastrado(s); "
                    f"0/{total} produto(s) novo(s) no cadastro"
                )
            )
            self.barra_progresso_cadastro.set(0)
            return

        if estado == "interrompido":
            self.barra_progresso_cadastro.set(progresso)
            self.status_cadastro.configure(
                text=f"Cadastro interrompido: {indice}/{total} enviados"
            )
            self.lista_cadastro.insert(
                "end",
                f"Cadastro interrompido após {indice}/{total} produto(s).\n",
            )
            self.lista_cadastro.see("end")
            return

        nome_produto = f"{produto['codigo']} - {produto['nome']}"
        if estado == "processando":
            self.status_cadastro.configure(
                text=(
                    f"Processando produto novo {indice}/{total} | "
                    f"{self.produtos_existentes} já existente(s)"
                )
            )
            self.lista_cadastro.insert(
                "end",
                f"Processando {indice}/{total}: {nome_produto}\n",
            )
        elif estado == "enviado":
            self.barra_progresso_cadastro.set(progresso)
            self.status_cadastro.configure(
                text=f"{indice}/{total} produtos enviados ao GDOOR"
            )
            self.lista_cadastro.insert(
                "end",
                f"Salvamento enviado ao GDOOR: {nome_produto}\n",
            )
        elif estado == "erro":
            self.status_cadastro.configure(
                text=f"Falha no produto {indice}/{total}"
            )
            self.lista_cadastro.insert(
                "end",
                f"Falha ao processar {indice}/{total}: {nome_produto}\n",
            )
        self.lista_cadastro.see("end")

    def selecionar_produtos(self):
        self._salvar_id_nota_temporario()
        self.limpar_conteudo()
        self.aba_atual = "consulta"

        titulo = ctk.CTkLabel(
            self.conteudo,
            text="Consulte produtos do sistema",
            font=("Arial", 20, "bold")
        )
        titulo.pack(pady=(16, 4))

        descricao = ctk.CTkLabel(
            self.conteudo,
            text=(
                "Consulte no GDOOR quais produtos do XML ativo "
                "já existem no sistema."
            ),
        )
        descricao.pack(pady=(0, 10))

        botoes_produtos = ctk.CTkFrame(
            self.conteudo,
            fg_color="transparent"
        )
        botoes_produtos.pack(pady=8)

        self.btn_consultar = ctk.CTkButton(
            botoes_produtos,
            text="Consultar produtos no sistema",
            height=40,
            command=self.iniciar_consulta_produtos,
            state="disabled",
        )
        self.btn_consultar.pack(side="left", padx=(0, 8))

        self.btn_abrir_consulta = ctk.CTkButton(
            botoes_produtos,
            text="Parar consulta",
            height=40,
            fg_color="#C62828",
            hover_color="#A31616",
            command=self.parar_consulta,
            state="disabled"
        )
        self.btn_abrir_consulta.pack(side="left")

        self.barra_progresso_consulta = ctk.CTkProgressBar(
            self.conteudo,
            width=650,
        )
        self.barra_progresso_consulta.set(0)
        self.barra_progresso_consulta.pack(
            padx=20,
            pady=(5, 0),
            fill="x",
        )

        self.label_progresso_consulta = ctk.CTkLabel(
            self.conteudo,
            text="Consultados: 0/0 | Faltantes: 0",
        )
        self.label_progresso_consulta.pack(pady=(0, 5))

        self.resultado_consulta = ctk.CTkTextbox(
            self.conteudo,
            width=650,
            height=280
        )
        self.resultado_consulta._textbox.tag_config(
            "existente",
            foreground="#2ECC71",
            font=("Arial", 13, "bold")
        )
        self.resultado_consulta._textbox.tag_config(
            "inexistente",
            foreground="#E74C3C",
            font=("Arial", 13, "bold")
        )
        self.resultado_consulta.pack(
            padx=20,
            pady=(5, 14),
            fill="both",
            expand=True
        )

        self.sincronizar_aba_consulta()

    def sincronizar_aba_consulta(self, novo_xml=False):
        xml_sessao = self.obter_xml_sessao()
        self.resultado_consulta.delete("1.0", "end")

        if xml_sessao is None:
            self.btn_consultar.configure(state="disabled")
            self.barra_progresso_consulta.set(0)
            self.label_progresso_consulta.configure(
                text="Selecione um XML no topo da janela para consultar."
            )
            return

        self.btn_consultar.configure(state="normal")
        total = len(xml_sessao["produtos"])
        resultados = (
            None if novo_xml else xml_sessao.get("resultados_consulta")
        )
        if resultados:
            faltantes = sum(
                1
                for item in resultados
                if not item["existe"] and not item.get("indeterminado")
            )
            self.atualizar_progresso_consulta(
                len(resultados),
                total,
                faltantes,
            )
            for item in resultados:
                self.atualizar_resultado(
                    item["texto"],
                    existe=(
                        None
                        if item.get("indeterminado")
                        else item["existe"]
                    ),
                )
            resumo = xml_sessao.get("resumo_consulta", "")
            if resumo:
                self.atualizar_resultado(resumo)
            return

        self.barra_progresso_consulta.set(0)
        self.label_progresso_consulta.configure(
            text=f"Consultados: 0/{total} | Faltantes: 0"
        )

    def parar_consulta(self):
        self.consulta_cancelada.set()
        self.btn_abrir_consulta.configure(
            state="disabled",
            text="Parando..."
        )

    def iniciar_consulta_produtos(self):
        self.consulta_cancelada.clear()
        self.definir_menu_habilitado(False)
        self.barra_progresso_consulta.set(0)
        self.label_progresso_consulta.configure(
            text="Preparando consulta..."
        )
        self.btn_consultar.configure(
            state="disabled",
            text="Consultando..."
        )
        self.btn_abrir_consulta.configure(
            state="normal",
            text="Parar consulta"
        )
        self.resultado_consulta.delete("1.0", "end")

        threading.Thread(
            target=self.executar_consulta_produtos,
            daemon=True
        ).start()

    def executar_consulta_produtos(self):
        if not self.sessao_gdoor or not self.sessao_gdoor.page:
            self.root.after(
                0,
                lambda: self.atualizar_resultado(
                    "Abra o Gdoor antes de consultar.",
                    finalizar=True
                )
            )
            return

        xml_sessao = self.obter_xml_sessao()
        if not xml_sessao:
            self.root.after(
                0,
                lambda: self.atualizar_resultado(
                    "Nenhum XML selecionado. Use o botão "
                    "'Selecionar XML' no topo da janela antes de iniciar.",
                    finalizar=True
                )
            )
            return

        try:
            resultados = self.sessao_gdoor.executar(
                consultar_produtos_no_sistema,
                [xml_sessao["caminho"]],
                produtos_por_arquivo=[
                    (xml_sessao["caminho"], xml_sessao["produtos"])
                ],
                stop_event=self.consulta_cancelada,
                callback=lambda resultado: self.root.after(
                    0,
                    lambda item=resultado: (
                        self.atualizar_resultado(
                            item["texto"],
                            existe=(
                                None
                                if item.get("indeterminado")
                                else item["existe"]
                            ),
                        )
                    )
                ),
                progress_callback=lambda consultados, total, faltantes: (
                    self.root.after(
                        0,
                        lambda c=consultados, t=total, f=faltantes: (
                            self.atualizar_progresso_consulta(c, t, f)
                        ),
                    )
                ),
            )
            existentes = sum(1 for item in resultados if item["existe"])
            nao_confirmados = sum(
                1 for item in resultados if item.get("indeterminado")
            )
            faltantes = len(resultados) - existentes - nao_confirmados
            interrompida = self.consulta_cancelada.is_set()
            estado = (
                "Consulta interrompida"
                if interrompida
                else "Consulta concluída"
            )
            resumo = (
                f"\n{estado}: {len(resultados)} consultado(s), "
                f"{existentes} existente(s) e {faltantes} faltante(s)."
            )
            if nao_confirmados:
                resumo += (
                    f" {nao_confirmados} não confirmado(s) por falta de "
                    "resposta do GDOOR; confira manualmente."
                )

            xml_sessao["resultados_consulta"] = resultados
            xml_sessao["resumo_consulta"] = resumo
            if (
                not interrompida
                and nao_confirmados == 0
                and len(resultados) == len(xml_sessao["produtos"])
            ):
                xml_sessao["consulta_concluida"] = True
                xml_sessao["produtos_faltantes"] = [
                    item["produto"]
                    for item in resultados
                    if not item["existe"]
                ]
                xml_sessao["produtos_existentes_qtd"] = existentes
            else:
                xml_sessao["consulta_concluida"] = False
                xml_sessao["produtos_faltantes"] = None

            self.root.after(
                0,
                lambda: self.finalizar_consulta(resumo)
            )
        except Exception as exc:
            mensagem_erro = f"Erro na consulta: {exc}"
            self.root.after(
                0,
                lambda: self.finalizar_consulta(mensagem_erro)
            )

    def atualizar_progresso_consulta(self, consultados, total, faltantes):
        progresso = consultados / total if total else 0
        self.barra_progresso_consulta.set(progresso)
        self.label_progresso_consulta.configure(
            text=(
                f"Consultados: {consultados}/{total} | "
                f"Faltantes: {faltantes}"
            )
        )

    def atualizar_resultado(self, texto, finalizar=False, existe=None):
        if existe is not None:
            marcacao = "EXISTE" if existe else "NÃO EXISTE"
            simbolo = "●"
            inicio = self.resultado_consulta._textbox.index("end-1c")
            self.resultado_consulta.insert(
                "end",
                f"{simbolo} {marcacao}"
            )
            fim = self.resultado_consulta._textbox.index("end-1c")
            self.resultado_consulta._textbox.tag_add(
                "existente" if existe else "inexistente",
                inicio,
                fim
            )

            inicio_texto = texto.find(" - ")
            if inicio_texto >= 0:
                prefixo = (
                    texto[:inicio_texto]
                    .replace("NÃO EXISTE", "")
                    .replace("EXISTE", "")
                    .strip()
                )
                criterio = texto[inicio_texto + 3:]
                detalhe = f" {prefixo} - {criterio}"
            else:
                detalhe = f" {texto}"
            self.resultado_consulta.insert("end", f"{detalhe}\n")
        else:
            self.resultado_consulta.insert("end", texto + "\n")
        self.resultado_consulta.see("end")

        if finalizar:
            self.definir_menu_habilitado(True)
            self.atualizar_barra_xml_sessao()
            self.btn_consultar.configure(
                state=(
                    "normal"
                    if self.obter_xml_sessao() is not None
                    else "disabled"
                ),
                text="Consultar produtos no sistema"
            )
            self.btn_abrir_consulta.configure(
                state="disabled",
                text="Parar consulta"
            )

    def finalizar_consulta(self, texto):
        self.atualizar_resultado(texto, finalizar=True)
        self.btn_abrir_consulta.configure(
            state="disabled",
            text="Parar consulta"
        )

    def selecionar_nota(self):
        self._salvar_id_nota_temporario()
        self.limpar_conteudo()
        self.aba_atual = "nota"

        titulo = ctk.CTkLabel(
            self.conteudo,
            text="Importação de nota fiscal",
            font=("Arial", 20, "bold")
        )
        titulo.pack(pady=(20, 8))

        self.label_xml_nota = ctk.CTkLabel(
            self.conteudo,
            text="Nenhum XML selecionado.",
        )
        self.label_xml_nota.pack(pady=(0, 12))

        self.campo_id = ctk.CTkEntry(
            self.conteudo,
            placeholder_text="Digite o ID da nota",
            width=300,
            height=40
        )
        self.campo_id.pack(pady=12)
        if getattr(self, "id_nota_digitado", ""):
            self.campo_id.insert(0, self.id_nota_digitado)

        self.checkbox_ibscbs = ctk.CTkCheckBox(
            self.conteudo,
            text="Importar IBS/CBS",
            command=self.alternar_ibscbs
        )
        self.checkbox_ibscbs.pack(pady=12)

        self.campos_adicionais = ctk.CTkFrame(
            self.conteudo,
            fg_color="transparent"
        )

        self.status_importacao = ctk.CTkLabel(
            self.conteudo,
            text="",
            wraplength=650
        )
        self.status_importacao.pack(pady=(0, 5))

        self.botoes_importacao_nota = ctk.CTkFrame(
            self.conteudo,
            fg_color="transparent",
        )
        self.botoes_importacao_nota.pack(pady=(5, 10))

        self.btn_iniciar = ctk.CTkButton(
            self.botoes_importacao_nota,
            text="Iniciar importação",
            height=40,
            command=self.iniciar_importacao,
            state="disabled",
        )
        self.btn_iniciar.pack(side="left", padx=8)

        self.sincronizar_aba_nota()

    def sincronizar_aba_nota(self, novo_xml=False):
        xml_sessao = self.obter_xml_sessao()
        if novo_xml:
            self.campo_id.delete(0, "end")
            self.status_importacao.configure(text="")

        if xml_sessao is None:
            self.label_xml_nota.configure(
                text="Selecione um XML no topo da janela para importar."
            )
            self.btn_iniciar.configure(state="disabled")
            return

        dados_nota = xml_sessao["dados_nota"]
        numero_nota = dados_nota.get("numero_nota", "-")
        itens_nota = len(dados_nota.get("produtos", []))
        self.label_xml_nota.configure(
            text=(
                f"XML da sessão: {xml_sessao['nome_arquivo']}  •  "
                f"NF-e nº {numero_nota}  •  {itens_nota} item(ns) na nota"
            )
        )
        self.btn_iniciar.configure(state="normal")

    def alternar_ibscbs(self):

        if self.checkbox_ibscbs.get():

            self.campos_adicionais.pack(pady=15)

        else:

            self.campos_adicionais.pack_forget()

    def definir_menu_habilitado(self, habilitado):
        """Habilita/desabilita a troca de operação e a troca do XML ativo.

        Enquanto uma operação está em andamento a tela atual e o XML da
        sessão não podem ser alterados, pois a thread de trabalho ainda
        atualiza seus widgets e pode estar aguardando o botão "Continuar".
        """
        estado = "normal" if habilitado else "disabled"
        for botao in (
            self.btn_produtos,
            self.btn_importar_produtos,
            self.btn_notas,
        ):
            botao.configure(state=estado)

        btn_selecionar_xml = getattr(
            self, "btn_selecionar_xml_sessao", None
        )
        if btn_selecionar_xml is not None:
            btn_selecionar_xml.configure(state=estado)

        btn_limpar_xml = getattr(self, "btn_limpar_xml_sessao", None)
        if btn_limpar_xml is not None:
            estado_limpar = (
                "normal"
                if habilitado and self.obter_xml_sessao() is not None
                else "disabled"
            )
            btn_limpar_xml.configure(state=estado_limpar)

    def limpar_conteudo(self):

        for widget in self.conteudo.winfo_children():
            widget.destroy()

    def iniciar_importacao(self):
        if not self.sessao_gdoor or not self.sessao_gdoor.page:
            self.mostrar_aviso_sessao()
            return

        id_nota = self.campo_id.get().strip()
        if not id_nota:
            return

        xml_sessao = self.obter_xml_sessao()
        if xml_sessao is None:
            self.status_importacao.configure(
                text="Selecione um arquivo XML no topo da janela para importar.",
                text_color="#E74C3C",
            )
            return

        importar_ibscbs = bool(self.checkbox_ibscbs.get())
        self.importacao_nota_cancelada.clear()
        self.status_importacao.configure(text="Importando nota...")
        self.btn_iniciar.configure(
            state="disabled",
            text="Importando...",
            command=self.iniciar_importacao
        )
        self.definir_menu_habilitado(False)
        threading.Thread(
            target=self.executar_importacao_nota,
            args=(id_nota, xml_sessao["dados_nota"], importar_ibscbs),
            daemon=True
        ).start()

    def aguardar_selecao_manual(self, produto):
        evento = threading.Event()
        self.evento_continuar_importacao = evento
        mensagem = (
            "Produto não encontrado automaticamente: "
            f"{produto['codigo']} - {produto['nome']}. "
            "Selecione-o manualmente na janela do Gdoor e clique "
            "em continuar."
        )
        self.root.after(
            0,
            lambda: self.solicitar_selecao_manual(mensagem)
        )
        evento.wait()
        self.evento_continuar_importacao = None

    def solicitar_selecao_manual(self, mensagem):
        self.status_importacao.configure(
            text=mensagem,
            text_color="#E74C3C"
        )
        self.btn_iniciar.configure(
            state="normal",
            text="Continuar",
            command=self.continuar_importacao_manual
        )

    def continuar_importacao_manual(self):
        evento = getattr(self, "evento_continuar_importacao", None)
        if evento is None:
            return
        self.status_importacao.configure(
            text="Seleção confirmada. Continuando a importação...",
            text_color=("gray10", "#DCE4EE")
        )
        self.btn_iniciar.configure(
            state="disabled",
            text="Importando...",
            command=self.iniciar_importacao
        )
        evento.set()

    def executar_importacao_nota(
        self,
        id_nota,
        dados_nota,
        importar_ibscbs=False,
    ):
        try:
            self.sessao_gdoor.executar(
                lancar_no_sistema,
                dados_nota,
                id_nota=id_nota,
                aguardar_selecao_manual=self.aguardar_selecao_manual,
                stop_event=self.importacao_nota_cancelada,
                importar_ibscbs=importar_ibscbs,
            )
            mensagem = "Importação concluída. Confira os dados no Gdoor."
        except Exception as exc:
            mensagem = f"Erro na importação: {exc}"
        finally:
            if not self._encerrando:
                self.root.after(
                    0,
                    lambda: self.finalizar_importacao(mensagem)
                )

    def finalizar_importacao(self, mensagem):
        self.status_importacao.configure(
            text=mensagem,
            text_color=("gray10", "#DCE4EE")
        )
        self.btn_iniciar.configure(
            state=(
                "normal"
                if self.obter_xml_sessao() is not None
                else "disabled"
            ),
            text="Iniciar importação",
            command=self.iniciar_importacao
        )
        self.definir_menu_habilitado(True)

    def mostrar_aviso_sessao(self):
        print("Abra o Gdoor antes de iniciar uma operação.")
