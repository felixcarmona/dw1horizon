"""pace._lowest: the y column of a bone's points under its world matrix, bit for bit what the full matrix product gives."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'field_animations'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numeric as np
from models.field_animations import pace


def full(points, world):
    """What _floors computed before: the whole product, then the y column."""
    v = np.array(points)[:, :3]
    w = np.array(world)
    return float((v @ w[:3, :3].T + w[:3, 3])[:, 1].max())


def scalar(rng):
    kind = rng.randrange(8)
    if kind == 0: return rng.uniform(-1, 1)
    if kind == 1: return rng.uniform(-4096, 4096) / 4096
    if kind == 2: return rng.choice([0.0, -0.0, 1.0, -1.0, 1e-300, -1e-300, 1e300, 5e-324, 0.1, 1 / 3])
    if kind == 3: return rng.uniform(-1e6, 1e6)
    if kind == 4: return rng.uniform(-1, 1) * 10 ** rng.randrange(-12, 12)
    if kind == 5: return float(rng.randrange(-40000, 40000))
    return rng.uniform(-3, 3)


def vertex(rng):
    kind = rng.randrange(4)
    if kind == 0: return [rng.randrange(-32768, 32768) for _ in range(3)]
    if kind == 1: return [rng.choice([-32768, 32767, 0, 1, -1]) for _ in range(3)]
    if kind == 2: return [rng.randrange(-300, 300) for _ in range(3)]
    return [float(rng.randrange(-5000, 5000)) + rng.choice([0, .5, .25]) for _ in range(3)]


class Lowest(unittest.TestCase):
    def test_same_bits_as_the_matrix_product(self):
        rng = random.Random(1969)
        for case in range(6000):
            points = [vertex(rng) for _ in range(rng.choice([1, 2, 3, 7, 40]))]
            world = [[scalar(rng) for _ in range(3)] + [rng.choice([scalar(rng), rng.randrange(-3000, 3000)])]
                     for _ in range(3)] + [[0, 0, 0, 1]]
            if case % 3 == 0:                     # a rotation that is exact in 1/4096 steps, like the tool's own poses
                world[1][:3] = [rng.randrange(-4096, 4097) / 4096 for _ in range(3)]
            want = full(points, world)
            got = pace._lowest([tuple(p) for p in points], world)
            self.assertEqual(repr(got), repr(want), (points, world))

    def test_the_extra_column_comes_from_the_second_row(self):
        world = [[9, 9, 9, 9], [0.0, 1.0, 0.0, 5], [9, 9, 9, 9], [0, 0, 0, 1]]
        self.assertEqual(pace._lowest([(1, 2, 3), (4, -7, 5)], world), 7.0)


if __name__ == '__main__':
    unittest.main()
