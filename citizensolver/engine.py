"""Deterministic experimental SCM model. See docs/model.md for assumptions."""
from __future__ import annotations

import math
from functools import cached_property, lru_cache

from .catalogue import display_name, kind, walk_ports
from .combat import aggregate_references, missile_inventory, weapon_references
from .insights import finite, handling_profile, stealth_profile

MODEL_VERSION = "scm-estimate-11"
STEALTH_MODE = "stealth_mode"
POWER_PROFILES = ("damage", "balanced", "stealth", STEALTH_MODE)
ASSUMPTIONS = [
    "Experimental model; same-build manual Erkul reference checks on 4.10.2-LIVE.12913470, not validated in game.",
    "SCM, stationary, primary firing mode, all shots hit. Raw DPS is separate from healthy-armor reference damage; no shield traversal or armor wear simulation.",
    "Unverified pilot-controllable turrets are shown separately and excluded from pilot scoring and power allocation.",
    "All fitted shields add HP, following Erkul. Only active generators (export pool limit and loadout order) add regeneration, power, cooling and emissions. Export ShieldHp excludes spare HP.",
    "Energy capacitor capacity and recharge scale with the weapon group's allocated power divided by its total rated demand. Ship capacitor buffs and synchronized firing groups are not simulated.",
    "EM/IR are steady-state estimates, not detection distances or transient firing/boost signatures.",
    "Flight rates are exported blade ratings; power-dependent handling and atmospheric flight are not simulated.",
    "Catalogue compatibility does not establish shop availability or ownership; crafted quality and attachment customization are excluded.",
]


class ModelError(ValueError):
    pass


def number(value, default=0.0):
    return float(value) if isinstance(value, (int, float)) and math.isfinite(value) else default


def required_number(item, *path):
    value = item
    for key in path:
        value = value.get(key) if isinstance(value, dict) else None
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ModelError(f"Missing/invalid {'.'.join(path)}: {display_name(item)} [{item['ClassName']}]")
    return value


def validate_component(item, *, firing=True):
    """Required calculation fields are distinct from optional display labels."""
    typ = kind(item)
    if typ == "PowerPlant":
        required_number(item, "ResourceNetwork", "Generation", "Power")
        required_number(item, "Size")
    # The self-contained rocket pods have a finite magazine and no network consumer.
    elif not (typ == "WeaponGun" and (item.get("Weapon") or {}).get("WeaponClass") == "Rocket"
              and "ResourceNetwork" not in item and not item["Weapon"].get("Capacitor")):
        for bound in ("Minimum", "Maximum"):
            required_number(item, "ResourceNetwork", "Usage", "Power", bound)
    if typ == "Cooler":
        required_number(item, "ResourceNetwork", "Generation", "Coolant")
    if typ == "Shield":
        for key in ("MaxShieldHealth", "MaxShieldRegen"):
            required_number(item, "Shield", key)
    if typ == "WeaponGun" and firing:
        weapon_stats(item)


def network(item):
    return item.get("ResourceNetwork") or {}


def usage(item, resource="Power", bound="Maximum"):
    return number(network(item).get("Usage", {}).get(resource, {}).get(bound))


def emission(item, field="Maximum"):
    return number((item.get("Emission") or {}).get("Em", {}).get(field))


def modifier(item, pips):
    ranges = [r for state in network(item).get("States", []) if state.get("Name") == "Online"
              for r in state.get("PowerRanges", []) if r.get("RegisterRange") and r["Start"] <= pips]
    return number(max(ranges, key=lambda r: r["Start"])["Modifier"], 1) if ranges else 1.0


def powered_fraction(item, allocated):
    maximum = usage(item)
    return min(1.0, allocated / maximum) if maximum else 1.0


def cooler_output(item, pips):
    return (number(network(item).get("Generation", {}).get("Coolant")) *
            powered_fraction(item, pips) * modifier(item, pips))


