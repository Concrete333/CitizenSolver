"""Trial of the fight measure in plans/combat-measure-design-2026-11-20.md.

Run from the repository root:
    python verification/combat_measure_trial.py              the report (a minute or two)
    python verification/combat_measure_trial.py --sweep      the report, then every assumption changed in turn (about twenty minutes)
    python verification/combat_measure_trial.py --sweep 0 8  only rows 0 to 7 of the sweep

It reads the active snapshot through the citizensolver package and the players' verdicts in
plans/research-combat-facts-2026-11-20.json. It writes nothing. Standard library only.

The measure asks four things of every pair of ships: can it hurt the other, can it hit it, who picks the
distance, and who lasts longer. One fight is built from those; a ship's rating is how it does across the field.
"""
import itertools, json, math, statistics, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from citizensolver.catalogue import Catalogue, kind, walk_ports          # noqa: E402
from citizensolver.engine import ShipModel, weapon_stats                  # noqa: E402
from citizensolver.equipment import read_equipment, offers_for            # noqa: E402
from citizensolver.workbench import ACTIVITIES                            # noqa: E402

# Every number that is not read from the game files. The sweep changes each in turn.
P = {
    'outline': 0.5,        # share of its box a ship's outline fills
    'sideways': 'files',   # sideways acceleration: 'files' (thruster totals / 4), 'turn' (1.33 x turning) or 'same' (70 for all)
    'dodge': 1.0,          # share of that acceleration a player spends dodging another player
    'dodge_ai_fire': 0.5,  # ... and dodging AI fire
    'pilot_arc': 30.0,     # widest angle off the nose at which a pilot can aim his own guns, degrees
    'hand_aim': 0.005,     # radians of aiming error for a gun with no swivel, or past the radar's aim-assist reach
    'patience': 600.0,     # a duel that would take longer than this many seconds counts as no result
    'speed_lead': 0.10,    # this much more boost speed gives full choice of distance
    'distances': [100, 200, 350, 500, 700, 1000, 1400, 2000, 3000],
    'ai_distances': [350, 500, 700, 1000, 1400],
    'ai_pass': 10.0,       # seconds a small AI ship stays in front before it has passed you
    'ai_aim': 0.5,         # an AI pilot lands this share of what a player would
    'line_up': 10.0,       # seconds to find and line up on each AI ship
    'escorts': {'average': 2, 'heavy': 4},
    'no_finish': 3600.0,   # seconds counted when a ship cannot finish a contract
    'after_shield': True,  # the armor threshold is tested on what is left of a shot after the shield's share (as Erkul does)
    'hull': 'vital',       # 'vital' largest part whose loss destroys the ship; 'vital_sum' all such parts; 'hull' every part
    'rates': 'files',      # one-entry firing sequences: 'files' uses the action's own shots a minute, 'engine' the engine's figure
    'ticks': 0.0,          # server ticks a second that firing rates are rounded down to; 0 leaves them as listed
    'choose_distance': True, 'out_turning': True, 'shield_refill': True,       # switch off to see what each adds
    'steps': 24, 'cap': 50.0,
}

# Hand-kept corrections from plans/research-combat-use-2026-11-20.md section 6. Each has its source there.
SIZE = {'ORIG_m80': (32.0, 17.3, 3.5)}                                                             # S93
THRESHOLD = {'RSI_Polaris': (525, 460), 'RSI_Constellation_Mk5_Centaurus': (390, 330)}            # S57
NEEDS_GUNNER = {'RSI_Constellation_Mk5_Centaurus': {'hardpoint_turret_upper', 'hardpoint_turret_lower'},   # S79
                'DRAK_Corsair': {'hardpoint_tail_turret'}}                                               # S80
PILOT_FIRES = {'ANVL_Paladin': {'hardpoint_remoteturret_left', 'hardpoint_remoteturret_right'}}          # S81, S103
FIGHTERS = {'Light Fighter', 'Medium Fighter', 'Heavy Fighter', 'Stealth Fighter', 'Interceptor', 'Interdiction',
            'Starter / Light Fighter', 'Heavy Fighter / Bomber'}


def num(v, d=0.0):
    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else d


