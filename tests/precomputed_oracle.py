"""Use the Python workbench/scoring rules as an oracle over a saved candidate bank."""
from copy import deepcopy
from unittest.mock import patch

from citizensolver.optimizer import score, utility, known_priorities, meets, dominates
from citizensolver.workbench import search_workbench


def reference_rank(catalogue, index, details, body, equipment=None):
    entries = {e['ship']['id']: e for e in index['ships']}

    def from_bank(catalogue, ship, request, component_market):
        entry, detail = entries[ship['ClassName']], details[ship['ClassName']]
        rows = [r for r in entry['candidates'] if request.equipment_mode in r['modes']
                and not r['scatterguns'] and meets(r['metrics'], request)]
        if request.goal == 'custom':
            rows = [r for r in rows if known_priorities(r['metrics'], request.weights)]
        required = {'handling': 'maneuverability_score', 'pvp': 'maneuverability_score', 'speed': 'max_speed',
                    'scm_speed': 'scm_speed', 'stealth': 'signature', 'balanced': 'signature'}.get(request.goal)
        if required:
            rows = [r for r in rows if r['metrics'].get(required) is not None
                    and (request.goal != 'handling' or r['metrics'].get('yaw') is not None)]
        if request.goal in {'damage', 'burst', 'alpha', 'pve', 'pvp', 'balanced', 'stealth'}:
            rows = [r for r in rows if r['metrics'].get('reference_duration_dps') is not None]
        best = max((r['metrics'].get('reference_duration_dps') or 0 for r in rows), default=0)
        if request.goal in {'stealth', 'balanced'}:
            rows = [r for r in rows if r['metrics']['reference_duration_dps'] >= request.damage_floor * best - 1e-8]
        ranked = sorted(rows, key=lambda r: (score(r['metrics'], request.goal, request.weights),
                                            r['metrics'].get('reference_duration_dps') or 0), reverse=True)
        selected, seen = [], set()
        for row in ranked:
            if row['metric_key'] in seen:
                continue
            seen.add(row['metric_key'])
            result = deepcopy(detail['builds'][row['id']])
            result['data'] = catalogue.manifest
            result['score'] = score(row['metrics'], request.goal, request.weights)
            if request.goal == 'custom':
                result['priority_scores'] = {k: utility(row['metrics'], k) * 100 for k, w in request.weights.items() if w}
            result['nondominated_in_searched_candidates'] = not any(dominates(r['metrics'], row['metrics']) for r in rows)
            selected.append(result)
            if len(selected) == request.limit:
                break
        baseline = deepcopy(detail['baseline'])
        if baseline:
            baseline['data'] = catalogue.manifest
        return {'results': selected, 'baseline': baseline, 'baseline_unavailable': detail['baseline_error'],
                'search': {}, 'message': entry['errors'].get(request.equipment_mode) or 'No precomputed fit meets these limits. A custom local search may find other builds.'}

    with patch('citizensolver.workbench.optimize', side_effect=from_bank):
        return search_workbench(catalogue, body, market=index['market'], component_market=equipment)


def projection(report):
    return {'ships_considered': report['ships_considered'], 'ships_eligible': report['ships_eligible'],
            'price_coverage': report['price_coverage'],
            'skipped': sorted(r['ship'] for r in report['skipped']),
            'results': [{'ship': r['ship']['id'], 'equipment': r.get('equipment'), 'pips': r.get('power', {}).get('allocation'),
                         'metrics': r['metrics'], 'score': r['score'], 'priority_scores': r.get('priority_scores'),
                         'nondominated': r.get('nondominated_in_searched_candidates'), 'budget_unknown': r['budget_unknown']}
                        for r in report['results']]}
