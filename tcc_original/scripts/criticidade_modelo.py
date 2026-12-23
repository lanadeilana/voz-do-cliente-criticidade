"""Criticidade: compara regra, tema, modelo local e Gemini nos meus 300 rótulos e salva o modelo do Shiny.

Rodar da pasta TCC_FINAL: python scripts/criticidade_modelo.py
"""

import json
import shutil
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import make_pipeline, make_union

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "interfaces"))
from criticidade import NIVEIS, norm, regra  # noqa: E402

DADOS, SAIDA = RAIZ / "dados", RAIZ / "interfaces" / "data"


def modelo_local(c=5):
    # palavras + pedaços de 3 a 5 letras, porque review de loja vem cheio de erro de digitação
    return make_pipeline(
        make_union(TfidfVectorizer(preprocessor=norm, ngram_range=(1, 2), sublinear_tf=True),
                   TfidfVectorizer(preprocessor=norm, analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        LogisticRegression(max_iter=3000, class_weight="balanced", C=c))


def floresta(**ajuste):
    # mesma representação do texto, trocando só o classificador
    return make_pipeline(
        make_union(TfidfVectorizer(preprocessor=norm, ngram_range=(1, 2), sublinear_tf=True),
                   TfidfVectorizer(preprocessor=norm, analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        RandomForestClassifier(n_estimators=500, class_weight="balanced_subsample", random_state=0, n_jobs=-1, **ajuste))


def medidas(y, p, base):
    return {"acuracia": round(accuracy_score(y, p), 4),
            "f1_macro": round(f1_score(y, p, average="macro", labels=NIVEIS), 4),
            "recall_alta": round(recall_score(y, p, labels=["Alta"], average="macro"), 4),
            "precisao_alta": round(precision_score(y, p, labels=["Alta"], average="macro", zero_division=0), 4),
            "n": int(len(y)), "base": base}


ref = pd.read_csv(DADOS / "criticidade_referencia_300.csv")
tema = pd.read_csv(DADOS / "criticidade_candidatos_300.csv")[["review_id", "tema_gemini"]]
d = ref.merge(tema, on="review_id")
nao_se_aplica = int((d.criticidade_referencia == "Não se aplica").sum())
d = d[d.criticidade_referencia != "Não se aplica"].reset_index(drop=True)
y = d.criticidade_referencia

# teste separado antes de qualquer ajuste
tr, te = train_test_split(d.index, test_size=0.2, stratify=y, random_state=2026)
d["split"] = "treino"
d.loc[te, "split"] = "teste"
d[["review_id", "split"]].to_csv(DADOS / "criticidade_split_holdout.csv", index=False)
no_teste = f"teste ({len(te)})"

comp = {}
maioria = y[tr].mode()[0]
comp["Chamar tudo de Alta (maioria)"] = medidas(y[te], [maioria] * len(te), no_teste)
nivel_do_tema = d.loc[tr].groupby("tema_gemini").criticidade_referencia.agg(lambda s: s.mode()[0])
comp["Só o tema"] = medidas(y[te], d.loc[te, "tema_gemini"].map(nivel_do_tema).fillna(maioria), no_teste)
comp["Regra de palavras-chave"] = medidas(y[te], d.loc[te, "review"].map(regra), no_teste)

busca = GridSearchCV(modelo_local(), {"logisticregression__C": [0.5, 1, 2, 5, 10]}, scoring="f1_macro",
                     cv=StratifiedKFold(5, shuffle=True, random_state=1))
busca.fit(d.loc[tr, "review"], y[tr])
c = busca.best_params_["logisticregression__C"]
pred_te = pd.Series(busca.predict(d.loc[te, "review"]), index=te)
comp["Modelo local (TF-IDF + logística)"] = medidas(y[te], pred_te, no_teste)
# para a defesa: quais erros o modelo comete e onde eles caem na fila do teste
p_alta_te = pd.Series(busca.predict_proba(d.loc[te, "review"])[:, list(busca.classes_).index("Alta")], index=te)

# Random Forest, para responder "por que não um modelo de árvores?"
busca_rf = GridSearchCV(floresta(), {"randomforestclassifier__max_features": ["sqrt", 0.05],
                                     "randomforestclassifier__min_samples_leaf": [1, 3]},
                        scoring="f1_macro", cv=StratifiedKFold(5, shuffle=True, random_state=1))
busca_rf.fit(d.loc[tr, "review"], y[tr])
ajuste_rf = {k.split("__")[1]: v for k, v in busca_rf.best_params_.items()}
comp["Random Forest (TF-IDF)"] = medidas(y[te], busca_rf.predict(d.loc[te, "review"]), no_teste)

# Gemini rodou fora (auditoria/criticidade_gemini); 2 reviews falharam e ficam de fora
d["gemini"] = d.review_id.map(pd.read_csv(DADOS / "criticidade_gemini_288.csv").set_index("review_id").criticidade)
te_g = pd.Index([i for i in te if pd.notna(d.loc[i, "gemini"])])
comp["Gemini 3.5 Flash-Lite zero-shot"] = medidas(y[te_g], d.loc[te_g, "gemini"], f"teste ({len(te_g)} com resposta)")
# como o Gemini não treinou com nada, todos os rotulados valem como teste para ele
ok = d.gemini.notna()
comp["Gemini zero-shot, todos os rotulados"] = medidas(y[ok], d.loc[ok, "gemini"], f"todos ({ok.sum()}), sem treino")



def erros(ref_, prev_):
    """Traduz a matriz de confusão em linguagem de operação: graves perdidos e alarmes a mais."""
    ref_, prev_ = pd.Series(ref_).reset_index(drop=True), pd.Series(prev_).reset_index(drop=True)
    graves, marcados = ref_ == "Alta", prev_ == "Alta"
    return {"graves": int(graves.sum()), "encontrados": int((graves & marcados).sum()),
            "perdidos_como": {n: int((graves & (prev_ == n)).sum()) for n in ["Média", "Baixa"]},
            "marcados_alta": int(marcados.sum()),
            "alarmes_eram": {n: int((marcados & (ref_ == n)).sum()) for n in ["Média", "Baixa"]}}


teste = d.loc[te, ["review_id", "review", "criticidade_referencia"]].assign(
    prevista=pred_te, p_alta=p_alta_te.round(3)).sort_values("p_alta", ascending=False)
teste["posicao_na_fila"] = range(1, len(teste) + 1)
teste.to_csv(SAIDA / "criticidade_teste_previsoes.csv", index=False)
perdidos = teste[(teste.criticidade_referencia == "Alta") & (teste.prevista != "Alta")]
erros_local = erros(teste.criticidade_referencia, teste.prevista) | {"posicoes_perdidos": perdidos.posicao_na_fila.tolist()}
erros_gemini = erros(y[te_g], d.loc[te_g, "gemini"])

# 58 é pouco: validação cruzada repetida dá um número mais estável pro modelo local
f1s, recalls = [], []
for semente in range(5):
    p = cross_val_predict(modelo_local(c), d.review, y, cv=StratifiedKFold(5, shuffle=True, random_state=semente))
    f1s.append(f1_score(y, p, average="macro"))
    recalls.append(recall_score(y, p, labels=["Alta"], average="macro"))
comp["Modelo local, validação cruzada 5x5"] = {
    "acuracia": None, "f1_macro": round(float(np.mean(f1s)), 4), "recall_alta": round(float(np.mean(recalls)), 4),
    "precisao_alta": None, "n": int(len(d)), "base": f"CV 5x5 ({len(d)}), ± {np.std(recalls):.3f} no recall"}
f1s, recalls = [], []
for semente in range(5):
    p = cross_val_predict(floresta(**ajuste_rf), d.review, y, cv=StratifiedKFold(5, shuffle=True, random_state=semente))
    f1s.append(f1_score(y, p, average="macro"))
    recalls.append(recall_score(y, p, labels=["Alta"], average="macro"))
comp["Random Forest, validação cruzada 5x5"] = {
    "acuracia": None, "f1_macro": round(float(np.mean(f1s)), 4), "recall_alta": round(float(np.mean(recalls)), 4),
    "precisao_alta": None, "n": int(len(d)), "base": f"CV 5x5 ({len(d)}), ± {np.std(recalls):.3f} no recall"}

# o modelo do Shiny usa os 288, depois de avaliado
joblib.dump(modelo_local(c).fit(d.review, y), SAIDA / "modelo_criticidade.joblib")
shutil.copy(DADOS / "criticidade_referencia_300.csv", SAIDA / "criticidade_referencia_300.csv")
saida = {
    "rotulos": {"total": int(len(ref)), "nao_se_aplica_excluidos": nao_se_aplica, "usados": int(len(d)),
                "distribuicao": y.value_counts().to_dict()},
    "holdout": {"treino": int(len(tr)), "teste": int(len(te)), "seed": 2026},
    "C_escolhido": c,
    "random_forest_ajuste": ajuste_rf,
    "gemini_falhas": int(len(d) - ok.sum()),
    "comparacao": comp,
    "matriz_confusao_modelo_teste": confusion_matrix(y[te], pred_te, labels=NIVEIS).tolist(),
    "erros_teste": {"modelo_local": erros_local, "gemini": erros_gemini, "teste": int(len(te))},
    "nota": "Modelo final treinado nos 288 rótulos após a avaliação. Holdout pequeno (22 Alta): intervalo largo.",
}
(SAIDA / "metricas_criticidade.json").write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
for nome, v in comp.items():
    print(f"{nome}: recall Alta {v['recall_alta']}, F1 {v['f1_macro']} ({v['base']})")
