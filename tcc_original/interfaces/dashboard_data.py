"""Leitura e inferência usadas pelos apps; nunca treina durante uma sessão."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import pandas as pd
from capstone import (
    clean_reviews,
    exit_signal,
    fingerprint,
    read_table,
)


def default_source() -> Path:
    return Path(os.environ.get("CAPSTONE_DATA", Path(__file__).resolve().parent / "data" / "classificacao_local_10500.csv"))


def evaluation_dir() -> Path:
    return Path(os.environ.get("CAPSTONE_EVALUATION", Path(__file__).resolve().parent / "data"))


def load_dashboard(path: str | Path) -> pd.DataFrame:
    source = read_table(path)
    # O pacote modelo_126 já contém o coorte completo de 10.500 reviews.
    # A versão legada continua usando o filtro antigo de notas 1–2.
    return clean_reviews(source, negative_only="classificacao_local_10500" not in str(path))[0]


def load_upload(content: bytes, filename: str) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    if suffix not in [".xlsx", ".csv"]:
        raise ValueError("Envie CSV ou XLSX.")
    with TemporaryDirectory() as temporary:
        path = Path(temporary) / ("base" + suffix)
        path.write_bytes(content)
        frame = read_table(path)
        return clean_reviews(frame, negative_only="tema_predito_local" not in frame.columns)[0]


def metrics_for(df: pd.DataFrame) -> pd.DataFrame:
    validation = evaluation_dir() / "validacao.json"
    if validation.exists():
        report = json.loads(validation.read_text(encoding="utf-8"))
        rows = []
        for task, result in report["escolhidos"].items():
            rows.append(
                {
                    "método": f"{task.capitalize()} local",
                    "acurácia OOF": result["acuracia_oof"],
                    "macro-F1 médio": result["f1_macro_medio"],
                    "n_grupos": result["grupos_validacao"],
                    "tipo_dado": "validação cruzada no desenvolvimento",
                }
            )
        historical = evaluation_dir() / "comparacao_historica_100.csv"
        if historical.exists():
            history = pd.read_csv(historical)
            rows.extend(
                {
                    "método": f"Histórico · {row['metodo_tarefa']}",
                    "acurácia OOF": row.get("acuracia", ""),
                    "macro-F1 médio": row.get("f1_macro", ""),
                    "n_grupos": row.get("n_teste", ""),
                    "tipo_dado": "comparação exploratória nos mesmos 100 IDs",
                }
                for _, row in history.iterrows()
            )
        return pd.DataFrame(rows)
    rows = []
    expected = fingerprint(df)
    for name in ["ml", "llm"]:
        path = evaluation_dir() / f"metricas_{name}.json"
        if not path.exists():
            continue
        metrics = json.loads(path.read_text())
        if metrics.get("base_sha256") != expected:
            continue
        methods = metrics["metodos"] if name == "ml" else {"LLM": metrics["metricas"]}
        for method, score in methods.items():
            rows.append(
                {
                    "método": method,
                    "acurácia": score["accuracy"],
                    "macro-F1": score["macro_f1"],
                    "F1 ponderado": score["weighted_f1"],
                    "n_teste": score["n_teste"],
                    "tipo_dado": metrics["tipo_dado"],
                }
            )
    return pd.DataFrame(rows)


def predict_review(text: str, model_version: str = "atual") -> dict:
    """Mantém a previsão original e explicita quando ela precisa de revisão."""
    if not text.strip():
        raise ValueError("Digite um texto para classificar.")
    if model_version not in {"atual", "reforco22"}:
        raise ValueError("Versão de modelo inválida.")
    experimental = model_version == "reforco22"
    model_dir = (Path(__file__).resolve().parents[1] / "desenvolvimento_reforco_22/resultados"
                 if experimental else evaluation_dir())
    prefix = "modelo_reforco" if experimental else "modelo"
    paths = {axis: model_dir / f"{prefix}_{axis}.joblib" for axis in ("tema", "sentimento")}
    if not all(path.is_file() for path in paths.values()):
        raise FileNotFoundError("Modelos locais ausentes. Confira a pasta interfaces/data da entrega.")
    policy_path = evaluation_dir() / "politica_revisao.json"
    policy = (json.loads(policy_path.read_text(encoding="utf-8"))
              if policy_path.exists() and not experimental else {})
    result = {"metodo": "Modelos locais modelo_126", "sinal_saida": exit_signal(text)}
    warnings = []
    if experimental:
        result["metodo"] = "Experimental: 148 referências / 147 grupos; tema com 10 classes"
        warnings.append("Modelo experimental: reconhece seguros, mas houve regressão em temas anteriores. Não substitui o modelo atual.")
    for axis, path in paths.items():
        model = joblib.load(path)
        prediction = str(model.predict([text])[0])
        ranked = sorted(zip(model.classes_, model.decision_function([text])[0]),
                        key=lambda pair: float(pair[1]), reverse=True)
        margin = float(ranked[0][1] - ranked[1][1])
        result[axis] = prediction
        result[axis + "_margem"] = margin
        result[axis + "_alternativas"] = [
            {"rotulo": str(label), "escore_svm": float(value)} for label, value in ranked[:3]]
        if model[:-1].transform([text]).nnz == 0:
            warnings.append(f"{axis}: não há padrões do vocabulário reconhecidos no texto.")
        if margin <= policy.get(axis, {}).get("margem_baixa", -1):
            warnings.append(f"{axis}: os dois primeiros escores estão próximos.")
    if result["tema"] in {"Sem tema específico", "Fora do escopo / Ininteligível"}:
        warnings.append("O modelo não indicou tema específico de produto. Confira o texto antes de descartar um problema.")
    if result["sentimento"] == "Indeterminado":
        warnings.append("Sentimento indeterminado: confira o texto.")
    result["categoria"] = result["tema"]
    result["avisos"] = warnings
    result["revisao_recomendada"] = bool(warnings)
    return result


def summary_for(df: pd.DataFrame) -> dict:
    """Resume a saída local sem misturar previsão com revisão humana."""
    if "tema_predito_local" not in df:
        from capstone import summary

        return summary(df)
    counts = df["tema_predito_local"].value_counts()
    categories = [
        {
            "categoria": name,
            "volume": int(count),
            "pct_total": round(100 * count / len(df), 2),
            "origem": "Predição automática local",
        }
        for name, count in counts.items()
    ]
    return {
        "tipo_dado": "real_revisado_modelo_126",
        "total": len(df),
        # A referência de 126 é um arquivo separado do coorte de previsões.
        "revisados_humanos": 126,
        "respostas_gemini": 720,
        "grupos_reservados": 100,
        "categorias": categories,
        "sinais_saida": None,
        "saida_incerta": None,
        "pendentes": 0,
        "avisos": [
            "As categorias exibidas são previsões locais, não rótulos revisados.",
            "As 126 referências e as 720 respostas Gemini permanecem separadas.",
            "Os 100 grupos reservados ficaram fora do treino.",
        ],
    }


def figure_for(df: pd.DataFrame):
    import matplotlib.pyplot as plt

    payload = summary_for(df)
    names = [row["categoria"] for row in payload["categorias"]]
    values = [row["volume"] for row in payload["categorias"]]
    figure, axis = plt.subplots(figsize=(10, 5))
    axis.barh(names[::-1], values[::-1], color="#176b53")
    axis.set_xlabel("Reviews")
    axis.set_title("Tema previsto pelo modelo local")
    figure.tight_layout()
    return figure
