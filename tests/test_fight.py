"""The fight measure's rules on made-up ships: can it hurt, can it hit, who picks the distance, who lasts."""
import math
import unittest
from unittest.mock import patch

from citizensolver.fight import (
    Measure,
    about,
    article,
    between,
    damage_time,
    duel,
    kill_time,
    lands,
    many,
    short,
)


def ship(**changes):
    base = {'key': 'A', 'name': 'Test Ship', 'role': 'Light Fighter', 'career': 'Combat', 'size': 2, 'seats': 1, 'player': True,
            'box': (20.0, 15.0, 5.0), 'scm': 200.0, 'boost': 500.0, 'turn': 60.0, 'thrust': 300.0,
            'shield': 0.0, 'refill': 0.0, 'refill_wait': 0.0, 'soak': 0.0, 'soak_resist': 0.0,
            'armor': 0.0, 'stop': {'p': 0.0, 'e': 0.0}, 'cut': {'p': 1.0, 'e': 1.0}, 'wear': {'p': 1.0, 'e': 1.0},
            'vital': 1000.0, 'hull': 5000.0, 'assist': 0.0, 'power': 1.0, 'guns': []}
    return {**base, **changes}


def weapon(p=0.0, e=0.0, rate=10.0, speed=1000.0, reach=3000.0):
    return {'name': 'gun', 'kind': 'Laser Repeater', 'p': p, 'e': e, 'pellets': 1, 'rate': rate, 'duty': 1.0,
            'speed': speed, 'reach': reach, 'ammo': None, 'sold': True}


def mounted(w, arc=0.0, swing=0.0, turret=False):
    return {'id': 'gun', 'w': w, 'arc': arc, 'swing': swing, 'turret': turret, 'duty': 1.0}


