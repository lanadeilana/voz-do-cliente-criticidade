"""Classificação inicial por regras. Referências revisadas ficam em campos próprios."""

import argparse
import csv
import hashlib
import json
import random
import re
import time
import unicodedata
from collections import Counter
from pathlib import Path

THEMES = {
    "Cartão / Crédito / Fatura": r"\b(cartao|cartoes|limite|fatura|credito|emprestimo|anuidade|juros|cashback|seguro|consignado|fgts)\b",
    "App / Acesso / Cadastro": r"\b(app|aplicativo|cadastro|cadastrar|senha|login|acessar|acesso|biometria|facial|trava\w*|bug\w*|instala\w*|atualiza\w*|propaganda\w*|anuncio\w*|interface|notifica\w*|lentidao|instavel|instabilidade)\b",
    "Suporte / Atendimento": r"\b(atendimento|atendente\w*|suporte|chat|sac|ouvidoria)\b",
    "Pix / Pagamentos / Transferências": r"\b(pix|transfer\w*|saqu\w*|pagamento\w*|pagar|saldo|dinheiro|comprovante)\b",
    "Segurança / Fraude relatada": r"\b(clonad\w*|hack\w*|invad\w*|invasao|furto|furtad\w*|vazamento|vazad\w*)\b|\b(sem (meu |o meu |minha |a minha )?(consentimento|autorizacao)|nao (autorizei|reconheco))\b",
    "Cofrinho / Investimentos / Rendimento": r"\b(cofrinho\w*|caixinha\w*|rendiment\w*|invest\w*|cdb|cdi|resgat\w*)\b",
    "Bloqueio / Encerramento da conta": r"\b(bloque\w*|limit\w*|encerr\w*|cancel\w*)\s+(?:(?:a|da|de|minha|essa|sua|uma|o|meu)\s+){0,3}conta\b|\bconta\s+(?:foi\s+)?(?:bloque\w*|limitada|encerrada|cancelada)\b",
}
POSITIVE = r"\b(bom+|boa+|bons|boas|otim\w*|excelente\w*|exelente|excepcional|maravilh\w*|perfeit\w*|sensacional|incrivel|to+p+|show|legal|recomendo|indico|amei|amo|gost\w*|satisfeit\w*|facil|pratico|praticidade|agil|eficiente|ador\w*|parabens)\b|\b(nota (10|mil)|melhor (banco|app|aplicativo)|nada a reclamar)\b"
NEGATIVE = r"\b(horrivel|pessim\w*|ruim|lixo|porcaria|merda|absurdo|palhacada|raiva|frustr\w*|decepcion\w*|insatisfeit\w*|demora\w*|reclam\w*|problema\w*|erro\w*|falha\w*|trav\w*|instavel|instabilidade|estafadores|ladrao|ladroes|roub\w*|golp\w*|fraud\w*|descaso|vergonha|sumiu|sumindo|indevid\w*|inutil|infelizmente)\b|\bnao (?:me |to |estou |ta |esta )?(?:funciona|abre|consigo|consegui|conseguindo|reconhece|recomendo|gost\w*|resolve\w*|responde\w*|libera\w*|cai\w*|receb\w*|autoriza\w*|permite|deixa\w*|volta\w*|aparece)\b|\bsem (?:acesso|resposta|retorno|solucao)\b|\b(dor de cabeca|perda de tempo|nunca libera)\b"
SUGGESTION = r"\b(poderia\w*|deveria\w*|devia\w*|sugiro|sugestao|seria (?:bom|melhor|legal)|faltou|falta a opcao)\b"
NEGATED_POSITIVE = r"\bnao (?:e |eh |esta |estou |ta |foi |era |acho |me |mais |muito |nada |tao |tem nada de ){0,3}(?:bom|boa|otim\w*|excelente\w*|gost\w*|recomendo|satisfeit\w*|pratic\w*|facil|eficiente)\b"
NEGATED_NEGATIVE = r"\b(?:nada (?:a |para )?reclamar|nao (?:tenho|tive|tem) (?:nenhum |mais )?(?:problema\w*|reclamacao)|sem (?:problema\w*|erro\w*|falha\w*))\b"
PAST_POSITIVE = r"\b(?:era|foi|ja foi|gostava|adorava|amava|sempre gostei)\b[^.!?;]{0,140}\b(?:mas|porem|hoje|agora|ficou|acabaram)\b"
EMOTIONS = {
    "Raiva / Indignação": r"\b(raiva|indign\w*|absurdo|palhacada|lixo|porcaria|merda|ladrao|ladroes|estafadores|descaso|vergonha)\b",
    "Frustração": r"\b(frustr\w*|decepcion\w*|insatisfeit\w*|estresse|deixa\w* a desejar)\b",
    "Preocupação / Medo": r"\b(medo|receio|preocup\w*|desconfi\w*)\b",
    "Satisfação / Entusiasmo": POSITIVE,
}
AXES = ("tema", "manifestacao", "sentimento", "emocao_principal", "emocao_secundaria")
VERSION = "regras_calibradas_v1"


