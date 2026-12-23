"""Fila priorizada: o mais grave primeiro, com um empurrão para quem relata espera."""

import pandas as pd

from .sinais import fala_em_sair, relata_espera


def montar_fila(df, modelo, texto="review", nota=None, nota_max=3, bonus_espera=0.10):
    """Classifica cada texto e ordena pela chance de ser Alta.

    `nota` é opcional: com nota de loja, só entram as de até `nota_max` estrelas (acima disso o modelo
    confunde elogio com reclamação). Chat e ticket não têm nota, então deixe `nota=None`.
    O bônus de espera é uma escolha de negócio, não foi estimado: ajuste com o tempo real de espera.
    """
    base = df[df[texto].astype(str).str.strip() != ""].copy()
    if nota:
        base = base[pd.to_numeric(base[nota], errors="coerce") <= nota_max]
    prob = modelo.predict_proba(base[texto].astype(str))
    classes = list(modelo.classes_)
    base["criticidade"] = [classes[i] for i in prob.argmax(1)]
    base["chance_alta"] = prob[:, classes.index("Alta")].round(4)
    base["relata_espera"] = base[texto].map(relata_espera)
    base["fala_em_sair"] = base[texto].map(fala_em_sair)
    base["prioridade"] = (base["chance_alta"] + bonus_espera * base["relata_espera"]).round(4)
    base = base.sort_values(["prioridade", "chance_alta"], ascending=False)
    base.insert(0, "posicao", range(1, len(base) + 1))
    return base
