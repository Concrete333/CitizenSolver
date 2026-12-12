"""Synthetic data only. Tests never read the user's downloaded catalogue."""
import json
import tempfile
import unittest
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from citizensolver.catalogue import Catalogue

REVISION = "a" * 40


@contextmanager
def running_server(request_handler, *, join_timeout=5):
    """Serve one test on an available loopback port and always release it."""
    with ThreadingHTTPServer(("127.0.0.1", 0), request_handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join(timeout=join_timeout)


class CatalogueTestCase(unittest.TestCase):
    """Give each test a fresh catalogue and a mutable test ship."""

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.catalogue = fixture(self.root)
        self.ship = self.catalogue.ship("TEST_Ship")


def snapshot_source(ships, items):
    """Simulate the two JSON endpoints used by catalogue sync."""
    def read(url):
        return ships if url.endswith('/ships.json') else items

    return read


def item(name, typ, size=1, power=1, minimum=1, em=100, **extras):
    return {"ClassName": name, "Name": name, "Type": typ + ".Gun" if typ == "WeaponGun" else typ + ".UNDEFINED",
            "Size": size, "Emission": {"Em": {"Maximum": em}, "Ir": 0},
            "ResourceNetwork": {"Usage": {"Power": {"Minimum": minimum, "Maximum": power}}}, **extras}


def gun(name="laser", alpha=100, distortion=0, energy=True, ammo=100, size=1):
    g = item(name, "WeaponGun", size, power=2 if energy else .1, minimum=0 if energy else .1)
    g["Ammunition"] = {"Capacity": ammo if not energy else 0, "Speed": 1000, "Range": 2000, "ImpactDamage": {"Physical": 0 if energy else alpha, "Energy": alpha if energy else 0, "Thermal": 0, "Distortion": distortion}}
    g["Weapon"] = {"EffectiveRange": 2000,
                   "Modes": [{"FireType": "single", "RoundsPerMinute": 60, "AmmoPerShot": 1, "PelletsPerShot": 1,
                              "AlphaEnergy": alpha if energy else 0,
                              "AlphaPhysical": 0 if energy else alpha, "AlphaDistortion": distortion}]}
    if energy:
        g["Weapon"]["Capacitor"] = {"MaxAmmoLoad": 10, "MaxRegenPerSec": 2, "Cooldown": 2}
    return g


def fixture(folder):
    laser = gun()
    cannon = gun("cannon", alpha=180, energy=False, ammo=15)
    power = item("plant", "PowerPlant", power=0, minimum=0, em=1000)
    power["ResourceNetwork"]["Generation"] = {"Power": 12}
    quiet = item("quiet", "PowerPlant", power=0, minimum=0, em=200)
    quiet["ResourceNetwork"]["Generation"] = {"Power": 10}
    cooler = item("cooler", "Cooler")
    cooler["ResourceNetwork"]["Generation"] = {"Coolant": 100}
    cooler["Emission"]["Ir"] = 1000
    shield = item("shield", "Shield", power=3, Shield={"MaxShieldHealth": 1000, "MaxShieldRegen": 100})
    flight = item("flight", "FlightController", power=4,
                  Ifcs={"Pitch": 50, "Yaw": 40, "Roll": 120, "PitchBoosted": 60, "YawBoosted": 48, "RollBoosted": 144})
    items = [laser, cannon, power, quiet, cooler, shield, flight]
    fitted = [laser, power, cooler, shield, flight]
    ports = [{"PortId": f"p{n}", "HardpointName": f"slot{n}", "ClassName": i["ClassName"],
              "Type": i["Type"], "Editable": True, "MinSize": 1, "MaxSize": 1,
              "CompatibleTypes": [{"Type": i["Type"].split('.')[0]}], "Path": [f"slot{n}"]}
             for n, i in enumerate(fitted)]
    ports.append({'ClassName': 'quantum', 'Type': 'QuantumDrive.UNDEFINED', 'PortId': 'quantum', 'Editable': False})
    ship = {"ClassName": "TEST_Ship", "Name": "Test Ship", "Role": "Medium Fighter", "IsSpaceship": True,
            "Crew": 1, "Loadout": ports, "PowerPools": {"WeaponGun": {"Size": 4}, "Shield": {"Size": 2}},
            "ShieldHp": 1000, "Power": {"GenerationSegments": 12},
            "Weaponry": {"FixedWeapons": {"Weapons": [{"ClassName": "laser"}]}},
            "Armor": {"SignalMultipliers": {"Electromagnetic": 1, "Infrared": 1}},
            "CrossSection": {"X": 500, "Y": 200, "Z": 1000}}
    ship["FlightCharacteristics"] = {"Acceleration": {"Raw": {"Main": 80, "Retro": 40}}}
    root = Path(folder)
    snapshot = root / REVISION
    snapshot.mkdir()
    (snapshot / "ships.json").write_text(json.dumps([ship]), encoding="utf-8")
    (snapshot / "ship-items.json").write_text(json.dumps([{"stdItem": i} for i in items]), encoding="utf-8")
    (root / "manifest.json").write_text(json.dumps({"revision": REVISION, "game_version": "synthetic", "source": "test"}), encoding="utf-8")
    catalogue = Catalogue(root)
    market_fixture(catalogue)
    # Explicit independent reference cohort, without adding browseable fixture ships.
    from citizensolver.combat import reference_targets
    refs = {band: {"ClassName": band, "Size": size, "IsSpaceship": True,
            "Armor": {"Deflection": dict.fromkeys(("Physical", "Energy", "Thermal"), 1),
                      "DamageMultipliers": dict.fromkeys(("Physical", "Energy", "Thermal"), 1)}}
            for band, size in (("small", 2), ("medium", 3), ("large", 5))}
    catalogue.reference_targets = reference_targets(refs, {band: {"status": "player"} for band in refs})
    return catalogue


def market_fixture(catalogue):
    """Explicit reviewed identities and dated acquisition routes for synthetic ships."""
    for name in catalogue.ships:
        catalogue.reviewed_ships.setdefault(name, {'status':'player', 'evidence':'synthetic fixture'})
    return {'ships':{name.casefold():{'auec':1000, 'in_game_listing':True} for name in catalogue.ships}}