def normalize(text):
    value = unicodedata.normalize("NFKD", text.casefold())
    return "".join(char for char in value if not unicodedata.combining(char))


def text_group(text):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def classify(text):
    """A nota da store não entra na função. Indeterminado é abstenção explícita."""
    value = normalize(text)
    issues = []
    negative_value = re.sub(NEGATED_NEGATIVE, "", value)
    positive_value = re.sub(NEGATED_POSITIVE, "", value)
    past = bool(re.search(PAST_POSITIVE, value))
    if past:
        # Considerar a posição atual, depois da oposição ao elogio passado.
        positive_value = re.split(
            r"\b(?:mas|porem|hoje|agora|ficou|acabaram)\b", positive_value, maxsplit=1
        )[-1]
        issues.append("Comparação entre passado e presente")
    negated_positive = bool(re.search(NEGATED_POSITIVE, value))
    negative = bool(re.search(NEGATIVE, negative_value)) or negated_positive
    positive = bool(re.search(POSITIVE, positive_value))
    positive_emoji = any(
        emoji in text for emoji in ["👍", "❤️", "😍", "👏", "🥰", "😊", "😃"]
    )
    negative_emoji = any(emoji in text for emoji in ["🤬", "😡", "👎"])
    negative = negative or negative_emoji
    positive = positive or (positive_emoji and not negative)
    suggestion = bool(re.search(SUGGESTION, value))
    if positive and negative:
        sentiment = "Misto"
        issues.append("Elogio e crítica no mesmo texto")
    elif negative:
        sentiment = "Negativo"
    elif positive:
        sentiment = "Positivo"
    elif suggestion or "?" in text:
        sentiment = "Neutro"
    else:
        sentiment = "Indeterminado"
        issues.append("Sentimento sem evidência lexical suficiente")

    matched_themes = [
        name for name, pattern in THEMES.items() if re.search(pattern, value)
    ]
    if len(matched_themes) > 1:
        issues.append("Mais de um tema candidato")
    # Produtos específicos precedem o termo genérico app. Fraude exige mecanismo relatado.
    priority = [
        "Cofrinho / Investimentos / Rendimento",
        "Bloqueio / Encerramento da conta",
        "Segurança / Fraude relatada",
        "Cartão / Crédito / Fatura",
        "Pix / Pagamentos / Transferências",
        "App / Acesso / Cadastro",
        "Suporte / Atendimento",
    ]
    theme = next(
        (name for name in priority if name in matched_themes), "Sem tema específico"
    )
    if negative:
        manifestation = "Reclamação"
    elif suggestion:
        manifestation = "Sugestão"
    elif sentiment == "Positivo":
        manifestation = "Elogio"
    elif "?" in text:
        manifestation = "Dúvida"
    else:
        manifestation = "Outro"
    if not re.search(r"[a-z]{2}", value) and not positive_emoji and not negative_emoji:
        theme = "Fora do escopo / Ininteligível"
        manifestation = "Spam / Irrelevante"

    emotions = []
    evidence = []
    for name, pattern in EMOTIONS.items():
        search_value = (
            positive_value if name == "Satisfação / Entusiasmo" else negative_value
        )
        if name == "Satisfação / Entusiasmo" and sentiment not in {"Positivo", "Misto"}:
            continue
        match = re.search(pattern, search_value)
        if match:
            emotions.append(name)
            evidence.append(match.group())
    if negative_emoji and "Raiva / Indignação" not in emotions:
        emotions.insert(0, "Raiva / Indignação")
        evidence.append(next(emoji for emoji in ["🤬", "😡", "👎"] if emoji in text))
    if positive_emoji and sentiment == "Positivo" and not emotions:
        emotions.append("Satisfação / Entusiasmo")
    if re.search(r"\b(kk+|haha|piada|ironia)\b", value) and negative:
        issues.append("Possível ironia")
    if re.search(r"\b(nubank|itau|bradesco|inter|neon|santander)\b", value):
        issues.append("Comparação com outra instituição")
    if not emotions and sentiment == "Negativo":
        issues.append("Sentimento negativo sem emoção específica identificável")
    return {
        "tema": theme,
        "manifestacao": manifestation,
        "sentimento": sentiment,
        "emocao_principal": emotions[0] if emotions else "Não identificável",
        "emocao_secundaria": emotions[1] if len(emotions) > 1 else "Não identificável",
        "temas_candidatos": " | ".join(matched_themes),
        "evidencia_regra_normalizada": " | ".join(evidence),
        "motivos_revisao": " | ".join(issues),
    }