# ---------------------------------------------------------------- reading the snapshot
def read_snapshot():
    c = Catalogue(); shops = read_equipment()
    exports = sorted((ROOT / 'data').glob('export-*/items'))
    guns, ships = {}, {}

    def gun(name):
        if name not in guns:
            try:
                item = c.items[name]; st = weapon_stats(item); mode = item['Weapon']['Modes'][0]
                entries = mode.get('SequenceEntries') or []
                files = num(mode.get('RoundsPerMinute'))
                d = st['damage_by_type']
                guns[name] = {'name': st['name'], 'kind': (item.get('DescriptionData') or {}).get('Item Type', ''),
                              'p': d['Physical'], 'e': d['Energy'] + d['Thermal'], 'pellets': st['pellets_per_shot'] or 1,
                              'rate': st['rounds_per_minute'] / 60,
                              # A firing sequence with one entry fires at the action's own rate, as Erkul's data page shows
                              # (4.10.3: SF7E 55 a minute, C-788 50; the wiki lists the 'WRATH' at 50). The engine reads the entry's delay: 100, 40 and 150.
                              'files_rate': files / 60 if mode.get('FireType') == 'sequence' and len(entries) == 1 and files > 0 else None,
                              'duty': st['sustained_dps'] / st['burst_dps'] if st['burst_dps'] else 0.0,
                              'speed': num(st['projectile_speed_m_s']), 'reach': num(st['range_m']), 'ammo': st['ammunition_shots'],
                              'sold': bool(offers_for(item, shops))}
            except Exception:
                guns[name] = None
        return guns[name]

    def mount_item(name):
        if name in c.items: return c.items[name]
        for folder in exports:          # manned turret bases are not in ship-items.json; their own files hold the swing speeds
            path = folder / (name.lower() + '.json')
            if path.exists():
                return (json.loads(path.read_text(encoding='utf-8')).get('Item') or {}).get('stdItem') or {}
        return {}

    def swing(item):
        """Half-angle a mount covers (degrees) and how fast it swings (degrees a second)."""
        yaw = pitch = None; speed = []
        for move in (item.get('Turret') or {}).get('MovementList', []):
            for axis in ('YawAxis', 'PitchAxis'):
                a = move.get(axis)
                if not a: continue
                lim = (a.get('AngleLimits') or [{}])[0]; lo, hi = lim.get('LowestAngle'), lim.get('HighestAngle')
                half = 180.0 if lo is None or hi is None else min(180.0, (hi - lo) / 2)
                speed.append(num(a.get('Speed')))
                if axis == 'YawAxis': yaw = half if yaw is None else max(yaw, half)
                else: pitch = half if pitch is None else max(pitch, half)
        if yaw is None and pitch is None: return None
        yaw = 180.0 if yaw is None else yaw; pitch = 90.0 if pitch is None else min(pitch, 90.0)
        return (180.0 if yaw >= 180 and pitch >= 90 else round(math.sqrt(yaw * pitch * (2 if yaw >= 180 else 1)), 1), min(speed) if speed else 0.0)

    for name, s in c.ships.items():
        if not s.get('IsSpaceship') or c.reviewed_ships.get(name, {}).get('status') != 'player': continue
        try: model = ShipModel(c, s)
        except Exception: continue
        rows = []

        def visit(ports, chain):
            for p in ports:
                here = chain + [p]
                if kind(p) == 'WeaponGun' and p.get('ClassName'):
                    roots = {x.get('HardpointName') for x in here}
                    if any((x.get('Type') or '').startswith('Turret.PDCTurret') for x in here): who = 'auto'
                    elif roots & PILOT_FIRES.get(name, set()): who = 'pilot'
                    elif roots & NEEDS_GUNNER.get(name, set()): who = 'crew:' + here[0]['PortId']
                    elif p['PortId'] in model.pilot_ports: who = 'pilot'
                    else: who = 'crew:' + here[0]['PortId']
                    mount = None
                    for x in (here[:-1] if who.startswith('crew') else reversed(here[:-1])):   # a gunner swings the turret; a pilot gun has its own mount
                        mount = swing(mount_item(x['ClassName'])) if x.get('ClassName') else None
                        if mount: break
                    if who.startswith('crew') and not mount: mount = (180.0, 95.0)
                    fits = [o for o in c.options(s, p, p.get('Editable', False)) if gun(o) and (o == p['ClassName'] or guns[o]['sold'])]
                    if fits and who != 'auto':
                        rows.append({'who': who, 'arc': mount[0] if mount else 0.0, 'swing': mount[1] if mount else 0.0,
                                     'stock': p['ClassName'] if gun(p['ClassName']) else None, 'fits': fits})
                visit(p.get('Loadout', []), here)

        visit(s['Loadout'], [])
        try:
            m = model.evaluate(profile='damage', duration=120, full_flight_power=True)
            now = m['metrics']; power = min((w['power_ratio'] for w in m['weapons']), default=1.0)
        except Exception:
            now, power = {}, 1.0
        fc = s.get('FlightCharacteristics') or {}
        sp, ang, acc = fc.get('Speeds', {}), fc.get('AngularRates', {}), (fc.get('Acceleration') or {}).get('Raw', {})
        arm, sh = s.get('Armor') or {}, s.get('ShieldsTotal') or {}
        delays = [num(c.items[p['ClassName']]['Shield'].get('DamagedDelay')) for p, _ in walk_ports(s['Loadout'])
                  if kind(p) == 'Shield' and p.get('ClassName') in c.items]
        assist = [num(((c.items[p['ClassName']].get('Radar') or {}).get('AimAssist') or {}).get('DistanceMaxAssignment'))
                  for p, _ in walk_ports(s['Loadout']) if kind(p) == 'Radar' and p.get('ClassName') in c.items]
        parts = [num(d.get('HP')) for d in s.get('DamageBeforeDestruction') or []]
        dp, de = THRESHOLD.get(name, (num((arm.get('Deflection') or {}).get('Physical')), num((arm.get('Deflection') or {}).get('Energy'))))
        ships[name] = {
            'name': s['Name'], 'role': s.get('Role'), 'career': s.get('Career'), 'size': s.get('Size') or 0, 'seats': s.get('Crew') or 1,
            'box': SIZE.get(name, (num(s.get('Length')), num(s.get('Width')), num(s.get('Height')))),
            'scm': num(sp.get('Scm')), 'boost': num(sp.get('BoostForward')) or num(sp.get('Scm')),
            'turn': (num(ang.get('Pitch')) + num(ang.get('Yaw'))) / 2,
            'thrust': num(acc.get('Main')) + num(acc.get('Retro')) + num(acc.get('Maneuver')),
            'shield': num(now.get('shield_hp'), num(sh.get('Hp'))), 'refill': num(sh.get('Regen')), 'refill_wait': min(delays, default=0.0),
            'soak': num(((sh.get('Absorption') or {}).get('Physical') or {}).get('Maximum')),      # share of a bullet a full shield takes
            'soak_resist': num(((sh.get('Resistance') or {}).get('Physical') or {}).get('Maximum')),
            'armor': num(arm.get('Health')), 'stop': {'p': dp, 'e': de},
            'cut': {'p': num((arm.get('DamageMultipliers') or {}).get('Physical'), 1), 'e': num((arm.get('DamageMultipliers') or {}).get('Energy'), 1)},
            'wear': {'p': num((arm.get('ResistanceMultipliers') or {}).get('Physical'), 1), 'e': num((arm.get('ResistanceMultipliers') or {}).get('Energy'), 1)},
            'vital': max(parts, default=0.0), 'vital_sum': sum(parts), 'hull': num(s.get('Health')),
            'assist': max(assist, default=0.0), 'power': power, 'guns': rows,
            'today': (65 * num(now.get('reference_duration_dps')) / (num(now.get('reference_duration_dps')) + 1500)
                      + 25 * num(now.get('shield_hp')) / (num(now.get('shield_hp')) + 10000) + 10 * num(now.get('maneuverability_score'))) if now else None,
        }
    return ships, {k: v for k, v in guns.items() if v}, c.manifest['game_version']