class Rules(unittest.TestCase):
    def test_shield_recharges_after_its_downed_delay_during_a_weapon_pause(self):
        target = ship(shield=100, vital=50, refill=100, downed_wait=4, refill_wait=1)
        # After one second of fire the shield is down. A five-second pause
        # restores it, so the next half-second of fire only damages the shield.
        shots = [(100, 1, 1, 'e')]
        windows = [(1.01, shots), (6.01, []), (6.51, shots)]
        self.assertTrue(math.isinf(damage_time(target, windows)))
        target['downed_wait'] = 6
        self.assertAlmostEqual(damage_time(target, windows), 6.50)

    def test_a_shot_under_the_armor_threshold_does_nothing(self):
        target = ship(armor=1000.0, stop={'p': 50.0, 'e': 50.0})
        self.assertTrue(math.isinf(kill_time([mounted(weapon(p=40))], target, [1.0])))
        self.assertAlmostEqual(kill_time([mounted(weapon(p=60))], target, [1.0]), 1000 / 600)

    def test_lasers_wait_for_the_shield_and_bullets_pass_in_part(self):
        target = ship(shield=1000.0, soak=.45)
        laser = kill_time([mounted(weapon(e=100))], target, [1.0])
        bullet = kill_time([mounted(weapon(p=100))], target, [1.0])
        self.assertAlmostEqual(laser, 2.0, places=6, msg='a second to take the shield down, a second for the hull')
        self.assertLess(bullet, laser, 'part of each bullet reaches the hull while the shield stands')

    def test_rocket_magazine_is_shared_across_shield_hull_and_successive_targets(self):
        pod = mounted({**weapon(p=150, rate=1), 'rocket': True, 'ammo': 18})
        target = ship(shield=900, vital=1800)
        # Physical hits pass an unabsorbing shield. Twelve rockets finish the first target.
        self.assertEqual(kill_time([pod], target, [1]), 12)
        self.assertTrue(math.isinf(kill_time([pod], target, [1], fired_for=12)))
        # A second gun keeps firing after the pod empties.
        other = mounted(weapon(p=10, rate=1))
        self.assertAlmostEqual(kill_time([pod, other], ship(vital=3000), [1, 1]), 30)
        # When the shield absorbs physical hits, the pod can run out partway through a shield band.
        heavy = ship(shield=20000, vital=2001, soak=.7)
        self.assertTrue(math.isinf(kill_time([pod], heavy, [1])))
        self.assertAlmostEqual(kill_time([pod], ship(vital=2700), [1]), 18)
        self.assertTrue(math.isinf(kill_time([pod], ship(vital=2701), [1])))

    def test_finite_gun_spends_rounds_on_misses_at_its_own_firing_cadence(self):
        gun = mounted({**weapon(p=100, rate=10), 'ammo': 10})
        gun['duty'] = .5
        target = ship(vital=600)
        self.assertAlmostEqual(kill_time([gun], target, [1]), 1.2)
        self.assertTrue(math.isinf(kill_time([gun], target, [.5])))
        self.assertAlmostEqual(kill_time([gun], ship(vital=500), [.5]), 2)
        for rounds in (0, 1):
            gun['w']['ammo'] = rounds
            self.assertTrue(math.isinf(kill_time([gun], target, [1])))

    def test_mixed_fit_keeps_its_energy_rate_after_the_ballistic_gun_empties(self):
        ballistic = mounted({**weapon(p=32), 'ammo': 1})
        laser = mounted(weapon(e=10))
        target = ship(vital=300)
        self.assertAlmostEqual(kill_time([ballistic, laser], target, [1, 1]), 2.68)
        self.assertAlmostEqual(kill_time([ballistic, laser], target, [1, 1], fired_for=.1), 3)
        self.assertAlmostEqual(kill_time([ballistic, laser], target, [.5, 1]), 2.84)

    def test_bounty_escorts_and_target_share_one_finite_magazine(self):
        attacker = ship(vital=100)
        target = ship(key='T')
        escort = ship(key='E', vital=60, guns=[
            {'who':'pilot', 'stock':'escort_gun', 'port':'gun', 'arc':0, 'swing':0}])
        model = Measure({'T':target, 'E':escort}, {'escort_gun':weapon(e=4, rate=1)})
        laser = mounted(weapon(e=10, rate=1))
        for rocket in (False, True):
            with self.subTest(rocket=rocket), patch('citizensolver.fight.lands', return_value=1):
                finite = mounted({**weapon(p=50, rate=1), 'ammo':1, 'rocket':rocket})
                result = model.contract_time(attacker, [finite, laser], 'T', 'E', 2, detail=True)
            # First escort takes 1s, second 6s, then the main target 100s, plus three lineups.
            self.assertEqual(result, (137, {'stretched':False, 'dry':True}))

    def test_bounty_requires_survival_and_prefers_a_slower_survivable_range(self):
        attacker = ship(vital=100)
        target = ship(key='T', vital=100, guns=[
            {'who': 'pilot', 'stock': 'target_gun', 'port': 'gun', 'arc': 0, 'swing': 0}])
        model = Measure({'T': target}, {'target_gun': weapon(e=20, rate=1)})
        guns = [mounted(weapon(e=10, rate=1))]

        def hit(shooter, gun, defender, distance, dodge, **kwargs):
            if distance == 350:
                return 1
            return .25 if shooter['key'] == 'A' else 0

        with patch('citizensolver.fight.lands', side_effect=hit):
            with patch.dict('citizensolver.fight.P', ai_distances=[350]):
                self.assertEqual(model.contract_time(attacker, guns, 'T', 'T', 0, detail=True),
                                 (40, {'stretched': True, 'dry': False}))
                self.assertTrue(math.isinf(model.contract_time(attacker, guns, 'T', 'T', 0)))
            with patch.dict('citizensolver.fight.P', ai_distances=[350, 500]):
                self.assertEqual(model.contract_time(attacker, guns, 'T', 'T', 0, detail=True),
                                 (50, {'stretched': False, 'dry': False}))

    def test_dodging_lowers_the_share_of_shots_that_land(self):
        a, t, gun = ship(), ship(key='B'), mounted(weapon(e=10, speed=800))
        self.assertGreater(lands(a, gun, t, 1000, 0.0), lands(a, gun, t, 1000, 1.0))

    def test_out_turned_the_pilots_guns_get_no_shots_while_a_manned_turret_fires(self):
        slow, quick = ship(turn=20.0), ship(key='B', turn=90.0, scm=300.0, thrust=800.0)
        self.assertEqual(lands(slow, mounted(weapon(e=10)), quick, 100, 1.0), 0.0)
        self.assertGreater(lands(slow, mounted(weapon(e=10), arc=180.0, swing=95.0, turret=True), quick, 100, 1.0), 0.0)

    def test_the_faster_ship_picks_the_distance(self):
        fast, slow = ship(boost=600.0), ship(key='B', boost=500.0)
        guns = [mounted(weapon(e=20, speed=1500))]
        lead, say, best, worst, _ = duel(fast, guns, slow, guns, detail=True)
        self.assertEqual(say, 1.0)
        self.assertAlmostEqual(lead, best[3])
        lead, say, best, worst, _ = duel(slow, guns, fast, guns, detail=True)
        self.assertEqual(say, 0.0)
        self.assertAlmostEqual(lead, worst[3])

    def test_swapping_the_same_duel_keeps_one_winner_and_reciprocal_leads(self):
        a, b = ship(boost=500), ship(key='B', boost=460)
        guns = [mounted(weapon(e=15, speed=1300))]
        other = [mounted(weapon(e=18, speed=1150))]
        forward, choice, *_, ranges = duel(a, guns, b, other, detail=True)
        reverse, reverse_choice, *_, mirror = duel(b, other, a, guns, detail=True)
        self.assertAlmostEqual(choice + reverse_choice, 1)
        self.assertAlmostEqual(forward * reverse, 1)
        self.assertGreater(forward, 1)
        self.assertLess(reverse, 1)
        for (distance, first, second, lead), (reverse_distance, reverse_first, reverse_second, reverse_lead) in zip(ranges, mirror):
            self.assertEqual((distance, first, second), (reverse_distance, reverse_second, reverse_first))
            self.assertAlmostEqual(lead * reverse_lead, 1)
        self.assertEqual(duel(a, guns, a, guns), 1)

    def test_a_duel_over_ten_minutes_has_no_result(self):
        tough = ship(vital=1e9)
        guns = [mounted(weapon(e=1, rate=1))]
        self.assertEqual(duel(tough, guns, ship(key='B', vital=1e9), guns), 1.0)

    def test_a_win_over_a_strong_fighter_counts_for_more(self):
        # A beats B and C, B beats C. D beats only A; E beats only C.
        leads = {'A': {'B': 2.0, 'C': 2.0}, 'B': {'A': .5, 'C': 2.0}, 'C': {'A': .5, 'B': .5},
                 'D': {'A': 2.0, 'B': .5, 'C': .5}, 'E': {'A': .5, 'B': .5, 'C': 2.0}}
        share, _ = Measure({}, {}).won(leads, ['A', 'B', 'C'])
        self.assertGreater(share['A'], share['B'])
        self.assertGreater(share['B'], share['C'])
        self.assertGreater(share['D'], share['E'], 'beating the strongest fighter counts for more')

    def test_a_shared_turret_transfers_aim_without_adding_or_losing_guns(self):
        pilot = {'who': 'pilot', 'stock': 'gun', 'port': 'wing', 'arc': 10, 'swing': 80}
        shared = {**pilot, 'port': 'top.left', 'station': 'top', 'gunner_mount': (120, 50)}
        model = Measure({}, {'gun': weapon(e=100)})
        craft = ship(guns=[pilot, shared, {**shared, 'port': 'top.right'}], power=1)
        solo, crew = model.fit(craft), model.fit(craft, friends=1)
        self.assertEqual(model.turrets(craft), 1)
        self.assertEqual([g['port'] for g in solo], [g['port'] for g in crew])
        self.assertFalse(any(g['turret'] for g in solo))
        self.assertEqual([(g['port'], g['arc']) for g in crew if g['turret']], [('top.left', 120), ('top.right', 120)])

    def test_the_words_stay_vague(self):
        self.assertEqual(about(3.2), 'about 3 seconds')
        self.assertEqual(about(70), 'about a minute')
        self.assertEqual(about(400), 'a few minutes')
        self.assertEqual(between(5.5, 9), '5 to 10 seconds')
        self.assertEqual(between(30, 70), '30 seconds to a minute')
        self.assertEqual(between(9, 11), 'about 10 seconds')
        self.assertEqual(many(.75), 'three fighters in four')
        self.assertEqual(many(1.0, 'ship'), 'every ship')
        self.assertEqual(f'{article(short("Anvil F7C Hornet Mk II"))} {short("Anvil F7C Hornet Mk II")}', 'an F7C Hornet Mk II')
        self.assertEqual(article('Redeemer'), 'a')


if __name__ == '__main__':
    unittest.main()