def run(input_path, output_dir):
    with Path(input_path).open(encoding="utf-8-sig", newline="") as handle:
        source = list(csv.DictReader(handle))
    if not source or len({row["review_id"] for row in source}) != len(source):
        raise ValueError("A entrada precisa conter registros com IDs únicos.")
    if any(not row["review"].strip() for row in source):
        raise ValueError("A entrada contém texto vazio.")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    results = []
    disagreements = Counter()
    for row in source:
        prediction = classify(row["review"])
        reviewed = row.get("status_revisao") in {"Confirmada", "Corrigida"}
        for axis in AXES:
            reference = row.get(f"{axis}_referencia", "")
            if reviewed and not reference:
                raise ValueError(f"Referência incompleta: {row['review_id']}, {axis}")
            if reviewed and prediction[axis] != reference:
                disagreements[axis] += 1
        result = dict(row)
        result.update({f"{axis}_automatico": prediction[axis] for axis in AXES})
        result.update(
            {
                f"{axis}_consolidado": row[f"{axis}_referencia"]
                if reviewed
                else prediction[axis]
                for axis in AXES
            }
        )
        result.update(
            {
                key: prediction[key]
                for key in [
                    "temas_candidatos",
                    "evidencia_regra_normalizada",
                    "motivos_revisao",
                ]
            }
        )
        result["origem_classificacao"] = (
            "Referência revisada" if reviewed else "Automática por regras"
        )
        result["metodo_automatico"] = VERSION
        results.append(result)
    elapsed = time.perf_counter() - start
    with (destination / "reviews_classificados_10500.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)

    known_groups = {
        text_group(row["review"])
        for row in results
        if row["origem_classificacao"] == "Referência revisada"
    }
    candidates = [
        row for row in results if text_group(row["review"]) not in known_groups
    ]
    random.Random(42).shuffle(candidates)
    candidates.sort(
        key=lambda row: (
            -len(row["motivos_revisao"].split(" | ")) if row["motivos_revisao"] else 0
        )
    )
    selected = []
    selected_groups = set()
    quotas = Counter()
    for row in candidates:
        group = text_group(row["review"])
        stratum = (row["plataforma"], row["sentimento_automatico"])
        if group in selected_groups or quotas[stratum] >= 30:
            continue
        selected.append(row)
        selected_groups.add(group)
        quotas[stratum] += 1
        if len(selected) == 200:
            break
    with (destination / "revisao_prioritaria.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(selected)
    reviewed_count = sum(
        row["origem_classificacao"] == "Referência revisada" for row in results
    )
    summary = {
        "registros_processados": len(results),
        "ids_unicos": len(results),
        "textos_distintos_normalizados": len(
            {text_group(row["review"]) for row in results}
        ),
        "referencias_revisadas": reviewed_count,
        "classificacoes_automaticas_nao_revisadas": len(results) - reviewed_count,
        "revisao_prioritaria_registros": len(selected),
        "segundos_classificacao_local": elapsed,
        "metodo": VERSION,
        "chamadas_api": 0,
        "sentimentos_automaticos": dict(
            Counter(row["sentimento_automatico"] for row in results)
        ),
        "temas_automaticos": dict(Counter(row["tema_automatico"] for row in results)),
        "divergencias_regras_com_amostra_calibracao": {
            axis: disagreements[axis] for axis in AXES
        },
        "aviso_avaliacao": "Os 64 textos orientaram os critérios. Concordância nesta amostra é diagnóstico de calibração, não desempenho em teste independente.",
        "entrada_sha256": hashlib.sha256(Path(input_path).read_bytes()).hexdigest(),
    }
    (destination / "resumo_execucao.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--entrada", type=Path, default=Path("dados/base_preparada_10500.csv")
    )
    parser.add_argument("--saida", type=Path, default=Path("resultados"))
    args = parser.parse_args()
    print(json.dumps(run(args.entrada, args.saida), ensure_ascii=False, indent=2))