S, G, BUILD = read_snapshot()
FACTS = json.loads((ROOT / 'plans' / 'research-combat-facts-2026-11-20.json').read_text(encoding='utf-8'))


# ---------------------------------------------------------------- one ship
def clamp(x, lo=0.0, hi=1.0): return lo if x < lo else hi if x > hi else x
def radius(t):
    L, W, H = t['box']; return math.sqrt(max(1.0, P['outline'] * (L * W + L * H + W * H) / 2) / math.pi)
def sideways(t):
    files, handling = t['thrust'] / 4, 1.33 * t['turn']
    return files if P['sideways'] == 'files' else handling if P['sideways'] == 'turn' else 70.0
def rate(w):
    r = w['files_rate'] if P['rates'] == 'files' and w['files_rate'] else w['rate']
    return P['ticks'] / math.ceil(P['ticks'] / r - 1e-9) if P['ticks'] and r > 0 else r      # a player's report on Spectrum, July 2026


def duty(w):
    """Share of the time a gun keeps firing. The engine works it out as fire-then-recover at its own rate; a gun given a slower rate fires for longer before it must recover."""
    return 1 / (1 + (1 / w['duty'] - 1) * rate(w) / w['rate']) if w['duty'] > 0 and w['rate'] > 0 else 0.0


def fit(ship, pick=None, friends=0):
    """The guns that fire: the pilot's, plus the turrets of this many friends (hardest-hitting turrets first)."""
    turrets = {}
    for g in ship['guns']:
        if g['who'] != 'pilot': turrets.setdefault(g['who'], []).append(g)
    punch = lambda rows: sum((G[r['stock']]['p'] + G[r['stock']]['e']) * rate(G[r['stock']]) for r in rows if r['stock'])
    manned = set(sorted(turrets, key=lambda k: -punch(turrets[k]))[:friends])
    out = []
    for g in ship['guns']:
        if g['who'] == 'pilot' or g['who'] in manned:
            name = (pick(g) if pick else None) or g['stock']
            if name:
                w = G[name]
                crewed = g['who'] != 'pilot'      # a pilot's own turret follows his aim, so it counts as a swivel mount
                out.append({'id': name, 'w': w, 'arc': g['arc'] if crewed else min(g['arc'], P['pilot_arc']), 'swing': g['swing'], 'turret': crewed,
                            'duty': duty(w) * (ship['power'] if w['ammo'] is None else 1.0)})
    return out


def fits(ship, friends=0):
    """Stock, then one fit per kind of gun: each mount takes the best gun of that kind sold in shops, by damage kept up and by damage a shot."""
    kinds = sorted({G[o]['kind'] for g in ship['guns'] for o in g['fits'] if G[o]['sold'] and G[o]['pellets'] == 1 and G[o]['p'] + G[o]['e'] > 0})
    out = {'stock': fit(ship, None, friends)}
    for k in kinds:
        for by in ('kept up', 'a shot'):
            def pick(g, k=k, by=by):
                rows = [o for o in g['fits'] if G[o]['kind'] == k and G[o]['sold'] and G[o]['pellets'] == 1]
                return max(rows, key=lambda o: (G[o]['p'] + G[o]['e']) * (rate(G[o]) * duty(G[o]) if by == 'kept up' else 1)) if rows else None
            f = fit(ship, pick, friends)
            if f and tuple(g['id'] for g in f) not in {tuple(g['id'] for g in v) for v in out.values()}: out[f'{k}, most damage {by}'] = f
    return {k: v for k, v in out.items() if v}


# ---------------------------------------------------------------- can it hit it?
def lands(a, gun, t, R, dodge, ai=False):
    """Share of this gun's shots that land on t from distance R."""
    w = gun['w']
    if not w['speed'] or R > w['reach']: return 0.0
    flight = R / w['speed']
    moved = 0.5 * sideways(t) * dodge * flight * flight                  # how far t can be from where the shot was aimed
    helped = gun['arc'] >= 10 and (R <= a['assist'] or gun['turret'])    # swivelling guns inside the radar's aim-assist reach
    wobble = 0.0 if helped else P['hand_aim'] * R
    r = radius(t)
    hit = r * r / (r * r + moved * moved + wobble * wobble)
    wide = gun['arc'] >= 90
    if ai:      # small AI ships charge, pass and come round again: forward guns lose the time it takes to turn back
        return hit * (1.0 if wide or t['size'] >= 4 else P['ai_pass'] / (P['ai_pass'] + 180 / max(a['turn'], 1.0)))
    if not P['out_turning'] or dodge <= 0: return hit
    # The other pilot can swing round you no faster than he turns, than his speed allows at this distance,
    # or than his sideways thrust can hold the circle.
    need = min(t['turn'], math.degrees(t['scm'] / R), math.degrees(math.sqrt(sideways(t) * dodge / R)))
    own = max(a['turn'], gun['swing']) if wide else a['turn']
    keep = clamp((own / need - 0.8) / 0.4) if need > 0 else 1.0
    covered = 1.0 if gun['arc'] >= 179 else gun['arc'] / 180 if wide else 0.0   # out-turned, a forward gun gets no shots
    return hit * (covered + (1 - covered) * keep)


