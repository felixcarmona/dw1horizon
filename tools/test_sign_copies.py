"""tools/check_sign_copies.py: a sign copy of a map that lost the Digimon list of content/maps is reported."""
import os
import shutil
import tempfile
import unittest

from tools import check_sign_copies as C

DISC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'extracted', 'MAP', 'MAP12', 'TWNA02.MAP')


@unittest.skipUnless(os.path.isfile(DISC), 'needs extracted/')
class SignCopies(unittest.TestCase):
    def build(self, copy):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        for sub, data in (('balance-maps/maps', None), ('lang-signs/es', copy)):
            p = os.path.join(d, sub, 'MAP/MAP12/TWNA02.MAP')
            os.makedirs(os.path.dirname(p))
            open(p, 'wb').write(data or open(DISC, 'rb').read())
        # the balance step's file has one more wild Digimon than the disc's
        m = C.dwmap.MapFile(open(DISC, 'rb').read())
        m.digimon.append(dict(m.digimon[0])); m.digimon_count += 1
        open(os.path.join(d, 'balance-maps/maps/MAP/MAP12/TWNA02.MAP'), 'wb').write(m.build())
        return d

    def test_a_copy_of_the_disc_file_is_reported(self):
        d = self.build(None)
        self.assertEqual(C.differences(d), [('lang-signs', 'es', 'MAP/MAP12/TWNA02.MAP', w) for w in ('digimon_count', 'digimon')])

    def test_a_copy_of_the_balance_file_passes(self):
        d = self.build(None)
        shutil.copy(os.path.join(d, 'balance-maps/maps/MAP/MAP12/TWNA02.MAP'), os.path.join(d, 'lang-signs/es/MAP/MAP12/TWNA02.MAP'))
        self.assertEqual(C.differences(d), [])


if __name__ == '__main__':
    unittest.main()
