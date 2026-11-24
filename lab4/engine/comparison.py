from fractions import Fraction

from engine.grid import TraceTarget
from engine.raster import dda_line, step_line


def compare_lines(x0, y0, x1, y1):
    count = max(abs(x1 - x0), abs(y1 - y0))
    leading_x = abs(x1 - x0) >= abs(y1 - y0)
    traces = []
    for function in (step_line, dda_line):
        records = []
        function(TraceTarget(), x0, y0, x1, y1,
                 trace=lambda i, x, y, px, py: records.append((i, x, y, px, py)))
        traces.append(records)
    rows = []
    for left, right in zip(*traces):
        index = left[0]
        ratio = Fraction(index, count) if count else Fraction(0)
        ideal_x = Fraction(x0) + (x1 - x0) * ratio
        ideal_y = Fraction(y0) + (y1 - y0) * ratio
        row = {"index": index, "ideal": (ideal_x, ideal_y)}
        for name, record in (("step", left), ("dda", right)):
            _, x, y, px, py = record
            numeric = (Fraction.from_float(x) - ideal_x,
                       Fraction.from_float(y) - ideal_y)
            quantization = (Fraction(px) - Fraction.from_float(x),
                            Fraction(py) - Fraction.from_float(y))
            row[name] = {
                "raw": (x, y),
                "pixel": (px, py),
                "numeric": numeric,
                "rounding": quantization,
                "geometric": (Fraction(px) - ideal_x, Fraction(py) - ideal_y),
            }
        row["different"] = row["step"]["pixel"] != row["dda"]["pixel"]
        row["leading_x"] = leading_x
        rows.append(row)
    return rows
