"""Healthy-hull reference estimates; no armor wear, shield traversal or hit model."""
import math
from statistics import median

from .catalogue import display_name, kind, walk_ports

BANDS = {'small': (1, 2), 'medium': (3, 4), 'large': (5, 6)}
FINDER_VERSION = 1
FINDER_BAND = 'medium'
FINDER_DURATION = 120
FINDER_METRIC = f'reference_{FINDER_BAND}_duration_dps'
MEASURES = ('alpha', 'burst_dps', 'sustained_dps', 'duration_dps')
TRACKS = ('Physical', 'Energy', 'Thermal')
SCOPE = ('Reference hull damage estimate: shields down, full armor, ordinary hull hits, '
         'all projectiles/pellets land. No weak points, armor wear, range falloff or hit probability. '
         'Firepower uses the equal average across small, medium and large references.')


def nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def clears_deflection(impact, threshold):
    """Compare damage per projectile, leaving exact equality unresolved."""
    if math.isclose(impact, threshold, abs_tol=1e-9, rel_tol=0):
        return None
    return impact > threshold


def reference_targets(ships, reviewed):
    """Pick actual base ships nearest each band's median thresholds; a product policy."""
    targets = {}
    for band, sizes in BANDS.items():
        cohort = [s for s in ships.values() if s.get('IsSpaceship') and s.get('Size') in sizes
                  and reviewed.get(s['ClassName'], {}).get('status') == 'player'
                  and all(nonnegative((s.get('Armor') or {}).get(group, {}).get(track))
                          for group in ('Deflection', 'DamageMultipliers') for track in TRACKS)]
        if not cohort:
            targets[band] = None
            continue
        centers = {k: median(s['Armor']['Deflection'][k] for s in cohort) for k in ('Physical', 'Energy')}
        ship = min(cohort, key=lambda s: (sum(abs(s['Armor']['Deflection'][k] - v) / max(v, 1)
                                             for k, v in centers.items()), s['ClassName']))
        targets[band] = {'id': ship['ClassName'], 'name': display_name(ship), 'size': ship['Size'],
                         'deflection': dict(ship['Armor']['Deflection']),
                         'damage_multipliers': dict(ship['Armor']['DamageMultipliers']),
                         'cohort_count': len(cohort), 'median_deflection': centers}
    return targets


def weapon_references(item, stats, targets):
    """Erkul's per-pellet gate, then exported hull multipliers, for pure impact tracks.

    Mixed tracks, explosion contributions and exact threshold equality need more
    evidence. They stay unknown instead of silently acquiring a guessed rule.
    """
    mode = item['Weapon']['Modes'][0]
    ammo = item.get('Ammunition') or {}
    impact = ammo.get('ImpactDamage') or {}
    pellets = mode.get('PelletsPerShot')
    tracks = [k for k in TRACKS if stats['damage_by_type'][k] > 0]
    problem = None
    if stats['alpha']:
        if len(tracks) != 1 or ammo.get('ExplosionRadius'):
            problem = 'Mixed damage tracks or explosive damage: armor interaction unverified'
        elif not nonnegative(pellets) or pellets < 1 or int(pellets) != pellets:
            problem = 'Projectile count unavailable'
        elif not nonnegative(impact.get(tracks[0])) or not math.isclose(
                impact[tracks[0]] * pellets, stats['alpha'], abs_tol=.01, rel_tol=0):
            problem = 'Impact damage and firing-mode alpha disagree; projectile scaling unverified'
    result = {}
    for band, target in targets.items():
        reason = problem or ('Reference target unavailable for this build' if target is None else None)
        alpha = 0.0
        if not reason and tracks:
            track = tracks[0]
            clears = clears_deflection(impact[track], target['deflection'][track])
            if clears is None:
                reason = 'Exact deflection-threshold equality is unverified'
            elif clears:
                alpha = stats['alpha'] * target['damage_multipliers'][track]
        factor = alpha / stats['alpha'] if stats['alpha'] else 0
        result[band] = {**{k: None if reason else stats[k] * factor for k in MEASURES}, 'unknown': reason}
    return result


def aggregate_references(weapons, targets, *, unavailable=None):
    rows, metrics = {}, {}
    for band in BANDS:
        unknowns = sorted({w['reference_damage'][band]['unknown'] for w in weapons
                           if w['reference_damage'][band]['unknown']})
        if targets.get(band) is None:
            unknowns.append('Reference target unavailable for this build')
        if unavailable:
            unknowns.append(unavailable)
        rows[band] = {'target': targets.get(band), 'unknowns': unknowns}
        for key in MEASURES:
            value = None if unknowns else sum(w['reference_damage'][band][key] for w in weapons)
            rows[band][key] = value
            metrics[f'reference_{band}_{key}'] = value
    for key in MEASURES:
        values = [rows[band][key] for band in BANDS]
        metrics[f'reference_{key}'] = None if any(v is None for v in values) else sum(values) / 3
    return {'scope': SCOPE, 'targets': rows}, metrics


def missile_inventory(catalogue, ship):
    """One-missile salvo and full carried payload, never a simultaneous-launch claim."""
    groups = {}
    for port, _ in walk_ports(ship['Loadout']):
        if kind(port) not in {'Missile', 'Bomb'} or not port.get('ClassName'):
            continue
        name = port['ClassName']
        if name not in groups:
            item = catalogue.items.get(name, port)
            missile = item.get(kind(port)) or {}
            damage = missile.get('DamageTotal')
            known = nonnegative(damage)
            groups[name] = {'id': name, 'name': display_name(item), 'count': 0, 'type': kind(port),
                            'damage_by_type': missile.get('Damage'),
                            'single_round_damage': damage if known and missile.get('IsCluster') is False else None,
                            'export_damage_per_round': damage if known else None,
                            'cluster': missile.get('IsCluster')}
        groups[name]['count'] += 1
    rows = list(groups.values())
    payload = (None if any(r['export_damage_per_round'] is None for r in rows)
               else sum(r['count'] * r['export_damage_per_round'] for r in rows))
    return {'count': sum(r['count'] for r in rows), 'groups': rows, 'carried_damage': payload,
            'scope': 'Stock ordnance. Salvo/drop figures are for ONE missile or bomb, before defenses; '
                     'carried payload is not one simultaneous salvo. Cluster damage, launch limits, '
                     'control permissions, interception and hit probability are unverified. Excluded from gun DPS and ranking.'}
