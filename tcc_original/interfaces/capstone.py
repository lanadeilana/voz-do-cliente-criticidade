"""Dados, regras e indicadores compartilhados pelo pipeline e pelas interfaces."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
PENDING = "Revisão necessária"
CATEGORIES = [
    "Cartão / Limite / Fatura",
    "App Trava / Bug",
    "Suporte / Atendimento",
    "Saque / Pix / Transferência",
    "Golpe / Segurança",
    "Cofrinho / Rendimento",
    "Bloqueio de Conta",
    "Avaliação Genérica (Sem Tema Específico)",
    "Spam / Texto Irrelevante",
    "Elogio / Avaliação Positiva",
]
NOISE = ["Spam / Texto Irrelevante", "Elogio / Avaliação Positiva"]
WEIGHTS = dict(zip(CATEGORIES, [10, 5, 6, 6, 7, 4, 8, 2, 1, 1], strict=True))
# A prioridade da regra é explícita; ela não substitui uma referência humana.
RULES = [
    ("Golpe / Segurança", r"\b(golpe\w*|fraud\w*|clonad\w*|roub\w*|hack\w*|invasao)\b"),
    ("Bloqueio de Conta", r"\b(bloque\w*|desbloque\w*)\b"),
    ("Cofrinho / Rendimento", r"\b(cofrinho\w*|rendiment\w*|resgate\w*|investimento\w*)\b"),
    (
        "Cartão / Limite / Fatura",
        r"\b(cartao|cartoes|limite\w*|fatura\w*|anuidade|credito|emprestimo\w*|crediario|consignado)\b",
    ),
    ("Saque / Pix / Transferência", r"\b(pix|saque\w*|transferencia\w*|comprovante\w*)\b"),
    (
        "App Trava / Bug",
        r"\b(trav\w*|bug\w*|erro\w*|login|biometr\w*|facial|lentidao|instabilidade|anuncio\w*|propaganda\w*)\b|\bnao (abre|consigo acessar|funciona)\b",
    ),
    ("Suporte / Atendimento", r"\b(suporte|atendiment\w*|atendente\w*|chat|ouvidoria|sac)\b"),
]
EXIT_PATTERN = (
    r"\b(cancel\w*|encerr\w*|fechar)\s+(?:(?:a|o|meu|minha|sua|seu|da|do|essa|esse)\s+){0,2}(conta|cartao|relacionamento)\b"
    r"|\b(desinstal\w*|migrar|migrando)\b"
    r"|\b(vou|irei) mudar para (outro|outra|o nubank|o banco)\b"
)
NEGATED_EXIT = (
    r"\bnao (?:quero|vou|pretendo|desejo) "
    r"(?:mais )?(?:cancel\w*|encerr\w*|fechar|desinstal\w*|migrar)"
    r"(?:\s+(?:a |o |minha |meu )?(?:conta|cartao|app|aplicativo))?"
)
ESCALATION_PATTERN = r"\b(procon|justica|processo judicial|processar|acao judicial)\b"
GENERIC_PATTERN = r"\b(horrivel|pessim\w*|ruim|lixo|decepcao|odiei)\b"
POSITIVE_PATTERN = r"\b(otimo|excelente|muito bom|gostei|recomendo)\b"
NEGATIVE_CONTEXT_PATTERN = r"\b(nao|mas|porem|problema)\b"


def normalize(text: object) -> str:
    clean = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", clean.lower()).strip()


def classify_rules(text: str) -> str:
    value = normalize(text)
    if len(value) < 4 or not re.search(r"[a-z]", value):
        return NOISE[0]
    for category, pattern in RULES:
        if re.search(pattern, value):
            return category
    if re.search(GENERIC_PATTERN, value):
        return CATEGORIES[7]
    if re.search(POSITIVE_PATTERN, value) and not re.search(NEGATIVE_CONTEXT_PATTERN, value):
        return NOISE[1]
    return PENDING


def themes(text: str) -> list[str]:
    value = normalize(text)
    return [category for category, pattern in RULES if re.search(pattern, value)]


def exit_signal(text: str) -> bool:
    value = re.sub(NEGATED_EXIT, "", normalize(text))
    return bool(re.search(EXIT_PATTERN, value))


def escalation_signal(text: str) -> bool:
    return bool(re.search(ESCALATION_PATTERN, normalize(text)))


def read_table(path: str | Path) -> pd.DataFrame:
    """Lê uma tabela simples ou as abas originais das lojas, sem fallback silencioso."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}. Informe a base usada no projeto.")
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype={"id_review": str, "review_id": str})
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Use um arquivo .csv ou .xlsx.")
    with pd.ExcelFile(path) as book:
        store_sheets = [s for s in book.sheet_names if s in ["Play Store", "App Store"]]
        frames = []
        for sheet in store_sheets or book.sheet_names[:1]:
            frame = book.parse(sheet, dtype={"id_review": str, "review_id": str})
            if "review" not in frame.columns:
                frame = book.parse(sheet, skiprows=2, dtype={"id_review": str})
            if "review" not in frame.columns:
                raise ValueError(f"A aba {sheet} não contém a coluna review.")
            if "plataforma" not in frame and sheet in store_sheets:
                frame["plataforma"] = sheet
            frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def clean_reviews(frame: pd.DataFrame, negative_only: bool = True) -> tuple[pd.DataFrame, dict]:
    if "review" not in frame:
        raise ValueError("A base precisa da coluna review.")
    df = frame.copy()
    audit = {"linhas_entrada": len(df)}
    if "titulo" in df:
        df["review"] = (
            df["titulo"].fillna("").astype(str) + " " + df["review"].fillna("").astype(str)
        )
        df = df.drop(columns="titulo")
    df["review"] = df["review"].fillna("").astype(str).str.strip()
    audit["textos_vazios_removidos"] = int(df["review"].eq("").sum())
    df = df[df["review"].ne("")].copy()
    if negative_only:
        if "nota" not in df:
            raise ValueError("A base precisa de nota para selecionar avaliações de 1 e 2 estrelas.")
        scores = pd.to_numeric(df["nota"], errors="coerce")
        if scores.isna().any() or not scores.isin([1, 2, 3, 4, 5]).all():
            raise ValueError("Há notas ausentes ou fora do intervalo 1 a 5.")
        df["nota"] = scores.astype(int)
        audit["fora_notas_1_2"] = int((~df["nota"].isin([1, 2])).sum())
        df = df[df["nota"].isin([1, 2])].copy()
    if "plataforma" not in df:
        df["plataforma"] = "Não informada"
    df["plataforma"] = df["plataforma"].fillna("Não informada").astype(str)
    if "id_review" not in df:
        df["id_review"] = ""
    df["id_review"] = df["id_review"].fillna("").astype(str).str.strip()
    missing = df["id_review"].eq("")
    audit["ids_derivados"] = int(missing.sum())
    if missing.any():
        df.loc[missing, "id_review"] = df.loc[missing].apply(
            lambda r: hashlib.sha256(
                f"{r.plataforma}|{r.review}|{r.get('data', '')}".encode()
            ).hexdigest()[:24],
            axis=1,
        )
    df["review_id"] = df["plataforma"] + ":" + df["id_review"]
    conflicts = df.groupby("review_id")["review"].nunique()
    if conflicts.gt(1).any():
        raise ValueError("Mesmo ID com textos diferentes. Resolva as versões antes de consolidar.")
    before = len(df)
    df = df.drop_duplicates("review_id").reset_index(drop=True)
    audit["ids_duplicados_removidos"] = before - len(df)
    if "categoria_final" in df and "categoria_legada" not in df:
        df["categoria_legada"] = df["categoria_final"]
    for col in ["categoria_humana", "categoria_regra", "categoria_llm"]:
        if col not in df:
            df[col] = ""
        df[col] = df[col].fillna("").astype(str).str.strip()
    for column in ["saida_referencia", "escalada_referencia"]:
        if column in df:
            df[column] = df[column].fillna("").astype(str).str.strip()
            invalid_signals = set(df[column]) - {"Sim", "Não", "Incerto", ""}
            if invalid_signals:
                raise ValueError(f"Valores inválidos em {column}: {sorted(invalid_signals)}")
    invalid = set(df["categoria_humana"]) - set(CATEGORIES) - {""}
    if invalid:
        raise ValueError(f"Rótulos humanos fora da taxonomia: {sorted(invalid)}")
    audit["linhas_saida"] = len(df)
    audit["por_plataforma"] = df["plataforma"].value_counts().to_dict()
    audit["tipo_dado"] = data_kind(df)
    return df, audit