def firing_rate(mode):
    """Shots/second, including the delays between a repeating sequence's actions."""
    if mode.get("FireType") != "sequence":
        return number(mode.get("RoundsPerMinute")) / 60
    entries = mode.get("SequenceEntries") or []
    if mode.get("SequenceMode") not in {"Looping", "Automatically"} or not entries:
        raise ModelError("Sequence timing is missing or unsupported; import complete local records")
    shots = seconds = 0
    payload = None
    for entry in entries:
        if entry.get("FireType") != "single":
            raise ModelError("Only single-shot actions in repeating sequences are modeled")
        signature = tuple(entry.get(k) for k in ("AmmoPerShot", "PelletsPerShot", "ProjectileType", "DamageMultiplier", "HeatPerShot"))
        if payload is not None and signature != payload:
            raise ModelError("Mixed projectiles or damage within a sequence are not modeled")
        payload = signature
        delay, repeats = number(entry.get("Delay")), entry.get("Repetitions")
        # Jericho pods have one single-fire action and zero inter-action delay.
        if (len(entries) == 1 and entry.get("Delay") == 0 and entry.get("Unit") == "Seconds"
                and type(repeats) is int and repeats == 1 and number(mode.get("RoundsPerMinute")) > 0):
            return mode["RoundsPerMinute"] / 60
        if delay <= 0 or type(repeats) is not int or repeats <= 0:
            raise ModelError("Invalid sequence delay or repetition count")
        if entry.get("Unit") == "RPM":
            interval = 60 / delay
        elif entry.get("Unit") == "Seconds":
            interval = delay
        else:
            raise ModelError("Unsupported sequence delay unit")
        shots += repeats
        seconds += interval * repeats
    # A sequence of one action fires at that action's own rate, as the game shows (Ares Ion SF7E 55 a minute).
    if len(entries) == 1 and number(mode.get("RoundsPerMinute")) > 0:
        return number(mode["RoundsPerMinute"]) / 60
    return shots / seconds


def _finite_damage(alpha, rate, shots, downtime, duration, ammo=None, firing_seconds=None):
    """Continuous firing windows, explicit full recharge/overheat pauses, finite ammo cap."""
    if rate <= 0 or shots <= 0:
        return 0.0
    if math.isinf(shots):
        count = duration * rate
    else:
        firing = shots / rate if firing_seconds is None else firing_seconds
        cycle = firing + downtime
        cycles = math.floor(duration / cycle)
        remainder = max(0, duration - cycles * cycle)
        count = cycles * shots + (shots if remainder >= firing else min(shots, remainder * rate))
    if ammo is not None:
        count = min(count, ammo)
    return max(0.0, count * alpha)


