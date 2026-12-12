"""How a ship does in a fight: against other players, small AI ships and big AI ships.

Four questions for every pair of ships: can it hurt the other, can it hit it, who picks the
distance and who lasts longer. A duel between players is won, lost or has no result. An AI
fight is a whole bounty from the game's own ladder: the target and its escorts. The rules are
those of verification/combat_measure_trial.py; plans/combat-measure-design-2026-11-20.md
explains them. Precompute works this out when the ready-made builds are prepared and keeps it.
"""
import math
import statistics

from .catalogue import kind
from .engine import MODEL_VERSION, ModelError, ShipModel, weapon_stats
from .equipment import offers_for
from .gun_ownership import review_key
from .ship_facts import (
    FIGHTS,
    gun_controls,
    gun_ports,
    load_facts,
    recorded,
    seat_assignment,
)
from .validation import combat_hold
from .workbench import ACTIVITIES

SCHEMA = 5
# Every number that is not read from the game files, with its reason.
P = {
    'outline': 0.5,          # share of its box a ship's outline fills
    'dodge': 1.0,            # share of its sideways thrust a player spends dodging another player
    'dodge_ai_fire': 0.5,    # ... and dodging AI fire
    'pilot_arc': 30.0,       # widest angle off the nose, in degrees, at which a pilot can aim his own guns
    'hand_aim': 0.005,       # radians of aiming error for a gun with no swivel, or past the radar's aim-assist reach
    'patience': 600.0,       # a duel that would take longer than this many seconds has no result
    'speed_lead': 0.10,      # a difference this large relative to the slower boost speed gives full choice of distance
    'distances': [100, 200, 350, 500, 700, 1000, 1400, 2000, 3000],   # metres a duel can be fought at
    'ai_distances': [350, 500, 700, 1000, 1400],                       # metres an AI fight can be fought at
    'ai_pass': 10.0,         # seconds a small AI ship stays in front before it has passed you
    'ai_aim': 0.5,           # an AI pilot lands this share of what a player would
    'line_up': 10.0,         # seconds to find and line up on each AI ship
    'escorts': {'average': 2, 'heavy': 4},   # escorts with the bounty ladder's average and heavy support
    'no_finish': 3600.0,     # seconds counted when a ship cannot finish a contract
    'after_shield': True,    # the armor threshold is tested on what is left of a shot after the shield's share, as Erkul does
    'steps': 24,             # slices of the shield worked through in turn
    'cap': 50.0,             # furthest ahead one ship can count in a duel
}
# The field a ship duels against: the fighters players meet.
FIGHTERS = {'Light Fighter', 'Medium Fighter', 'Heavy Fighter', 'Stealth Fighter', 'Interceptor', 'Interdiction',
            'Starter / Light Fighter', 'Heavy Fighter / Bomber'}
BAND = {'good': 2, 'fair': 1, 'poor': 0}
MAKERS = ('Consolidated Outland', 'Aegis', 'Anvil', 'Aopoa', 'Argo', 'Banu', 'C.O.', 'Crusader', 'Drake', 'Esperia', 'Gatac',
          'Greycat', "Grey's", 'Kruger', 'Mirai', 'MISC', 'Origin', 'RSI', 'Tumbril')


def num(v, d=0.0):
    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else d


def clamp(x, lo=0.0, hi=1.0):
    return lo if x < lo else hi if x > hi else x


def inputs(catalogue, equipment):
    """What the measure depends on; it is worked out again only when one of these changes."""
    sold = sorted(k for k, item in catalogue.items.items() if kind(item) == 'WeaponGun' and offers_for(item, equipment))
    key = review_key(catalogue)
    return [SCHEMA, catalogue.manifest['revision'], MODEL_VERSION, catalogue.reviewed_ships, sold, load_facts(), P,
            sorted(FIGHTERS), ACTIVITIES['combat']['roles'], *([key] if key else [])]


