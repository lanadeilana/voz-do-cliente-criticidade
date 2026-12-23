"""Seleciona iniciativas em cenários hipotéticos; não estima impacto observado."""

import csv
import json
import math
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAPACITY = 7
DISCLAIMER = (
    'Simulação com benefício e esforço assumidos. Não estima impacto financeiro, '
    'redução de churn ou efeito causal. Volume é frequência de temas previstos, '
    'não quantidade de problemas confirmados.'
)


def load_initiatives(path=None):
    path = Path(path) if path else ROOT / 'dados/iniciativas.csv'
    with path.open(encoding='utf-8-sig', newline='') as handle:
        return list(csv.DictReader(handle))


def validate(initiatives, capacity):
    capacity = float(capacity)
    if not math.isfinite(capacity) or capacity < 0:
        raise ValueError('Capacidade deve ser finita e não negativa.')
    if not 1 <= len(initiatives) <= 12:
        raise ValueError('Informe de 1 a 12 iniciativas; a enumeração é destinada a cenários pequenos.')
    normalized = []
    ids = set()
    for row in initiatives:
        item = dict(row)
        identifier = str(item['id']).strip()
        if not identifier or identifier in ids:
            raise ValueError('IDs devem ser preenchidos e únicos.')
        ids.add(identifier)
        item['id'] = identifier
        for key in ('beneficio', 'esforco', 'volume_tema'):
            item[key] = float(item[key])
            if not math.isfinite(item[key]) or item[key] < 0:
                raise ValueError(f'{identifier}: {key} deve ser finito e não negativo.')
        if item['esforco'] == 0:
            raise ValueError(f'{identifier}: esforço deve ser positivo.')
        if not item['volume_tema'].is_integer():
            raise ValueError('Volume do tema deve ser inteiro.')
        item['volume_tema'] = int(item['volume_tema'])
        normalized.append(item)
    return sorted(normalized, key=lambda row: row['id']), capacity


def summarize(selected, capacity):
    effort = sum(row['esforco'] for row in selected)
    return {
        'ids': sorted(row['id'] for row in selected),
        'beneficio_assumido': sum(row['beneficio'] for row in selected),
        'esforco_pessoa_dias': effort,
        'capacidade_restante': max(0.0, capacity - effort),
    }


def compare(initiatives, capacity):
    rows, capacity = validate(initiatives, capacity)
    feasible = []
    for size in range(len(rows) + 1):
        for subset in combinations(rows, size):
            result = summarize(subset, capacity)
            if result['esforco_pessoa_dias'] <= capacity + 1e-9:
                feasible.append(result)
    optimum = min(feasible, key=lambda r: (
        -r['beneficio_assumido'], r['esforco_pessoa_dias'], r['ids']))
    tied = sum(math.isclose(r['beneficio_assumido'], optimum['beneficio_assumido'],
                           abs_tol=1e-9) for r in feasible)
    baseline = []
    remaining = capacity
    for row in sorted(rows, key=lambda r: (-r['volume_tema'], r['id'])):
        if row['esforco'] <= remaining + 1e-9:
            baseline.append(row)
            remaining -= row['esforco']
    return {
        'capacidade_pessoa_dias': capacity,
        'iniciativas': rows,
        'otimo': optimum,
        'baseline_volume': summarize(baseline, capacity),
        'combinacoes_viaveis': len(feasible),
        'otimos_por_pontuacao': tied,
        'desempate': 'Menor esforço total; depois ordem lexicográfica dos IDs.',
        'aviso': DISCLAIMER,
    }


def sensitivity(initiatives):
    """Cenários prefixados, sem buscar pesos que favoreçam um resultado."""
    results = []
    for profile in ('base', 'seguranca_bloqueio_mais_25pct'):
        scenario = [dict(row) for row in initiatives]
        if profile != 'base':
            for row in scenario:
                if row['id'] in ('SEG', 'BLQ'):
                    row['beneficio'] = float(row['beneficio']) * 1.25
        for capacity in (4, 7, 10, 14):
            result = compare(scenario, capacity)
            results.append({
                'perfil': profile,
                'capacidade': capacity,
                'ids_otimo': ';'.join(result['otimo']['ids']),
                'pontos_otimo': result['otimo']['beneficio_assumido'],
                'esforco_otimo': result['otimo']['esforco_pessoa_dias'],
                'ids_baseline': ';'.join(result['baseline_volume']['ids']),
                'pontos_baseline': result['baseline_volume']['beneficio_assumido'],
            })
    return results


def main():
    initiatives = load_initiatives()
    result = compare(initiatives, DEFAULT_CAPACITY)
    out = ROOT / 'resultados/priorizacao'
    out.mkdir(exist_ok=True, parents=True)
    (out / 'cenario_padrao.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    scenarios = sensitivity(initiatives)
    with (out / 'sensibilidade.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(scenarios[0]))
        writer.writeheader()
        writer.writerows(scenarios)
    print(json.dumps({k: v for k, v in result.items() if k != 'iniciativas'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
