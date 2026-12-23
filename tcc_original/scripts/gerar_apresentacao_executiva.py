"""Monta interfaces/apresentacao_executiva_voz_do_cliente.html: junta o template com os dados reais. Rodar da pasta TCC_FINAL."""
import json
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "interfaces"))
import criticidade as c  # noqa: E402
from dashboard_data import default_source, load_dashboard  # noqa: E402

base = load_dashboard(default_source())


def data_br(d):
    return pd.to_datetime(d, utc=True).strftime("%d/%m/%Y")


def no_celular(r, n=220):
    resposta = r.resposta_empresa if isinstance(r.resposta_empresa, str) else ""
    return {"plataforma": r.plataforma, "nota": int(r.nota), "data": data_br(r.data),
            "texto": c.corta(r.review, n), "resposta": c.corta(resposta, 230) if resposta else ""}


def pega(trecho):
    return base[base.review.str.contains(trecho, regex=False)].iloc[0]


# capa: avaliações reais curtas, escolhidas a dedo (sem nome de pessoa no texto)
hero = [no_celular(pega(t)) for t in [
    "Sumiu 5 mil da minha conta", "Melhor de todos O melhor cartão",
    "O app Pic Pay é essencial", "Em pleno domingo, eu estou no mercado", "me roubou 850 reais"]]
caso = no_celular(pega("me roubou 850 reais"))

# slide 3: tipo de resposta por nota (só Play Store: a coleta da App Store não traz a resposta da empresa)
play = base[base.plataforma == "Play Store"].copy()
nomes = {"Padrão: fale com o suporte no app": "Fale com o suporte", "Padrão: limpe o cache": "Limpe o cache",
         "Padrão: agradecimento por elogio": "Obrigado pelo elogio"}
play["grupo"] = play.resposta_empresa.map(c.tipo_resposta).map(nomes).fillna("Outra / sem resposta")
dist = pd.crosstab(play.nota, play.grupo, normalize="index")
frase = {}
for n, d in dist.iterrows():
    sup, cache, obg = (round(100 * d.get(k, 0)) for k in ["Fale com o suporte", "Limpe o cache", "Obrigado pelo elogio"])
    frase[n] = f"{n}★: {sup}% “fale com o suporte”, {cache}% “limpe o cache”, {obg}% agradecimento."
frase[1] = f"<span class='r'>{round(100 * dist.loc[1, 'Limpe o cache'])}%</span> recebem “limpe o cache”, seja qual for o relato. Nenhuma recebe agradecimento."
frase[5] = f"<span class='g'>{round(100 * dist.loc[5, 'Obrigado pelo elogio'])}%</span> recebem agradecimento, mesmo quando o texto reclama."
estrelas = {"dist": {int(n): d.to_dict() for n, d in dist.iterrows()},
            "n": {int(n): int(v) for n, v in play.nota.value_counts().items()},
            "modelo": {int(n): c.corta(g.resposta_empresa.dropna().value_counts().index[0], 230) for n, g in play.groupby("nota")},
            "frase": {int(n): f for n, f in frase.items()}}

# slide 7: números do script de criticidade
m = c.metricas()["comparacao"]
cores = {"Chamar tudo de Alta (maioria)": "#b6c3bc", "Só o tema": "#b6c3bc", "Regra de palavras-chave": "#93a79c",
         "Modelo local (TF-IDF + logística)": "#11c76f", "Gemini 3.5 Flash-Lite zero-shot": "#2f78c4"}
curtos = {"Chamar tudo de Alta (maioria)": "Chamar tudo de Alta", "Só o tema": "Só o tema",
          "Regra de palavras-chave": "Regra de palavras", "Modelo local (TF-IDF + logística)": "Modelo local",
          "Gemini 3.5 Flash-Lite zero-shot": "Gemini sem treino"}
resultado = {
    "teste": [{"nome": curtos[k], "recall": m[k]["recall_alta"], "precisao": m[k]["precisao_alta"], "cor": cores[k],
               "nota": "só serve de régua" if k.startswith("Chamar") else ""} for k in cores],
    "mais": [{"nome": "Modelo local", "recall": m["Modelo local, validação cruzada 5x5"]["recall_alta"], "precisao": None,
              "cor": "#11c76f", "nota": "validação cruzada 5×5, 288 casos"},
             {"nome": "Gemini sem treino", "recall": m["Gemini zero-shot, todos os rotulados"]["recall_alta"],
              "precisao": m["Gemini zero-shot, todos os rotulados"]["precisao_alta"], "cor": "#2f78c4",
              "nota": "todos os 286, ele não treinou com nenhum"}],
}

