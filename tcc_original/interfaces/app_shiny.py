"""Shiny para Python. Execute: shiny run app_shiny.py."""

import json
from pathlib import Path

import pandas as pd
from dashboard_data import (
    default_source,
    figure_for,
    load_dashboard,
    load_upload,
    metrics_for,
    predict_review,
    summary_for,
)
from priorizacao import (
    DEFAULT_CAPACITY,
    DISCLAIMER,
    compare,
    load_initiatives,
    sensitivity,
)
from shiny import App, reactive, render, ui

import criticidade as crit

INITIATIVES = load_initiatives()
po_fields = []
for row in INITIATIVES:
    po_fields.append(ui.card(
        ui.h4(f"{row['id']} · {row['iniciativa']}"),
        ui.p(f"Tema: {row['tema']} · {row['volume_tema']} reviews com esse tema previsto."),
        ui.row(
            ui.column(6, ui.input_numeric(f"benefit_{row['id']}", "Benefício assumido (pontos)",
                                         value=float(row['beneficio']), min=0, step=0.25)),
            ui.column(6, ui.input_numeric(f"effort_{row['id']}", "Esforço assumido (pessoa-dias)",
                                         value=float(row['esforco']), min=0.25, step=0.25)),
        ),
        ui.tags.details(ui.tags.summary("Evidência e hipótese"),
                        ui.p(f"{row['origem_evidencia']} · {row['review_id_evidencia']}"),
                        ui.tags.blockquote(row['trecho_evidencia']),
                        ui.p(row['justificativa']), ui.p(row['status_parametros'])),
    ))

