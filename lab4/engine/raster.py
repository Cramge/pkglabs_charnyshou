import math


def nearest(value):
    return math.floor(value + 0.5)


def step_line(target, x0, y0, x1, y1, trace=None):
    dx, dy = x1 - x0, y1 - y0
    steps = max(abs(dx), abs(dy))
    put = target.set_pixel
    if not steps:
        put(x0, y0, 1.0)
        if trace is not None:
            trace(0, float(x0), float(y0), x0, y0)
    elif abs(dx) >= abs(dy):
        sign = 1 if dx > 0 else -1
        slope = dy / dx
        for index in range(abs(dx) + 1):
            x = x0 + sign * index
            raw_y = y0 + slope * (x - x0)
            y = nearest(raw_y)
            put(x, y, 1.0)
            if trace is not None:
                trace(index, float(x), raw_y, x, y)
    else:
        sign = 1 if dy > 0 else -1
        slope = dx / dy
        for index in range(abs(dy) + 1):
            y = y0 + sign * index
            raw_x = x0 + slope * (y - y0)
            x = nearest(raw_x)
            put(x, y, 1.0)
            if trace is not None:
                trace(index, raw_x, float(y), x, y)


def dda_line(target, x0, y0, x1, y1, trace=None):
    dx, dy = x1 - x0, y1 - y0
    steps = max(abs(dx), abs(dy))
    put = target.set_pixel
    if not steps:
        put(x0, y0, 1.0)
        if trace is not None:
            trace(0, float(x0), float(y0), x0, y0)
        return
    x, y = float(x0), float(y0)
    x_step, y_step = dx / steps, dy / steps
    for index in range(steps + 1):
        pixel_x, pixel_y = math.floor(x + 0.5), math.floor(y + 0.5)
        put(pixel_x, pixel_y, 1.0)
        if trace is not None:
            trace(index, x, y, pixel_x, pixel_y)
        x += x_step
        y += y_step


def bresenham_line(target, x0, y0, x1, y1):
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    put = target.set_pixel
    if dx >= dy:
        error = dx // 2
        for _ in range(dx + 1):
            put(x0,y0,1.0)
            x0 += sx
            error -= dy
            if error < 0:
                y0 += sy
                error += dx
    else:
        error = dy // 2
        for _ in range(dy + 1):
            put(x0,y0,1.0)
            y0 += sy
            error -= dx
            if error < 0:
                x0 += sx
                error += dy


def bresenham_circle(target, cx, cy, radius):
    if radius < 0:
        raise ValueError("Радиус не может быть отрицательным")
    x, y, error = 0, radius, 3 - 2 * radius
    put = target.set_pixel
    while x <= y:
        for xx, yy in ((x,y),(-x,y),(x,-y),(-x,-y),(y,x),(-y,x),(y,-x),(-y,-x)):
            put(cx + xx, cy + yy, 1.0)
        if error < 0:
            error += 4 * x + 6
        else:
            error += 4 * (x - y) + 10
            y -= 1
        x += 1


def wu_line(target, x0, y0, x1, y1):
    if x0 == x1 and y0 == y1:
        target.set_pixel(x0, y0, 1.0)
        return
    steep = abs(y1 - y0) > abs(x1 - x0)
    if steep:
        x0, y0, x1, y1 = y0, x0, y1, x1
    if x0 > x1:
        x0, y0, x1, y1 = x1, y1, x0, y0
    gradient = (y1 - y0) / (x1 - x0)
    put = target.set_pixel

    def plot(x, y, alpha):
        if steep:
            put(y, x, alpha)
        else:
            put(x, y, alpha)

    def fraction(value):
        return value - math.floor(value)

    first_x = nearest(x0)
    first_y = y0 + gradient * (first_x - x0)
    first_gap = 1 - fraction(x0 + 0.5)
    base = math.floor(first_y)
    plot(first_x, base, (1 - fraction(first_y)) * first_gap)
    plot(first_x, base + 1, fraction(first_y) * first_gap)
    last_x = nearest(x1)
    last_y = y1 + gradient * (last_x - x1)
    last_gap = fraction(x1 + 0.5)
    base = math.floor(last_y)
    plot(last_x, base, (1 - fraction(last_y)) * last_gap)
    plot(last_x, base + 1, fraction(last_y) * last_gap)
    intersection = first_y + gradient
    for x in range(first_x + 1, last_x):
        base = math.floor(intersection)
        part = fraction(intersection)
        plot(x, base, 1 - part)
        plot(x, base + 1, part)
        intersection += gradient


