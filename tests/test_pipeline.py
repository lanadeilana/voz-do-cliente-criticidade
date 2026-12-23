import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from vozcliente import matriz_gravidade_saida, matriz_volume_gravidade  # noqa: E402
from vozcliente.sinais import fala_em_sair, relata_espera  # noqa: E402
from vozcliente.texto import mascarar  # noqa: E402

EX = RAIZ / "exemplos" / "picpay"


def test_mascara_dados_pessoais():
    t = mascarar("me liga 11 91234-5678 ou fulano@gmail.com, cpf 123.456.789-00")
    assert "[telefone]" in t and "[email]" in t and "[cpf]" in t and "gmail" not in t


def test_sinais():
    assert relata_espera("estou esperando desde segunda e ninguém responde")
    assert fala_em_sair("vou encerrar minha conta")
    assert not fala_em_sair("adoro o app")


def test_matrizes_com_dados_feitos_a_mao():
    fila = pd.DataFrame({"criticidade": ["Alta"] * 10 + ["Média"] * 10 + ["Baixa"] * 10,
                         "fala_em_sair": [True] * 5 + [False] * 5 + [True] * 2 + [False] * 8 + [True] + [False] * 9,
                         "tema": ["A"] * 15 + ["B"] * 15})
    tab, resumo = matriz_gravidade_saida(fila)
    assert tab.set_index("criticidade").pct_fala_em_sair.to_dict() == {"Alta": 50.0, "Média": 20.0, "Baixa": 10.0}
    assert resumo["razao_alta_sobre_baixa"] == 5.0
    mapa = matriz_volume_gravidade(fila)
    assert set(mapa.columns) == {"tema", "volume", "pct_alta", "quadrante"}


def test_pipeline_reproduz_o_tcc(tmp_path):
    subprocess.run([sys.executable, str(RAIZ / "pipeline.py"), "--rotulos", str(EX / "rotulados_300.csv"),
                    "--base", str(EX / "amostra_avaliacoes.csv"), "--nota", "nota", "--tema", "tema",
                    "--saida-revisada", "fala_em_sair_revisado", "--saida", str(tmp_path)], check=True)
    m = json.loads((tmp_path / "metricas.json").read_text(encoding="utf-8"))
    # os números do TCC: 19 de 22 graves no teste, 86% de recall, 77% em validação cruzada
    assert m["na_operacao"]["graves_encontrados"] == 19 and m["na_operacao"]["graves_no_teste"] == 22
    assert round(m["teste_holdout"]["recall_alta"], 2) == 0.86
    assert round(m["validacao_cruzada_5x5"]["recall_alta_medio"], 2) == 0.77
    assert m["gravidade_x_saida"]["razao_alta_sobre_baixa"] == 4.8
    assert (tmp_path / "matriz_volume_gravidade.png").exists()