def data_kind(df: pd.DataFrame) -> str:
    if "tipo_dado" in df and df["tipo_dado"].eq("sintetico").all() and len(df):
        return "sintetico"
    if (
        len(df)
        and "status_revisao" in df
        and df["status_revisao"].isin(["Confirmada", "Corrigida"]).all()
    ):
        return "real_revisado"
    return "real_nao_auditado"


def fingerprint(df: pd.DataFrame) -> str:
    columns = ["review_id", "review", "categoria_humana"]
    records = (
        df.reindex(columns=columns, fill_value="")
        .fillna("")
        .sort_values("review_id")
        .to_dict("records")
    )
    return hashlib.sha256(
        json.dumps(records, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def add_rules(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    result["categoria_regra"] = result["review"].map(classify_rules)
    result["temas_detectados"] = result["review"].map(lambda value: " | ".join(themes(value)))
    result["sinal_saida_lexical"] = result["review"].map(exit_signal)
    result["sinal_escalada_lexical"] = result["review"].map(escalation_signal)
    for reference, lexical, final in [
        ("saida_referencia", "sinal_saida_lexical", "sinal_saida_final"),
        ("escalada_referencia", "sinal_escalada_lexical", "sinal_escalada_final"),
    ]:
        result[final] = result[lexical].map({True: "Sim", False: "Não"})
        if reference in result:
            provided = result[reference].isin(["Sim", "Não", "Incerto"])
            result.loc[provided, final] = result.loc[provided, reference]
    return result


def consolidate(df: pd.DataFrame) -> pd.DataFrame:
    result = add_rules(df)
    result["categoria_final"] = PENDING
    result["origem_classificacao"] = "pendente"
    for column, origin in [
        ("categoria_regra", "regra"),
        ("categoria_llm", "llm"),
        ("categoria_humana", "humana"),
    ]:
        if column in result:
            valid = result[column].isin(CATEGORIES)
            result.loc[valid, "categoria_final"] = result.loc[valid, column]
            result.loc[valid, "origem_classificacao"] = origin
    return result


def write_frame(df: pd.DataFrame, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name("." + path.stem + ".tmp" + path.suffix)
    if path.suffix.lower() == ".xlsx":
        df.to_excel(temporary, index=False)
    else:
        df.to_csv(temporary, index=False)
    temporary.replace(path)


def write_json(value: dict, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    temporary.replace(path)


def merge_labels(df: pd.DataFrame, labels: pd.DataFrame, column: str) -> pd.DataFrame:
    if not {"review_id", column}.issubset(labels.columns):
        raise ValueError(f"A tabela precisa de review_id e {column}.")
    if labels["review_id"].duplicated().any():
        raise ValueError("IDs duplicados na tabela de rótulos.")
    if not set(labels["review_id"]).issubset(set(df["review_id"])):
        raise ValueError("A tabela contém IDs que não pertencem à base.")
    values = labels[column].fillna("").astype(str)
    allowed = set(CATEGORIES) | ({"", PENDING} if column == "categoria_llm" else {""})
    if not set(values).issubset(allowed):
        raise ValueError("A tabela contém categorias fora da taxonomia.")
    result = df.copy()
    update = labels.set_index("review_id")[column]
    mapped = result["review_id"].map(update)
    supplied = mapped.notna() & mapped.ne("")
    result.loc[supplied, column] = mapped.loc[supplied]
    return result


def summary(df: pd.DataFrame) -> dict:
    df = consolidate(df)
    total = len(df)
    thematic = df[~df["categoria_final"].isin(NOISE)].copy()
    rows = []
    for category, group in df.groupby("categoria_final", sort=False):
        count = len(group)
        signals = int(group["sinal_saida_final"].eq("Sim").sum())
        signal_rate = 100 * signals / count
        weight = WEIGHTS.get(category, 1)
        priority = (
            "P1"
            if count >= 30 and signal_rate >= 5
            else "P2"
            if signal_rate >= 5
            else "P3"
            if count >= 30
            else "P4"
        )
        rows.append(
            {
                "categoria": category,
                "volume": count,
                "sinais_saida": signals,
                "saida_incerta": int(group["sinal_saida_final"].eq("Incerto").sum()),
                "pct_total": round(100 * count / total, 2) if total else 0,
                "taxa_sinal_pct": round(signal_rate, 2),
                "peso_estrategico": weight,
                "prioridade": priority,
                "amostra_pequena": count < 10,
                "exemplos": group["review"].head(2).tolist(),
            }
        )
    rows.sort(key=lambda row: row["volume"], reverse=True)
    focus = int(df["categoria_final"].isin(CATEGORIES[:2]).sum())
    result = {
        "schema_version": 1,
        "gerado_em": datetime.now(UTC).isoformat(),
        "tipo_dado": data_kind(df),
        "base_sha256": fingerprint(df),
        "total": total,
        "total_tematico": len(thematic),
        "ruido_ou_elogio": total - len(thematic),
        "pendentes": int(df["categoria_final"].eq(PENDING).sum()),
        "revisados_humanos": int(df["categoria_humana"].isin(CATEGORIES).sum()),
        "sinais_saida": int(df["sinal_saida_final"].eq("Sim").sum()),
        "saida_incerta": int(df["sinal_saida_final"].eq("Incerto").sum()),
        "sinais_escalada": int(df["sinal_escalada_final"].eq("Sim").sum()),
        "escalada_incerta": int(df["sinal_escalada_final"].eq("Incerto").sum()),
        "sinais_fonte": "referencia"
        if "saida_referencia" in df
        and df["saida_referencia"].isin(["Sim", "Não", "Incerto"]).all()
        and total
        else "regras_ou_misto",
        "cartao_app_volume": focus,
        "cartao_app_pct_total": round(100 * focus / total, 2) if total else 0,
        "cartao_app_pct_tematico": round(100 * focus / len(thematic), 2) if len(thematic) else 0,
        "origens": df["origem_classificacao"].value_counts().to_dict(),
        "categorias": rows,
        "avisos": [
            "Declarações de saída não são cancelamentos observados. Incertos permanecem separados.",
            "Pesos e cortes da matriz são hipóteses de priorização, não impacto financeiro medido.",
            "Amostra de avaliações públicas; sem representatividade populacional demonstrada.",
        ],
    }
    if "data" in df:
        dates = pd.to_datetime(df["data"], format="mixed", errors="coerce", utc=True)
        result["periodo"] = {
            "inicio": dates.min().date().isoformat() if dates.notna().any() else None,
            "fim": dates.max().date().isoformat() if dates.notna().any() else None,
            "datas_invalidas": int(dates.isna().sum()),
        }
    result["notas"] = {str(k): int(v) for k, v in df["nota"].value_counts().items()}
    result["plataformas"] = df["plataforma"].value_counts().to_dict()
    return result


def figure_matrix(df: pd.DataFrame):
    import matplotlib.pyplot as plt

    payload = summary(df)
    points = [r for r in payload["categorias"] if r["categoria"] not in NOISE]
    fig, ax = plt.subplots(figsize=(11, 6))
    if points:
        ax.scatter(
            [r["volume"] for r in points],
            [r["taxa_sinal_pct"] for r in points],
            s=[r["peso_estrategico"] * 45 for r in points],
            c="#176B53",
            alpha=0.65,
            edgecolors="white",
        )
        for index, row in enumerate(points):
            label = {
                CATEGORIES[0]: "Cartão / Crédito",
                CATEGORIES[1]: "App / Acesso",
                CATEGORIES[2]: "Atendimento",
                CATEGORIES[3]: "Pix / Transações",
                CATEGORIES[4]: "Segurança",
                CATEGORIES[5]: "Cofrinho",
                CATEGORIES[6]: "Conta bloqueada",
                CATEGORIES[7]: "Genérica",
            }.get(row["categoria"], row["categoria"])
            right_edge = row["volume"] > max(r["volume"] for r in points) * 0.75
            ax.annotate(
                f"{label} (n={row['volume']})",
                (row["volume"], row["taxa_sinal_pct"]),
                xytext=(-8 if right_edge else 8, 10 + 8 * (index % 2)),
                textcoords="offset points",
                fontsize=8,
                ha="right" if right_edge else "left",
            )
    ax.axvline(30, color="#9AAEA5", linestyle="--", linewidth=1)
    ax.axhline(5, color="#9AAEA5", linestyle="--", linewidth=1)
    ax.set(
        xlabel="Reviews por categoria",
        ylabel="Declaração de saída / reviews da categoria (%)",
        title="Priorização exploratória - pesos e cortes assumidos",
    )
    ax.set_ylim(bottom=-1.5, top=max([r["taxa_sinal_pct"] for r in points] + [10]) * 1.25 + 1)
    ax.set_xlim(left=0, right=max([r["volume"] for r in points] + [35]) * 1.1)
    fig.tight_layout()
    return fig


def financial_scenario(
    population: int,
    observed_rate: float,
    relative_effect: float,
    monthly_revenue: float,
    months: int,
    tickets_avoided: float,
    cost_per_ticket: float,
    implementation_cost: float,
) -> dict:
    if (
        population < 0
        or months < 1
        or any(
            v < 0 for v in [monthly_revenue, tickets_avoided, cost_per_ticket, implementation_cost]
        )
    ):
        raise ValueError("As premissas não podem ser negativas; o horizonte deve ser positivo.")
    if not 0 <= observed_rate <= 1 or not 0 <= relative_effect <= 1:
        raise ValueError("Taxa observada e efeito relativo devem estar entre 0 e 1.")
    retained = population * observed_rate * relative_effect
    return {
        "cenario_ilustrativo": True,
        "clientes_retidos_estimados": retained,
        "receita_bruta_acumulada": retained * monthly_revenue * months,
        "economia_suporte": retained * tickets_avoided * cost_per_ticket,
        "custo_implementacao": implementation_cost,
        "horizonte_meses": months,
        "aviso": "Projeção sob premissas fornecidas; não é efeito medido, LTV econômico nem ROI.",
    }