# ---------------------------------------------------------------- reading the snapshot
def read(catalogue, equipment, facts, folder, *, ships_to_read=None):
    """The ships a player can own and their guns, with the hand-kept corrections."""
    guns, ships = {}, {}

    def gun(name):
        if name not in guns:
            guns[name] = None
            item = catalogue.items.get(name)
            if not item:
                return None
            try:
                st = weapon_stats(item)
            except (ModelError, KeyError, IndexError, TypeError, ValueError):
                return None
            d = st['damage_by_type']
            guns[name] = {'name': st['name'], 'kind': (item.get('DescriptionData') or {}).get('Item Type', ''),
                          'p': d['Physical'], 'e': d['Energy'] + d['Thermal'], 'pellets': st['pellets_per_shot'] or 1,
                          'rate': st['rounds_per_minute'] / 60,
                          'duty': st['sustained_dps'] / st['burst_dps'] if st['burst_dps'] else 0.0,
                          'speed': num(st['projectile_speed_m_s']), 'reach': num(st['range_m']), 'ammo': st['ammunition_shots'],
                          'sold': bool(offers_for(item, equipment))}
        return guns[name]

    def mount_item(port):
        name = port.get('ClassName')
        if name in catalogue.items:
            return catalogue.items[name]
        # Manned turret bases may only have movement data in the snapshot's raw export.
        mount = catalogue.turret_mounts.get(name)
        if mount and mount['UUID'] == port.get('UUID'):
            return mount
        return {}

    def swing(item):
        """Half-angle a mount covers (degrees) and how fast it swings (degrees a second)."""
        yaw = pitch = None
        speed = []
        for move in (item.get('Turret') or {}).get('MovementList', []):
            for axis in ('YawAxis', 'PitchAxis'):
                a = move.get(axis)
                if not a:
                    continue
                lim = (a.get('AngleLimits') or [{}])[0]
                lo, hi = lim.get('LowestAngle'), lim.get('HighestAngle')
                half = 180.0 if lo is None or hi is None else min(180.0, (hi - lo) / 2)
                speed.append(num(a.get('Speed')))
                if axis == 'YawAxis':
                    yaw = half if yaw is None else max(yaw, half)
                else:
                    pitch = half if pitch is None else max(pitch, half)
        if yaw is None and pitch is None:
            return None
        yaw = 180.0 if yaw is None else yaw
        pitch = 90.0 if pitch is None else min(pitch, 90.0)
        return (180.0 if yaw >= 180 and pitch >= 90 else round(math.sqrt(yaw * pitch * (2 if yaw >= 180 else 1)), 1),
                min(speed) if speed else 0.0)

    for name, s in (catalogue.ships if ships_to_read is None else ships_to_read).items():
        status = catalogue.reviewed_ships.get(name, {}).get('status')
        if not s.get('IsSpaceship') or status not in ('player', 'variant') or combat_hold(catalogue, name):
            continue
        try:
            model = ShipModel(catalogue, s)
        except (ModelError, KeyError, ValueError, TypeError):
            continue
        kept = recorded(catalogue, name, facts)
        controls = gun_controls(catalogue, name, kept)
        rows = []
        for here, who in gun_ports(catalogue, s, kept):
            p = here[-1]
            if not p.get('ClassName'):
                continue
            if who in ('remote', 'crew'):
                who = 'crew:' + here[0]['PortId']     # a friend mans one turret
            mount = None
            for x in (here[:-1] if who.startswith('crew') else reversed(here[:-1])):   # a gunner swings the turret; a pilot gun has its own mount
                mount = swing(mount_item(x))
                if mount:
                    break
            if who.startswith('crew') and not mount:
                mount = (180.0, 95.0)
            fits = [o for o in catalogue.options(s, p, p.get('Editable', False)) if gun(o) and (o == p['ClassName'] or guns[o]['sold'])]
            if fits and who != 'auto':
                rows.append({'port': p['PortId'], 'who': who, 'arc': mount[0] if mount else 0.0, 'swing': mount[1] if mount else 0.0,
                             'stock': p['ClassName'] if gun(p['ClassName']) else None, 'fits': fits})
                if assignment := seat_assignment(controls, here):
                    rows[-1]['seat'], rows[-1]['station'] = assignment
                for part in here[:-1]:
                    if part.get('HardpointName') in controls.get('shared_turrets', []):
                        gunner_mount = swing(mount_item(part))
                        if gunner_mount:
                            rows[-1].update(station=part['PortId'], gunner_mount=gunner_mount)
                        break
        try:
            m = model.evaluate(profile='damage', duration=120, full_flight_power=True)
            now, power = m['metrics'], min((w['power_ratio'] for w in m['weapons']), default=1.0)
        except (ModelError, KeyError, ValueError, TypeError):
            now, power = {}, 1.0
        fc = s.get('FlightCharacteristics') or {}
        sp, ang, acc = fc.get('Speeds', {}), fc.get('AngularRates', {}), (fc.get('Acceleration') or {}).get('Raw', {})
        arm, sh = s.get('Armor') or {}, s.get('ShieldsTotal') or {}
        delays = [num(catalogue.items[p['ClassName']]['Shield'].get('DamagedDelay')) for p, _ in model.ports.values()
                  if kind(p) == 'Shield' and p.get('ClassName') in catalogue.items]
        assist = [num(((catalogue.items[p['ClassName']].get('Radar') or {}).get('AimAssist') or {}).get('DistanceMaxAssignment'))
                  for p, _ in model.ports.values() if kind(p) == 'Radar' and p.get('ClassName') in catalogue.items]
        parts = [num(d.get('HP')) for d in s.get('DamageBeforeDestruction') or []]
        size, stop = kept.get('size_m'), kept.get('armor_threshold')
        deflection = arm.get('Deflection') or {}
        ships[name] = {
            'key': name, 'name': s['Name'], 'role': s.get('Role'), 'career': s.get('Career'), 'size': s.get('Size') or 0,
            'seats': s.get('Crew') or 1, 'player': status == 'player',
            'box': (size['length'], size['width'], size['height']) if size else (num(s.get('Length')), num(s.get('Width')), num(s.get('Height'))),
            'scm': num(sp.get('Scm')), 'boost': num(sp.get('BoostForward')) or num(sp.get('Scm')),
            'turn': (num(ang.get('Pitch')) + num(ang.get('Yaw'))) / 2,
            'thrust': num(acc.get('Main')) + num(acc.get('Retro')) + num(acc.get('Maneuver')),
            'shield': num(now.get('shield_hp'), num(sh.get('Hp'))), 'refill': num(sh.get('Regen')), 'refill_wait': min(delays, default=0.0),
            'soak': num(((sh.get('Absorption') or {}).get('Physical') or {}).get('Maximum')),      # share of a bullet a full shield takes
            'soak_resist': num(((sh.get('Resistance') or {}).get('Physical') or {}).get('Maximum')),
            'armor': num(arm.get('Health')),
            'stop': {'p': stop['ballistic'], 'e': stop['laser']} if stop else {'p': num(deflection.get('Physical')), 'e': num(deflection.get('Energy'))},
            'cut': {'p': num((arm.get('DamageMultipliers') or {}).get('Physical'), 1), 'e': num((arm.get('DamageMultipliers') or {}).get('Energy'), 1)},
            'wear': {'p': num((arm.get('ResistanceMultipliers') or {}).get('Physical'), 1), 'e': num((arm.get('ResistanceMultipliers') or {}).get('Energy'), 1)},
            'vital': max(parts, default=0.0), 'hull': num(s.get('Health')),
            'assist': max(assist, default=0.0), 'power': power, 'guns': rows,
        }
    return ships, {k: v for k, v in guns.items() if v}


# ---------------------------------------------------------------- can it hit it?
def radius(t):
    L, W, H = t['box']
    return math.sqrt(max(1.0, P['outline'] * (L * W + L * H + W * H) / 2) / math.pi)


