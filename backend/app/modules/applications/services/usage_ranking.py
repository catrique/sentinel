"""Transparent management ranking with explicit availability categories."""

from app.modules.applications.entities.application import ApplicationDefinition
from app.modules.applications.services.usage_kind import usage_kind


def rank_usage(applications: list[ApplicationDefinition], usage: dict[str, dict],
               coverage: dict, source_active: bool, sort_by: str, limit: int = 10,
               historically_observed_ids: set[str] | None = None, allow_partial: bool = False) -> dict:
    eligible = []
    zero_evidence: set[str] = set()
    kinds = {'web': 0, 'api': 0, 'worker': 0, 'infrastructure': 0, 'unknown': 0}
    for app in applications:
        kind = usage_kind(app)
        kinds[kind] += 1
        if app.type != 'application' or kind not in {'web', 'api'} or not app.routes:
            continue
        if ('nginx' in app.sources and app.correlation_confidence >= 0.85
                and app.id in (historically_observed_ids or set())):
            zero_evidence.add(app.id)
        metrics = usage.get(app.id, {})
        eligible.append({
            'application_id': app.id,
            'display_name': app.display_name or app.name,
            'usage_kind': kind,
            'reach_estimate': metrics.get('reach_estimate'),
            'reach_source': metrics.get('reach_source', 'unavailable'),
            'address_coverage_ratio': metrics.get('address_coverage_ratio'),
            'requests': metrics.get('requests', 0),
            'raw_requests': metrics.get('raw_requests', 0),
            'technical_excluded': metrics.get('technical_excluded', 0),
            'active_days': metrics.get('active_days', 0),
            'first_observed_hour': metrics.get('first_observed_hour'),
            'coverage_ratio': coverage['coverage_ratio'],
        })
    positives = [item for item in eligible if item['requests'] > 0]
    zeroes = [item for item in eligible if item['requests'] == 0]
    effective_sort = sort_by
    if sort_by == 'reach' and not any(item['reach_estimate'] is not None for item in positives):
        effective_sort = 'requests'
    rankable = [item for item in positives if source_active and (coverage['sufficient'] or allow_partial) and
                (effective_sort != 'reach' or item['reach_estimate'] is not None)]
    insufficient = [item for item in positives if item not in rankable]
    if source_active and coverage['sufficient']:
        no_use = [item for item in zeroes if item['application_id'] in zero_evidence]
        insufficient.extend(item for item in zeroes if item['application_id'] not in zero_evidence)
    else:
        no_use = []
        insufficient.extend(zeroes)
    keys = {
        'reach': lambda item: (item['reach_estimate'] or 0, item['requests'], item['active_days']),
        'requests': lambda item: (item['requests'], item['active_days'], item['reach_estimate'] or 0),
        'days': lambda item: (item['active_days'], item['requests'], item['reach_estimate'] or 0),
    }
    ordered = sorted(rankable, key=lambda item: (*keys[effective_sort](item), item['application_id']), reverse=True)
    least = sorted(rankable, key=lambda item: (*keys[effective_sort](item), item['application_id'])) if coverage['sufficient'] else []
    return {
        'sort_by': effective_sort,
        'reach_fallback': sort_by == 'reach' and effective_sort != 'reach',
        'most_used': ordered[:limit],
        'least_used': least[:limit],
        'no_use_observed': no_use,
        'insufficient_data': insufficient,
        'usage_kinds': kinds,
    }
