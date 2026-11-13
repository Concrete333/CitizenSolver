"""Use the Python workbench/scoring rules as an oracle over a saved candidate bank."""
from copy import deepcopy
from unittest.mock import patch

from citizensolver.optimizer import select_results
from citizensolver.workbench import search_workbench


def reference_rank(catalogue, index, details, body, equipment=None):
    entries = {e['ship']['id']: e for e in index['ships']}

    def from_bank(catalogue, ship, request, component_market):
        entry, detail = entries[ship['ClassName']], details[ship['ClassName']]
        rows = [{**r, 'feasible': True} for r in entry['candidates'] if request.equipment_mode in r['modes']
                and not r['scatterguns'] and (request.equipment_mode != 'shop' or 'component_prices' not in index
                    or all(index['component_prices'].get(k) for k in r.get('changed_items', [])))]
        def evaluate(row):
            result = deepcopy(detail['builds'][row['id']])
            result['data'] = catalogue.manifest
            return result
        selected, _ = select_results(rows, request, evaluate)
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
