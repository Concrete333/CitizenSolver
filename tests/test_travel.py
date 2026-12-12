import unittest
from types import SimpleNamespace

from citizensolver.travel import quantum_comparison


def drive(name, rate, speed, spool, *, size=1, subtype='UNDEFINED', **extra):
    return {'ClassName': name, 'Name': name, 'Size': size, 'Type': f'QuantumDrive.{subtype}',
            'QuantumDrive': {'FuelRate': rate, 'StandardJump': {'DriveSpeed': speed, 'SpoolUpTime': spool}},
            **extra}


class QuantumComparison(unittest.TestCase):
    def setUp(self):
        self.port = {'PortId': 'drive', 'ClassName': 'Fitted', 'Type': 'QuantumDrive.UNDEFINED',
                     'Editable': True, 'MinSize': 1, 'MaxSize': 1,
                     'CompatibleTypes': [{'Type': 'QuantumDrive', 'SubTypes': ['QDrive']}]}
        self.ship = {'QuantumTravel': {'FuelCapacity': 600, 'Range': 60_000_000_000},
                     'Loadout': [self.port, {'PortId': 'tank', 'ClassName': 'Tank', 'UUID': 'tank-id',
                                            'Type': 'QuantumFuelTank.QuantumFuel'}]}
        self.catalogue = SimpleNamespace(items={
            'Fitted': drive('Fitted', 1e-8, 200e6, 5),
            'Alternative': drive('Alternative', 7.5e-9, 250e6, 4),
            'Tank': {'ClassName': 'Tank', 'UUID': 'tank-id', 'Type': 'QuantumFuelTank.QuantumFuel',
                     'QuantumFuelTank': {'Capacity': .6}},
        })

    def test_same_tank_range_and_port_restrictions(self):
        self.port['ExcludedTags'] = ['blocked']
        self.catalogue.items.update({
            'Oversize': drive('Oversize', 7.5e-9, 250e6, 4, size=2),
            'Bespoke': drive('Bespoke', 7.5e-9, 250e6, 4, subtype='Bespoke'),
            'Tagged': drive('Tagged', 7.5e-9, 250e6, 4, Tags=['$BLOCKED']),
            'Needs tag': drive('Needs tag', 7.5e-9, 250e6, 4, RequiredTags=['mount']),
            'Missing rate': drive('Missing rate', None, 250e6, 4),
            'Drive_TEST_01': drive('Drive_TEST_01', 7.5e-9, 250e6, 4),
            'Placeholder': drive('Placeholder', 7.5e-9, 250e6, 4, Name='<= PLACEHOLDER =>'),
        })
        comparison = quantum_comparison(self.catalogue, self.ship)
        self.assertEqual(comparison['port'], 'drive')
        self.assertEqual(comparison['tanks'], {'tank': 'Tank'})
        self.assertEqual(comparison['tank_scu'], .6)
        self.assertEqual(comparison['tank_units'], 600)
        self.assertEqual([row['id'] for row in comparison['choices']], ['Alternative', 'Fitted'])
        expected = [(80, 7.5, 250e6, 4), (60, 10, 200e6, 5)]
        for row, (range_gm, fuel, speed, spool) in zip(comparison['choices'], expected):
            self.assertAlmostEqual(row['range_gm'], range_gm)
            self.assertAlmostEqual(row['fuel_per_gm'], fuel)
            self.assertEqual(row['speed_m_s'], speed)
            self.assertEqual(row['spool_seconds'], spool)
        self.port['Editable'] = False
        self.assertEqual([row['id'] for row in quantum_comparison(self.catalogue, self.ship)['choices']], ['Fitted'])

    def test_missing_tank_or_conflicting_stock_range_withholds_comparison(self):
        self.ship['QuantumTravel']['Range'] = 600
        self.assertIn('stock quantum drive ratings', quantum_comparison(self.catalogue, self.ship)['reason'])
        self.catalogue.items.pop('Tank')
        self.assertIn('Quantum fuel capacity', quantum_comparison(self.catalogue, self.ship)['reason'])


if __name__ == '__main__':
    unittest.main()