def sideways(t):
    """Sideways push from the thruster totals in the files; rough, but it orders ships about right."""
    return t['thrust'] / 4


def lands(a, gun, t, R, dodge, ai=False):
    """Share of this gun's shots that land on t from distance R."""
    w = gun['w']
    if not w['speed'] or R > w['reach']:
        return 0.0
    flight = R / w['speed']
    moved = 0.5 * sideways(t) * dodge * flight * flight                  # how far t can be from where the shot was aimed
    helped = gun['arc'] >= 10 and (R <= a['assist'] or gun['turret'])    # swivelling guns inside the radar's aim-assist reach
    wobble = 0.0 if helped else P['hand_aim'] * R
    r = radius(t)
    hit = r * r / (r * r + moved * moved + wobble * wobble)
    wide = gun['arc'] >= 90
    if ai:      # small AI ships charge, pass and come round again: forward guns lose the time it takes to turn back
        return hit * (1.0 if wide or t['size'] >= 4 else P['ai_pass'] / (P['ai_pass'] + 180 / max(a['turn'], 1.0)))
    if dodge <= 0:
        return hit
    # The other pilot can swing round you no faster than he turns, than his speed allows at this distance,
    # or than his sideways thrust can hold the circle.
    need = min(t['turn'], math.degrees(t['scm'] / R), math.degrees(math.sqrt(sideways(t) * dodge / R)))
    own = max(a['turn'], gun['swing']) if wide else a['turn']
    keep = clamp((own / need - 0.8) / 0.4) if need > 0 else 1.0
    covered = 1.0 if gun['arc'] >= 179 else gun['arc'] / 180 if wide else 0.0   # out-turned, a forward gun gets no shots
    return hit * (covered + (1 - covered) * keep)


# ---------------------------------------------------------------- can it hurt it, and how long does that take?
def projectile_groups(w, hits):
    return [(hits, w[k], w['pellets'], k) for k in ('p', 'e') if hits > 0 and w[k] > 0]


def kill_time(guns, t, shares, *, fired_for=0.0):
    """Return time to destroy t, spending ammunition across earlier firing windows too."""
    groups, expiring = [], {}
    for g, share in zip(guns, shares):
        w = g['w']
        rounds_per_second = w['rate'] * g['duty']
        hits = rounds_per_second * share
        if hits <= 0:
            continue
        start = len(groups)
        if w['ammo'] is not None:
            # Misses spend rounds at the same cadence as hits.
            remaining = w['ammo'] / rounds_per_second - fired_for
            if remaining <= 0:
                continue
        groups.extend(projectile_groups(w, hits))
        if w['ammo'] is not None:
            expiring.setdefault(remaining, []).extend(groups[start:])
    def windows():
        for until, spent in [*sorted(expiring.items()), (math.inf, ())]:
            if not groups:
                break
            yield until, groups
            for group in spent:
                groups.remove(group)

    return damage_time(t, windows())


def damage_time(t, windows, *, armor_gate=None):
    """Carry shield, armor and vital HP across successive windows of incoming fire."""
    shield, soak, resist = t['shield'], t['soak'], t['soak_resist']

    def rates(u, armored):
        """Damage a second to the hull and to the armor while the shield stands at fraction u."""
        hull = armor = 0.0
        for h, a, n, k in groups:
            if k == 'e' and u > 0:
                continue                                         # a laser is absorbed until the shield is down
            through = a * (1 - soak * u) if k == 'p' else a     # a bullet passes in part
            if not armored:
                hull += h * through
                continue
            impact, threshold = (through if P['after_shield'] else a) / n, t['stop'][k]
            if not (armor_gate(impact, threshold, k) if armor_gate else impact > threshold):
                continue
            hull += h * through * t['cut'][k]
            armor += h * through * t['wear'][k]
        return hull, armor

    def run(hp, armor, u, seconds):
        used = 0.0
        while seconds > 1e-12:
            hull_rate, armor_rate = rates(u, armor > 0)
            if hull_rate <= 0 and armor_rate <= 0:
                return hp, armor, used + (0.0 if math.isinf(seconds) else seconds), False
            to_kill = hp / hull_rate if hull_rate > 0 else math.inf
            to_strip = armor / armor_rate if armor > 0 and armor_rate > 0 else math.inf
            step = min(to_kill, to_strip, seconds)
            hp -= hull_rate * step
            used += step
            seconds -= step
            if armor > 0:
                armor -= armor_rate * step
            if step == to_kill:
                return hp, armor, used, True
            if step == to_strip:
                armor = 0.0
        return hp, armor, used, False

    # The ship is destroyed when its largest vital part goes, not when every part does.
    hp, armor, clock = t['vital'] or t['hull'], t['armor'], 0.0
    if hp <= 0:
        return math.inf
    steps = P['steps']
    band = 0 if shield > 0 else steps
    layer = shield / steps
    last_hit = 0.0
    for until, groups in windows:
        if not groups:
            if shield and t['refill'] > 0:
                down = band == steps
                delay = t.get('downed_wait', t['refill_wait']) if down else t['refill_wait']
                refill_time = max(0, until - max(clock, last_hit + delay))
                remaining = 0 if down else (steps - band - 1) * shield / steps + layer
                remaining = min(shield, remaining + t['refill'] * refill_time)
                layers = min(steps, math.ceil(remaining / (shield / steps)))
                band = steps - layers
                layer = remaining - (layers - 1) * shield / steps if layers else 0
            clock = until
            continue
        last_hit = until
        refill = t['refill'] * math.exp(-sum(g[0] for g in groups) * t['refill_wait']) if shield > 0 else 0.0
        lasers = sum(h * a for h, a, n, k in groups if k == 'e')
        bullets = sum(h * a for h, a, n, k in groups if k == 'p')
        while clock < until:
            u = 1 - (band + 0.5) / steps if band < steps else 0.0
            drain = lasers + bullets * soak * u * (1 - resist * u) - refill
            to_next = layer / drain if u and drain > 1e-9 else math.inf
            span = min(to_next, until - clock)
            hp, armor, used, dead = run(hp, armor, u, span)
            if dead:
                return clock + used
            if math.isinf(span):
                return math.inf
            if span == to_next:
                band += 1
                layer = shield / steps
            elif u and drain > 0:
                layer -= span * drain
            if span == until - clock:
                clock = until
                break
            clock += span
    return math.inf


