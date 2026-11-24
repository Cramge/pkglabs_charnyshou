from typing import Protocol


class IRasterTarget(Protocol):
    def set_pixel(self, x: int, y: int, intensity: float = 1.0) -> None: ...


class VirtualGrid:
    def __init__(self, width=257, height=257):
        if not 1 <= width <= 4097 or not 1 <= height <= 4097:
            raise ValueError("Размер растра должен быть от 1 до 4097")
        self.width, self.height = width, height
        self.origin_x, self.origin_y = width // 2, height // 2
        self.data = [bytearray(width) for _ in range(height)]

    def set_pixel(self, x, y, intensity=1.0):
        col, row = x + self.origin_x, self.origin_y - y
        if 0 <= col < self.width and 0 <= row < self.height:
            value = int(intensity * 255 + 0.5)
            if value > self.data[row][col]:
                self.data[row][col] = min(255, value)

    def clear(self):
        for row in self.data:
            row[:] = bytes(self.width)

    def pixels(self):
        for row, values in enumerate(self.data):
            for col, value in enumerate(values):
                if value:
                    yield col - self.origin_x, self.origin_y - row, value / 255


class TraceTarget:
    def __init__(self):
        self.points = []

    def set_pixel(self, x, y, intensity=1.0):
        if intensity > 0:
            self.points.append((x, y, min(1.0, max(0.0, intensity))))
