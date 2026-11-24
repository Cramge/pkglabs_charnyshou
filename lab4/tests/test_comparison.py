import unittest
from fractions import Fraction

from engine.comparison import compare_lines
from engine.grid import TraceTarget
from engine.raster import dda_line, step_line


class ComparisonTests(unittest.TestCase):
    def test_actual_float_difference(self):
        rows = compare_lines(0, 0, 12, 10)
        differences = [row for row in rows if row["different"]]
        self.assertEqual([9], [row["index"] for row in differences])
        row = rows[9]
        self.assertEqual(Fraction(15, 2), row["ideal"][1])
        self.assertEqual((9, 8), row["step"]["pixel"])
        self.assertEqual((9, 7), row["dda"]["pixel"])
        self.assertEqual(0, row["step"]["numeric"][1])
        self.assertLess(row["dda"]["numeric"][1], 0)

    def test_exact_binary_increment_has_same_raster(self):
        rows = compare_lines(0, 0, 8, 3)
        self.assertFalse(any(row["different"] for row in rows))
        self.assertTrue(all(value == 0 for row in rows for name in ("step", "dda")
                            for value in row[name]["numeric"]))

    def test_trace_matches_drawn_pixels(self):
        for endpoint in ((12, 10), (10, 12), (-10, 12), (-12, 10),
                         (-12, -10), (-10, -12), (10, -12), (12, -10), (0, 0)):
            rows = compare_lines(0, 0, *endpoint)
            for name, function in (("step", step_line), ("dda", dda_line)):
                target = TraceTarget()
                function(target, 0, 0, *endpoint)
                self.assertEqual([(x, y) for x, y, _ in target.points],
                                 [row[name]["pixel"] for row in rows])
                self.assertEqual((0, 0), rows[0][name]["pixel"])
                self.assertEqual(endpoint, rows[-1][name]["pixel"])

    def test_error_decomposition_is_exact(self):
        for coordinates in ((0, 0, 12, 10), (-7, -3, 17, 14), (12, 10, 0, 0)):
            for row in compare_lines(*coordinates):
                for name in ("step", "dda"):
                    for axis in (0, 1):
                        self.assertEqual(row[name]["geometric"][axis],
                                         row[name]["rounding"][axis] + row[name]["numeric"][axis])

    def test_degenerate_trace(self):
        rows = compare_lines(3, -2, 3, -2)
        self.assertEqual(1, len(rows))
        self.assertEqual((3, -2), rows[0]["step"]["pixel"])
        self.assertFalse(rows[0]["different"])


if __name__ == "__main__":
    unittest.main()