# ---------------------------------------------------------------- one fight between two players
def duel(a, fa, b, fb, detail=False):
    """How far ahead a is: b's time to destroy a over a's time to destroy b, at the distance the faster ship picks."""
    rows = []
    for R in P['distances']:
        if R < max(100.0, 1.5 * max(a['box'][0], b['box'][0])):
            continue
        ta = kill_time(fa, b, [lands(a, g, b, R, P['dodge']) for g in fa])
        tb = kill_time(fb, a, [lands(b, g, a, R, P['dodge']) for g in fb])
        ta, tb = (math.inf if x > P['patience'] else x for x in (ta, tb))      # nobody sits through a longer fight
        lead = (1.0 if math.isinf(ta) and math.isinf(tb) else 1 / P['cap'] if math.isinf(ta) else P['cap'] if math.isinf(tb)
                else clamp(tb / ta, 1 / P['cap'], P['cap']))
        rows.append((R, ta, tb, lead))
    if not rows:
        return (1.0, 0.5, None, None, rows) if detail else 1.0
    best = max(rows, key=lambda r: (r[3], -r[1]))
    worst = min(rows, key=lambda r: (r[3], r[2]))
    slower = min(a['boost'], b['boost'])
    say = clamp(0.5 + 0.5 * (a['boost'] - b['boost']) / (slower * P['speed_lead'])) if slower > 0 else 0.5
    log_lead = say * math.log(best[3]) + (1 - say) * math.log(worst[3])
    lead = 1.0 if abs(log_lead) <= 1e-12 else math.exp(log_lead)
    return (lead, say, best, worst, rows) if detail else lead


