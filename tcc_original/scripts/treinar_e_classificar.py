"""Validação por grupos revisados e classificação local, sem chamadas à API."""

import csv
import hashlib
import json
import platform
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'dados'
OUT = ROOT / 'resultados'
AXES = ('tema', 'sentimento')


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def write_csv(name, rows):
    with (OUT / name).open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def group_key(text):
    plain = ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                    if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', '', plain)).strip() or (
        'unicode:' + unicodedata.normalize('NFKC', text).strip())


def make_model(analyzer, balanced):
    return make_pipeline(
        TfidfVectorizer(analyzer=analyzer, max_features=1500,
                        ngram_range=(1, 2) if analyzer == 'word' else (3, 5),
                        sublinear_tf=True,
                        strip_accents='unicode' if analyzer == 'word' else None),
        LinearSVC(C=1, class_weight='balanced' if balanced else None, random_state=42))


def main():
    OUT.mkdir(exist_ok=True)
    base = read_csv(DATA / 'base_preparada_10500.csv')
    reference = read_csv(DATA / 'referencia_revisada_126.csv')
    automatic = read_csv(DATA / 'classificacoes_llm_720.csv')
    reserved = read_csv(DATA / 'teste_100_revisado.csv')
    by_id = {r['review_id']: r for r in base}
    reserved_groups = {group_key(r['review']) for r in reserved}
    assert len(base) == len(by_id) == 10500
    assert len(reference) == len({r['review_id'] for r in reference}) == 126
    assert len(reserved_groups) == 100
    candidates = []
    for row in reference:
        assert row['review'] == by_id[row['review_id']]['review']
        candidates.append(dict(review_id=row['review_id'], review=row['review'],
                               origem='Revisada',
                               **{a: row[a + '_referencia'] for a in AXES}))
    for row in automatic:
        candidates.append(dict(review_id=row['review_id'],
                               review=by_id[row['review_id']]['review'],
                               origem='Automática Gemini', **{a: row[a] for a in AXES}))
    grouped = defaultdict(list)
    for row in candidates:
        group = group_key(row['review'])
        if group not in reserved_groups:
            grouped[group].append(row)
        else:
            assert row['origem'] != 'Revisada'
    training, conflicts = [], []
    for group, members in sorted(grouped.items()):
        pool = [r for r in members if r['origem'] == 'Revisada'] or members
        if any(len({r[a] for r in pool}) != 1 for a in AXES):
            conflicts.append({'grupo': group, 'ids': ';'.join(r['review_id'] for r in pool)})
            continue
        chosen = sorted(pool, key=lambda r: r['review_id'])[0]
        training.append(dict(chosen, grupo=group))
    human = [r for r in training if r['origem'] == 'Revisada']
    auto = [r for r in training if r['origem'] != 'Revisada']
    assert len(human) == 125
    assert not {r['grupo'] for r in training} & reserved_groups
    write_csv('inventario_treino.csv', training)
    write_csv('conflitos.csv', conflicts or [{'grupo': '', 'ids': ''}])
    comparison, out_of_fold, winners, details = [], [], {}, {}
    for axis in AXES:
        labels = [r[axis] for r in human]
        classes = sorted(set(labels))
        folds = min(5, min(Counter(labels).values()))
        assert folds >= 2
        # Cada linha já representa um grupo único. Os dois conjuntos usam os mesmos folds.
        splitter = list(StratifiedKFold(n_splits=folds, shuffle=True, random_state=42)
                        .split(np.zeros(len(human)), labels))
        dummy = [None] * len(human)
        for train_idx, valid_idx in splitter:
            majority = Counter(labels[i] for i in train_idx).most_common(1)[0][0]
            for i in valid_idx:
                dummy[i] = majority
        details[axis] = {'dummy_f1_macro': float(f1_score(labels, dummy, average='macro')),
                         'dummy_acuracia': float(accuracy_score(labels, dummy)),
                         'distribuicao_revisada': dict(Counter(labels))}
        for dataset in ('revisado', 'misto'):
            for analyzer in ('word', 'char'):
                for balanced in (False, True):
                    config = f'{axis}_{dataset}_{analyzer}_{balanced}'
                    predictions = [None] * len(human)
                    scores = []
                    start = perf_counter()
                    for fold, (train_idx, valid_idx) in enumerate(splitter):
                        train = [human[i] for i in train_idx]
                        if dataset == 'misto':
                            train += auto
                        assert {labels[i] for i in valid_idx} == set(classes)
                        valid_groups = {human[i]['grupo'] for i in valid_idx}
                        assert not valid_groups & {r['grupo'] for r in train}
                        assert not reserved_groups & {r['grupo'] for r in train}
                        model = make_model(analyzer, balanced)
                        model.fit([r['review'] for r in train], [r[axis] for r in train])
                        pred = model.predict([human[i]['review'] for i in valid_idx])
                        scores.append(float(f1_score([labels[i] for i in valid_idx], pred,
                                                     labels=classes, average='macro', zero_division=0)))
                        for i, predicted in zip(valid_idx, pred):
                            predictions[i] = predicted
                            out_of_fold.append(dict(configuracao=config, fold=fold,
                                                    review_id=human[i]['review_id'],
                                                    referencia=labels[i], predicao=predicted))
                    score = dict(configuracao=config, tarefa=axis, conjunto=dataset,
                                 representacao=analyzer, balanceado=balanced, folds=folds,
                                 grupos_validacao=len(human), f1_macro_medio=float(np.mean(scores)),
                                 f1_macro_desvio=float(np.std(scores)),
                                 f1_macro_oof=float(f1_score(labels, predictions, labels=classes,
                                                           average='macro', zero_division=0)),
                                 acuracia_oof=float(accuracy_score(labels, predictions)),
                                 segundos=perf_counter() - start)
                    comparison.append(score)
                    details[config] = classification_report(labels, predictions, labels=classes,
                                                             output_dict=True, zero_division=0)
        best = max((r for r in comparison if r['tarefa'] == axis),
                   key=lambda r: r['f1_macro_medio'])
        winners[axis] = best
        # O arquivo OOF está na ordem dos folds; recupere a ordem original por ID.
        oof_by_id = {r['review_id']: r['predicao'] for r in out_of_fold
                     if r['configuracao'] == best['configuracao']}
        pred = [oof_by_id[r['review_id']] for r in human]
        matrix = confusion_matrix(labels, pred, labels=classes)
        write_csv(f'matriz_oof_{axis}.csv', [dict(referencia=c, **dict(zip(classes, map(int, matrix[i]))))
                                             for i, c in enumerate(classes)])
    write_csv('comparacao_validacao.csv', comparison)
    write_csv('predicoes_validacao.csv', out_of_fold)
    predictions = [{**r} for r in base]
    for axis, best in winners.items():
        train = training if best['conjunto'] == 'misto' else human
        model = make_model(best['representacao'], best['balanceado'])
        model.fit([r['review'] for r in train], [r[axis] for r in train])
        joblib.dump(model, OUT / f'modelo_{axis}.joblib')
        texts = [r['review'] for r in base]
        predicted = model.predict(texts)
        decision = model.decision_function(texts)
        # Diferença entre os dois maiores escores SVM: não é uma probabilidade.
        sorted_scores = np.sort(decision, axis=1)
        margins = sorted_scores[:, -1] - sorted_scores[:, -2]
        ranks = np.argsort(margins)
        order = np.empty(len(base), dtype=int)
        order[ranks] = np.arange(1, len(base) + 1)
        for i, row in enumerate(predictions):
            row[axis + '_predito_local'] = predicted[i]
            row[axis + '_margem_svm'] = float(margins[i])
            row[axis + '_ordem_incerteza'] = int(order[i])
    ref_groups = {r['grupo'] for r in human}
    auto_groups = {r['grupo'] for r in auto}
    for row in predictions:
        group = group_key(row['review'])
        row['grupo_sha256'] = hashlib.sha256(group.encode()).hexdigest()
        row['particao_grupo'] = ('Avaliacao reservada' if group in reserved_groups else
                                'Desenvolvimento revisado' if group in ref_groups else
                                'Desenvolvimento automatico' if group in auto_groups else 'Somente inferencia')
        for axis, best in winners.items():
            row[axis + '_usado_no_treino_final'] = (group in ref_groups or
                (best['conjunto'] == 'misto' and group in auto_groups))
        row['status_predicao'] = 'Predição automática local; não é rótulo revisado'
    write_csv('classificacao_local_10500.csv', predictions)
    write_csv('fila_revisao_incerteza.csv', sorted(predictions,
              key=lambda r: min(r[a + '_ordem_incerteza'] for a in AXES)))
    report = dict(api_executada=False, novas_chamadas=0, referencias_ids=126,
                  grupos_revisados=len(human), grupos_automaticos=len(auto),
                  grupos_totais=len(training), grupos_reservados=100,
                  rotulos_teste_usados_na_selecao=False, conflitos=len(conflicts),
                  classificacoes_locais=len(predictions), escolhidos=winners,
                  metricas_por_classe=details,
                  ambiente=dict(python=platform.python_version(), sklearn=sklearn.__version__,
                                numpy=np.__version__, joblib=joblib.__version__),
                  limites=[
                      'Validação cruzada usada para seleção: desempenho estimado no desenvolvimento, não teste final independente.',
                      'Amostra revisada dirigida às classes raras; não representa a prevalência dos 10.500 reviews.',
                      'Os 100 casos reservados já foram examinados em etapa anterior; resultados históricos permanecem inalterados.',
                      'Rótulos automáticos do Gemini entram somente no treino misto, nunca na referência de validação.',
                      'Margem SVM não é probabilidade calibrada; fila de revisão não simula chamadas LLM nem roteamento validado.',
                      'Os 46 novos casos foram confirmados somente em tema e sentimento; emoções permanecem sem nova revisão.'
                  ])
    (OUT / 'validacao.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('referencias_ids', 'grupos_revisados',
          'grupos_automaticos', 'grupos_totais', 'classificacoes_locais', 'escolhidos')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