# ---------------------------------------------------------------- can it hurt it, and how long does that take?
def kill_time(guns, t, shares):
    """Seconds for these guns, landing these shares of their shots, to destroy t. Infinite when they never do."""
    groups = []
    for g, share in zip(guns, shares):
        w = g['w']; hits = rate(w) * g['duty'] * share
        if hits <= 0: continue
        if w['p'] > 0: groups.append((hits, w['p'], w['pellets'], 'p'))
        if w['e'] > 0: groups.append((hits, w['e'], w['pellets'], 'e'))
    if not groups: return math.inf
    shield, soak, resist = t['shield'], t['soak'], t['soak_resist']
    # A shield starts to refill once nothing has hit it for its delay; with hits arriving at random that is exp(-hits x delay) of the time.
    refill = t['refill'] * math.exp(-sum(g[0] for g in groups) * t['refill_wait']) if shield > 0 and P['shield_refill'] else 0.0
    lasers = sum(h * a for h, a, n, k in groups if k == 'e'); bullets = sum(h * a for h, a, n, k in groups if k == 'p')

    def rates(u, armored):
        """Damage a second to the hull and to the armor while the shield stands at fraction u."""
        hull = armor = 0.0
        for h, a, n, k in groups:
            if k == 'e' and u > 0: continue                      # a laser is absorbed until the shield is down
            through = a * (1 - soak * u) if k == 'p' else a     # a bullet passes in part
            if not armored: hull += h * through; continue
            if (through if P['after_shield'] else a) / n <= t['stop'][k]: continue     # weaker than the armor's threshold: nothing
            hull += h * through * t['cut'][k]; armor += h * through * t['wear'][k]
        return hull, armor

    def run(hp, armor, u, seconds):
        used = 0.0
        while seconds > 1e-12:
            hull_rate, armor_rate = rates(u, armor > 0)
            if hull_rate <= 0 and armor_rate <= 0: return hp, armor, used + (0.0 if math.isinf(seconds) else seconds), False
            to_kill = hp / hull_rate if hull_rate > 0 else math.inf
            to_strip = armor / armor_rate if armor > 0 and armor_rate > 0 else math.inf
            step = min(to_kill, to_strip, seconds)
            hp -= hull_rate * step; used += step; seconds -= step
            if armor > 0: armor -= armor_rate * step
            if step == to_kill: return hp, armor, used, True
            if step == to_strip: armor = 0.0
        return hp, armor, used, False

    hp, armor, clock = t[P['hull']] or t['hull'], t['armor'], 0.0
    if hp <= 0: return math.inf
    if shield > 0:
        for i in range(P['steps']):
            u = 1 - (i + 0.5) / P['steps']
            drain = lasers + bullets * soak * u * (1 - resist * u) - refill
            if drain <= 1e-9:                                    # the shield holds here: only what passes it counts
                hp, armor, used, dead = run(hp, armor, u, math.inf)
                return clock + used if dead else math.inf
            hp, armor, used, dead = run(hp, armor, u, shield / P['steps'] / drain)
            clock += used
            if dead: return clock
    hp, armor, used, dead = run(hp, armor, 0.0, math.inf)
    return clock + used if dead else math.inf


# ---------------------------------------------------------------- one fight between two players
def duel(a, fa, b, fb, detail=False):
    """How far ahead a is: b's time to destroy a over a's time to destroy b, at the distance the faster ship picks."""
    rows = []
    for R in P['distances']:
        if R < max(100.0, 1.5 * max(a['box'][0], b['box'][0])): continue
        ta = kill_time(fa, b, [lands(a, g, b, R, P['dodge']) for g in fa])
        tb = kill_time(fb, a, [lands(b, g, a, R, P['dodge']) for g in fb])
        ta, tb = (math.inf if x > P['patience'] else x for x in (ta, tb))      # nobody sits through a longer fight
        lead = 1.0 if math.isinf(ta) and math.isinf(tb) else 1 / P['cap'] if math.isinf(ta) else P['cap'] if math.isinf(tb) else clamp(tb / ta, 1 / P['cap'], P['cap'])
        rows.append((R, ta, tb, lead))
    if not rows: return (1.0, 0.5, None, None, rows) if detail else 1.0
    best = max(rows, key=lambda r: (r[3], -r[1])); worst = min(rows, key=lambda r: (r[3], r[2]))
    say = clamp(0.5 + 0.5 * (a['boost'] / b['boost'] - 1) / P['speed_lead']) if P['choose_distance'] else 0.5
    lead = math.exp(say * math.log(best[3]) + (1 - say) * math.log(worst[3]))
    return (lead, say, best, worst, rows) if detail else lead


def best_fit(key, field, field_fits, friends=0):
    best = None
    for name, f in fits(S[key], friends).items():
        score = statistics.fmean(math.log(duel(S[key], f, S[o], field_fits[o])) for o in field if o != key)
        if best is None or score > best[0] + 1e-9: best = (score, name, f)
    return best