app_ui = ui.page_fluid(
    ui.tags.style(
        "body{font-family:system-ui;background:#f4f7f4;color:#18342d} .container-fluid{max-width:1240px;padding:32px} h1{font-weight:750} .card{border:1px solid #d9e5df;border-radius:14px} .nav-link{color:#176b53} .btn-primary{background:#176b53;border-color:#176b53} .status{padding:16px;border-left:4px solid #176b53;background:white;margin:16px 0}"
    ),
    ui.head_content(ui.tags.script(src="three.min.js"), ui.tags.script(src="cidade3d.js"), ui.tags.script(src="fila_atendimento.js")),
    ui.h1("PicPay · Evidências de produto"),
    ui.p("Capstone PADS | Reviews públicos e apoio à priorização"),
    ui.input_file("base", "Carregar base CSV ou XLSX", accept=[".csv", ".xlsx"]),
    ui.output_ui("status"),
    ui.navset_tab(
        ui.nav_panel(
            "Universo PicPay",
            ui.p("A conta digital por dentro, para o atendimento: a cidade fica sobre a tela inicial do app, cada funcionalidade "
                 "da conta é um prédio e cada janela é um cliente que avaliou com até 3 estrelas, na cor da criticidade prevista. "
                 "É a visão geral: clique num prédio e depois em \"Ver a fila deste tema\" para abrir a fila do atendente já filtrada. Arraste para girar."),
            ui.div(id="cidade3d", style="height:660px"),
            ui.output_ui("universo_casos"),
            # a cidade é desenhada no navegador (www/cidade3d.js); o servidor só manda os dados e recebe os cliques
            ui.tags.script("""Shiny.addCustomMessageHandler("cidade_dados", dados => {
  if (window.cidade) { window.cidade.atualizar(dados); return; }
  window.cidade = CidadePicPay.criar(document.getElementById("cidade3d"), dados, {
    textoAcao: "Ver a fila deste tema",
    aoEscolherTema: tema => Shiny.setInputValue("universo_tema", tema, {priority: "event"}),
    aoAcao: tema => Shiny.setInputValue("universo_ver_fila", tema, {priority: "event"}),
  });
});"""),
        ),
        ui.nav_panel(
            "Fila de atendimento",
            ui.p("A visão do atendente: avaliações de até 3 estrelas, da mais urgente para a menos urgente. Clique num caso para "
                 "ler o relato inteiro, ver por que ele está nessa posição e a resposta que a pessoa recebeu. Se discordar do "
                 "modelo, corrija o nível: a correção é gravada em interfaces/data/correcoes_atendimento.csv."),
            ui.div(id="fila_atendimento", style="height:760px"),
            ui.output_ui("correcoes_resumo"),
            # a tela é desenhada no navegador (www/fila_atendimento.js); o servidor manda os casos e grava as correções
            ui.tags.script("""Shiny.addCustomMessageHandler("fila_dados", dados => {
  if (window.filaAtendimento) { window.filaAtendimento.atualizar(dados); return; }
  window.filaAtendimento = FilaAtendimento.criar(document.getElementById("fila_atendimento"), dados, {
    aoCorrigir: (caso, nivel) => Shiny.setInputValue("correcao_atendimento",
      {id: caso.id, previsto: caso.nivel, atendente: nivel}, {priority: "event"}),
  });
});
Shiny.addCustomMessageHandler("fila_filtrar", f => { if (window.filaAtendimento) window.filaAtendimento.filtrar(f); });"""),
        ),
        ui.nav_panel(
            "Fila completa (tabela)",
            ui.p("Reviews de até 3 estrelas, do mais grave para o menos grave. Grave (Alta) é quando o dinheiro do cliente "
                 "está em risco ou fora do alcance dele. A coluna Resposta recebida mostra o que o PicPay respondeu."),
            ui.output_ui("fila_resumo"),
            ui.row(
                ui.column(2, ui.input_checkbox_group("fila_niveis", "Criticidade prevista", crit.NIVEIS, selected=["Alta"])),
                ui.column(4, ui.input_selectize("fila_temas", "Tema (vazio = todos)", crit.TEMAS, multiple=True,
                          options={"placeholder": "Todos os temas"})),
                ui.column(2, ui.input_select("fila_resposta", "Resposta recebida", ["Todas", "Padrão: limpe o cache",
                          "Padrão: fale com o suporte no app", "Padrão: agradecimento por elogio", "Sem resposta", "Outra",
                          crit.SEM_FONTE])),
                ui.column(2, ui.input_slider("bonus_espera", "Bônus por espera relatada", 0, 0.3, 0.10, step=0.05)),
                ui.column(2, ui.input_numeric("fila_limite", "Linhas na tela", 50, min=10, max=500, step=10)),
            ),
            ui.output_ui("fila_contagem"),
            ui.p("Prioridade = P(Alta) + bônus quando o cliente conta que está esperando (\"desde quarta\", \"ninguém responde\"). "
                 "O bônus não foi estimado, é um ajuste: mude e veja a ordem mudar."),
            ui.output_data_frame("fila_tabela"),
            ui.download_button("fila_export", "Exportar fila filtrada para o atendimento (CSV)"),
            ui.div(crit.AVISO_FILA, class_="status"),
            ui.card(
                ui.h4("Testar um review"),
                ui.input_text_area("crit_texto", "Review", placeholder="Ex.: guardei dinheiro no cofrinho e ele sumiu", width="100%"),
                ui.input_action_button("crit_btn", "Classificar criticidade", class_="btn-primary"),
                ui.output_code("crit_saida"),
            ),
        ),
        ui.nav_panel(
            "Mapa de melhorias",
            ui.p("Para produto e UX: quantos reviews de até 3 estrelas cada tema tem e quanto deles é grave. "
                 "Sem tema específico e Fora do escopo não entram, porque não apontam o que melhorar."),
            ui.input_select("mapa_plataforma", "Loja", ["Todas", "Play Store", "App Store"]),
            ui.output_plot("mapa_plot", height="480px"),
            ui.output_data_frame("mapa_tabela"),
            ui.p("Tema e criticidade vêm dos modelos, não de revisão humana. A tendência só compara a 1ª metade do período com a 2ª."),
        ),
        ui.nav_panel(
            "Diagnóstico",
            ui.output_plot("matrix", height="460px"),
            ui.output_data_frame("categories"),
        ),
        ui.nav_panel(
            "Classificação",
            ui.input_select("model_version", "Modelo para esta demonstração", choices={
                "atual": "Atual: referência 126, taxonomia de 9 temas",
                "reforco22": "Experimental: referência 148, incluindo Seguros / Assinaturas",
            }, selected="atual", width="100%"),
            ui.p("A seleção altera somente esta inferência. Os gráficos e a priorização continuam usando o modelo atual. O experimental ainda apresentou regressão em temas anteriores."),
            ui.input_text_area(
                "review", "Review", placeholder="Digite uma avaliação…", width="100%"
            ),
            ui.input_action_button("classify", "Classificar", class_="btn-primary"),
            ui.output_code("prediction"),
        ),
        ui.nav_panel(
            "Avaliação",
            ui.output_data_frame("metrics"),
            ui.p(
                "As previsões locais, as referências revisadas e as respostas Gemini são exibidas como fontes separadas."
            ),
            ui.h4("Criticidade (Alta, Média, Baixa)"),
            ui.p("300 reviews das lojas marcados à mão, sem ver sugestão de modelo (12 Não se aplica ficaram de fora). "
                 "58 foram separados para teste antes de qualquer ajuste. O número que mais importa é o recall da Alta."),
            ui.output_data_frame("metrics_crit"),
        ),
        ui.nav_panel(
            "Escopo",
            ui.p(
                "Declarações de saída não são cancelamentos observados. Pesos e cortes da matriz são hipóteses de priorização."
            ),
        ),
        ui.nav_panel(
            "Cenários de priorização",
            ui.p(DISCLAIMER),
            ui.p("Capacidade agregada de uma equipe; esforços aditivos e iniciativas independentes. Não é um cronograma."),
            ui.input_numeric("capacity", "Capacidade disponível (pessoa-dias)", value=DEFAULT_CAPACITY, min=0, step=0.25),
            *po_fields,
            ui.input_action_button("optimize", "Calcular seleção", class_="btn-primary"),
            ui.p("Após editar, clique em Calcular seleção. A exportação corresponde ao último cenário calculado."),
            ui.output_ui("po_summary"),
            ui.output_data_frame("po_comparison"),
            ui.output_data_frame("po_selected"),
            ui.download_button("export_po", "Exportar parâmetros e resultado (JSON)"),
            ui.h4("Sensibilidade do cenário calculado"),
            ui.p("Capacidades prefixadas: 4, 7, 10 e 14 pessoa-dias. Segundo perfil: +25% nos pontos de Segurança e Bloqueio; demais parâmetros mantidos."),
            ui.output_data_frame("po_sensitivity"),
        ),
        id="abas",
    ),
    title="PicPay | Capstone PADS",
)


