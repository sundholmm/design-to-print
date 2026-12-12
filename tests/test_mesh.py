import unittest

from dtp.mesh import FACET, cross, inspect, subtract

O, X, Y, Z = (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)
FACES = [(O, Y, X), (O, X, Z), (O, Z, Y), (X, Y, Z)]


def binary(faces):
    buf = bytearray(80) + len(faces).to_bytes(4, 'little')
    for a, b, c in faces:
        n = cross(subtract(b, a), subtract(c, a))
        buf.extend(FACET.pack(*n, *a, *b, *c, 0))
    return bytes(buf)


def report(data):
    return inspect(data, (1, 1, 1), 0, 1/6, 1e-8)


class MeshTests(unittest.TestCase):
    def test_tetrahedron(self):
        self.assertEqual(report(binary(FACES))['errors'], [])
        errors = inspect(binary(FACES), (2, 1, 1), .1, 1, .1)['errors']
        self.assertEqual(errors, ['signed volume', 'extents'])

    def test_broken(self):
        self.assertIn('unpaired_or_nonmanifold', report(binary(FACES[:-1]))['errors'])
        self.assertIn('winding_conflicts', report(binary([(O, X, Y)] + FACES[1:]))['errors'])
        self.assertIn('degenerate', report(binary(FACES + [(O, O, O)]))['errors'])
        shifted = [[(x+2, y, z) for x, y, z in face] for face in FACES]
        self.assertEqual(report(binary(FACES + shifted))['shells'], 2)

    def test_invalid(self):
        for data in (b'', binary(FACES)[:-1], binary([((float('nan'), 0, 0), X, Z)])):
            with self.assertRaises(ValueError):
                report(data)
        with self.assertRaises(ValueError):
            inspect(binary(FACES), (1, 1, 1), float('nan'), 1, 0)
