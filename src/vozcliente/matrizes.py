"""As duas matrizes do projeto.

1. Volume x gravidade, por tema: onde o problema é grande e onde é grave (para produto e atendimento).
2. Gravidade x intenção de sair: se quem tem problema grave fala mais em ir embora (sinal de churn).
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy.stats import chi2_contingency

from .modelo import NIVEIS

CORES = {"Corrigir já": "#c0392b", "Risco concentrado": "#e67e22", "Atrito de volume": "#2e86c1", "Monitorar": "#7f8c8d"}


def matriz_volume_gravidade(fila, tema="tema", ignorar=()):
    t = (fila[~fila[tema].isin(ignorar)].groupby(tema)
         .agg(volume=("criticidade", "size"), pct_alta=("criticidade", lambda s: round(100 * (s == "Alta").mean(), 1)))
         .reset_index())
    # média e não mediana: com poucos temas a mediana cai em cima de um deles
    muito_vol, muito_grave = t.volume > t.volume.mean(), t.pct_alta > t.pct_alta.mean()
    t["quadrante"] = "Monitorar"
    t.loc[muito_vol & ~muito_grave, "quadrante"] = "Atrito de volume"
    t.loc[~muito_vol & muito_grave, "quadrante"] = "Risco concentrado"
    t.loc[muito_vol & muito_grave, "quadrante"] = "Corrigir já"
    return t.sort_values("pct_alta", ascending=False).reset_index(drop=True)


def matriz_gravidade_saida(fila, saida="fala_em_sair"):
    t = pd.crosstab(fila["criticidade"], fila[saida]).reindex(NIVEIS).fillna(0).astype(int)
    t.columns = ["nao_fala" if not c else "fala_em_sair" for c in t.columns]
    for col in ("nao_fala", "fala_em_sair"):
        if col not in t:
            t[col] = 0
    t["total"] = t.nao_fala + t.fala_em_sair
    t["pct_fala_em_sair"] = (100 * t.fala_em_sair / t.total).round(1)
    p = chi2_contingency(t[["nao_fala", "fala_em_sair"]])[1] if (t.fala_em_sair > 0).all() else None
    razao = (t.loc["Alta", "pct_fala_em_sair"] / t.loc["Baixa", "pct_fala_em_sair"]
             if t.loc["Baixa", "pct_fala_em_sair"] else None)
    resumo = {"razao_alta_sobre_baixa": round(float(razao), 1) if razao else None,
              "p_valor_qui_quadrado": float(p) if p is not None else None}
    return t.reset_index(names="criticidade"), resumo


def figura_volume_gravidade(tabela, arquivo):
    fig, ax = plt.subplots(figsize=(9, 5.5), dpi=150)
    ax.axvline(tabela.volume.mean(), color="#c9d6cf", lw=1, ls="--")
    ax.axhline(tabela.pct_alta.mean(), color="#c9d6cf", lw=1, ls="--")
    usados = []
    for _, r in tabela.sort_values("pct_alta", ascending=False).iterrows():
        ax.scatter(r.volume, r.pct_alta, s=80 + r.volume * 2, color=CORES[r.quadrante], alpha=.85, edgecolor="white")
        # nome curto e rótulo embaixo quando outro ponto já ocupa a mesma altura
        perto = any(abs(r.pct_alta - y) < 3 and abs(r.volume - x) < 60 for x, y in usados)
        ax.annotate(str(r.iloc[0]).split(" / ")[0], (r.volume, r.pct_alta), xytext=(10, -14 if perto else 4),
                    textcoords="offset points", fontsize=9)
        usados.append((r.volume, r.pct_alta))
    ax.margins(x=0.15, y=0.12)
    ax.set_xlabel("Volume (textos no tema)")
    ax.set_ylabel("Gravidade (% previsto como Alta)")
    ax.set_title("Matriz volume x gravidade por tema", loc="left", fontsize=12, fontweight="bold")
    for nome, cor in CORES.items():
        ax.scatter([], [], color=cor, label=nome)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(arquivo)
    plt.close(fig)


def figura_gravidade_saida(tabela, arquivo):
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=150)
    cores = {"Alta": "#d93d2b", "Média": "#e58b0e", "Baixa": "#7c8b84"}
    t = tabela.iloc[::-1]
    ax.barh(t.criticidade, t.pct_fala_em_sair, color=[cores[n] for n in t.criticidade])
    for y, (v, n, tot) in enumerate(zip(t.pct_fala_em_sair, t.fala_em_sair, t.total)):
        ax.text(v + 0.15, y, f"{v:.1f}%  ({n} de {tot})", va="center", fontsize=9)
    ax.set_xlabel("% que fala em sair")
    ax.set_title("Gravidade x intenção de sair", loc="left", fontsize=12, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(arquivo)
    plt.close(fig)
