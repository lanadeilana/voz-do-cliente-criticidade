"""Fila de atendimento e mapa de melhorias. O modelo vem pronto de scripts/criticidade_modelo.py."""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

DATA = Path(__file__).resolve().parent / "data"
NIVEIS = ["Alta", "Média", "Baixa"]
TEMAS = ["Cartão / Crédito / Fatura", "App / Acesso / Cadastro", "Pix / Pagamentos / Transferências",
         "Suporte / Atendimento", "Bloqueio / Encerramento da conta", "Cofrinho / Investimentos / Rendimento",
         "Segurança / Fraude relatada", "Sem tema específico", "Fora do escopo / Ininteligível"]
# temas genéricos não apontam melhoria nenhuma
TEMAS_FORA_DO_MAPA = {"Sem tema específico", "Fora do escopo / Ininteligível"}
# a coleta da App Store não traz a resposta da empresa: não dá para dizer que ela não respondeu
SEM_FONTE = "Não disponível na fonte (App Store)"
AVISO_FILA = ("A fila só ordena: quem lê e responde é o atendente. No teste, de cada 3 casos que o modelo "
              "chamou de Alta, 2 eram Alta de fato. Exportar o CSV faz o papel da notificação neste protótipo.")


def norm(texto):
    # o modelo salvo chama esta função, não renomear
    texto = unicodedata.normalize("NFKD", str(texto).lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


# escritas a partir do codebook, sem olhar o desempenho
ALTA = (r"golpe|fraud|roub|clonad|nao reconhec|nao fiz|sem (minha )?autoriza|bloque|preso|presa|retid|sumiu|"
        r"desaparec|procon|bacen|banco central|justica|processo|advogad|serasa|spc|negativ|cobranca indevid|"
        r"cobrando .*nunca|estorno|reembols|devolv|dinheiro .*(nao|nunca) (cai|caiu|chegou|volt)|encerr")
MEDIA = (r"nao consigo|nao consegui|nao funciona|nao chega|nao chegou|erro|travad|trava|nao abre|nao carrega|"
         r"esperando|aguardando|ninguem (responde|atende)|sem resposta|sem atendimento|nao (me )?atend|dias|"
         r"demora|nao libera|nao aprova|recusad|negad")
ESPERA = (r"desde (ontem|segunda|terca|quarta|quinta|sexta|sabado|domingo|o dia|dia \d)|"
          r"\d+\s*(dias|semanas|meses|horas)|(ha|faz|a) (dias|semanas|meses|um mes|uma semana)|"
          r"ninguem (responde|atende|resolve)|sem resposta|nao (me )?respond|aguardando|esperando|"
          r"ate (hoje|agora) nada")


def regra(texto):
    t = norm(texto)
    if re.search(ALTA, t):
        return "Alta"
    if re.search(MEDIA, t):
        return "Média"
    return "Baixa"


def sinal_espera(texto):
    return bool(re.search(ESPERA, norm(texto)))


def tipo_resposta(resposta):
    # são só ~12 textos prontos na base, então palavra-chave resolve
    r = str(resposta).lower()
    if r in ("", "nan", "none"):
        return "Sem resposta"
    if "cache" in r:
        return "Padrão: limpe o cache"
    if "elogio" in r or "obrigado pelo" in r or "alegrou nosso dia" in r:
        return "Padrão: agradecimento por elogio"
    if "perfil >" in r or "central de ajuda" in r or "fale com" in r:
        return "Padrão: fale com o suporte no app"
    return "Outra"


def corta(texto, n=150):
    texto = str(texto)
    return texto if len(texto) <= n else texto[:n].rsplit(" ", 1)[0] + "…"


@lru_cache(maxsize=1)
def modelo():
    return joblib.load(DATA / "modelo_criticidade.joblib")


@lru_cache(maxsize=1)
def metricas():
    return json.loads((DATA / "metricas_criticidade.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def rotulos_humanos():
    ref = pd.read_csv(DATA / "criticidade_referencia_300.csv")
    return ref.set_index("review_id").criticidade_referencia


@lru_cache(maxsize=1)
def saida_declarada():
    # 100 candidatos achados por palavra-chave e revisados à mão: só "Sim" conta como intenção de sair
    r = pd.read_csv(DATA / "saida_revisada_100.csv", encoding="utf-8-sig")
    return frozenset(r.loc[r.saida_humana == "Sim", "review_id"])


def classificar(texto):
    texto = (texto or "").strip()
    if not texto:
        raise ValueError("Digite um review.")
    m = modelo()
    prob = dict(zip(m.classes_, m.predict_proba([texto])[0]))
    return {"criticidade": max(prob, key=prob.get), "prob": {k: float(prob[k]) for k in NIVEIS},
            "espera": sinal_espera(texto), "regra": regra(texto)}


def montar_fila(df, nota_max=3):
    # acima de 3 estrelas o modelo confunde "nada a reclamar" com reclamação
    base = df[df["review"].astype(str).str.strip() != ""].copy()
    if "nota" in base:
        base = base[pd.to_numeric(base["nota"], errors="coerce") <= nota_max]
    if base.empty:
        return base
    m = modelo()
    prob = m.predict_proba(base["review"].astype(str))
    classes = list(m.classes_)
    base["criticidade_prevista"] = [classes[i] for i in prob.argmax(1)]
    base["prob_alta"] = prob[:, classes.index("Alta")]
    base["espera_relatada"] = base["review"].map(sinal_espera)
    base["resposta_tipo"] = base["resposta_empresa"].map(tipo_resposta) if "resposta_empresa" in base else "Sem resposta"
    if "plataforma" in base:
        base.loc[base.plataforma == "App Store", "resposta_tipo"] = SEM_FONTE
    base["tema"] = base["tema_predito_local"].fillna("Não classificado") if "tema_predito_local" in base else "Não classificado"
    base["revisao_humana"] = base["review_id"].map(rotulos_humanos()).fillna("") if "review_id" in base else ""
    base["saida_declarada"] = base["review_id"].isin(saida_declarada()) if "review_id" in base else False
    return base


@lru_cache(maxsize=1)
def fila_padrao():
    from dashboard_data import default_source, load_dashboard
    return montar_fila(load_dashboard(default_source()))


def priorizar(fila, bonus_espera=0.10):
    # o bônus é hipótese, não foi estimado; por isso fica editável no app
    f = fila.copy()
    f["prioridade"] = f["prob_alta"] + bonus_espera * f["espera_relatada"]
    return f.sort_values(["prioridade", "prob_alta"], ascending=False)


def resumo_fila(fila):
    alta = fila[fila.criticidade_prevista == "Alta"]
    # a % de resposta pronta só faz sentido onde a resposta foi coletada
    com_resposta = alta[alta.resposta_tipo != SEM_FONTE]
    return {"total": len(fila), "alta": len(alta), "alta_com_dado_resposta": len(com_resposta),
            "alta_resposta_padrao": int(com_resposta.resposta_tipo.str.startswith("Padrão").sum()),
            "alta_limpe_cache": int((alta.resposta_tipo == "Padrão: limpe o cache").sum()),
            "alta_espera": int(alta.espera_relatada.sum())}


def tabela_fila(fila, limite=200):
    f = fila.head(limite).reset_index(drop=True)
    return pd.DataFrame({
        "#": range(1, len(f) + 1),
        "Prioridade": f.prioridade.round(2),
        "P(Alta)": f.prob_alta.round(2),
        "Criticidade prevista": f.criticidade_prevista,
        "Espera relatada": f.espera_relatada.map({True: "sim", False: ""}),
        "Tema (modelo)": f.tema,
        "Nota": f.get("nota"),
        "Data": pd.to_datetime(f.get("data"), errors="coerce", utc=True).dt.strftime("%d/%m/%Y"),
        "Review": f.review.map(corta),
        "Resposta recebida": f.resposta_tipo,
        "Revisão humana": f.revisao_humana,
        "Diz que vai sair": f.saida_declarada.map({True: "sim", False: ""}),
    })


def estilos_fila(tabela):
    col = list(tabela.columns).index("Criticidade prevista")
    cores = {"Alta": ("#fde2e0", "#9b1c13"), "Média": ("#fff0d6", "#8a5300"), "Baixa": ("#eef1ef", "#4d5b54")}
    estilos = []
    for nivel, (fundo, letra) in cores.items():
        linhas = list(tabela.index[tabela["Criticidade prevista"] == nivel])
        if linhas:
            estilos.append({"rows": linhas, "cols": [col],
                            "style": {"background-color": fundo, "color": letra, "font-weight": "600"}})
    return estilos


def exportar_fila(fila):
    cols = ["review_id", "prioridade", "prob_alta", "criticidade_prevista", "espera_relatada", "tema",
            "nota", "data", "plataforma", "review", "resposta_tipo", "revisao_humana", "saida_declarada"]
    return fila[[c for c in cols if c in fila]].to_csv(index=False)


def mapa_melhorias(fila):
    f = fila[~fila.tema.isin(TEMAS_FORA_DO_MAPA)].copy()
    if f.empty:
        return pd.DataFrame()
    # tendência simples: 1ª metade do período contra a 2ª
    datas = pd.to_datetime(f.get("data"), errors="coerce", utc=True)
    meio = datas.min() + (datas.max() - datas.min()) / 2
    f["segunda_metade"] = datas > meio
    linhas = []
    for tema, g in f.groupby("tema"):
        n1, n2 = (~g.segunda_metade).sum(), g.segunda_metade.sum()
        linhas.append({
            "Tema": tema,
            "Reviews (nota ≤ 3)": len(g),
            "% Alta prevista": round(100 * (g.criticidade_prevista == "Alta").mean(), 1),
            "Nota média": round(pd.to_numeric(g.get("nota"), errors="coerce").mean(), 2),
            "Tendência (2ª vs 1ª metade)": f"{(n2 - n1) / n1 * 100:+.0f}%" if n1 else "-",
            "Exemplo mais crítico": corta(g.sort_values("prob_alta", ascending=False).review.iloc[0]),
        })
    t = pd.DataFrame(linhas)
    # média e não mediana: com 7 temas a mediana cai em cima de um deles
    vol, sev = t["Reviews (nota ≤ 3)"].mean(), t["% Alta prevista"].mean()
    muito_vol, muito_grave = t["Reviews (nota ≤ 3)"] >= vol, t["% Alta prevista"] >= sev
    t.insert(1, "Quadrante", "Monitorar")
    t.loc[muito_vol & ~muito_grave, "Quadrante"] = "Atrito de volume"
    t.loc[~muito_vol & muito_grave, "Quadrante"] = "Risco concentrado"
    t.loc[muito_vol & muito_grave, "Quadrante"] = "Corrigir já"
    return t.sort_values(["% Alta prevista", "Reviews (nota ≤ 3)"], ascending=False).reset_index(drop=True)


def figura_mapa(tabela):
    fig, ax = plt.subplots(figsize=(9, 5.6))
    if tabela.empty:
        ax.text(0.5, 0.5, "Sem dados", ha="center")
        return fig
    x, y = tabela["Reviews (nota ≤ 3)"], tabela["% Alta prevista"]
    cores = {"Corrigir já": "#c0392b", "Risco concentrado": "#e67e22", "Atrito de volume": "#2e86c1", "Monitorar": "#7f8c8d"}
    ax.axvline(x.mean(), color="#c9d6cf", lw=1, ls="--")
    ax.axhline(y.mean(), color="#c9d6cf", lw=1, ls="--")
    ja_rotulados = []
    for _, r in tabela.iterrows():
        px, py = r["Reviews (nota ≤ 3)"], r["% Alta prevista"]
        ax.scatter(px, py, s=140, color=cores[r["Quadrante"]], zorder=3)
        # Pix e Segurança ficam quase em cima um do outro: o segundo rótulo desce
        perto = any(abs(px - a) < 0.08 * (x.max() - x.min()) and abs(py - b) < 0.08 * (y.max() - y.min())
                    for a, b in ja_rotulados)
        ja_rotulados.append((px, py))
        ax.annotate(r["Tema"].split(" /")[0], (px, py), xytext=(7, -13 if perto else 5),
                    textcoords="offset points", fontsize=9, color="#18342d")
    for nome, cor in cores.items():
        ax.scatter([], [], color=cor, label=nome)
    ax.legend(frameon=False, fontsize=8)
    ax.set_xlabel("Volume: reviews com nota até 3")
    ax.set_ylabel("Gravidade: % com criticidade Alta prevista")
    ax.set_title("Mapa de melhorias por tema (tracejado = médias)", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return fig


def tabela_metricas():
    return pd.DataFrame([{"Abordagem": nome, "Acurácia": v["acuracia"], "F1 macro": v["f1_macro"],
                          "Recall Alta": v["recall_alta"], "Precisão Alta": v["precisao_alta"], "Base": v["base"]}
                         for nome, v in metricas()["comparacao"].items()])


# Universo PicPay: a fila vista como uma cidade, um prédio por tema
LOTE_CINZA = "Sem tema / fora do escopo"


def lote(tema):
    return tema if tema in TEMAS and tema not in TEMAS_FORA_DO_MAPA else LOTE_CINZA


def temas_do_lote(nome):
    return sorted(TEMAS_FORA_DO_MAPA) if nome == LOTE_CINZA else [nome]


def universo(fila):
    if fila.empty:
        return pd.DataFrame()
    f = fila.assign(lote=fila.tema.map(lote))
    alta = f.criticidade_prevista == "Alta"
    t = f.groupby("lote").agg(total=("review", "size"))
    t["alta"] = f[alta].groupby("lote").size()
    t["espera"] = f[alta & f.espera_relatada].groupby("lote").size()
    t["cache"] = f[alta & (f.resposta_tipo == "Padrão: limpe o cache")].groupby("lote").size()
    t["saida"] = f[f.saida_declarada].groupby("lote").size()
    t = t.fillna(0).astype(int).reset_index().rename(columns={"lote": "tema"})
    t["pct_alta"] = (100 * t.alta / t.total).round(1)
    t["nome"] = t.tema.map(lambda x: "Sem tema" if x == LOTE_CINZA else x.split(" /")[0])
    m = mapa_melhorias(fila)
    info = m.set_index("Tema")[["Quadrante", "Tendência (2ª vs 1ª metade)"]] if not m.empty else pd.DataFrame()
    t["quadrante"] = t.tema.map(info["Quadrante"] if len(info) else {}).fillna("Fora do mapa")
    t["tendencia"] = t.tema.map(info["Tendência (2ª vs 1ª metade)"] if len(info) else {}).fillna("-")
    # o lote cinza vai sempre por último, na frente à direita
    t["_cinza"] = t.tema == LOTE_CINZA
    return t.sort_values(["_cinza", "alta"], ascending=[True, False]).drop(columns="_cinza").reset_index(drop=True)


def saida_por_nivel(fila):
    # quem declara que vai sair, por criticidade prevista: a base da hipótese de churn
    t = fila.groupby("criticidade_prevista").saida_declarada.agg(["sum", "size"]).reindex(NIVEIS)
    t["pct"] = (100 * t["sum"] / t["size"]).round(1)
    return t.rename(columns={"sum": "dizem_que_vao_sair", "size": "avaliacoes"})


def casos_do_tema(fila, tema, n=5):
    f = fila[fila.tema.map(lote) == tema]
    f = f[f.criticidade_prevista == "Alta"].head(n)
    return pd.DataFrame({"P(Alta)": f.prob_alta.round(2), "Nota": f.get("nota"),
                         "Espera": f.espera_relatada.map({True: "sim", False: ""}),
                         "Review": f.review.map(lambda t: corta(t, 120)),
                         "Resposta recebida": f.resposta_tipo.str.replace("Padrão: ", "")}).reset_index(drop=True)


def dados_cidade(fila):
    # tudo o que a cidade 3D precisa, em listas curtas: o HTML da apresentação e o Shiny usam o mesmo formato
    f = fila.assign(lote=fila.tema.map(lote))
    tab = universo(f)
    temas = tab.tema.tolist()
    respostas = sorted({r for r in f.get("resposta_empresa", pd.Series(dtype=str)).dropna().astype(str) if r.strip()})
    idx_resp = {r: i for i, r in enumerate(respostas)}
    f = f.assign(quando=pd.to_datetime(f.get("data"), errors="coerce", utc=True)).sort_values(["lote", "quando"])
    janelas = []
    for r in f.itertuples():
        resp = r.resposta_empresa if isinstance(getattr(r, "resposta_empresa", None), str) and r.resposta_empresa.strip() else None
        janelas.append([temas.index(r.lote), NIVEIS.index(r.criticidade_prevista), round(100 * float(r.prob_alta)),
                        int(r.nota), 1 if r.plataforma == "App Store" else 0,
                        r.quando.strftime("%d/%m/%Y") if pd.notna(r.quando) else "",
                        corta(r.review, 280), idx_resp[resp] if resp else (-2 if r.plataforma == "App Store" else -1),
                        r.resposta_tipo.replace("Padrão: ", ""), 1 if r.espera_relatada else 0, r.tema.split(" /")[0],
                        1 if r.saida_declarada else 0])
    return {"temas": tab[["tema", "nome", "total", "alta", "pct_alta", "espera", "cache", "saida", "quadrante", "tendencia"]].to_dict("records"),
            "respostas": respostas, "janelas": janelas}


NOME_CURTO = {
    "Cartão / Crédito / Fatura": "Cartão", "App / Acesso / Cadastro": "Acesso ao app",
    "Pix / Pagamentos / Transferências": "Pix", "Cofrinho / Investimentos / Rendimento": "Cofrinho",
    "Segurança / Fraude relatada": "Segurança", "Bloqueio / Encerramento da conta": "Conta bloqueada",
    "Suporte / Atendimento": "Atendimento", LOTE_CINZA: "Outros assuntos",
}


def dados_fila_atendimento(fila, limite=None):
    """A fila como o atendente vê: um caso por linha, na ordem de prioridade (www/fila_atendimento.js)."""
    f = fila if limite is None else fila.head(limite)
    respostas = sorted({r for r in f.get("resposta_empresa", pd.Series(dtype=str)).dropna().astype(str) if r.strip()})
    idx_resp = {r: i for i, r in enumerate(respostas)}
    quando = pd.to_datetime(f.get("data"), errors="coerce", utc=True)
    casos = []
    for (_, r), q in zip(f.iterrows(), quando):
        resp = r.get("resposta_empresa")
        resp = resp if isinstance(resp, str) and resp.strip() else None
        casos.append({
            "id": str(r.review_id), "nivel": r.criticidade_prevista, "chance": round(100 * float(r.prob_alta)),
            "prioridade": round(float(r.prioridade), 2), "nota": int(r.nota),
            "loja": r.plataforma, "data": q.strftime("%d/%m/%Y") if pd.notna(q) else "",
            "texto": corta(r.review, 600), "tema": NOME_CURTO[lote(r.tema)],
            "resp": idx_resp[resp] if resp else (-2 if r.plataforma == "App Store" else -1),
            "tipo": r.resposta_tipo.replace("Padrão: ", ""), "espera": bool(r.espera_relatada),
            "saida": bool(r.saida_declarada), "revisao": r.revisao_humana if isinstance(r.revisao_humana, str) else ""})
    total = fila.criticidade_prevista.value_counts()
    alta = fila[fila.criticidade_prevista == "Alta"]
    return {"casos": casos, "respostas": respostas,
            "kpi": {"total": int(len(fila)), "alta": int(total.get("Alta", 0)), "media": int(total.get("Média", 0)),
                    "baixa": int(total.get("Baixa", 0)), "alta_espera": int(alta.espera_relatada.sum())},
            "temas": [NOME_CURTO[t] for t in TEMAS if t in NOME_CURTO and t not in TEMAS_FORA_DO_MAPA] + ["Outros assuntos"]}


CORRECOES = DATA / "correcoes_atendimento.csv"


def registrar_correcao(review_id, previsto, atendente, arquivo=None):
    """Cada revisão do atendente vira uma linha: é o registro que mede e melhora o modelo no piloto."""
    arquivo = arquivo or CORRECOES
    linha = pd.DataFrame([{"quando": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"), "review_id": review_id,
                           "nivel_previsto": previsto, "nivel_atendente": atendente}])
    linha.to_csv(arquivo, mode="a", header=not Path(arquivo).exists(), index=False, encoding="utf-8-sig")


def resumo_correcoes(arquivo=None):
    arquivo = arquivo or CORRECOES
    if not Path(arquivo).exists():
        return {"total": 0, "confirmados": 0, "corrigidos": 0}
    c = pd.read_csv(arquivo, encoding="utf-8-sig").drop_duplicates("review_id", keep="last")
    iguais = int((c.nivel_previsto == c.nivel_atendente).sum())
    return {"total": int(len(c)), "confirmados": iguais, "corrigidos": int(len(c) - iguais)}
