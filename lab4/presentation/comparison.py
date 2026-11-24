import math
import tkinter as tk
from tkinter import messagebox, ttk

from engine.comparison import compare_lines
from engine.grid import VirtualGrid
from presentation.painter import GridPainter


EXAMPLES = {
    "Видимое расхождение": (0, 0, 12, 10),
    "Совпадающий растр": (0, 0, 8, 3),
    "Крутой отрезок": (0, 0, 10, 12),
    "Отрицательные координаты": (0, 0, -12, -10),
}


def coordinate_text(values):
    return "(" + "; ".join(format(float(value), ".17g") for value in values) + ")"


def error_text(values):
    return "(" + "; ".join(f"{float(value):+.3e}" for value in values) + ")"


class ComparisonView:
    def __init__(self, parent, source_values):
        self.parent = parent
        self.source_values = source_values
        self.values = [tk.IntVar(value=v) for v in EXAMPLES["Видимое расхождение"]]
        self.example = tk.StringVar(value="Видимое расхождение")
        self.index = tk.DoubleVar(value=12)
        self.zoom = tk.DoubleVar(value=24)
        self.show_ideal = tk.BooleanVar(value=True)
        self.summary = tk.StringVar()
        self.detail = tk.StringVar()
        self.progress = tk.StringVar()
        self.rows = []
        self.coordinates = (0, 0, 12, 10)
        self._selecting = False
        self._build()
        parent.after_idle(self.calculate)

    def _build(self):
        toolbar = ttk.Frame(self.parent)
        toolbar.pack(fill="x", pady=(0, 6))
        for label, variable in zip(("X₀", "Y₀", "X₁", "Y₁"), self.values):
            ttk.Label(toolbar, text=label).pack(side="left", padx=(4, 2))
            ttk.Spinbox(toolbar, from_=-120, to=120, textvariable=variable,
                        width=5).pack(side="left")
        ttk.Button(toolbar, text="Сравнить", command=self.calculate).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Из основного окна", command=self.from_main).pack(side="left")
        examples = ttk.Combobox(toolbar, textvariable=self.example, values=tuple(EXAMPLES),
                                state="readonly", width=27)
        examples.pack(side="left", padx=8)
        examples.bind("<<ComboboxSelected>>", self.load_example)
        ttk.Label(self.parent, textvariable=self.summary, wraplength=1300,
                  foreground="#183153", font=("Segoe UI", 10), padding=(4, 4)).pack(fill="x")
        legend = ttk.Frame(self.parent)
        legend.pack(fill="x", pady=4)
        for text, color in (("■ Общие пиксели", "#2769b0"),
                            ("■ Только пошаговый", "#dc8a1c"),
                            ("■ Только ЦДА", "#16825e"),
                            ("┄ Идеальная прямая", "#aa3c59")):
            ttk.Label(legend, text=text, foreground=color).pack(side="left", padx=7)
        ttk.Checkbutton(legend, text="Идеальная прямая и концы A, B",
                        variable=self.show_ideal, command=self.repaint).pack(side="right")
        graphics = ttk.Frame(self.parent)
        graphics.pack(fill="both", expand=True)
        self.painters = []
        self.grids = []
        for title in ("Пошаговый: координата из уравнения", "ЦДА: накопление приращений"):
            frame = ttk.LabelFrame(graphics, text=title, padding=3)
            frame.pack(side="left", fill="both", expand=True, padx=4)
            canvas = tk.Canvas(frame, background="white", highlightthickness=0, height=270)
            canvas.pack(fill="both", expand=True)
            painter = GridPainter(canvas)
            self.painters.append(painter)
            self.grids.append(VirtualGrid())
            canvas.bind("<Configure>", lambda event: self.repaint())
            canvas.bind("<MouseWheel>", self.wheel)
        stepbar = ttk.Frame(self.parent)
        stepbar.pack(fill="x", pady=5)
        ttk.Label(stepbar, text="Шаг:").pack(side="left")
        self.slider = ttk.Scale(stepbar, from_=0, to=12, variable=self.index, command=self.on_step)
        self.slider.pack(side="left", fill="x", expand=True, padx=6)
        ttk.Label(stepbar, textvariable=self.progress, width=10).pack(side="left")
        ttk.Button(stepbar, text="Следующий", command=self.next_step).pack(side="left", padx=3)
        ttk.Button(stepbar, text="К расхождению", command=self.jump_difference).pack(side="left", padx=3)
        ttk.Button(stepbar, text="Все шаги", command=self.all_steps).pack(side="left", padx=3)
        ttk.Label(stepbar, text="Масштаб").pack(side="left", padx=(10, 3))
        ttk.Scale(stepbar, from_=6, to=44, variable=self.zoom,
                  command=lambda value: self.repaint()).pack(side="left", fill="x")
        tablebox = ttk.Frame(self.parent)
        tablebox.pack(fill="x", padx=4)
        columns = ("i", "ideal", "step_raw", "dda_raw", "step_pixel", "dda_pixel", "step_error", "dda_error", "result")
        self.table = ttk.Treeview(tablebox, columns=columns, show="headings", height=6)
        titles = ("Шаг i", "Точно (x; y)", "Пошаговый: до округления", "ЦДА: до округления",
                  "Пошаговый: пиксель", "ЦДА: пиксель", "Пошаговый: ε float", "ЦДА: ε float", "Сравнение")
        widths = (60, 130, 270, 270, 140, 140, 220, 220, 110)
        for key, title, width in zip(columns, titles, widths):
            self.table.heading(key, text=title)
            self.table.column(key, width=width, minwidth=width, stretch=False, anchor="center")
        self.table.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(tablebox, orient="vertical", command=self.table.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(tablebox, orient="horizontal", command=self.table.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self.table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.table.tag_configure("different", background="#fff0d6", foreground="#783c00")
        self.table.bind("<<TreeviewSelect>>", self.select_row)
        tablebox.columnconfigure(0, weight=1)
        detailbox = ttk.LabelFrame(self.parent, text="Вычисления выбранного шага", padding=7)
        detailbox.pack(fill="x", padx=4, pady=5)
        ttk.Label(detailbox, textvariable=self.detail, justify="left",
                  font=("Consolas", 9), wraplength=1300).pack(fill="x")
        ttk.Label(self.parent, text="ε float = вычисленная дробная координата − точная рациональная координата. "
                  "Ошибка округления = пиксель − дробная координата; геометрическая ошибка = пиксель − точная координата. "
                  "Совпадение пикселей нормально; выделенные различия возникают из фактических вычислений float.",
                  wraplength=1300, padding=(4, 3), foreground="#4d6176").pack(fill="x")

    def calculate(self):
        try:
            coordinates = tuple(int(variable.get()) for variable in self.values)
            if any(abs(value) > 120 for value in coordinates):
                raise ValueError("Координаты должны быть в пределах −120…120")
        except (ValueError, tk.TclError) as error:
            messagebox.showerror("Координаты", str(error))
            return
        self.coordinates = coordinates
        self.rows = compare_lines(*coordinates)
        differences = [row for row in self.rows if row["different"]]
        first = f"Первое расхождение: шаг {differences[0]['index']}." if differences else "Все пиксели совпадают."
        self.summary.set(f"A{coordinates[:2]} → B{coordinates[2:]}. Записей: {len(self.rows)}; "
                         f"шагов с разными пикселями: {len(differences)}. {first} "
                         "Правило округления одинаковое: floor(v + 0,5). Концы задаются одними координатами.")
        self._selecting = True
        self.table.delete(*self.table.get_children())
        for row in self.rows:
            a, b = row["step"], row["dda"]
            ideal = "(" + "; ".join(str(value) for value in row["ideal"]) + ")"
            self.table.insert("", "end", iid=str(row["index"]), tags=("different",) if row["different"] else (),
                              values=(row["index"], ideal, coordinate_text(a["raw"]), coordinate_text(b["raw"]),
                                      str(a["pixel"]), str(b["pixel"]), error_text(a["numeric"]),
                                      error_text(b["numeric"]), "Разные" if row["different"] else "Совпадают"))
        self._selecting = False
        self.slider.configure(to=max(1, len(self.rows) - 1))
        self.index.set(len(self.rows) - 1)
        span = max(abs(coordinates[2] - coordinates[0]), abs(coordinates[3] - coordinates[1]), 1)
        self.zoom.set(max(6, min(28, 340 / (span + 3))))
        self.on_step()

    def load_example(self, event=None):
        for variable, value in zip(self.values, EXAMPLES[self.example.get()]):
            variable.set(value)
        self.calculate()

    def from_main(self):
        try:
            values = self.source_values()
        except (ValueError, tk.TclError) as error:
            messagebox.showerror("Координаты", str(error))
            return
        for variable, value in zip(self.values, values[:4]):
            variable.set(value)
        self.calculate()

    def on_step(self, value=None):
        if not self.rows:
            return
        index = max(0, min(len(self.rows) - 1, round(self.index.get())))
        self.index.set(index)
        self.progress.set(f"{index} / {len(self.rows) - 1}")
        self._selecting = True
        self.table.selection_set(str(index))
        self.table.see(str(index))
        self._selecting = False
        self.describe(index)
        self.repaint()

    def select_row(self, event=None):
        selection = self.table.selection()
        if selection and not self._selecting:
            index = int(selection[0])
            if round(self.index.get()) != index:
                self.index.set(index)
                self.on_step()

    def describe(self, index):
        row = self.rows[index]
        axis = 1 if row["leading_x"] else 0
        name = "y" if axis else "x"
        leading = "x" if axis else "y"
        a, b = row["step"], row["dda"]
        x0, y0, x1, y1 = self.coordinates
        minor0 = y0 if axis else x0
        major0 = x0 if axis else y0
        major = a["raw"][1 - axis]
        delta_major = (x1 - x0) if axis else (y1 - y0)
        delta_minor = (y1 - y0) if axis else (x1 - x0)
        slope = delta_minor / delta_major if delta_major else 0
        increment = delta_minor / (len(self.rows) - 1) if len(self.rows) > 1 else 0
        previous = self.rows[index - 1]["dda"]["raw"][axis] if index else float(minor0)
        first = f"Шаг {index}: точка в точной арифметике {coordinate_text(row['ideal'])}. Ведущая ось {leading.upper()}."
        step = f"Пошаговый: {name} = {minor0} + ({slope:.17g}) × ({major:.17g} − {major0}) = {a['raw'][axis]:.17g}; пиксель {a['pixel']}."
        dda = (f"ЦДА: {name} = {previous:.17g} + ({increment:.17g}) = {b['raw'][axis]:.17g}; пиксель {b['pixel']}."
               if index else f"ЦДА: начальная точка {coordinate_text(b['raw'])}; пиксель {b['pixel']}.")
        errors = (f"Ось {name.upper()}: ε float: {float(a['numeric'][axis]):+.17g} / {float(b['numeric'][axis]):+.17g}; "
                  f"ошибка округления: {float(a['rounding'][axis]):+.17g} / {float(b['rounding'][axis]):+.17g}; "
                  f"геометрическая: {float(a['geometric'][axis]):+.17g} / {float(b['geometric'][axis]):+.17g}.")
        rounding = (f"floor({a['raw'][axis]:.17g} + 0,5) = {math.floor(a['raw'][axis] + .5)}; "
                    f"floor({b['raw'][axis]:.17g} + 0,5) = {math.floor(b['raw'][axis] + .5)}. "
                    "Порядок значений: пошаговый / ЦДА.")
        self.detail.set("\n".join((first, step, dda, errors, rounding)))

    def repaint(self):
        if not self.rows:
            return
        index = max(0, min(len(self.rows) - 1, round(self.index.get())))
        visible = self.rows[:index + 1]
        sets = [{row[name]["pixel"] for row in visible} for name in ("step", "dda")]
        for painter, grid, name, color, own, other in zip(
                self.painters, self.grids, ("step", "dda"), ("#dc8a1c", "#16825e"), sets, sets[::-1]):
            grid.clear()
            for x, y in own:
                grid.set_pixel(x, y)
            painter.scale = self.zoom.get()
            painter.pan_x = -(self.coordinates[0] + self.coordinates[2]) / 2 * painter.scale
            painter.pan_y = (self.coordinates[1] + self.coordinates[3]) / 2 * painter.scale
            painter.pixel_colors = {point: color for point in own - other}
            painter.ideal_line = self.coordinates if self.show_ideal.get() else None
            painter.focus = self.rows[index][name]["pixel"]
            painter.paint(grid)

    def wheel(self, event):
        self.zoom.set(max(6, min(44, self.zoom.get() + (2 if event.delta > 0 else -2))))
        self.repaint()

    def next_step(self):
        self.index.set(min(len(self.rows) - 1, round(self.index.get()) + 1))
        self.on_step()

    def all_steps(self):
        self.index.set(len(self.rows) - 1)
        self.on_step()

    def jump_difference(self):
        indices = [row["index"] for row in self.rows if row["different"]]
        if not indices:
            messagebox.showinfo("Сравнение", "На этом отрезке растр совпадает. Выберите пример «Видимое расхождение».")
            return
        current = round(self.index.get())
        self.index.set(next((index for index in indices if index > current), indices[0]))
        self.on_step()
