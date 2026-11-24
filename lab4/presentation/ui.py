import csv
import json
import math
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image

from engine.benchmark import run_benchmark, save_results
from engine.grid import TraceTarget, VirtualGrid
from engine.raster import CIRCLE_NAME, ELLIPSE_NAME, LINE_METHODS, METHODS, draw
from presentation.painter import GridPainter
from presentation.comparison import ComparisonView


EXPLANATIONS = {
    "Пошаговый": "Выбирается ведущая ось. На каждом шаге в уравнение y = y₀ + k(x − x₀) подставляется целая координата; вторая округляется. Для крутых линий оси меняются местами.",
    "ЦДА": "N = max(|Δx|, |Δy|); приращения Δx/N и Δy/N накапливаются в вещественных x и y. На каждом шаге координаты округляются до центра ячейки.",
    "Брезенхем — отрезок": "Выбирается ведущая ось, e = Δmajor // 2. На шаге e уменьшается на Δminor; при e < 0 меняется вторая координата и e увеличивается на Δmajor. Все вычисления целочисленные.",
    "Ву — сглаживание": "Для дробной координаты y = n + f два соседних пикселя получают интенсивности 1 − f и f. На концах учитывается половинное покрытие. Цвет клетки показывает Alpha.",
    "Кастл—Питвей — отрезок": "Периодическая версия: алгоритм Евклида находит НОД приращений. Строится целочисленный базовый рисунок длины Δmajor/НОД; затем он повторяется со сдвигом. Это алгоритм для линий.",
    CIRCLE_NAME: "x = 0, y = r, d = 3 − 2r. По знаку d выбирается осевой или диагональный шаг. Каждая точка отражается в восемь октантов относительно центра.",
    ELLIPSE_NAME: "Частный случай метода Питвея для F = b²x² + a²y² − a²b². В двух областях сравнивается ошибка в середине между кандидатами. Ошибка умножена на 4: все расчеты эллипса целочисленные. Угловая маска выделяет дугу.",
}


class RasterApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("RasterLab — лабораторная работа 4")
        self.root.geometry("1440x920")
        self.root.minsize(1120,760)
        self.grid = VirtualGrid()
        self.points = []
        self.events = queue.Queue()
        self.cancelled = threading.Event()
        self.benchmark_thread = None
        self.benchmark_result = None
        self.method = tk.StringVar(value="Брезенхем — отрезок")
        self.values = [tk.IntVar(value=v) for v in (-12,-5,12,8,10,15,8,0,360)]
        self.explanation = tk.StringVar()
        self.status = tk.StringVar(value="")
        self.step = tk.DoubleVar(value=0)
        self.zoom = tk.DoubleVar(value=18)
        self.progress = tk.DoubleVar(value=0)
        self.click_start = None
        self._build()
        self.root.after(100,self._initial)
        self.root.after(100,self._poll)
        self.root.protocol("WM_DELETE_WINDOW",self._close)

    def _build(self):
        style=ttk.Style(self.root)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("Title.TLabel",font=("Segoe UI",18,"bold"),foreground="#183153")
        style.configure("TButton",padding=(8,5))
        ttk.Label(self.root,text="Базовые растровые алгоритмы",style="Title.TLabel",padding=(16,12)).pack(anchor="w")
        self.notebook=ttk.Notebook(self.root)
        self.notebook.pack(fill="both",expand=True,padx=14,pady=(0,10))
        page=ttk.Frame(self.notebook)
        benchmark=ttk.Frame(self.notebook,padding=12)
        self.notebook.add(page,text="Растеризация и вычисления")
        self.notebook.add(benchmark,text="Бенчмарк и графики")
        controls=ttk.Frame(page,padding=12,width=285)
        controls.pack(side="left",fill="y")
        controls.pack_propagate(False)
        ttk.Label(controls,text="Алгоритм",font=("Segoe UI",10,"bold")).pack(anchor="w")
        combo=ttk.Combobox(controls,textvariable=self.method,values=METHODS,state="readonly",width=32)
        combo.pack(fill="x",pady=(4,12))
        combo.bind("<<ComboboxSelected>>",lambda event:self.render())
        self.fields=[]
        for i,label in enumerate(("X₀ / X центра","Y₀ / Y центра","X₁","Y₁","Радиус r","Полуось a","Полуось b","Начальный угол, °","Угол дуги, °")):
            row=ttk.Frame(controls)
            row.pack(fill="x",pady=3)
            ttk.Label(row,text=label).pack(side="left")
            lower,upper=(-120,120) if i < 4 else ((0,100) if i<7 else (0,360))
            entry=ttk.Spinbox(row,textvariable=self.values[i],from_=lower,to=upper,width=8)
            entry.pack(side="right")
            self.fields.append(entry)
        ttk.Button(controls,text="Построить",command=self.render).pack(fill="x",pady=(12,4))
        ttk.Button(controls,text="Пример во всех 8 октантах",command=self.sun).pack(fill="x",pady=4)
        ttk.Button(controls,text="Сохранить растр PNG",command=self.export_image).pack(fill="x",pady=4)
        ttk.Label(controls,text="Масштаб ячейки",font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(16,2))
        ttk.Scale(controls,from_=4,to=44,variable=self.zoom,command=self._zoom).pack(fill="x")
        ttk.Button(controls,text="Вернуть начало координат",command=self.home).pack(fill="x",pady=4)
        ttk.Label(controls,text="Целая координата (x, y) — центр клетки. Границы клетки: x ± 0,5; y ± 0,5. Ось Y направлена вверх.\n\nКолесо — масштаб; правая кнопка — перемещение. Два щелчка левой кнопкой задают отрезок.",wraplength=255,justify="left").pack(anchor="w",pady=14)
        work=ttk.Frame(page)
        work.pack(side="left",fill="both",expand=True)
        self.canvas=tk.Canvas(work,background="white",highlightthickness=0,height=430)
        self.canvas.pack(fill="both",expand=True)
        self.painter=GridPainter(self.canvas)
        self.canvas.bind("<Configure>",lambda event:self.painter.paint(self.grid))
        self.canvas.bind("<MouseWheel>",self._wheel)
        self.canvas.bind("<ButtonPress-3>",self._pan_start)
        self.canvas.bind("<B3-Motion>",self._pan)
        self.canvas.bind("<Button-1>",self._click)
        ttk.Label(work,textvariable=self.explanation,wraplength=1050,padding=8,foreground="#274c77").pack(fill="x")
        stepbar=ttk.Frame(work)
        stepbar.pack(fill="x",padx=6,pady=3)
        ttk.Label(stepbar,text="Показать первые записи:").pack(side="left")
        self.slider=ttk.Scale(stepbar,from_=0,to=1,variable=self.step,command=self._step)
        self.slider.pack(side="left",fill="x",expand=True,padx=8)
        ttk.Button(stepbar,text="Следующий шаг",command=self.next_step).pack(side="left")
        self.step_label=ttk.Label(stepbar,width=12)
        self.step_label.pack(side="left")
        columns=("n","x","y","alpha","residual")
        tablebox=ttk.Frame(work)
        tablebox.pack(fill="x",pady=4)
        self.table=ttk.Treeview(tablebox,columns=columns,show="headings",height=6)
        for key,title in zip(columns,("Шаг записи","X","Y","Интенсивность α","F(x,y), невязка")):
            self.table.heading(key,text=title)
            self.table.column(key,width=110,anchor="center")
        self.table.pack(side="left",fill="x",expand=True)
        scroll=ttk.Scrollbar(tablebox,orient="vertical",command=self.table.yview)
        scroll.pack(side="right",fill="y")
        self.table.configure(yscrollcommand=scroll.set)
        self.statusbar=ttk.Label(self.root,textvariable=self.status,padding=(16,0,16,10))
        self.statusbar.pack(fill="x")
        self._benchmark_page(benchmark)
        comparison=ttk.Frame(self.notebook,padding=8)
        self.notebook.insert(1,comparison,text="Пошаговый и ЦДА — сравнение")
        self.comparison=ComparisonView(comparison,self._parameters)
        self.notebook.bind("<<NotebookTabChanged>>",self._tab_status)

    def _tab_status(self,event=None):
        page=self.notebook.index("current")
        if page==1:
            self.statusbar.configure(textvariable="",text="Сравнение: выберите строку таблицы или нажмите «К расхождению». Черная рамка выделяет пиксель текущего шага.")
        else:
            self.statusbar.configure(textvariable=self.bench_status if page==2 else self.status)

    def _initial(self):
        self.render()
        path=Path(__file__).resolve().parent.parent/'results'/'benchmark.json'
        if path.exists():
            try:
                self.benchmark_result=json.loads(path.read_text(encoding='utf-8'))
                self._benchmark_display()
            except (OSError,ValueError,KeyError):
                pass

    def _parameters(self):
        values=[int(v.get()) for v in self.values]
        if any(abs(v)>120 for v in values[:4]) or any(not 0<=v<=100 for v in values[4:7]) or any(not 0<=v<=360 for v in values[7:]):
            raise ValueError("Координаты: −120…120, радиус и полуоси: 0…100, углы: 0…360")
        return values

    def render(self):
        try:
            values=self._parameters()
            method=self.method.get()
            trace=TraceTarget()
            draw(trace,method,values)
            self.points=trace.points
            self.grid.clear()
            started=time.perf_counter_ns()
            draw(self.grid,method,values)
            elapsed=(time.perf_counter_ns()-started)/1000
        except (ValueError,tk.TclError) as error:
            messagebox.showerror("Параметры",str(error))
            return
        active={0,1,2,3} if method in LINE_METHODS else ({0,1,4} if method==CIRCLE_NAME else {0,1,5,6,7,8})
        for i,field in enumerate(self.fields):
            field.configure(state="normal" if i in active else "disabled")
        self.explanation.set(EXPLANATIONS[method])
        self.slider.configure(to=max(1,len(self.points)))
        self.step.set(len(self.points))
        self._table(values,method)
        self._step()
        self.status.set(f"{method}: {len(self.points)} записей; {sum(1 for _ in self.grid.pixels())} различных пикселей. Чистый растр: {elapsed:.1f} мкс. Для сравнения скорости используйте бенчмарк.")

    def _table(self,v,method):
        self.table.delete(*self.table.get_children())
        for i,(x,y,alpha) in enumerate(self.points,1):
            if method==CIRCLE_NAME:
                residual=(x-v[0])**2+(y-v[1])**2-v[4]**2
            elif method==ELLIPSE_NAME:
                residual=v[6]**2*(x-v[0])**2+v[5]**2*(y-v[1])**2-v[5]**2*v[6]**2
            else:
                residual=(v[3]-v[1])*(x-v[0])-(v[2]-v[0])*(y-v[1])
            self.table.insert("","end",values=(i,x,y,f"{alpha:.4f}",residual))

    def _step(self,*args):
        count=min(len(self.points),max(0,round(self.step.get())))
        self.grid.clear()
        for x,y,alpha in self.points[:count]:
            self.grid.set_pixel(x,y,alpha)
        self.step_label.configure(text=f"{count} / {len(self.points)}")
        self.painter.paint(self.grid)

    def next_step(self):
        self.step.set(min(len(self.points),int(self.step.get())+1))
        self._step()

    def sun(self):
        method=self.method.get()
        if method not in LINE_METHODS:
            self.method.set("Брезенхем — отрезок")
            method=self.method.get()
        trace=TraceTarget()
        for x,y in ((18,7),(7,18),(-7,18),(-18,7),(-18,-7),(-7,-18),(7,-18),(18,-7)):
            LINE_METHODS[method](trace,0,0,x,y)
        self.points=trace.points
        self.slider.configure(to=len(self.points))
        self.step.set(len(self.points))
        self.table.delete(*self.table.get_children())
        self.explanation.set("Восемь отрезков из начала координат во все октанты. Каждый пиксель сначала записан алгоритмом в виртуальный растр, затем показан на сетке.")
        self._step()
        self.status.set("Пример: все восемь октантов")

    def _zoom(self,*args):
        self.painter.scale=float(self.zoom.get())
        self.painter.paint(self.grid)

    def _wheel(self,event):
        self.zoom.set(max(4,min(44,self.zoom.get()+(2 if event.delta>0 else -2))))
        self._zoom()

    def _pan_start(self,event):
        self.pan_anchor=(event.x,event.y,self.painter.pan_x,self.painter.pan_y)

    def _pan(self,event):
        x,y,px,py=self.pan_anchor
        self.painter.pan_x=px+event.x-x
        self.painter.pan_y=py+event.y-y
        self.painter.paint(self.grid)

    def home(self):
        self.painter.pan_x=self.painter.pan_y=0
        self.painter.paint(self.grid)

    def _click(self,event):
        x,y=self.painter.coordinate(event.x,event.y)
        if abs(x)>120 or abs(y)>120:
            return
        if self.click_start is None or self.method.get() not in LINE_METHODS:
            self.values[0].set(x)
            self.values[1].set(y)
            self.click_start=(x,y)
            self.status.set(f"Начало: ({x}, {y}). Выберите конец отрезка.")
        else:
            self.values[2].set(x)
            self.values[3].set(y)
            self.click_start=None
            self.render()

    def export_image(self):
        path=filedialog.asksaveasfilename(defaultextension=".png",filetypes=(("PNG","*.png"),))
        if path:
            data=bytes(255-value for row in self.grid.data for value in row)
            Image.frombytes("L",(self.grid.width,self.grid.height),data).save(path)

    def _benchmark_page(self,parent):
        toolbar=ttk.Frame(parent)
        toolbar.pack(fill="x")
        self.bench_button=ttk.Button(toolbar,text="Полный тест: 100 000 отрезков + 50 000 окружностей",command=self.start_benchmark)
        self.bench_button.pack(side="left")
        ttk.Button(toolbar,text="Отменить",command=self.cancelled.set).pack(side="left",padx=8)
        ttk.Button(toolbar,text="Экспорт JSON и CSV",command=self.export_benchmark).pack(side="left")
        ttk.Label(parent,text="Пять алгоритмов отрезка обрабатывают одинаковую последовательность (seed 410), равномерно по восьми октантам. Подготовка данных, очистка и UI исключены из замера. Значения — фактическое время этой реализации; универсального порядка скоростей нет.",wraplength=1200,padding=(0,10)).pack(fill="x")
        self.bench_status=tk.StringVar(value="Запустите тест или просмотрите сохраненные результаты")
        ttk.Label(parent,textvariable=self.bench_status).pack(fill="x")
        ttk.Progressbar(parent,variable=self.progress,maximum=100).pack(fill="x",pady=8)
        charts=ttk.Frame(parent)
        charts.pack(fill="both",expand=True)
        self.charts=[]
        for title in ("Время от количества отрезков","Время от длины отрезков"):
            frame=ttk.LabelFrame(charts,text=title,padding=6)
            frame.pack(side="left",fill="both",expand=True,padx=4)
            canvas=tk.Canvas(frame,background="white",highlightthickness=0)
            canvas.pack(fill="both",expand=True)
            self.charts.append(canvas)
            canvas.bind("<Configure>",lambda event:self._benchmark_display())
        self.bench_table=ttk.Treeview(parent,columns=("method","n","length","time"),show="headings",height=9)
        for key,title in zip(("method","n","length","time"),("Алгоритм","Количество","Длина до / радиус до","Время, с")):
            self.bench_table.heading(key,text=title)
            self.bench_table.column(key,width=220,anchor="center")
        self.bench_table.pack(fill="x",pady=8)

    def start_benchmark(self):
        if self.benchmark_thread and self.benchmark_thread.is_alive():
            return
        self.cancelled.clear()
        self.progress.set(0)
        self.bench_button.configure(state="disabled")
        self.bench_status.set("Выполняется полный бенчмарк, окно остается доступным...")
        def task():
            try:
                result=run_benchmark(lambda a,b,c:self.events.put(("progress",a/b*100,c)),self.cancelled.is_set)
                self.events.put(("benchmark",result))
            except InterruptedError:
                self.events.put(("cancelled",))
            except Exception as error:
                self.events.put(("error",str(error)))
        self.benchmark_thread=threading.Thread(target=task,daemon=True)
        self.benchmark_thread.start()

    def _poll(self):
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=="progress":
                    self.progress.set(event[1])
                    self.bench_status.set(event[2])
                else:
                    self.bench_button.configure(state="normal")
                    if event[0]=="benchmark":
                        self.benchmark_result=event[1]
                        self._benchmark_display()
                        self.progress.set(100)
                        self.bench_status.set("Готово. Все измерения выполнены без отрисовки интерфейса.")
                    elif event[0]=="cancelled":
                        self.bench_status.set("Тест отменен")
                    elif event[0]=="error":
                        messagebox.showerror("Бенчмарк",event[1])
        except queue.Empty:
            pass
        self.root.after(100,self._poll)

    def _benchmark_display(self):
        if self.benchmark_result is None:
            return
        rows=self.benchmark_result['results']
        self.bench_table.delete(*self.bench_table.get_children())
        for row in rows:
            self.bench_table.insert("","end",values=(row['method'],row['count'],row['length'],f"{row['seconds']:.4f}"))
        colors=("#2769b0","#dc8a1c","#16825e","#b74c72","#7058b0")
        for canvas,series,key in zip(self.charts,("count","length"),("count","length")):
            canvas.delete("all")
            width,height=max(200,canvas.winfo_width()),max(180,canvas.winfo_height())
            left,top,right,bottom=65,28,width-18,height-110
            selected=[r for r in rows if r['series']==series]
            xmax=max(r[key] for r in selected)
            ymax=max(r['seconds'] for r in selected)*1.1
            canvas.create_line(left,top,left,bottom,right,bottom,fill="#6c7d90")
            for i in range(5):
                value=ymax*i/4
                y=bottom-(bottom-top)*i/4
                canvas.create_line(left,y,right,y,fill="#e3e8ef")
                canvas.create_text(left-5,y,text=f"{value:.2f}",anchor="e")
            canvas.create_text(8,10,text="с",anchor="nw")
            for value in sorted({row[key] for row in selected}):
                x=left+value/xmax*(right-left)
                canvas.create_text(x,bottom+12,text=str(value),font=("Segoe UI",8))
            for index,(method,color) in enumerate(zip(LINE_METHODS,colors)):
                values=sorted((r for r in selected if r['method']==method),key=lambda r:r[key])
                coordinates=[]
                for row in values:
                    coordinates.extend((left+row[key]/xmax*(right-left),bottom-row['seconds']/ymax*(bottom-top)))
                canvas.create_line(*coordinates,fill=color,width=2)
                canvas.create_text(left,bottom+32+index*14,text=method,fill=color,anchor="w",font=("Segoe UI",8))

    def export_benchmark(self):
        if self.benchmark_result is None:
            messagebox.showinfo("Экспорт","Сначала выполните бенчмарк")
            return
        folder=filedialog.askdirectory(title="Каталог результатов")
        if folder:
            save_results(self.benchmark_result,folder)

    def _close(self):
        self.cancelled.set()
        self.root.destroy()

    def run(self):
        self.root.mainloop()
