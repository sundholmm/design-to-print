from importlib.util import find_spec
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from tests.test_mesh import binary, FACES

BASE = all(find_spec(p) for p in ('numpy','PIL','shapely'))
EXTRAS = all(find_spec(p) for p in ('trimesh','scipy','manifold3d'))


@unittest.skipUnless(BASE, 'optional preview environment')
class CrossChecks(unittest.TestCase):
    def test_explicit_request_does_not_fall_back(self):
        from dtp.screen import analyze
        with patch.dict(sys.modules, {'manifold3d':None}):
            with self.assertRaisesRegex(ValueError, 'install.sh --engineering'):
                analyze(binary(FACES),crosscheck=True)
            self.assertNotIn('crosscheck',analyze(binary(FACES))[0])

    @unittest.skipUnless(EXTRAS, 'optional engineering environment')
    def test_checked_screen(self):
        from dtp.screen import analyze
        raw = (Path(__file__).resolve().parents[1]/'examples/bracket/model.stl').read_bytes()
        original = analyze(raw)[0]
        checked = analyze(raw,crosscheck=True)[0]
        secondary = checked.pop('crosscheck')
        self.assertEqual(original,checked)
        self.assertEqual(secondary['shells'],1)
        self.assertEqual(secondary['genus'],2)
        for value in secondary['volumes_mm3'].values():
            self.assertAlmostEqual(original['topology']['signed_mm3'],value,places=7)

    @unittest.skipUnless(EXTRAS, 'optional engineering environment')
    def test_disagreement(self):
        import numpy as np
        from dtp.crosscheck import verify
        vertices, ids = np.unique(np.array(FACES,dtype=float).reshape(-1,3),axis=0,return_inverse=True)
        reference = dict(triangles=4,shells=1,signed_mm3=1/6)
        for key in reference:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(vertices,ids.reshape(-1,3),reference | {key:0})
        with self.assertRaisesRegex(ValueError,'Trimesh'):
            verify(vertices,ids.reshape(-1,3)[:-1],reference)
