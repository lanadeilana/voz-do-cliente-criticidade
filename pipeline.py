"""Roda o fluxo inteiro: treina a criticidade, monta a fila e gera as duas matrizes.

Exemplo com os dados do caso PicPay:
    python pipeline.py --rotulos exemplos/picpay/rotulados_300.csv --base exemplos/picpay/amostra_avaliacoes.csv \
        --nota nota --tema tema --saida-revisada fala_em_sair_revisado \
        --ignorar-temas "Sem tema específico" "Fora do escopo / Ininteligível" --saida exemplos/picpay/resultados

Com seus dados: um CSV com textos rotulados (Alta, Média, Baixa) e um CSV com os textos a priorizar.
"""

import argparse
import json
import sys
from pathlib import Path

import joblib
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from vozcliente import NIVEIS, matriz_gravidade_saida, matriz_volume_gravidade, montar_fila, treinar_e_avaliar  # noqa: E402
from vozcliente.matrizes import figura_gravidade_saida, figura_volume_gravidade  # noqa: E402


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--rotulos", required=True, help="CSV com textos rotulados à mão")
    a.add_argument("--base", required=True, help="CSV com os textos a priorizar")
    a.add_argument("--texto", default="review", help="coluna do texto (nos dois CSVs)")
    a.add_argument("--rotulo", default="criticidade", help="coluna do rótulo no CSV de rótulos")
    a.add_argument("--tema", help="coluna de tema na base, vinda de qualquer classificador; sem ela não há matriz por tema")
    a.add_argument("--nota", help="coluna de nota (1 a 5), se houver")
    a.add_argument("--saida-revisada", help="coluna booleana com a intenção de sair revisada à mão; sem ela, vale a palavra-chave")
    a.add_argument("--ignorar-temas", nargs="*", default=[], help="temas genéricos que ficam fora da matriz")
    a.add_argument("--saida", default="resultados")
    arg = a.parse_args()

    saida = Path(arg.saida)
    saida.mkdir(parents=True, exist_ok=True)

    rot = pd.read_csv(arg.rotulos, encoding="utf-8-sig")
    rot = rot[rot[arg.rotulo].isin(NIVEIS)].reset_index(drop=True)
    modelo, metricas = treinar_e_avaliar(rot[arg.texto].astype(str), rot[arg.rotulo])
    joblib.dump(modelo, saida / "modelo_criticidade.joblib")

    fila = montar_fila(pd.read_csv(arg.base, encoding="utf-8-sig"), modelo, texto=arg.texto, nota=arg.nota)
    if arg.saida_revisada:
        fila["fala_em_sair"] = fila[arg.saida_revisada].astype(bool)
    fila.to_csv(saida / "fila_priorizada.csv", index=False, encoding="utf-8-sig")

    saida_tab, saida_resumo = matriz_gravidade_saida(fila)
    saida_tab.to_csv(saida / "matriz_gravidade_saida.csv", index=False, encoding="utf-8-sig")
    figura_gravidade_saida(saida_tab, saida / "matriz_gravidade_saida.png")
    metricas["fila"] = {"total": int(len(fila)), **{n: int((fila.criticidade == n).sum()) for n in NIVEIS}}
    metricas["gravidade_x_saida"] = saida_resumo

    if arg.tema:
        mapa = matriz_volume_gravidade(fila, tema=arg.tema, ignorar=arg.ignorar_temas)
        mapa.to_csv(saida / "matriz_volume_gravidade.csv", index=False, encoding="utf-8-sig")
        figura_volume_gravidade(mapa, saida / "matriz_volume_gravidade.png")

    (saida / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    t = metricas["teste_holdout"]
    print(f"Teste ({metricas['teste']}): acha {t['recall_alta']:.0%} dos graves, acerta {t['precisao_alta']:.0%} quando diz grave")
    print(f"Validação cruzada 5x5: {metricas['validacao_cruzada_5x5']['recall_alta_medio']:.0%} dos graves")
    print(f"Fila: {metricas['fila']} · resultados em {saida}/")


if __name__ == "__main__":
    main()
