import json
from pathlib import Path
import tempfile
import unittest

try:
    from dtp.preview import section, compare, generate
except ModuleNotFoundError as e:
    if e.name not in ('shapely', 'PIL', 'numpy'):
        raise
    section = None

EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


@unittest.skipIf(section is None, 'optional preview environment')
class PreviewTests(unittest.TestCase):
    def test_reject_bad_facets(self):
        from tests.test_mesh import binary, FACES
        from struct import pack_into
        raw = bytearray(binary(FACES))
        with self.assertRaises(ValueError):
            section(raw[:-1],.5)
        with self.assertRaises(ValueError):
            section(binary(FACES[:-1]),.5)
        pack_into('<f',raw,84,float('nan'))
        with self.assertRaisesRegex(ValueError,'Nonfinite'):
            section(raw,.5)

    def test_detail(self):
        shape = section((EXAMPLES/'detail/model.stl').read_bytes(), 1.01)
        self.assertAlmostEqual(shape.area, 36, places=4)
        wide = compare(shape, 0, .42)[2]
        narrow = compare(shape, 0, .32)[2]
        self.assertGreater(wide['uncovered_mm2'], narrow['uncovered_mm2'])
        self.assertGreater(compare(shape, .1, .42)[2]['area_mm2'], 36)
        with self.assertRaises(ValueError):
            compare(shape, 0, 0)

    def test_coupon(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp)/'model.stl'
            sample.write_bytes((EXAMPLES/'coupon/model.stl').read_bytes())
            self.assertEqual(compare(section(sample.read_bytes(), 1.01), 0, .4)[2]['holes'], 3)
            out = generate(sample, 1.01, [(0, .4), (10, .4)])
            review = json.loads((out/'comparison.json').read_text())['quality']
            self.assertEqual(review['original']['holes'], 3)
            self.assertEqual(review['variants'][0]['hole_change'], 0)
            self.assertLess(review['variants'][1]['hole_change'], 0)
            self.assertTrue((out/'comparison.png').read_bytes().startswith(b'\x89PNG'))
            with self.assertRaises(ValueError):
                generate(sample, 1.01, [(0,.4)], [0,0,1,1])
            with self.assertRaises(ValueError):
                section(sample.read_bytes(), 100)
            with self.assertRaises(ValueError):
                section(sample.read_bytes(), 0)