def players(friends=0, rounds=2):
    """Every ship against the field of fighters. Returns win share, the fit used and the leads against each fighter."""
    field = [k for k, s in S.items() if s['role'] in FIGHTERS and fit(s)]
    ff = {k: fit(S[k]) for k in field}; names = {k: 'stock' for k in field}
    for _ in range(rounds):                     # each fighter answers the field's fits with its own best fit
        new = {k: best_fit(k, field, ff) for k in field}
        ff = {k: v[2] for k, v in new.items()}; names = {k: v[1] for k, v in new.items()}
    mine = dict(ff) if not friends else {}
    for k, s in S.items():
        if k not in mine and fit(s, None, friends):
            b = best_fit(k, field, ff, friends); mine[k] = b[2]; names[k] = b[1]
    leads = {a: {b: duel(S[a], mine[a], S[b], ff[b]) for b in field if b != a} for a in mine}
    if friends:                                  # with friends aboard, the field still flies alone
        solo = won({a: {b: duel(S[a], ff[a], S[b], ff[b]) for b in field if b != a} for a in field}, field)
        return {a: sum(max(solo[b], 0.05) * ((m > 1) - 0.001 * (m < 1)) for b, m in row.items()) / sum(max(solo[b], 0.05) for b in row) for a, row in leads.items()}, names, leads, field
    return won(leads, field), names, leads, field


def won(leads, field, rounds=3):
    """Share of duels won, counting a win over a strong fighter for more: a ship is good if it beats good ships."""
    weight = {b: 1.0 for b in field}; share = {}
    for _ in range(rounds):
        share = {a: sum(weight[b] * ((m > 1) - 0.001 * (m < 1)) for b, m in row.items()) / sum(weight[b] for b in row) for a, row in leads.items()}
        if all(b in share for b in field): weight = {b: max(share[b], 0.05) for b in field}
    return share