def weapon_stats(item, power_ratio=1.0, duration=120.0):
    weapon = item.get("Weapon") or {}
    modes = weapon.get("Modes", [])
    if not isinstance(modes, list) or not modes or not isinstance(modes[0], dict):
        raise ModelError(f"Missing firing data: {display_name(item)}")
    mode = modes[0]
    if mode.get("FireType") not in {"single", "rapid", "sequence"} or mode.get("ShotCount", 1) != 1:
        raise ModelError(f"Unsupported primary fire mode: {display_name(item)}")
    rate = firing_rate(mode)
    ammo_cost = mode.get('AmmoPerShot')
    if type(ammo_cost) not in (int, float) or not math.isfinite(ammo_cost):
        raise ModelError(f'Missing ammunition cost: {display_name(item)}')
    if rate <= 0 or ammo_cost <= 0:
        raise ModelError(f"Missing firing rate/ammunition cost: {display_name(item)}")
    # Alpha* fields already include projectile/pellet multipliers from the extractor.
    damage = {k: number(mode.get("Alpha" + k)) for k in ("Physical", "Energy", "Thermal", "Distortion")}
    if not any(damage.values()):
        raise ModelError(f"Missing typed projectile damage: {display_name(item)}")
    alpha = sum(damage[k] for k in ("Physical", "Energy", "Thermal"))
    cap = weapon.get("Capacitor") or {}
    heat = weapon.get("Heat") or {}
    ammo = None
    shots = math.inf
    firing_seconds = None
    cooldown = 0.0
    if cap:
        for key in ('MaxAmmoLoad', 'MaxRegenPerSec', 'Cooldown'):
            required_number(item, 'Weapon', 'Capacitor', key)
        fraction = max(0.0, min(1.0, power_ratio))
        load = math.floor(number(cap.get("MaxAmmoLoad")) * fraction + .5)
        regen = number(cap.get("MaxRegenPerSec")) * fraction
        if load <= 0 or regen <= 0:
            raise ModelError(f"No powered capacitor data: {display_name(item)}")
        shots = math.floor(load / ammo_cost)
        cooldown = number(cap.get("Cooldown")) + load / regen
    else:
        ammunition = item.get("Ammunition") or {}
        capacity = number(ammunition.get("Capacity"))
        if capacity <= 0:
            raise ModelError(f"Unknown finite ammunition: {display_name(item)}")
        ammo = math.floor(capacity / ammo_cost)
    heat_shots = number(heat.get("ShotsToOverheat"))
    if number(heat.get("HeatPerShot")) > 0 and number(heat.get("OverheatTemperature")) > 0:
        heat_shots = number(heat["OverheatTemperature"]) / number(heat["HeatPerShot"])
    if heat_shots > 0 and heat_shots <= shots:
        required_number(item, 'Weapon', 'Heat', 'OverheatFixTime')
        # The shot that crosses the thermal threshold still deals damage.
        # Keep the continuous threshold time separate from the whole shot count.
        shots = math.ceil(heat_shots)
        firing_seconds = heat_shots / rate
        # Conservatively allow recharge and heat recovery concurrently after firing stops.
        recharge = (number(cap.get("Cooldown")) + shots * ammo_cost /
                    (number(cap.get("MaxRegenPerSec")) * power_ratio)) if cap else 0
        cooldown = max(number(heat.get("OverheatFixTime")), recharge)
    burst = alpha * rate
    if firing_seconds is None and not math.isinf(shots):
        firing_seconds = shots / rate
    sustained = burst if math.isinf(shots) else alpha * shots / (firing_seconds + cooldown)
    distortion = damage["Distortion"]
    finite = _finite_damage(alpha, rate, shots, cooldown, duration, ammo, firing_seconds)
    fired = _finite_damage(1, rate, shots, cooldown, duration, ammo, firing_seconds)
    return {"name": display_name(item), "id": item["ClassName"], "alpha": alpha, "rounds_per_minute": rate * 60,
            "burst_dps": burst, "sustained_dps": sustained,
            "damage_by_type": damage, "shots_fired": fired,
            "ammunition_remaining": max(0, ammo - fired) if ammo is not None else None,
            "distortion_alpha": distortion, "distortion_burst_dps": distortion * rate,
            "damage_over_duration": finite, "distortion_over_duration": fired * distortion,
            "duration_dps": finite / duration, "energy": bool(cap),
            "shots_per_cycle": None if math.isinf(shots) else shots,
            "fire_seconds": firing_seconds,
            "recovery_seconds": cooldown, "ammunition_shots": ammo,
            "ammo_trigger_seconds": ammo / rate if ammo is not None else None,
            "projectile_speed_m_s": (item.get("Ammunition") or {}).get("Speed"),
            "range_m": weapon.get("EffectiveRange"), "pellets_per_shot": mode.get("PelletsPerShot"),
            "power_ratio": power_ratio}


