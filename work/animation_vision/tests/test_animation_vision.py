import sys
import types
import unittest
from pathlib import Path

# Import animation_vision without requiring bpy/PIL for pure parsing unit tests.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


class ArgStub:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class TestParsing(unittest.TestCase):
    def test_frames_parse(self):
        from animation_vision import frames_parse
        self.assertEqual(frames_parse('all', 10, 1, 0), list(range(11)))
        self.assertEqual(frames_parse('all', 5, 2, 1), [1, 3, 5])
        self.assertEqual(frames_parse('2,4.5,6:10:2', 20, 1, 0), [2.0, 4.5, 6.0, 8.0, 10.0])

    def test_angle_specs_default_orbit8(self):
        from animation_vision import angle_specs
        a = ArgStub(views='', orbit=0, elevations_list=[20.0])
        specs = angle_specs(a)
        self.assertEqual(len(specs), 8)
        self.assertEqual(sorted(round(s['az']) for s in specs),
                         [-135, -90, -45, 0, 45, 90, 135, 180])

    def test_angle_specs_all_angles(self):
        from animation_vision import angle_specs
        a = ArgStub(views='all_angles', orbit=0, elevations_list=[20.0])
        specs = angle_specs(a)
        self.assertEqual(len(specs), 26)  # 8x3 + top + bottom
        self.assertIn('top', [s['name'] for s in specs])

    def test_angle_specs_explicit(self):
        from animation_vision import angle_specs
        a = ArgStub(views='front,45:15', orbit=0, elevations_list=[20.0])
        specs = angle_specs(a)
        self.assertEqual(len(specs), 2)
        self.assertEqual((specs[0]['az'], specs[0]['el']), (0.0, 0.0))
        self.assertEqual((specs[1]['az'], specs[1]['el']), (45.0, 15.0))


if __name__ == '__main__':
    unittest.main()