# slide 5: a cidade 3D (visão geral) e a fila do atendente, com todas as avaliações de até 3 estrelas (as mesmas do Shiny)
fila = c.priorizar(c.fila_padrao(), 0.10)
resumo = c.resumo_fila(fila)
kpi = {"total": resumo["total"], "alta": resumo["alta"], "cache": resumo["alta_limpe_cache"], "espera": resumo["alta_espera"],
       "pct_padrao": round(100 * resumo["alta_resposta_padrao"] / resumo["alta_com_dado_resposta"]),
       "alta_play": resumo["alta_com_dado_resposta"]}
fila_tela = c.dados_fila_atendimento(fila)
cidade = c.dados_cidade(fila)

# slide 10: intenção de saída declarada (revisada à mão) por criticidade
sn = c.saida_por_nivel(fila)
saida = {"alta": float(sn.loc["Alta", "pct"]), "media": float(sn.loc["Média", "pct"]), "baixa": float(sn.loc["Baixa", "pct"]),
         "n": int(sn.dizem_que_vao_sair.sum()), "razao": round(float(sn.loc["Alta", "pct"] / sn.loc["Baixa", "pct"]), 1)}

# slide 9: mapa
mapa = [{"tema": r["Tema"], "nome": r["Tema"].split(" /")[0], "volume": int(r["Reviews (nota ≤ 3)"]),
         "alta": float(r["% Alta prevista"]), "quadrante": r["Quadrante"],
         "tendencia": r["Tendência (2ª vs 1ª metade)"], "exemplo": c.corta(r["Exemplo mais crítico"], 200)}
        for _, r in c.mapa_melhorias(c.fila_padrao()).iterrows()]

# slide 5: de onde vêm os rótulos
ref = pd.read_csv(RAIZ / "dados" / "referencia_revisada_516.csv")
gemini = pd.read_csv(RAIZ / "auditoria" / "gemini_historico" / "nov2026_flash_lite" / "classificacoes_llm.csv")
antigos = pd.read_csv(RAIZ / "dados" / "classificacoes_llm_720.csv")
comum = gemini.merge(ref, on="review_id")
crit = pd.read_csv(RAIZ / "dados" / "criticidade_referencia_300.csv").criticidade_referencia.value_counts()
reservada = base[base.particao_grupo == "Avaliacao reservada"]
base_info = {
    "total": len(base), "play": int((base.plataforma == "Play Store").sum()), "app": int((base.plataforma == "App Store").sum()),
    "revisadas": len(ref), "criticidade": int(crit.sum()), "crit_dist": {k: int(v) for k, v in crit.items()},
    "gemini": len(gemini) + len(antigos), "comum": len(comum),
    "conc_sentimento": round(float((comum.sentimento == comum.sentimento_referencia).mean()), 3),
    "conc_tema": round(float((comum.tema == comum.tema_referencia).mean()), 3),
    "reservadas": len(reservada), "reservadas_grupos": int(reservada.grupo_sha256.nunique()),
}

dados = {"base": base_info, "fila_tela": fila_tela, "cidade": cidade, "nome_curto": c.NOME_CURTO, "erros": c.metricas()["erros_teste"], "saida": saida, "hero": hero, "caso": caso, "estrelas": estrelas, "resultado": resultado,
         "fila": {"kpi": kpi}, "mapa": mapa}
html = (RAIZ / "interfaces" / "templates" / "apresentacao_executiva.html").read_text(encoding="utf-8")
assert all(html.count(m) == 1 for m in ["__DADOS__", "__THREE__", "__CIDADE__", "__FILA__"])
# as bibliotecas vão dentro do HTML para a apresentação abrir sem internet
www = RAIZ / "interfaces" / "www"
html = html.replace("__THREE__", (www / "three.min.js").read_text(encoding="utf-8").replace("</script", "<\\/script"))
html = html.replace("__CIDADE__", (www / "cidade3d.js").read_text(encoding="utf-8"))
html = html.replace("__FILA__", (www / "fila_atendimento.js").read_text(encoding="utf-8"))
saida = RAIZ / "interfaces" / "apresentacao_executiva_voz_do_cliente.html"
saida.write_text(html.replace("__DADOS__", json.dumps(dados, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
print(saida, f"{len(fila_tela['casos'])} casos na fila e {len(cidade['janelas'])} janelas na cidade")