class Measure:
    """The fights for every ship of one snapshot. S: ships, G: guns, both from read()."""

    def __init__(self, ships, guns):
        self.S, self.G = ships, guns
        self._fits, self._best, self._leads, self._ai, self._field, self._solo = {}, {}, {}, {}, None, None

    def turrets(self, ship):
        return len({g.get('seat', g.get('station', g['who'])) for g in ship['guns'] if g['who'] != 'pilot' or 'station' in g})

    def fit(self, ship, pick=None, friends=0):
        """The guns that fire: the pilot's, plus this many friends at gunner-only turrets first, then shared turrets."""
        G, turrets = self.G, {}
        for g in ship['guns']:
            if g['who'] != 'pilot' or 'station' in g:
                turrets.setdefault(g.get('station', g['who']), []).append(g)
        def priority(station):
            rows = turrets[station]
            weapons = [G[name] for row in rows if (name := (pick(row) if pick and 'seat' in row else None) or row['stock'])]
            return all(g['who'] == 'pilot' for g in rows), -sum((w['p'] + w['e']) * w['rate'] for w in weapons)

        manned, occupied = set(), set()
        if friends:
            for station in sorted(turrets, key=priority):
                seat = turrets[station][0].get('seat', station)
                if seat not in occupied:
                    occupied.add(seat)
                    manned.add(station)
                    if len(occupied) == friends:
                        break
        out = []
        for g in ship['guns']:
            crewed = g.get('station', g['who']) in manned
            if crewed or (g['who'] == 'pilot' and g.get('seat') not in occupied):
                name = (pick(g) if pick else None) or g['stock']
                if name:
                    w = G[name]
                    arc, swing = (g.get('gunner_mount') if crewed else None) or (g['arc'], g['swing'])
                    out.append({'port': g.get('port'), 'id': name, 'w': w, 'arc': arc if crewed else min(arc, P['pilot_arc']), 'swing': swing,
                                'turret': crewed, 'duty': w['duty'] * (ship['power'] if w['ammo'] is None else 1.0)})
        return out

    def fits(self, ship, friends=0):
        """Stock, then one fit per kind of gun: each mount takes the best gun of that kind sold in shops, by damage kept up and by damage a shot."""
        memo = ship['key'], min(friends, self.turrets(ship))
        if memo in self._fits:
            return self._fits[memo]
        G = self.G
        kinds = sorted({G[o]['kind'] for g in ship['guns'] for o in g['fits'] if G[o]['sold'] and G[o]['pellets'] == 1 and G[o]['p'] + G[o]['e'] > 0})
        out = {'stock': self.fit(ship, None, friends)}
        for k in kinds:
            for by in ('kept up', 'a shot'):
                def pick(g, k=k, by=by):
                    rows = [o for o in g['fits'] if G[o]['kind'] == k and G[o]['sold'] and G[o]['pellets'] == 1]
                    return max(rows, key=lambda o: (G[o]['p'] + G[o]['e']) * (G[o]['rate'] * G[o]['duty'] if by == 'kept up' else 1)) if rows else None
                f = self.fit(ship, pick, friends)
                if f and [(g['port'], g['id']) for g in f] not in [[(g['port'], g['id']) for g in v] for v in out.values()]:
                    out[f'{k}, most damage {by}'] = f
        self._fits[memo] = out = {k: v for k, v in out.items() if v}
        return out

    def best_fit(self, key, field, field_fits, friends=0):
        S, best = self.S, None
        for name, f in self.fits(S[key], friends).items():
            score = statistics.fmean(math.log(duel(S[key], f, S[o], field_fits[o])) for o in field if o != key)
            if best is None or score > best[0] + 1e-9:
                best = (score, name, f)
        return best

    def field(self):
        """The fighters players meet, each flying its best answer to the others' fits."""
        if self._field is None:
            S = self.S
            field = [k for k, s in S.items() if s['player'] and s['role'] in FIGHTERS and self.fit(s)]
            ff, names = {k: self.fit(S[k]) for k in field}, {k: 'stock' for k in field}
            if len(field) > 1:
                for _ in range(2):
                    new = {k: self.best_fit(k, field, ff) for k in field}
                    ff, names = {k: v[2] for k, v in new.items()}, {k: v[1] for k, v in new.items()}
            self._field = field, ff, names
        return self._field

    def leads(self, key, name, friends):
        """How far ahead this ship, on this fit, is of each fighter in the field."""
        S, (field, ff, _) = self.S, self.field()
        memo = key, min(friends, self.turrets(S[key])), name
        if memo not in self._leads:
            f = self.fits(S[key], friends)[name]
            self._leads[memo] = {b: duel(S[key], f, S[b], ff[b]) for b in field if b != key}
        return self._leads[memo]

    def players(self, friends=0):
        """Every ship against the field of fighters: win share, the fit used, the leads and the weights the share used."""
        S = self.S
        field, ff, field_names = self.field()
        if len(field) < 2:
            return {}, {}, {}, {}
        names = dict(field_names) if not friends else {}
        for k, s in S.items():
            if k not in names and self.fit(s, None, friends):
                memo = k, min(friends, self.turrets(s))
                if memo not in self._best:
                    self._best[memo] = self.best_fit(k, field, ff, friends)[1]
                names[k] = self._best[memo]
        leads = {k: self.leads(k, name, friends) for k, name in names.items()}
        if friends:                                  # with friends aboard, the field still flies alone
            if self._solo is None:
                self._solo = self.won({a: self.leads(a, field_names[a], 0) for a in field}, field)[0]
            weight = {b: max(self._solo[b], 0.05) for b in field}
            return self.share(leads, weight), names, leads, weight
        share, weight = self.won(leads, field)
        return share, names, leads, weight

    @staticmethod
    def share(leads, weight):
        return {a: sum(weight[b] * ((m > 1) - 0.001 * (m < 1)) for b, m in row.items()) / sum(weight[b] for b in row)
                for a, row in leads.items() if row}

    def won(self, leads, field, rounds=3):
        """Share of duels won, counting a win over a strong fighter for more: a ship is good if it beats good ships."""
        weight, share, used = {b: 1.0 for b in field}, {}, None
        for _ in range(rounds):
            used, share = weight, self.share(leads, weight)
            if all(b in share for b in field):
                weight = {b: max(share[b], 0.05) for b in field}
        return share, used

    # ---------------------------------------------------------------- AI contracts, from the game's own bounty ladder
    # VLRT "Single Seater Craft, Minimal Support"; LRT "Single Seater Craft, Average Support"; MRT "Small Multicrew Craft,
    # Average Support"; HRT "Large Multicrew Craft, Average Support"; VHRT "Large Multicrew Craft, Heavy Support";
    # ERT "Sub-Capital Class Vessel, Heavy Support" (Star Citizen Wiki, datamined 4.10.0).
    def middle(self, keys):
        rows = sorted(keys, key=lambda k: (self.S[k]['shield'] + self.S[k]['vital'], k))
        return rows[len(rows) // 2] if rows else None

    def yardsticks(self):
        S = self.S
        single = [k for k, s in S.items() if s['player'] and s['role'] in FIGHTERS and s['seats'] == 1 and self.fit(s)]
        combat = lambda size: [k for k, s in S.items() if s['player'] and s['size'] == size and s['career'] in ('Combat', 'Gunship')]
        return {'light': self.middle([k for k in single if S[k]['role'] == 'Light Fighter']),
                'medium': self.middle([k for k in single if S[k]['role'] == 'Medium Fighter']),
                'heavy': self.middle([k for k in single if S[k]['role'] == 'Heavy Fighter']),
                'large': self.middle(combat(4)), 'subcapital': self.middle(combat(5))}

    def contracts(self, which):
        y, e = self.yardsticks(), P['escorts']
        if which == 'small':
            rows = [(y['light'], y['light'], 1), (y['medium'], y['light'], e['average'])]                 # VLRT, LRT
        else:
            rows = [(y['large'], y['medium'], e['average']), (y['large'], y['medium'], e['heavy']), (y['subcapital'], y['medium'], e['heavy'])]   # HRT, VHRT, ERT
        return [] if any(t is None or s is None for t, s, _ in rows) else rows

    def contract_time(self, a, f, target, escort, n, detail=False):
        """Time to complete an AI bounty alive. Detail also reports a survival-penalized projection if brought down."""
        S = self.S
        T, E = S[target], S[escort]
        tf, ef = self.fit(T, None, 99), self.fit(E, None, 99)        # AI crews sit in every turret
        finite_guns = [g for g in f if g['w']['ammo'] is not None]
        best, info = (True, math.inf), {'stretched': False, 'dry': False}
        for R in P['ai_distances']:
            fire_t = [P['ai_aim'] * lands(T, g, a, R, P['dodge_ai_fire']) for g in tf]
            fire_e = [P['ai_aim'] * lands(E, g, a, R, P['dodge_ai_fire']) for g in ef]
            on_t = [lands(a, g, T, R, 0.0, ai=True) for g in f]
            on_e = [lands(a, g, E, R, 0.0, ai=True) for g in f]

            kt = kill_time(f, T, on_t)
            if not math.isfinite(kt):
                continue
            # The contract ends with the target. Every escort fires in the target-first plan.
            total = kt + P['line_up']
            die = kill_time(tf + ef, a, fire_t + [x * n for x in fire_e])
            plans = [(total > die, total * max(1.0, total / die), kt)]
            if n and math.isfinite(ke := kill_time(f, E, on_e)):
                escort_times = [ke] * n
                if finite_guns:
                    # Carry the same magazines between opponents. Lineup time spends no ammunition.
                    for i in range(1, n):
                        escort_times[i] = kill_time(f, E, on_e, fired_for=sum(escort_times[:i]))
                    kt = kill_time(f, T, on_t, fired_for=sum(escort_times))
                firing = sum(escort_times) + kt
                if math.isfinite(firing):
                    total = firing + (n + 1) * P['line_up']
                    alive = sum((n-i) * (seconds + P['line_up']) for i, seconds in enumerate(escort_times)) / total
                    die = kill_time(tf + ef, a, fire_t + [x * alive for x in fire_e])
                    plans.append((total > die, total * max(1.0, total / die), firing))

            stretched, took, firing = min(plans)
            if (stretched, took) < best:
                best = stretched, took
                info = {'stretched': stretched, 'dry': any(
                    g['w']['ammo'] < g['w']['rate'] * g['duty'] * firing for g in finite_guns)}
        return (best[1], info) if detail else math.inf if best[0] else best[1]

    def ai(self, which, friends=0):
        """Every ship against the contracts of one kind: seconds (lower is better), the fit used, and seconds on stock guns."""
        out, names, stock = {}, {}, {}
        rows = self.contracts(which)
        for k, s in self.S.items():
            memo = which, k, min(friends, self.turrets(s))
            if memo not in self._ai:
                best, plain = None, None
                for name, f in (self.fits(s, friends).items() if rows else ()):
                    times = [min(self.contract_time(s, f, *c), P['no_finish']) for c in rows]
                    t = math.exp(statistics.fmean(math.log(max(x, 1.0)) for x in times))
                    if name == 'stock':
                        plain = t
                    if best is None or t < best[0] - 1e-9:
                        best = (t, name)
                self._ai[memo] = best, plain
            best, plain = self._ai[memo]
            if best:
                out[k], names[k] = best
                if plain is not None:
                    stock[k] = plain
        return out, names, stock

    # ---------------------------------------------------------------- what players see
    def results(self, facts_for):
        """For each ship and fight, and each group size (alone, one friend, two): band, place and the words of its reason."""
        S, roles = self.S, set(ACTIVITIES['combat']['roles'])
        verdicts = {k: {v['fight']: v for v in facts_for(k).get('fight', [])} for k in S}
        firsthand = lambda v: any(facts_for.sources.get(s, {}).get('firsthand', True) for s in v['sources'])
        listed = lambda k, fight: S[k]['role'] in roles or verdicts[k].get(fight, {}).get('verdict') in ('good', 'fair')
        y = self.yardsticks()
        out, detail, counts = {}, {}, [{}, {}, {}]
        for friends in range(3):
            share, pnames, leads, weight = self.players(friends)
            scores, names, stock = {'players': share}, {'players': pnames}, {'players': {}}
            for k in share:
                plain = self.fits(S[k], friends).get('stock')
                stock['players'][k] = share[k] if pnames[k] == 'stock' else self.share({k: self.leads(k, 'stock', friends)}, weight).get(k) if plain else None
            for fight in ('small', 'big'):
                times, names[fight], plain = self.ai(fight, friends)
                scores[fight], stock[fight] = {k: -t for k, t in times.items()}, {k: -t for k, t in plain.items()}
            for fight in FIGHTS:
                score = scores[fight]
                rows = sorted((k for k in score if listed(k, fight) and S[k]['player']), key=lambda k: -score[k])
                n = counts[friends][fight] = len(rows)
                place = {k: i + 1 for i, k in enumerate(rows)}
                for k in score:
                    if listed(k, fight) and k not in place:      # edition copies sit among the ships they copy
                        place[k] = 1 + sum(score[r] > score[k] for r in rows)
                third = lambda p: 2 if p - 1 < n / 3 else 1 if p - 1 < 2 * n / 3 else 0
                pace = {}
                if fight != 'players' and rows:
                    T = S[y['medium'] if fight == 'small' else y['large']]
                    whole = {k: kill_time(f, T, [1.0] * len(f)) for k in place for f in [self.fits(S[k], friends)[names[fight][k]]]}
                    pace = {k: sum(whole[k] < whole[r] for r in rows if r != k) / max(1, len(rows) - (k in rows)) for k in place}
                for k, p in place.items():
                    band = measured = third(p)
                    v = verdicts[k].get(fight)
                    if friends == 0 and v and firsthand(v) and BAND[v['verdict']] != band:       # players who have flown it move it one band their way
                        band += 1 if BAND[v['verdict']] > band else -1
                    if friends == 0 and fight == 'big' and 'Bomber' in (S[k]['role'] or '') and v:  # torpedoes and bombs are left out, so players' word stands
                        band = BAND[v['verdict']]
                    plain = stock[fight].get(k)
                    held = plain is not None and third(1 + sum(score[r] > plain for r in rows)) < measured
                    x = self.answers(k, fight, friends, names[fight][k], y, pace.get(k))
                    kept = detail.setdefault(k, {f: [None, None, None] for f in FIGHTS})
                    kept[fight][friends] = {'fit': names[fight][k], 'answers': x}
                    if fight == 'players':
                        kept[fight][friends].update(beats=sorted(b for b, m in leads[k].items() if m > 1), loses=sorted(b for b, m in leads[k].items() if m < 1))
                    row = {'band': band, 'place': p, 'why': self.why(fight, x),
                           'seconds': self.seconds(k, fight, friends, y),
                           'fit': self.fit_line(k, fight, friends, names[fight][k], y) if held else
                                  ('Fit ' + names[fight][k].split(',')[0].lower() + 's for this fight.' if names[fight][k] != 'stock' else None)}
                    if row['fit'] and 'armor' in row['fit'] and (row['seconds'] or '').startswith("Its stock guns can't"):
                        row['seconds'] = None     # the fit line already says so
                    entry = out.setdefault(k, {f: {'rows': [None, None, None]} for f in FIGHTS})
                    entry[fight]['rows'][friends] = {x: v for x, v in row.items() if v is not None}
        for k, entry in out.items():
            for fight in FIGHTS:
                v = verdicts[k].get(fight)
                if v:
                    entry[fight]['say'] = v['text']
                entry[fight]['good'] = bool(v and v['verdict'] == 'good' and firsthand(v))
            # A bit of everything: the average of its three bands and places, and the words of its strongest fight.
            entry['any'] = {'good': any(entry[f]['good'] for f in FIGHTS), 'rows': []}
            for friends in range(3):
                rows = {f: entry[f]['rows'][friends] for f in FIGHTS}
                if not any(rows.values()):
                    entry['any']['rows'].append(None)
                    continue
                top = max((f for f in FIGHTS if rows[f]), key=lambda f: (rows[f]['band'], -rows[f]['place']))
                bands = [rows[f]['band'] if rows[f] else 0 for f in FIGHTS]
                places = [rows[f]['place'] if rows[f] else counts[friends][f] + 1 for f in FIGHTS]
                entry['any']['rows'].append({**{x: rows[top][x] for x in ('why', 'seconds', 'fit') if x in rows[top]},
                                             'band': int(statistics.fmean(bands) + 0.5), 'place': round(statistics.fmean(places), 2)})
                if 'say' in entry[top] and 'say' not in entry['any']:
                    entry['any']['say'] = entry[top]['say']
        return out, detail

    # ---------------------------------------------------------------- the words
    def answers(self, k, fight, friends, name, y, pace=None):
        """The four questions for this ship and fight: can it hurt, can it hit, who picks the distance, who lasts."""
        S, a = self.S, self.S[k]
        f = self.fits(a, friends)[name]
        if fight == 'players':
            field, ff, _ = self.field()
            others = [b for b in field if b != k]
            if not others:
                return None
            n = len(others)
            main = lambda guns: max(guns, key=lambda g: (g['w']['p'] + g['w']['e']) * g['w']['rate'])

            def turned(b):
                t = S[b]
                return a['turn'] < min(t['turn'], math.degrees(t['scm'] / 200), math.degrees(math.sqrt(sideways(t) / 200)))
            mine = statistics.fmean(lands(a, main(f), S[b], 500, P['dodge']) for b in others)
            theirs = statistics.fmean(lands(S[b], main(ff[b]), a, 500, P['dodge']) for b in others)
            kills = {b: kill_time(f, S[b], [1.0] * len(f)) for b in others}
            return {'faster': sum(a['boost'] > S[b]['boost'] for b in others) / n, 'turned_inside': sum(turned(b) for b in others) / n,
                    'hits': mine / theirs if theirs else 2.0, 'hurts': sum(not math.isinf(t) for t in kills.values()) / n,
                    'out_guns': sum(kill_time(ff[b], a, [1.0] * len(ff[b])) > kills[b] for b in others) / n}
        rows = self.contracts(fight)
        if not rows:
            return None
        T = S[y['medium'] if fight == 'small' else y['large']]
        details = [self.contract_time(a, f, *c, detail=True)[1] for c in rows]
        wide = sum((g['w']['p'] + g['w']['e']) * g['w']['rate'] for g in f if g['arc'] >= 90)
        total = sum((g['w']['p'] + g['w']['e']) * g['w']['rate'] for g in f)
        return {'target': short(T['name']), 'hurts': not math.isinf(kill_time(f, T, [1.0] * len(f))),
                'hurts_biggest': fight == 'big' and not math.isinf(kill_time(f, S[y['subcapital']], [1.0] * len(f))),
                'pace': pace, 'brought_down': [d['stretched'] for d in details], 'runs_dry': any(d['dry'] for d in details),
                'turrets': bool(total) and wide >= total / 2, 'turn': a['turn']}

    @staticmethod
    def why(fight, x):
        """The ship's strongest answer to the four questions and its weakest, in one sentence."""
        if not x:
            return None
        strong, weak = [], []
        if fight == 'players':
            faster, inside, ratio, paper, hurt = x['faster'], x['turned_inside'], x['hits'], x['out_guns'], x['hurts']
            if faster >= .6:
                strong.append((faster, f'its boost speed favors its preferred ranges against {many(faster)}'))
            if faster <= .4:
                weak.append((1 - faster, f'boost speed favors the ranges preferred by {many(1 - faster)}'))
            if inside >= .6:
                weak.append((inside, f'{many(inside)} {"turns" if inside > .99 else "turn"} inside it up close'))
            if inside <= .2:
                strong.append((1 - inside, 'no fighter can turn inside it' if inside == 0 else 'few fighters can turn inside it'))
            if ratio >= 1.25:
                strong.append((min(1.0, ratio / 2), 'its shots land more often than theirs'))
            if ratio <= .8:
                weak.append((1 - ratio, 'their shots land more often than its own'))
            if paper >= .6:
                strong.append((paper, f'on paper it out-guns {many(paper)}'))
            if paper <= .4:
                weak.append((1 - paper, f'on paper {many(1 - paper)} {"out-guns" if 1 - paper > .99 else "out-gun"} it'))
            if hurt < .9:
                weak.append((2 - hurt, "some fighters survive even when every shot lands" if hurt >= .5
                             else "most fighters survive even when every shot lands"))
        else:
            pace, down = x['pace'], x['brought_down']
            if not x['hurts']:
                weak.append((3, f"{article(x['target'])} {x['target']} survives even when every shot lands"))
            elif x['hurts_biggest']:
                strong.append((.6, "its guns can finish even the biggest modeled target at full hits"))
            if pace is not None and pace >= .6:
                strong.append((pace, 'its guns bring targets down faster than any other ship' if pace == 1 else f'its guns bring targets down faster than {many(pace, "ship")}'))
            elif pace is not None and pace <= .3:
                weak.append((1.2 - pace, f'{many(1 - pace, "ship")} bring targets down faster'))
            if all(down):
                weak.append((2, 'incoming fire brings it down before it finishes any modeled bounty'))
            elif any(down):
                weak.append((1.1, 'incoming fire brings it down before it finishes some modeled bounties'))
            if x['runs_dry']:
                weak.append((1.5, 'it runs out of ammunition before it finishes'))
            if fight == 'small':
                if x['turrets']:
                    strong.append((.85, 'its turrets stay on small ships as they pass'))
                elif x['turn'] >= 55:
                    strong.append((.7, 'it turns back onto small ships quickly'))
                elif x['turn'] <= 40:
                    weak.append((.9, 'small ships get around it before it turns back'))
        best = max(strong)[1] if strong else None
        worst = max(weak)[1] if weak else None
        if not best and not worst:
            return None
        text = f'{best}, but {worst}' if best and worst else best or worst
        return text[0].upper() + text[1:] + '.'

    def seconds(self, k, fight, friends, y):
        """Time to bring down a named ship with the guns it comes with: every shot landing, then a moving target."""
        S, a = self.S, self.S[k]
        f = self.fits(a, friends).get('stock')
        target = y['large'] if fight == 'big' else y['medium']
        if not f or not target:
            return None
        T = S[target]
        name = short(T['name'])
        who = 'another ' + name if target == k else f'{article(name)} {name}'
        cap = lambda t: math.inf if t > P['patience'] else t
        whole = cap(kill_time(f, T, [1.0] * len(f)))
        if math.isinf(whole):
            return f"Its stock guns can't get through {who}'s armor."
        start = f'It brings down {who} in {about(whole)} of continuous hits'
        return start + (', longer if the target dodges.' if fight == 'players' else '.')

    def fit_line(self, k, fight, friends, name, y):
        """What to fit when the guns it comes with hold it a band lower."""
        if name == 'stock':
            return None
        kinds = name.split(',')[0].lower() + 's'
        if fight == 'players':
            return f'Fit {kinds} first: they win far more duels than its stock guns.'
        a = self.S[k]
        stock, best = self.fits(a, friends)['stock'], self.fits(a, friends)[name]
        T = self.S[y['large'] if fight == 'big' else y['medium']]
        if math.isinf(kill_time(stock, T, [1.0] * len(stock))) and not math.isinf(kill_time(best, T, [1.0] * len(best))):
            return f"Fit {kinds} first: its stock guns can't get through the armor."
        return f'Fit {kinds} first: they finish the job far faster than its stock guns.'


def short(name):
    maker = next((m for m in MAKERS if name.startswith(m + ' ')), None)
    return name[len(maker) + 1:] if maker else name


def article(name):
    return 'an' if name[:1] in 'AEIOU' or name[:1] in 'FHLMNRSX' and name[1:2] and not name[1:2].islower() else 'a'


def many(share, noun='fighter'):
    """'every fighter', 'nine fighters in ten', 'three fighters in four' or 'most fighters'."""
    return (f'every {noun}' if share > .99 else f'nine {noun}s in ten' if share >= .85 else
            f'three {noun}s in four' if share >= .7 else f'most {noun}s')


# Times are kept vague: round steps, never a figure to the second.
STEPS = ((1.5, 'a second'), (2.5, 2), (4, 3), (7, 5), (12, 10), (17, 15), (25, 20), (37, 30), (52, 45),
         (80, 'a minute'), (150, 'two minutes'), (math.inf, 'a few minutes'))


def step(seconds):
    return next(value for limit, value in STEPS if seconds < limit)


def bounty_result(size, contracts, duration, baseline, stock):
    starting = 'its standard parts' if stock else 'your starting fit'
    finished = [c['seconds'] is not None and not c.get('stretched') for c in contracts]
    shortfalls = sum(c.get('stretched', False) for c in contracts)
    survival = (f' Survival shortfall in {shortfalls} of {len(contracts)} modeled bounties.' if shortfalls else '')
    for old, new, complete in zip(baseline[size+'_contracts'], contracts, finished):
        if complete and (old['seconds'] is None or old.get('stretched')):
            return new_finish(new, stock) + survival
    count = sum(finished)
    if not count:
        return f"Can't finish any of the bounties against {size} ships." + survival
    change = f', faster than with {starting}' if duration < baseline[size+'_seconds'] - 1e-9 else ''
    return f'Finishes {count} of {len(contracts)} bounties against {size} ships{change}.' + survival


def new_finish(contract, stock):
    before = 'Its standard guns' if stock else 'Your starting fit'
    target = contract['target']
    seconds = contract['seconds']
    duration = (f"about {max(5, 5 * round(seconds / 5))} seconds" if 5 <= seconds < 60 else
                f"about {round(seconds / 60)} minutes" if seconds >= 120 else about(seconds))
    return f"{before} can't finish the bounty against {article(target)} {target}. With these parts it finishes in {duration}."


def about(seconds):
    value = step(seconds)
    return f'about {value} seconds' if isinstance(value, int) else {'two minutes': 'a minute or two', 'a few minutes': 'a few minutes'}.get(value, 'about ' + value)


def between(low, high):
    """'5 to 10 seconds', '30 seconds to a minute', 'a minute to a few minutes'; one step when both round the same."""
    a, b = step(low), step(high)
    if a == b:
        return about(low)
    word = lambda v: f'{v} seconds' if isinstance(v, int) else v
    return f'{a} to {b} seconds' if isinstance(a, int) and isinstance(b, int) else f'{word(a)} to {word(b)}'


class Facts:
    """Hand-kept facts by ship, edition copies taking their base ship's; sources for the firsthand test."""

    def __init__(self, catalogue, facts):
        self.catalogue, self.facts, self.sources = catalogue, facts, facts['sources']

    def __call__(self, key):
        return recorded(self.catalogue, key, self.facts)


def measure(catalogue, equipment, folder):
    """Every ship's fights: what Find a ship sorts on and shows, and the fit, answers and duels behind it."""
    facts = load_facts()
    ships, guns = read(catalogue, equipment, facts, folder)
    shown, detail = Measure(ships, guns).results(Facts(catalogue, facts))
    return {'ships': shown, 'detail': detail}