class ShipModel:
    def __init__(self, catalogue, ship, mounts=None, *, fight_ports=None):
        from .mounts import configured_ship
        from .validation import combat_hold
        self.mounts = mounts if mounts is not None else {}
        ship = configured_ship(catalogue, ship, self.mounts)
        self.mounts = dict(self.mounts)
        self.catalogue, self.ship = catalogue, ship
        self.combat_hold = combat_hold(catalogue, ship['ClassName'])
        self.ports = dict((p["PortId"], (p, editable)) for p, editable in walk_ports(ship["Loadout"]))
        self.stock = {key: p["ClassName"] for key, (p, _) in self.ports.items() if p.get("ClassName")}
        from .ship_facts import (
            gun_controls,
            gun_ports,
            load_facts,
            recorded,
            seat_assignment,
        )
        kept = recorded(catalogue, ship["ClassName"], load_facts())
        ownership = gun_ports(catalogue, ship, kept)
        self.pilot_ports = {chain[-1]['PortId'] for chain, who in ownership if who == 'pilot'}
        self.controllable_turret_ports = {chain[-1]['PortId'] for chain, who in ownership if who == 'remote'}
        # Keep the export's own definition for snapshot validation.
        self.exported_control_ports = {chain[-1]['PortId'] for chain, _ in ownership
                                       if all(p.get('IsPilotSlaveable') is not False for p in chain)}
        self.fight_ports = None
        self.unoccupied_gun_ports = set()
        active_guns = self.pilot_ports
        if fight_ports is not None:
            permitted = {chain[-1]['PortId'] for chain, who in ownership if who != 'auto' and chain[-1].get('ClassName')}
            if not isinstance(fight_ports, list) or any(not isinstance(p,str) or p not in permitted for p in fight_ports):
                raise ValueError('Invalid gun port for this fight configuration')
            self.fight_ports = sorted(set(fight_ports))
            active_guns = set(self.fight_ports)
            self.unoccupied_gun_ports = permitted - active_guns
            controls = gun_controls(catalogue, ship['ClassName'], kept)
            if controls.get('seats'):
                aiming = {}
                for chain, _ in ownership:
                    if chain[-1]['PortId'] in active_guns and (assignment := seat_assignment(controls, chain)):
                        seat, group = assignment
                        if aiming.setdefault(seat, group) != group:
                            raise ModelError('The same gunner seat cannot aim both selected weapon groups')
        shields = [k for k, (p, _) in self.ports.items() if kind(p) == "Shield"]
        limit = (ship.get("PowerPools") or {}).get("Shield", {}).get("Size")
        if limit is not None and type(limit) is not int:
            raise ModelError("Invalid Shield pool size")
        # ScDataDumper treats a missing or negative maxItemCount as unlimited.
        self.spare_shields = set(shields[limit:]) if limit is not None and limit >= 0 else set()
        self.spare_shield_hp = 0
        for key in self.spare_shields:
            item = catalogue.items.get(self.stock.get(key))
            if item is None:
                raise ModelError("Missing spare shield component: " + key)
            self.spare_shield_hp += required_number(item, 'Shield', 'MaxShieldHealth')
        self.active = {}
        missing = []
        for key, (port, _) in self.ports.items():
            k = kind(port)
            if key in self.spare_shields or (k == "WeaponGun" and key not in active_guns):
                continue
            if k in {"WeaponGun", "Shield", "PowerPlant", "Cooler", "Radar", "FlightController", "LifeSupportGenerator"}:
                item = catalogue.items.get(port.get("ClassName"))
                if item is None:
                    missing.append(port.get("ClassName", key))
                else:
                    self.active[key] = item
        remote_roots = {t['HardpointName'] for t in ship.get('RemoteTurrets', [])}
        unknown_mounts = {p['PortId'] for chain, who in ownership if who == 'remote'
                          for p in chain if p.get('HardpointName') in remote_roots}
        self.pilot_controllable_turrets = [
            {"port":k, "name":display_name(p), "export_burst_dps":p.get("DpsTotal"),
             "guns":[g for g in sorted(self.controllable_turret_ports)
                     if k == g or g.startswith(k + '.loadout.')], "pilot_control":"unverified"}
            for k, (p, _) in self.ports.items()
            if k in unknown_mounts and p.get('ClassName') and p.get('IsPilotSlaveable') is True]
        if missing:
            raise ModelError("Missing component records: " + ", ".join(missing))
        if not any(kind(x) == "PowerPlant" for x in self.active.values()):
            raise ModelError("No power plant in the snapshot")
        self.missiles = missile_inventory(catalogue, ship)
        self._weapon_cached = lru_cache(maxsize=8192)(self._weapon)
        self._validate_cached = lru_cache(maxsize=None)(lambda name, firing: validate_component(catalogue.items[name], firing=firing))

    @cached_property
    def _replacements(self):
        """Only upgrade searches and the editor need compatible alternatives."""
        variables, excluded = [], {}
        for key in self.active:
            port, editable = self.ports[key]
            choices = []
            for candidate in self.catalogue.options(self.ship, port, editable):
                try:
                    self._validate_cached(candidate, True)
                except ModelError as exc:
                    excluded[candidate] = str(exc)
                    continue
                choices.append(candidate)
            if choices and (len(choices) > 1 or choices[0] != self.stock[key]):
                variables.append((key, tuple(choices)))
        return variables, excluded

    @property
    def variables(self):
        return self._replacements[0]

    @property
    def excluded(self):
        return self._replacements[1]

    def _weapon(self, class_name, ratio, duration):
        item = self.catalogue.items[class_name]
        stats = weapon_stats(item, ratio, duration)
        stats["reference_damage"] = weapon_references(item, stats, self.catalogue.reference_targets)
        return stats

    def selection(self, swaps):
        selected = dict(self.active)
        for key, name in swaps.items():
            if key not in self.ports:
                raise ValueError(f"Unknown port: {key}")
            p, editable = self.ports[key]
            if key not in self.active and key not in self.unoccupied_gun_ports:
                raise ValueError(f"Swaps for this subsystem are not modeled: {key}")
            if name not in self.catalogue.options(self.ship, p, editable):
                raise ValueError(f"Incompatible or locked component: {name} on {key}")
            if key in self.active:
                selected[key] = self.catalogue.items[name]
        return selected

    @staticmethod
    def available_power(items):
        plants = [i for i in items.values() if kind(i) == "PowerPlant"]
        n = len(plants)
        if not n:
            return 0
        return sum(math.floor(number(network(i).get("Generation", {}).get("Power")) / n + .5)
                   for i in plants) + (n - 1) * sum(i["Size"] for i in plants)

    def bounds(self, items, *, stealth_mode=False):
        limits = {}
        for key, item in items.items():
            if kind(item) in {"PowerPlant", "WeaponGun"}:
                continue
            maximum = math.ceil(usage(item))
            if maximum:
                limits[key] = (max(1, math.ceil(usage(item, bound="Minimum"))), maximum)
        raw_weapons = sum(usage(i) for i in items.values() if kind(i) == "WeaponGun")
        pool = (self.ship.get("PowerPools") or {}).get("WeaponGun", {}).get("Size", raw_weapons)
        if pool < 0:
            pool = raw_weapons
        if raw_weapons > 0:
            limits["weapons"] = (1, max(1, math.ceil(min(raw_weapons, pool))))
        elif stealth_mode and any(kind(item) == "WeaponGun" for item in items.values()):
            # Self-contained pods still need an explicit off/on setting in Stealth mode.
            limits["weapons"] = (1, 1)
        return limits

    @staticmethod
    def consumed_power(items, pips):
        weapon_demand = sum(usage(i) for i in items.values() if kind(i) == "WeaponGun")
        return sum(pips.values()) - max(0, pips.get("weapons", 0) - weapon_demand)

    def cooling(self, items, pips, *, stealth_mode=False):
        available = sum(cooler_output(i, pips.get(k, 0)) for k, i in items.items()
                        if kind(i) == "Cooler" and (not stealth_mode or pips.get(k, 0)))
        used = self.consumed_power(items, pips)
        extra = sum(usage(i, "Coolant") * powered_fraction(i, pips.get(k, 0)) * modifier(i, pips.get(k, 0))
                    for k, i in items.items() if kind(i) in {"Shield", "Radar", "LifeSupportGenerator"}
                    and (not stealth_mode or pips.get(k, 0)))
        return used + extra, available

    def allocate_stealth_mode(self, items, bounds):
        pips = dict.fromkeys(bounds, 0)
        shield = next((key for key in bounds if key in items and kind(items[key]) == "Shield"), None)
        for key in bounds:
            if key in items and (key == shield or kind(items[key]) in {"FlightController", "Radar"}):
                pips[key] = bounds[key][0]
        remaining = self.available_power(items) - sum(pips.values())
        if remaining < 0:
            return pips
        demand, _ = self.cooling(items, pips, stealth_mode=True)
        # For each total spent on cooling, keep the allocation with the most output.
        # Each cooler pip adds one unit of demand, so spending less is better when feasible.
        plans = {0: (0.0, {})}
        for key, item in items.items():
            if key not in bounds or kind(item) != "Cooler":
                continue
            low, high = bounds[key]
            next_plans = dict(plans)
            for amount in range(low, min(high, remaining) + 1):
                output = cooler_output(item, amount)
                for used, (capacity, allocation) in plans.items():
                    total = used + amount
                    if total <= remaining and (total not in next_plans or capacity + output > next_plans[total][0]):
                        next_plans[total] = (capacity + output, {**allocation, key: amount})
            plans = next_plans
        feasible = [used for used, (output, _) in plans.items() if output - demand - used > 1e-8]
        # If none work, report the best available cooling margin and let evaluate explain the hold.
        spent = min(feasible) if feasible else max(plans, key=lambda used: plans[used][0] - used)
        return {**pips, **plans[spent][1]}

    def allocate(self, items, profile="damage", full_flight_power=False):
        if profile not in POWER_PROFILES:
            raise ValueError("Unknown power profile")
        if profile == STEALTH_MODE:
            return self.allocate_stealth_mode(items, self.bounds(items, stealth_mode=True))
        bounds = self.bounds(items)
        pips = {k: low for k, (low, _) in bounds.items()}
        if full_flight_power:
            pips.update({k: bounds[k][1] for k, item in items.items() if kind(item) == 'FlightController' and k in bounds})
        available = self.available_power(items)
        coolers = [k for k, i in items.items() if kind(i) == "Cooler"]

        def ensure_cooling(candidate):
            while True:
                demand, output = self.cooling(items, candidate)
                if demand <= output + 1e-8:
                    return candidate if sum(candidate.values()) <= available else None
                possible = [k for k in coolers if candidate.get(k, 0) < bounds.get(k, (0, 0))[1]]
                if not possible:
                    return None
                # Choose the extra pip that produces most cooling, recomputing range transitions.
                key = max(possible, key=lambda k: self.cooling(items, {**candidate, k: candidate[k] + 1})[1])
                candidate[key] += 1

        valid = ensure_cooling(dict(pips))
        if valid is None:
            return pips
        pips = valid
        if profile != "stealth":
            priority = ["WeaponGun", "Shield", "FlightController", "Radar"] if profile == "damage" else ["Shield", "WeaponGun", "FlightController", "Radar"]
            for typ in priority:
                keys = (["weapons"] if "weapons" in bounds else []) if typ == "WeaponGun" else [k for k, i in items.items() if kind(i) == typ and k in bounds]
                changing = True
                while changing:
                    changing = False
                    for key in keys:
                        if pips[key] < bounds[key][1]:
                            candidate = ensure_cooling({**pips, key: pips[key] + 1})
                            if candidate is not None:
                                pips, changing = candidate, True
        return pips

    def evaluate(self, swaps=None, *, profile="damage", pips=None, duration=120.0, full_flight_power=False):
        if not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 1 <= duration <= 3600:
            raise ValueError("Duration must be between 1 and 3600 seconds")
        if profile not in POWER_PROFILES:
            raise ValueError("Unknown power profile")
        stealth_mode = profile == STEALTH_MODE
        swaps = swaps or {}
        items = self.selection(swaps)
        fitted = {**items, **{p: self.catalogue.items[swaps[p]] for p in self.unoccupied_gun_ports & swaps.keys()}}
        firing = not stealth_mode or (isinstance(pips, dict) and pips.get('weapons', 0) != 0)
        for item in items.values():
            self._validate_cached(item['ClassName'], firing)
        bounds = self.bounds(items, stealth_mode=stealth_mode)
        if pips is None:
            pips = self.allocate(items, profile, full_flight_power)
        else:
            label = lambda key: 'Shared weapons' if key == 'weapons' else display_name(items[key])
            if not isinstance(pips, dict) or set(pips) != set(bounds):
                limits = ', '.join(f'{label(key)} {low}–{high}' for key, (low, high) in bounds.items())
                raise ValueError(f'Explicit pips must specify exactly the powered subsystems. Current bounds: {limits or "none"}')
            invalid = [f'{label(key)} allows {"0 or " if stealth_mode else ""}{low}–{high} pips'
                       for key, (low, high) in bounds.items()
                       if type(pips[key]) is not int or not (low <= pips[key] <= high or stealth_mode and pips[key] == 0)]
            if invalid:
                raise ValueError('Enter whole pips within the current bounds. ' + '. '.join(invalid) + '.')
        available = self.available_power(items)
        used = sum(pips.values())
        cooling_load, cooling_output = self.cooling(items, pips, stealth_mode=stealth_mode)
        violations = []
        if used > available:
            violations.append(f"Power demand {used} exceeds supply {available}")
        if stealth_mode and cooling_output - cooling_load <= 1e-8:
            violations.append("Stealth mode needs cooling below 100% utilization")
        elif cooling_load > cooling_output + 1e-8:
            violations.append("Insufficient modeled cooling")
        guns = [i for i in items.values() if kind(i) == "WeaponGun"]
        ballistic_demand = sum(usage(i) for i in guns if not (i.get("Weapon") or {}).get("Capacitor"))
        energy_demand = sum(usage(i) for i in guns if (i.get("Weapon") or {}).get("Capacitor"))
        weapon_demand = ballistic_demand + energy_demand
        weapon_ratio = min(1, pips.get("weapons", 0) / weapon_demand) if weapon_demand else 1
        weapon_em_ratio = min(1, pips.get("weapons", 0) / math.ceil(weapon_demand)) if weapon_demand else 1
        weapons_offline = stealth_mode and pips.get("weapons", 0) == 0
        if not weapons_offline and ballistic_demand > pips.get("weapons", 0):
            violations.append("Insufficient power for ballistic weapons")
        weapons = [{**self._weapon_cached(i["ClassName"], round(weapon_ratio, 8), duration), "port": k}
                   for k, i in items.items() if kind(i) == "WeaponGun" and not weapons_offline]
        shield_hp = self.spare_shield_hp
        shield_regen = em = ir_nominal = 0.0
        plants_em = sum(emission(i) for i in items.values() if kind(i) == "PowerPlant")
        consumed = self.consumed_power(items, pips)
        em += plants_em * consumed / available if available else 0
        signal_items = []
        flight = self.ship.get("FlightCharacteristics") or {}
        rates = flight.get("AngularRates", {})
        boosted = flight.get("AngularRatesBoosted", {})
        speed = flight.get("Speeds", {})
        for key, item in items.items():
            typ = kind(item)
            allocated = pips.get(key, 0)
            powered = not weapons_offline if typ == "WeaponGun" else allocated > 0
            online = not stealth_mode or typ == "PowerPlant" or powered
            ratio = (weapon_em_ratio if typ == "WeaponGun" else powered_fraction(item, allocated)) if online else 0
            power_modifier = 1 if typ == "PowerPlant" else modifier(item, allocated)
            # Cooler IR follows the same powered fraction and range modifier as
            # cooler output. Other online IR retains its exported nominal input.
            ir_scale = ratio * power_modifier if typ == "Cooler" else int(bool(online))
            if online:
                signal_items.append(item)
            if typ != "PowerPlant":
                em += emission(item) * ratio * power_modifier
            ir_nominal += number((item.get("Emission") or {}).get("Ir")) * ir_scale
            if typ == "Shield":
                shield = item.get("Shield") or {}
                shield_hp += number(shield.get("MaxShieldHealth"))
                shield_regen += number(shield.get("MaxShieldRegen")) * ratio * power_modifier
            if typ == "FlightController" and item.get("Ifcs"):
                ifcs = item["Ifcs"]
                rates = {axis: ifcs.get(axis) for axis in ("Pitch", "Yaw", "Roll")}
                boosted = {axis: ifcs.get(axis + "Boosted") for axis in rates}
                speed = {"Scm": ifcs.get("ScmSpeed"), "Max": ifcs.get("MaxSpeed"), "BoostForward": ifcs.get("BoostSpeedForward")}
        armor = self.ship.get("Armor") or {}
        signals = armor.get("SignalMultipliers", {})
        em *= number(signals.get("Electromagnetic"), 1)
        ir = ir_nominal * min(1, cooling_load / cooling_output) * number(signals.get("Infrared"), 1) if cooling_output else None
        if any(finite((i.get('Emission') or {}).get('Em', {}).get('Maximum')) is None for i in signal_items):
            em = None
        if any(finite((i.get('Emission') or {}).get('Ir')) is None for i in signal_items):
            ir = None
        metrics = {name: sum(w[name] for w in weapons) for name in
                   ("alpha", "burst_dps", "sustained_dps", "duration_dps", "damage_over_duration", "distortion_alpha", "distortion_burst_dps")}
        metrics.update(em=em, ir=ir, shield_hp=shield_hp, shield_regen=shield_regen,
                       pitch=rates.get("Pitch"), yaw=rates.get("Yaw"), roll=rates.get("Roll"),
                       minimum_weapon_range=None if any(finite(w['range_m']) is None for w in weapons) else min((w['range_m'] for w in weapons), default=0),
                       minimum_projectile_speed=None if any(finite(w['projectile_speed_m_s']) is None for w in weapons) else min((w['projectile_speed_m_s'] for w in weapons), default=0),
                       scm_speed=speed.get("Scm"), max_speed=speed.get("Max"),
                       cargo_scu=self.ship.get("Cargo"),
                       hull_hp=self.ship.get("Health"), armor_hp=armor.get("Health"),
                       handling=(rates["Pitch"] + rates["Yaw"]) / 2 if rates.get("Pitch") is not None and rates.get("Yaw") is not None else None)
        reference_damage, reference_metrics = aggregate_references(weapons, self.catalogue.reference_targets,
                                                                   unavailable=self.combat_hold)
        metrics.update(reference_metrics)
        stealth = stealth_profile(self.ship, em, ir)
        handling = handling_profile(self.ship, rates, boosted, speed)
        metrics.update(signature=stealth["ranking_signal"], maneuverability_score=handling["score"])
        radars = [{"name": display_name(i), "id": i["ClassName"], "sensitivity": (i.get("Radar") or {}).get("Sensitivity"),
                   "aim_assist": (i.get("Radar") or {}).get("AimAssist"), "pips": pips.get(k)}
                  for k, i in items.items() if kind(i) == "Radar" and (not stealth_mode or pips.get(k, 0))]
        return {"ship": {"id": self.ship["ClassName"], "name": self.ship["Name"], "role": self.ship.get("Role")},
                "model_version": MODEL_VERSION, "data": self.catalogue.manifest,
                "status": "experimental", "feasible": not violations, "violations": violations,
                "scenario": {"mode": "SCM", "duration_seconds": duration, "power_profile": profile, "crew": "selected gun stations" if self.fight_ports is not None else "pilot only"},
                "metrics": metrics, "weapons": weapons, "reference_damage": reference_damage, "missiles": self.missiles,
                "pilot_controllable_turrets": self.pilot_controllable_turrets,
                "shield_configuration": {
                    "hp_basis": "all_fitted",
                    "active_limit": (self.ship.get("PowerPools") or {}).get("Shield", {}).get("Size"),
                    "selection": ("All fitted generators add HP. Only generators with power recharge shields."
                                  if stealth_mode else "First installed generators in export loadout order are active. All fitted generators add HP; spares add no regeneration or operating costs."),
                    "active": [{"port": k, "name": display_name(i), "id": i['ClassName']}
                               for k, i in items.items() if kind(i) == 'Shield' and (not stealth_mode or pips.get(k, 0))],
                    "spares": [{"port": k, "name": display_name(p), "id": p['ClassName']}
                               for k, (p, _) in self.ports.items() if k in self.spare_shields]},
                "flight": {"rated": rates, "boosted_rated": boosted, "speeds_m_s": speed},
                "cross_section": self.ship.get("CrossSection"),
                "stealth": {**stealth, "own_radars": radars}, "maneuverability": handling,
                "power": {"available": available, "used": used, "consumed": consumed, "allocation": pips, "bounds": bounds},
                "cooling": {"demand": cooling_load, "available": cooling_output},
                "loadout": [{"port": k, "hardpoint": self.ports[k][0]["HardpointName"],
                             "path": self.ports[k][0].get("Path", [self.ports[k][0]["HardpointName"]]), "size": i.get("Size"),
                             "id": i["ClassName"], "name": display_name(i), "type": kind(i),
                             "changed": i["ClassName"] != self.stock.get(k)} for k, i in fitted.items()],
                "swaps": {k: i["ClassName"] for k, i in fitted.items() if i["ClassName"] != self.stock.get(k)},
                "equipment": {**self.stock, **swaps}, "mounts": dict(self.mounts),
                **({"fight_ports":self.fight_ports} if self.fight_ports is not None else {}),
                "assumptions": [*ASSUMPTIONS, self.combat_hold] if self.combat_hold else list(ASSUMPTIONS)}