def server(input, output, session):
    @reactive.calc
    def current_data():
        files = input.base()
        try:
            if files:
                item = files[0]
                return load_upload(Path(item["datapath"]).read_bytes(), item["name"]), None
            if default_source().exists():
                return load_dashboard(default_source()), None
            return None, "Aguardando a base real. Não há resultados reais pré-carregados."
        except (ValueError, OSError) as error:
            return None, str(error)

    @reactive.calc
    def fila_base():
        if input.base():
            df, _ = current_data()
            return crit.montar_fila(df) if df is not None else crit.fila_padrao().iloc[0:0]
        return crit.fila_padrao()

    @reactive.calc
    def fila_filtrada():
        f = crit.priorizar(fila_base(), input.bonus_espera())
        niveis = input.fila_niveis() or crit.NIVEIS
        f = f[f.criticidade_prevista.isin(niveis)]
        if input.fila_resposta() != "Todas":
            f = f[f.resposta_tipo == input.fila_resposta()]
        if input.fila_temas():
            f = f[f.tema.isin(input.fila_temas())]
        return f

    tema_escolhido = reactive.value(None)

    @reactive.effect
    @reactive.event(input.universo_tema)
    def _guarda_tema():
        tema_escolhido.set(input.universo_tema())

    @reactive.calc
    def universo():
        return crit.universo(crit.priorizar(fila_base(), input.bonus_espera()))

    def tema_atual():
        u = universo()
        if u.empty:
            return None
        return tema_escolhido() if tema_escolhido() in set(u.tema) else u.tema.iloc[0]

    @reactive.effect
    async def _manda_fila():
        f = fila_base()
        if not f.empty:
            await session.send_custom_message("fila_dados", crit.dados_fila_atendimento(crit.priorizar(f, input.bonus_espera())))

    correcoes = reactive.value(0)

    @reactive.effect
    @reactive.event(input.correcao_atendimento)
    def _grava_correcao():
        c = input.correcao_atendimento()
        crit.registrar_correcao(c["id"], c["previsto"], c["atendente"])
        correcoes.set(correcoes() + 1)

    @render.ui
    def correcoes_resumo():
        correcoes()
        r = crit.resumo_correcoes()
        if not r["total"]:
            return ui.p("Nenhuma correção registrada ainda.", class_="text-muted")
        return ui.p(ui.strong(f"{r['total']} revisões registradas pelo atendimento"),
                    f" · {r['confirmados']} confirmaram o nível do modelo · {r['corrigidos']} corrigiram")

    @reactive.effect
    async def _manda_cidade():
        f = fila_base()
        if not f.empty:
            await session.send_custom_message("cidade_dados", crit.dados_cidade(crit.priorizar(f, 0.10)))

    @render.ui
    def universo_casos():
        if universo().empty:
            return ui.div()
        casos = crit.casos_do_tema(crit.priorizar(fila_base(), input.bonus_espera()), tema_atual())
        return ui.card(ui.h5(f"Os 5 casos Alta mais urgentes de {tema_atual()}"),
                       ui.HTML(casos.to_html(index=False, classes="table table-sm", border=0)),
                       ui.input_action_button("ver_fila_tema", "Ver a fila deste tema", class_="btn-primary"))

    @reactive.effect
    @reactive.event(input.universo_ver_fila)
    async def _botao_da_cidade():
        tema_escolhido.set(input.universo_ver_fila())
        await abre_fila()

    @reactive.effect
    @reactive.event(input.ver_fila_tema)
    async def _abre_fila():
        await abre_fila()

    async def abre_fila():
        # a cidade é a visão geral; o botão leva para a fila do atendente já no tema escolhido
        ui.update_checkbox_group("fila_niveis", selected=["Alta"])
        ui.update_selectize("fila_temas", selected=crit.temas_do_lote(tema_atual()))
        ui.update_navset("abas", selected="Fila de atendimento")
        await session.send_custom_message("fila_filtrar", {"tema": crit.NOME_CURTO.get(tema_atual(), "Todos"),
                                                           "nivel": "Alta", "espera": False})

    @render.ui
    def fila_contagem():
        f = fila_filtrada()
        partes = [f"{(f.criticidade_prevista == n).sum()} {n}" for n in crit.NIVEIS if n in (input.fila_niveis() or crit.NIVEIS)]
        return ui.p(ui.strong(f"{len(f)} reviews nesta fila"), " · " + " · ".join(partes))

    @render.ui
    def fila_resumo():
        r = crit.resumo_fila(fila_base())
        pct = f"{100 * r['alta_resposta_padrao'] / r['alta_com_dado_resposta']:.0f}%" if r["alta_com_dado_resposta"] else "—"
        return ui.row(
            ui.column(4, ui.card(ui.h3(r["total"]), ui.p("reviews de até 3 estrelas"))),
            ui.column(2, ui.card(ui.h3(r["alta"]), ui.p("previstos como Alta"))),
            ui.column(2, ui.card(ui.h3(pct), ui.p("dos Alta da Play Store receberam resposta pronta"))),
            ui.column(2, ui.card(ui.h3(r["alta_limpe_cache"]), ui.p("Alta receberam \"limpe o cache\""))),
            ui.column(2, ui.card(ui.h3(r["alta_espera"]), ui.p("Alta contam que estão esperando"))),
        )

    @render.data_frame
    def fila_tabela():
        tabela = crit.tabela_fila(fila_filtrada(), int(input.fila_limite() or 50))
        return render.DataGrid(tabela, height="680px", styles=crit.estilos_fila(tabela))

    @render.download_button(filename="fila_criticidade.csv")
    def fila_export():
        yield crit.exportar_fila(fila_filtrada())

    @render.code
    @reactive.event(input.crit_btn)
    def crit_saida():
        try:
            r = crit.classificar(input.crit_texto())
        except ValueError as error:
            return str(error)
        probs = " | ".join(f"{k}: {v:.2f}" for k, v in r["prob"].items())
        return (f"Criticidade prevista: {r['criticidade']}\nProbabilidades do modelo: {probs}\n"
                f"Relata espera: {'sim' if r['espera'] else 'não'}\nRegra de palavras-chave diria: {r['regra']}\n"
                "Modelo treinado com 288 exemplos: leia como estimativa.")

    @reactive.calc
    def mapa():
        f = fila_base()
        if input.mapa_plataforma() != "Todas" and "plataforma" in f:
            f = f[f.plataforma == input.mapa_plataforma()]
        return crit.mapa_melhorias(f)

    @render.plot
    def mapa_plot():
        return crit.figura_mapa(mapa())

    @render.data_frame
    def mapa_tabela():
        return render.DataGrid(mapa())

    @render.data_frame
    def metrics_crit():
        return render.DataGrid(crit.tabela_metricas())

    @render.ui
    def status():
        df, error = current_data()
        if df is None:
            return ui.div(error, class_="status")
        payload = summary_for(df)
        label = (
            "DADOS SINTÉTICOS · Demonstração, sem valor de evidência do TCC."
            if payload["tipo_dado"] == "sintetico"
            else "Avaliações públicas do PicPay"
            if str(payload["tipo_dado"]).startswith("real_revisado")
            else "Amostra carregada"
        )
        return ui.div(
            ui.strong(label),
            ui.p(
            f"{payload['total']} reviews · 516 revisados à mão (o modelo de tema usa {payload['revisados_humanos']}) · "
            f"3728 rótulos do Gemini, só como apoio · 176 reservados fora do treino (100 textos distintos)"
            if not input.base() else
            f"{payload['total']} reviews · {payload['revisados_humanos']} referências com tema"
            ),
            class_="status",
        )

    @render.plot
    def matrix():
        df, _ = current_data()
        if df is not None:
            return figure_for(df)

    @render.data_frame
    def categories():
        df, _ = current_data()
        frame = (
            pd.DataFrame(summary_for(df)["categorias"])
            if df is not None
            else pd.DataFrame({"status": ["Aguardando dados"]})
        )
        return render.DataGrid(frame)

    @render.data_frame
    def metrics():
        df, _ = current_data()
        frame = metrics_for(df) if df is not None else pd.DataFrame()
        if frame.empty:
            frame = pd.DataFrame({"status": ["Avaliação pendente para esta versão da base."]})
        return render.DataGrid(frame)

    @render.code
    @reactive.event(input.classify)
    def prediction():
        try:
            result = predict_review(input.review(), input.model_version())
        except (ValueError, OSError) as error:
            return str(error)
        alternatives = " | ".join(
            f"{row['rotulo']}: {row['escore_svm']:.3f}" for row in result["tema_alternativas"])
        notes = "\n".join(result["avisos"]) or "Nenhum alerta desta regra. Isso não garante que a previsão esteja correta."
        return (
            f"Tema: {result['tema']}\nSentimento: {result['sentimento']}\n"
            f"Método: {result['metodo']}\n"
            f"Revisão recomendada: {'sim' if result['revisao_recomendada'] else 'sem alerta automático'}\n"
            f"{notes}\n\nAlternativas de tema (escores SVM): {alternatives}\n"
            "Escores e margens não são probabilidades.\n"
            f"Sinal lexical de saída: {'sim' if result['sinal_saida'] else 'não identificado'}\n"
            "Não representa probabilidade de churn."
        )

    @reactive.calc
    @reactive.event(input.optimize, ignore_none=False)
    def po_result():
        try:
            rows = [dict(row, beneficio=input[f"benefit_{row['id']}"](),
                         esforco=input[f"effort_{row['id']}"]()) for row in INITIATIVES]
            return compare(rows, input.capacity())
        except (ValueError, TypeError) as error:
            return {"erro": str(error)}

    @render.ui
    def po_summary():
        result = po_result()
        if "erro" in result:
            return ui.p(result["erro"], role="alert")
        return ui.div(
            ui.h4(f"Capacidade do cenário: {result['capacidade_pessoa_dias']:g} pessoa-dias"),
            ui.p(f"{result['combinacoes_viaveis']} combinações viáveis; "
                 f"{result['otimos_por_pontuacao']} solução(ões) com pontuação máxima. "
                 + result['desempate']),
            ui.p("Selecionar uma iniciativa significa incluí-la na hipótese de investigação, sem garantir efeito da execução."),
        )

    @render.data_frame
    def po_comparison():
        result = po_result()
        if "erro" in result:
            return render.DataGrid(pd.DataFrame({"erro": [result["erro"]]}))
        rows = []
        for key, name in (("baseline_volume", "Regra por volume"), ("otimo", "Seleção ótima")):
            item = result[key]
            rows.append({"Método": name, "Iniciativas": ", ".join(item["ids"]) or "Nenhuma",
                         "Pontos assumidos": item["beneficio_assumido"],
                         "Esforço (pessoa-dias)": item["esforco_pessoa_dias"],
                         "Capacidade restante": item["capacidade_restante"]})
        return render.DataGrid(pd.DataFrame(rows))

    @render.data_frame
    def po_selected():
        result = po_result()
        if "erro" in result:
            return render.DataGrid(pd.DataFrame())
        chosen = set(result["otimo"]["ids"])
        return render.DataGrid(pd.DataFrame([
            {"ID": r["id"], "Iniciativa": r["iniciativa"], "Tema": r["tema"],
             "Pontos assumidos": r["beneficio"], "Pessoa-dias": r["esforco"]}
            for r in result["iniciativas"] if r["id"] in chosen
        ]))

    @render.data_frame
    def po_sensitivity():
        result = po_result()
        return render.DataGrid(pd.DataFrame(sensitivity(result["iniciativas"]))
                               if "erro" not in result else pd.DataFrame())

    @render.download_button(filename="cenario_priorizacao.json")
    def export_po():
        result = po_result()
        if "erro" in result:
            raise ValueError("Corrija os parâmetros e calcule o cenário antes de exportar.")
        yield json.dumps(result, ensure_ascii=False, indent=2)


app = App(app_ui, server, static_assets=Path(__file__).resolve().parent / "www")