# ---------------------------------------------------------------- AI contracts, from the game's own bounty ladder
# Contract text in the files (Star Citizen Wiki, datamined 4.10.0): VLRT "Single Seater Craft, Minimal Support";
# LRT "Single Seater Craft, Average Support"; MRT "Small Multicrew Craft, Average Support"; HRT "Large Multicrew
# Craft, Average Support"; VHRT "Large Multicrew Craft, Heavy Support"; ERT "Sub-Capital Class Vessel, Heavy Support".
def middle(keys):
    rows = sorted(keys, key=lambda k: (S[k]['shield'] + S[k]['vital'], k)); return rows[len(rows) // 2]


def yardsticks():
    single = [k for k, s in S.items() if s['role'] in FIGHTERS and s['seats'] == 1 and fit(s)]
    combat = lambda size: [k for k, s in S.items() if s['size'] == size and s['career'] in ('Combat', 'Gunship')]
    return {'light': middle([k for k in single if S[k]['role'] == 'Light Fighter']), 'medium': middle([k for k in single if S[k]['role'] == 'Medium Fighter']),
            'heavy': middle([k for k in single if S[k]['role'] == 'Heavy Fighter']), 'large': middle(combat(4)), 'subcapital': middle(combat(5))}


def contracts(which):
    y = yardsticks(); e = P['escorts']
    if which == 'small': return [(y['light'], y['light'], 1), (y['medium'], y['light'], e['average'])]        # VLRT, LRT
    return [(y['large'], y['medium'], e['average']), (y['large'], y['medium'], e['heavy']), (y['subcapital'], y['medium'], e['heavy'])]   # HRT, VHRT, ERT


def contract_time(a, f, target, escort, n):
    """Seconds for a to finish a bounty on one AI target with n AI escorts, stretched when a would be destroyed first."""
    T, E = S[target], S[escort]; tf, ef = fit(T, None, 99), fit(E, None, 99)        # AI crews sit in every turret
    best = math.inf
    for R in P['ai_distances']:
        fire_t = [P['ai_aim'] * lands(T, g, a, R, P['dodge_ai_fire']) for g in tf]
        fire_e = [P['ai_aim'] * lands(E, g, a, R, P['dodge_ai_fire']) for g in ef]
        on_t = [lands(a, g, T, R, 0.0, ai=True) for g in f]; on_e = [lands(a, g, E, R, 0.0, ai=True) for g in f]

        def plan(left):
            kt = kill_time(f, T, [x * s for x, s in zip(on_t, left)]); ke = kill_time(f, E, [x * s for x, s in zip(on_e, left)])
            out = []
            if not math.isinf(kt):               # target first: the contract ends when it dies, and every escort fires throughout
                total = kt + P['line_up']; die = kill_time(tf + ef, a, fire_t + [x * n for x in fire_e])
                out.append((total * max(1.0, total / die), kt))
                if n and not math.isinf(ke):     # or escorts first, then the target
                    total = n * (ke + P['line_up']) + kt + P['line_up']
                    alive = n * (n + 1) / 2 * (ke + P['line_up']) / total
                    die = kill_time(tf + ef, a, fire_t + [x * alive for x in fire_e])
                    out.append((total * max(1.0, total / die), n * ke + kt))
            return min(out) if out else (math.inf, math.inf)

        full = [1.0] * len(f); took, firing = plan(full)
        for _ in range(2):                       # a gun that runs dry counts for the share of the fight its ammunition lasts
            if math.isinf(firing): break
            left = [1.0 if g['w']['ammo'] is None else min(1.0, g['w']['ammo'] / max(1e-9, rate(g['w']) * g['duty'] * firing)) for g in f]
            if min(left) >= 0.999: break
            took, firing = plan(left)
        best = min(best, took)
    return best


def ai(which, friends=0):
    """Every ship against the contracts of one kind. Returns seconds (lower is better) and the fit used."""
    out, names = {}, {}
    for k, s in S.items():
        best = None
        for name, f in fits(s, friends).items():
            times = [min(contract_time(s, f, *c), P['no_finish']) for c in contracts(which)]
            t = math.exp(statistics.fmean(math.log(max(x, 1.0)) for x in times))
            if best is None or t < best[0] - 1e-9: best = (t, name)
        if best: out[k], names[k] = best
    return out, names


# ---------------------------------------------------------------- the exam: players' verdicts
BAND = {'good': 2, 'fair': 1, 'poor': 0}


def verdicts(field, firsthand=False):
    """good / fair / poor by ship. firsthand drops verdicts that rest only on one site's tier list (S60) or the files (S50)."""
    out = {}
    for k, row in FACTS['ships'].items():
        v = row.get(field)
        if isinstance(v, dict) and v.get('verdict') in BAND and not (firsthand and set(v.get('sources', [])) <= {'S60', 'S50'}): out[k] = v['verdict']
    return out


def agreement(score, verd):
    """score: higher is better. When players rate one ship above another, how often does the score agree?"""
    keys = [k for k in verd if k in score]
    pairs = [(a, b) if BAND[verd[a]] > BAND[verd[b]] else (b, a) for a, b in itertools.combinations(keys, 2) if verd[a] != verd[b]]
    right = sum(score[hi] > score[lo] for hi, lo in pairs)
    gp = [(a, b) for a, b in pairs if verd[a] == 'good' and verd[b] == 'poor']
    return {'ships': len(keys), 'pairs': len(pairs), 'agree': right / len(pairs) if pairs else None,
            'good_over_poor': sum(score[a] > score[b] for a, b in gp) / len(gp) if gp else None}


def line(label, score, verd, only=None):
    a = agreement({k: v for k, v in score.items() if only is None or k in only}, verd); pct = lambda x: ' n/a' if x is None else f'{100 * x:3.0f}%'
    return f"  {label:28s} agrees on {pct(a['agree'])} of {a['pairs']:3d} pairs; good above poor {pct(a['good_over_poor'])}  ({a['ships']} ships rated by players)"


def fighting_list(key, score):
    """Ships a player would be shown for this fight: a fighting role in the game, or players rate it good or fair for it."""
    v = verdicts(key); roles = set(ACTIVITIES['combat']['roles'])
    return [k for k in score if S[k]['role'] in roles or v.get(k) in ('good', 'fair')]


def bands(key, score, best_high):
    rows = sorted(fighting_list(key, score), key=lambda k: -score[k] if best_high else score[k]); n = len(rows)
    return rows, {k: 'good' if i < n / 3 else 'fair' if i < 2 * n / 3 else 'poor' for i, k in enumerate(rows)}


def why(k, share, names, leads, field):
    """The four questions for one ship against the field of fighters."""
    a = S[k]; fa = fits(a)[names[k]]; ff = {b: fits(S[b])[names[b]] for b in field if b != k}
    main = lambda f: max(f, key=lambda g: (g['w']['p'] + g['w']['e']) * rate(g['w']))
    def out_turned(b):
        t = S[b]; need = min(t['turn'], math.degrees(t['scm'] / 200), math.degrees(math.sqrt(sideways(t) / 200)))
        return a['turn'] < need
    n = len(ff)
    return {'faster than': sum(a['boost'] > S[b]['boost'] for b in ff) / n, 'out-turned up close by': sum(out_turned(b) for b in ff) / n,
            'can hurt': sum(not math.isinf(kill_time(fa, S[b], [1.0] * len(fa))) for b in ff) / n,
            'its shots land at 500 m': statistics.fmean(lands(a, main(fa), S[b], 500, P['dodge']) for b in ff),
            'theirs land on it': statistics.fmean(lands(S[b], main(f), a, 500, P['dodge']) for b, f in ff.items()),
            'out-guns on paper': sum(kill_time(f, a, [1.0] * len(f)) > kill_time(fa, S[b], [1.0] * len(fa)) for b, f in ff.items()) / n,
            'wins': sum(m > 1 for m in leads[k].values()) / n, 'loses': sum(m < 1 for m in leads[k].values()) / n}


def report():
    t0 = time.time()
    share, pfit, leads, field = players()
    small, sfit = ai('small'); big, bfit = ai('big')
    big1, _ = ai('big', 1); big2, _ = ai('big', 2); share1, _, _, _ = players(1)
    today = {k: s['today'] for k, s in S.items() if s['today'] is not None}
    place = lambda score, hi=True: {k: i + 1 for i, k in enumerate(sorted(score, key=lambda k: -score[k] if hi else score[k]))}
    print(f'Fight measure trial on {BUILD}: {len(S)} ships, {len(field)} fighters in the field, {time.time() - t0:.0f} s')
    y = yardsticks(); print('AI yardsticks picked by rule:', ', '.join(f"{k} {S[v]['name']}" for k, v in y.items()))
    fights = (('OTHER PLAYERS', 'dogfight', share, True, pfit, 'share of duels won'), ('SMALL AI SHIPS', 'small_ai_targets', {k: -v for k, v in small.items()}, True, sfit, 'seconds to finish'),
              ('BIG AI SHIPS', 'large_ai_targets', {k: -v for k, v in big.items()}, True, bfit, 'seconds to finish'))
    print('\nAGREEMENT WITH PLAYERS: when players rate one ship above another, how often the order agrees')
    for title, key, score, hi, names, unit in fights:
        both = set(score) & set(today)
        print(title)
        for label, sc in (('this measure', score), ("today's fighting score", today)):
            print(line(label + ', every verdict', sc, verdicts(key), both)); print(line(label + ', firsthand', sc, verdicts(key, True), both))
    fs = set(field) & set(today)
    print('OTHER PLAYERS, fighters only'); print(line('this measure, firsthand', share, verdicts('dogfight', True), fs)); print(line("today's score, firsthand", today, verdicts('dogfight', True), fs))
    print('\nBANDS: thirds of the ships a player would be shown, against players\' good / fair / poor')
    for title, key, score, hi, names, unit in fights:
        rows, band = bands(key, score, hi); v = verdicts(key); rated = [k for k in rows if k in v]
        same = sum(band[k] == v[k] for k in rated); apart = [S[k]['name'] for k in rated if abs(BAND[band[k]] - BAND[v[k]]) == 2]
        print(f"  {title:15s} {len(rows)} ships; same band {same} of {len(rated)}; two bands apart {len(apart)} {apart if apart else ''}")
    rp, rs, rb, rb1, rb2 = place(share), place(small, False), place(big, False), place(big1, False), place(big2, False)
    print(f'\nTHE FIVE SHIPS THAT MUST COME OUT RIGHT: place of {len(rp)} against players, {len(rs)} small AI, {len(rb)} big AI, {len(rb1)} with one friend aboard')
    for k in ('CRUS_Starfighter_Ion', 'ORIG_m80', 'AEGS_Gladius', 'DRAK_Corsair', 'RSI_Perseus'):
        g = lambda d: f"{d[k]:3d}" if k in d else '  -'
        print(f"  {S[k]['name'][:32]:32s} players {g(rp)}   small AI {g(rs)}   big AI {g(rb)}   big AI with one friend {g(rb1)}, with two {g(rb2)}")
    print('\nWHY: the four questions, against the field of fighters')
    for k in ('CRUS_Starfighter_Ion', 'ORIG_m80', 'AEGS_Gladius', 'DRAK_Corsair'):
        print(f"  {S[k]['name'][:30]:30s} " + '; '.join(f"{n} {100 * v:.0f}%" for n, v in why(k, share, pfit, leads, field).items()))
    for title, key, score, hi, names, unit in fights:
        rows, band = bands(key, score, hi); v = verdicts(key)
        print(f'\n{title}: {unit}. Top 15 and bottom 5 of the {len(rows)} ships a player would be shown (players\' verdict in brackets)')
        for i, k in list(enumerate(rows, 1))[:15] + list(enumerate(rows, 1))[-5:]:
            tally = f"  won {sum(m > 1 for m in leads[k].values()):2d}, lost {sum(m < 1 for m in leads[k].values()):2d} of {len(leads[k])}" if key == 'dogfight' else ''
            print(f"  {i:3d}  {abs(score[k]):8.2f}  {S[k]['name'][:34]:34s} [{v.get(k, '-'):4s}] {names[k]}{tally}")
        for k in ('CRUS_Starfighter_Ion', 'ORIG_m80', 'AEGS_Gladius', 'DRAK_Corsair', 'ANVL_Hornet_F7A_Mk2'):
            if k in rows: print(f"       {S[k]['name']}: place {rows.index(k) + 1} of {len(rows)}, band {band[k]}, players say {v.get(k, '-')}")
    crew = [k for k in ('RSI_Perseus', 'AEGS_Hammerhead_GS', 'RSI_Polaris', 'AEGS_Redeemer', 'ANVL_Paladin', 'RSI_Scorpius', 'ANVL_Hurricane', 'MISC_Starlancer_TAC', 'DRAK_Corsair', 'RSI_Constellation_Andromeda_GS', 'AEGS_Vanguard')]
    print('\nWITH FRIENDS IN THE TURRETS: seconds to finish big AI contracts alone, with one friend, with two; share of duels won against players alone and with one friend')
    for k in crew:
        t = lambda d: f"{d[k]:6.0f}" if k in d else '     -'; w = lambda d: f"{100 * d[k]:3.0f}%" if k in d else '   -'
        print(f"  {S[k]['name'][:32]:32s} {t(big)} {t(big1)} {t(big2)}    {w(share)} {w(share1)}")
    print('\nASIDES THE BRIEF QUOTES')
    ion = 'CRUS_Starfighter_Ion'; flown = {k: fits(S[k])[pfit[k]] for k in share}
    res = {b: duel(S[ion], flown[ion], S[b], flown[b]) for b in flown if b != ion}
    beaten = sorted((b for b, m in res.items() if m > 1), key=lambda b: S[b]['name'])
    print(f"  The Ion against every ship a pilot can fight alone: won {len(beaten)}, lost {sum(m < 1 for m in res.values())}, no result {sum(m == 1 for m in res.values())} of {len(res)}. "
          f"The fastest ship it beats boosts to {max(S[b]['boost'] for b in beaten):.0f} m/s; the Ion to {S[ion]['boost']:.0f}.")
    print('    it beats: ' + ', '.join(S[b]['name'] for b in beaten))
    roles = set(ACTIVITIES['combat']['roles']); cs = contracts('big'); done = lambda s, f: sum(contract_time(s, f, *c) < P['no_finish'] for c in cs)
    fighting = [k for k in share if S[k]['role'] in roles]; stuck = [k for k in fighting if done(S[k], fit(S[k])) == 0]
    print(f"  Big AI contracts on stock guns: {len(stuck)} of {len(fighting)} fighting ships finish none of the three; "
          f"{sum(any(done(S[k], f) for f in fits(S[k]).values()) for k in stuck)} of those finish at least one on guns from shops.")
    weight = {b: 1.0 for b in field}
    for _ in range(3):                           # the same duels scored as the ratio of the two kill times, as the first plan had it
        ratio = {a: sum(weight[b] * m / (1 + m) for b, m in row.items()) / sum(weight[b] for b in row) for a, row in leads.items()}
        weight = {b: max(ratio[b], 0.05) for b in field}
    print('  Duels scored as a ratio of the two kill times instead of wins:')
    print('  ' + line('ratio, firsthand', ratio, verdicts('dogfight', True), set(share) & set(today)))
    print(f"    places of {len(ratio)}: Corsair {place(ratio)['DRAK_Corsair']} (by wins {rp['DRAK_Corsair']}), Ion {place(ratio)[ion]} (by wins {rp[ion]}), M80 {place(ratio)['ORIG_m80']} (by wins {rp['ORIG_m80']})")
    gl = S['AEGS_Gladius']; gun = flown[ion][0]; hit = lands(S[ion], gun, gl, 800, P['dodge'])
    print(f"  The Ion's gun on a dodging Gladius at 800 m lands {100 * hit:.0f} shots in 100: one hit every {1 / (rate(gun['w']) * hit):.0f} s at best, "
          f"and the Gladius's shield starts to refill after {gl['refill_wait']:.1f} s.")

    def seconds(k, change):
        saved = json.loads(json.dumps(P)); P.update(change); rows = []
        for f in fits(S[k]).values():
            times = [min(contract_time(S[k], f, *c), P['no_finish']) for c in contracts('big')]
            rows.append((math.exp(statistics.fmean(math.log(max(x, 1.0)) for x in times)), [round(x) for x in times]))
        P.clear(); P.update(saved)
        return min(rows)[1]
    print('  Seconds move with rules the files do not settle. The three big contracts on the best fit (3600 = cannot finish):')
    for label, change in (('as written', {}), ('every hull part counts', {'hull': 'hull'}), ('AI aims as well as a player', {'ai_aim': 1.0}), ('threshold tested before the shield', {'after_shield': False})):
        print(f"    {label:36s} Corsair {seconds('DRAK_Corsair', change)}   Ares Inferno {seconds('CRUS_Starfighter_Inferno', change)}")
    return share, small, big


SWEEP = [('as written', {}), ('dodge half as hard', {'dodge': .5}), ('dodge half again harder', {'dodge': 1.5}), ('speed lead 5%', {'speed_lead': .05}), ('speed lead 20%', {'speed_lead': .2}),
         ('patience 5 minutes', {'patience': 300.0}), ('patience 20 minutes', {'patience': 1200.0}),
         ('threshold before the shield', {'after_shield': False}), ('hull: all vital parts', {'hull': 'vital_sum'}), ('hull: every part', {'hull': 'hull'}),
         ('no hand-aim error', {'hand_aim': 0.0}), ('hand-aim error doubled', {'hand_aim': .01}), ('outline 35%', {'outline': .35}), ('outline 70%', {'outline': .7}),
         ('sideways from turning', {'sideways': 'turn'}), ('sideways the same for all', {'sideways': 'same'}), ("engine's firing rates", {'rates': 'engine'}), ('firing rates rounded down to 30 server ticks', {'ticks': 30.0}),
         ('AI aim 25%', {'ai_aim': .25}), ('AI aim 100%', {'ai_aim': 1.0}), ('AI pass 5 s', {'ai_pass': 5.0}), ('AI pass 20 s', {'ai_pass': 20.0}), ('line-up 0 s', {'line_up': 0.0}), ('line-up 20 s', {'line_up': 20.0}),
         ('escorts 1 and 2', {'escorts': {'average': 1, 'heavy': 2}}), ('escorts 3 and 6', {'escorts': {'average': 3, 'heavy': 6}}),
         ('pilot aims 15 degrees off the nose', {'pilot_arc': 15.0}), ('pilot aims 60 degrees off the nose', {'pilot_arc': 60.0}),
         ('WITHOUT choice of distance', {'choose_distance': False}), ('WITHOUT out-turning', {'out_turning': False}), ('WITHOUT dodging', {'dodge': 0.0}), ('WITHOUT shield refill', {'shield_refill': False})]


def sweep(first=0, last=None):
    print('\nEVERY ASSUMPTION CHANGED IN TURN: pairs agreed with firsthand verdicts (players, fighters only | small AI | big AI) and places of the Ion and M80')
    for label, change in SWEEP[first:last]:
        saved = json.loads(json.dumps(P)); P.update(change)
        share, _, _, field = players(); small, _ = ai('small'); big, _ = ai('big')
        fs = {k: v for k, v in share.items() if k in field}
        a = agreement(fs, verdicts('dogfight', True)); b = agreement({k: -v for k, v in small.items()}, verdicts('small_ai_targets')); c = agreement({k: -v for k, v in big.items()}, verdicts('large_ai_targets'))
        place = lambda score, k, hi=True: sorted(score, key=lambda x: -score[x] if hi else score[x]).index(k) + 1
        print(f"  {label:44s} {100 * a['agree']:3.0f}% | {100 * b['agree']:3.0f}% | {100 * c['agree']:3.0f}%   Ion {place(fs, 'CRUS_Starfighter_Ion'):2d} of {len(fs)} against players, {place(big, 'CRUS_Starfighter_Ion', False):3d} against big AI; M80 {place(fs, 'ORIG_m80'):2d} and {place(big, 'ORIG_m80', False):2d}", flush=True)
        P.clear(); P.update(saved)


if __name__ == '__main__':
    if '--sweep' in sys.argv:
        i = sys.argv.index('--sweep'); nums = [int(x) for x in sys.argv[i + 1:i + 3] if x.isdigit()]
        if not nums: report()
        sweep(*nums)
    else:
        report()
