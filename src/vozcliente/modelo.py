"""Modelo de criticidade: TF-IDF (palavras + pedaços de palavra) e regressão logística."""

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import make_pipeline, make_union

from .texto import norm

NIVEIS = ["Alta", "Média", "Baixa"]


def criar_modelo(c=5):
    # pedaços de 3 a 5 letras porque texto de cliente vem cheio de erro de digitação
    return make_pipeline(
        make_union(TfidfVectorizer(preprocessor=norm, ngram_range=(1, 2), sublinear_tf=True),
                   TfidfVectorizer(preprocessor=norm, analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
        LogisticRegression(max_iter=3000, class_weight="balanced", C=c))


def medidas(y, previsto):
    return {"acuracia": round(accuracy_score(y, previsto), 4),
            "f1_macro": round(f1_score(y, previsto, average="macro", labels=NIVEIS), 4),
            "recall_alta": round(recall_score(y, previsto, labels=["Alta"], average="macro"), 4),
            "precisao_alta": round(precision_score(y, previsto, labels=["Alta"], average="macro", zero_division=0), 4),
            "n": int(len(y))}


def treinar_e_avaliar(textos, rotulos, semente=2026, teste=0.2):
    """Separa o teste antes de tudo, escolhe C só no treino, mede no teste e repete em validação cruzada 5x5.

    Devolve o modelo final (treinado com todos os rótulos) e as métricas.
    """
    textos, rotulos = list(textos), np.asarray(rotulos)
    idx = np.arange(len(textos))
    tr, te = train_test_split(idx, test_size=teste, stratify=rotulos, random_state=semente)
    t = np.asarray(textos, dtype=object)

    busca = GridSearchCV(criar_modelo(), {"logisticregression__C": [0.5, 1, 2, 5, 10]}, scoring="f1_macro",
                         cv=StratifiedKFold(5, shuffle=True, random_state=1))
    busca.fit(t[tr], rotulos[tr])
    c = busca.best_params_["logisticregression__C"]
    previsto = busca.predict(t[te])

    recalls = []
    for s in range(5):
        p = cross_val_predict(criar_modelo(c), t, rotulos, cv=StratifiedKFold(5, shuffle=True, random_state=s))
        recalls.append(recall_score(rotulos, p, labels=["Alta"], average="macro"))

    graves, marcados = rotulos[te] == "Alta", previsto == "Alta"
    metricas = {
        "rotulos_usados": int(len(textos)), "treino": int(len(tr)), "teste": int(len(te)), "semente": semente,
        "C_escolhido": c,
        "teste_holdout": medidas(rotulos[te], previsto),
        "validacao_cruzada_5x5": {"recall_alta_medio": round(float(np.mean(recalls)), 4),
                                  "desvio": round(float(np.std(recalls)), 4)},
        "na_operacao": {"graves_no_teste": int(graves.sum()), "graves_encontrados": int((graves & marcados).sum()),
                        "graves_que_foram_para_baixa": int((graves & (previsto == "Baixa")).sum()),
                        "marcados_alta": int(marcados.sum()),
                        "alarmes_a_mais": int((marcados & ~graves).sum())},
    }
    return criar_modelo(c).fit(t, rotulos), metricas
