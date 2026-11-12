"""Offline coverage of exact-identity picture metadata; never fetches imagery."""
import unittest

from citizensolver.market import normalize


class ShipPictures(unittest.TestCase):
    def test_exact_fleetyards_picture_uses_small_image_and_preserves_prices(self):
        row={'scIdentifier':'EXACT','pledgePrice':100,
             'availability':{'soldAt':[{'location':'Shop','price':500}]},
             'media':{'angledViewColored':{'contentType':'image/webp',
                       'smallUrl':'https://api.fleetyards.net/small.webp',
                       'url':'https://api.fleetyards.net/large.webp'}}}
        records=normalize([row,{'scIdentifier':'EXACT_VARIANT'}])
        self.assertEqual(records['exact']['image_url'],'https://api.fleetyards.net/small.webp')
        self.assertEqual((records['exact']['auec'],records['exact']['usd']),(500,100))
        self.assertIsNone(records['exact_variant']['image_url'])

    def test_missing_or_unsafe_picture_stays_unknown(self):
        for url,kind in [('javascript:alert(1)','image/png'),('https://other.example/ship.png','image/png'),
                         ('https://api.fleetyards.net/ship.pdf','application/pdf'),
                         ('https://user:pass@api.fleetyards.net/ship.png','image/png')]:
            with self.subTest(url=url):
                row={'scIdentifier':'EXACT','media':{'angledView':{'url':url,'contentType':kind}}}
                self.assertIsNone(normalize([row])['exact']['image_url'])