def castle_pitteway_line(target, x0, y0, x1, y1):
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    steep = dy > dx
    major, minor = (dy, dx) if steep else (dx, dy)
    if major == 0:
        target.set_pixel(x0, y0, 1.0)
        return
    a, b = major, minor
    while b:
        a, b = b, a % b
    repeats = a
    length, rise = major // repeats, minor // repeats
    pattern = [(i, (2 * rise * i + length) // (2 * length)) for i in range(length)]
    sx, sy = (1 if x1 >= x0 else -1), (1 if y1 >= y0 else -1)
    put = target.set_pixel
    for block in range(repeats):
        for u, v in pattern:
            u, v = block * length + u, block * rise + v
            if steep:
                put(x0 + sx * v, y0 + sy * u, 1.0)
            else:
                put(x0 + sx * u, y0 + sy * v, 1.0)
    put(x1, y1, 1.0)


def pitteway_ellipse(target, cx, cy, rx, ry):
    if rx < 0 or ry < 0:
        raise ValueError("Полуоси не могут быть отрицательными")
    if rx == 0 or ry == 0:
        bresenham_line(target, cx - rx, cy - ry, cx + rx, cy + ry)
        return
    a2, b2 = rx * rx, ry * ry
    x, y = 0, ry
    dx, dy = 0, 2 * a2 * y
    decision = 4 * b2 - 4 * a2 * ry + a2
    put = target.set_pixel

    def symmetry(x, y):
        put(cx + x, cy + y, 1.0)
        put(cx - x, cy + y, 1.0)
        put(cx + x, cy - y, 1.0)
        put(cx - x, cy - y, 1.0)

    while dx < dy:
        symmetry(x, y)
        x += 1
        dx += 2 * b2
        if decision < 0:
            decision += 4 * dx + 4 * b2
        else:
            y -= 1
            dy -= 2 * a2
            decision += 4 * dx - 4 * dy + 4 * b2
    decision = b2 * (2 * x + 1) ** 2 + 4 * a2 * (y - 1) ** 2 - 4 * a2 * b2
    while y >= 0:
        symmetry(x, y)
        y -= 1
        dy -= 2 * a2
        if decision > 0:
            decision += 4 * a2 - 4 * dy
        else:
            x += 1
            dx += 2 * b2
            decision += 4 * dx - 4 * dy + 4 * a2
    while x < rx:
        x += 1
        symmetry(x,0)


LINE_METHODS = {
    "Пошаговый": step_line,
    "ЦДА": dda_line,
    "Брезенхем — отрезок": bresenham_line,
    "Ву — сглаживание": wu_line,
    "Кастл—Питвей — отрезок": castle_pitteway_line,
}
CIRCLE_NAME = "Брезенхем — окружность"
ELLIPSE_NAME = "Питвей — эллипс / дуга"
METHODS = tuple(LINE_METHODS) + (CIRCLE_NAME, ELLIPSE_NAME)


class ArcTarget:
    def __init__(self, target, cx, cy, start, sweep):
        self.target, self.cx, self.cy = target, cx, cy
        self.start, self.sweep = start % 360, sweep

    def set_pixel(self, x, y, intensity=1.0):
        angle = math.degrees(math.atan2(y - self.cy, x - self.cx)) % 360
        if self.sweep >= 360 or (angle - self.start) % 360 <= self.sweep + 1e-9:
            self.target.set_pixel(x, y, intensity)


def draw(target, method, values):
    if method in LINE_METHODS:
        LINE_METHODS[method](target, *values[:4])
    elif method == CIRCLE_NAME:
        bresenham_circle(target, values[0], values[1], values[4])
    elif method == ELLIPSE_NAME:
        destination = target if values[8] >= 360 else ArcTarget(target, values[0], values[1], values[7], values[8])
        pitteway_ellipse(destination, values[0], values[1], values[5], values[6])
    else:
        raise ValueError("Неизвестный алгоритм")
