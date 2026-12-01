import json
import ctypes
import math
import queue
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog,messagebox,ttk
from engine.geometry import EPS,Operations,bounds,cohen_sutherland,convex_edges,cyrus_beck,rect_ring,signed_area,validate_rect
from engine.io import load_scene,load_segments
from engine.polygons import weiler_atherton
from engine.spatial import Quadtree,generate
from engine.benchmark import run as benchmark

SCENES={
 'Вогнутый: две части':{'subject':[[[-180,-130],[180,-130],[180,130],[70,130],[70,-40],[-70,-40],[-70,130],[-180,130]]],'clipper':[[[-220,0],[220,0],[220,100],[-220,100]]]},
 'Внутреннее отверстие':{'subject':[[[-180,-130],[180,-130],[180,130],[-180,130]],[[-50,-50],[-50,50],[50,50],[50,-50]]],'clipper':[[[-120,-100],[120,-100],[120,100],[-120,100]]]},
 'Самопересечение':{'subject':[[[-180,-130],[180,130],[-180,130],[180,-130]]],'clipper':[[[-100,-100],[100,-100],[100,100],[-100,100]]]},
 'Рёбра через вершины':{'subject':[[[0,-200],[200,0],[0,200],[-200,0]]],'clipper':[[[-100,-100],[100,-100],[100,100],[-100,100]]]},
}

class Plot:
    def __init__(self,parent):
        self.canvas=tk.Canvas(parent,bg='#fcfdff',highlightthickness=0)
        self.canvas.pack(fill='both',expand=True);self.scale=1.5;self.pan=(0.,0.);self.pending_fit=None
    def screen(self,x,y):return self.canvas.winfo_width()/2+self.pan[0]+x*self.scale,self.canvas.winfo_height()/2+self.pan[1]-y*self.scale
    def world(self,x,y):return (x-self.canvas.winfo_width()/2-self.pan[0])/self.scale,(self.canvas.winfo_height()/2+self.pan[1]-y)/self.scale
    def grid(self,preserve=False):
        c=self.canvas;c.delete('grid' if preserve else 'all');w,h=c.winfo_width(),c.winfo_height();ox,oy=self.screen(0,0)
        step=10**math.ceil(math.log10(55/max(.0001,self.scale)))
        left,bottom=self.world(0,h);right,top=self.world(w,0)
        for value in range(math.floor(left/step),math.ceil(right/step)+1):
            x,_=self.screen(value*step,0);c.create_line(x,0,x,h,fill='#e7edf4',tags='grid');c.create_text(x,min(h-12,max(12,oy+12)),text=f'{value*step:g}',fill='#6d7d90',font=('Segoe UI',8),tags='grid')
        for value in range(math.floor(bottom/step),math.ceil(top/step)+1):
            _,y=self.screen(0,value*step);c.create_line(0,y,w,y,fill='#e7edf4',tags='grid');c.create_text(min(w-25,max(25,ox-20)),y,text=f'{value*step:g}',fill='#6d7d90',font=('Segoe UI',8),tags='grid')
        c.create_line(0,oy,w,oy,fill='#75879b',arrow='last',tags='grid');c.create_line(ox,h,ox,0,fill='#75879b',arrow='last',tags='grid');c.tag_lower('grid')
    def line(self,s,color,width=2):
        x,y=self.screen(*s[:2]);u,v=self.screen(*s[2:])
        if math.hypot(x-u,y-v)<1:self.canvas.create_oval(x-3,y-3,x+3,y+3,fill=color,outline=color)
        else:self.canvas.create_line(x,y,u,v,fill=color,width=width)
    def ring(self,ring,color,width=2,fill=''):
        points=[v for p in ring for v in self.screen(*p)]
        if len(points)>=6:self.canvas.create_polygon(*points,fill=fill,outline=color,width=width)
    def fit(self,rect):
        if self.canvas.winfo_width()<100 or self.canvas.winfo_height()<100:self.pending_fit=rect;return
        self.pending_fit=None
        a,b,c,d=rect;self.scale=min(max(100,self.canvas.winfo_width()-100)/max(c-a,1),max(100,self.canvas.winfo_height()-100)/max(d-b,1));self.pan=(-(a+c)/2*self.scale,(b+d)/2*self.scale)

class App:
    def __init__(self):
        self.root=tk.Tk();self.root.title('ClipLab — лабораторная работа 5');self.root.geometry('1440x940');self.root.minsize(1100,800)
        self.events=queue.Queue();self.busy=False;self.closing=False;self.drag=None;self.last_frame=None;self.frame_times=[];self.timer_active=False;self.frame_pending=False
        self.rect=(-100.,-80.,100.,80.);self.convex=[(-140,-40),(-30,-110),(130,-60),(100,100),(-100,120)]
        self.segments=[(-200,0,200,0),(0,-170,0,170),(-200,-150,200,150),(-180,130,180,130),(-100,-80,100,-80),(-100,-80,-100,-80),(100,80,100,80),(-180,-150,-130,-100),(0,0,80,50)]
        self.mode=tk.StringVar(value='Сазерленд—Коэн');self.status=tk.StringVar();self.rect_vars=[tk.StringVar(value=str(v)) for v in self.rect]
        self.big_store=None;self.big_tree=None;self.big_rect=(-120.,-120.,120.,120.);self.animation=tk.BooleanVar(value=False);self.dynamic=tk.BooleanVar(value=False);self.depth=tk.IntVar(value=8);self.big_count=tk.IntVar(value=500000);self.big_info=tk.StringVar(value='Создайте базу, затем перетаскивайте окно.');self.big_counter=0;self.tick=0;self.big_items=[]
        self._build();self.root.after(100,self.initial);self.root.after(50,self.poll);self.root.protocol('WM_DELETE_WINDOW',self.close)
    def _build(self):
        style=ttk.Style();style.theme_use('vista' if 'vista' in style.theme_names() else style.theme_use());style.configure('TButton',padding=(8,5));style.configure('Title.TLabel',font=('Segoe UI',19,'bold'),foreground='#17395c')
        ttk.Label(self.root,text='Отсечение отрезков и многоугольников',style='Title.TLabel',padding=14).pack(anchor='w')
        self.tabs=ttk.Notebook(self.root);self.tabs.pack(fill='both',expand=True,padx=12,pady=4)
        line_page=ttk.Frame(self.tabs);poly_page=ttk.Frame(self.tabs);big_page=ttk.Frame(self.tabs);bench_page=ttk.Frame(self.tabs,padding=12)
        for page,title in ((line_page,'Отрезки • вариант 10'),(poly_page,'Многоугольники'),(big_page,'500 000 отрезков'),(bench_page,'Измерения')):self.tabs.add(page,text=title)
        toolbar=ttk.Frame(line_page,padding=8);toolbar.pack(fill='x')
        combo=ttk.Combobox(toolbar,textvariable=self.mode,values=('Сазерленд—Коэн','Сайрус—Бек'),state='readonly',width=24);combo.pack(side='left');combo.bind('<<ComboboxSelected>>',lambda e:self.draw_lines())
        ttk.Button(toolbar,text='Открыть TXT',command=self.open_file).pack(side='left',padx=6)
        ttk.Button(toolbar,text='Добавить отрезок',command=self.add_segment).pack(side='left')
        ttk.Button(toolbar,text='Сохранить результат',command=self.save_lines).pack(side='left',padx=6)
        self.rect_entries=[]
        for title,var in zip(('Xmin','Ymin','Xmax','Ymax'),self.rect_vars):
            ttk.Label(toolbar,text=title).pack(side='left',padx=3);entry=ttk.Entry(toolbar,textvariable=var,width=7);entry.pack(side='left');self.rect_entries.append(entry)
        self.rect_button=ttk.Button(toolbar,text='Применить',command=self.apply_rect);self.rect_button.pack(side='left',padx=5)
        ttk.Label(line_page,text='Оранжевый — окно; серый — исходные отрезки; зелёный — видимые части. ЛКМ: перетащить вершину, конец отрезка или окно. ПКМ: перемещение вида. Колесо: масштаб.',padding=7).pack(fill='x')
        self.line_plot=Plot(line_page);self.bind_plot(self.line_plot,'line')
        self.line_table=ttk.Treeview(line_page,columns=('i','s','result','mul','div'),show='headings',height=7)
        for key,title,width in zip(('i','s','result','mul','div'),('№','Исходные координаты','Результат','Умножения','Деления'),(40,360,360,90,90)):
            self.line_table.heading(key,text=title);self.line_table.column(key,width=width,anchor='center')
        self.line_table.pack(fill='x',padx=8);self.line_table.bind('<<TreeviewSelect>>',self.describe_line)
        self.trace=tk.StringVar(value='Выберите строку для просмотра кодов или параметрического интервала.')
        ttk.Label(line_page,textvariable=self.trace,wraplength=1300,padding=8).pack(fill='x')
        polybar=ttk.Frame(poly_page,padding=8);polybar.pack(fill='x');self.scene=tk.StringVar(value=next(iter(SCENES)))
        box=ttk.Combobox(polybar,textvariable=self.scene,values=tuple(SCENES),state='readonly',width=32);box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda e:self.load_preset())
        ttk.Button(polybar,text='Применить JSON',command=self.apply_scene).pack(side='left',padx=6);ttk.Button(polybar,text='Сохранить контуры',command=self.save_polygons).pack(side='left')
        self.poly_info=tk.StringVar();ttk.Label(poly_page,textvariable=self.poly_info,padding=6).pack(fill='x')
        area=ttk.Frame(poly_page);area.pack(fill='both',expand=True);editor=ttk.Frame(area,width=285);editor.pack(side='left',fill='y');editor.pack_propagate(False)
        ttk.Label(editor,text='Внешние контуры и отверстия задаются списками вершин. Правило заполнения: чётность (even–odd).',wraplength=270,padding=6).pack(fill='x')
        self.editor=tk.Text(editor,width=30,font=('Consolas',10),wrap='none');self.editor.pack(fill='both',expand=True,padx=5,pady=5)
        self.poly_plot=Plot(area);self.bind_plot(self.poly_plot,'poly');self.subject=[];self.clipper=[];self.poly_result=[]
        ttk.Label(poly_page,text='Уайлер—Атертон с разбиением рёбер и обходом границ: зелёная заливка — пересечение, белые области — отверстия. ЛКМ перемещает вершину или отсекатель целиком.',padding=8).pack(fill='x')
        bigbar=ttk.Frame(big_page,padding=8);bigbar.pack(fill='x')
        ttk.Label(bigbar,text='Отрезков').pack(side='left');ttk.Spinbox(bigbar,from_=500000,to=2000000,increment=100000,textvariable=self.big_count,width=10).pack(side='left',padx=4)
        ttk.Label(bigbar,text='Глубина').pack(side='left');ttk.Spinbox(bigbar,from_=0,to=12,textvariable=self.depth,width=4).pack(side='left',padx=4)
        ttk.Button(bigbar,text='Создать базу и индекс',command=self.create_big).pack(side='left',padx=6)
        ttk.Checkbutton(bigbar,text='Движение окна',variable=self.animation,command=self.start_frames).pack(side='left',padx=6)
        ttk.Checkbutton(bigbar,text='Динамические отрезки',variable=self.dynamic).pack(side='left')
        ttk.Label(big_page,textvariable=self.big_info,padding=8,wraplength=1300).pack(fill='x');self.big_plot=Plot(big_page);self.bind_plot(self.big_plot,'big')
        ttk.Label(big_page,text='Индекс отбирает кандидатов, затем выполняется точное отсечение. Для перегруженного вида рисуется до 1 500 отрезков; число видимых рассчитывается полностью. FPS включает вычисления и отрисовку.',padding=8,wraplength=1300).pack(fill='x')
        ttk.Button(bench_page,text='Измерить 500 000 отрезков: глубина дерева и плотность',command=self.run_benchmark).pack(anchor='w')
        self.bench_info=tk.StringVar(value='Результаты сохраняются в JSON и CSV; построение индекса измеряется отдельно от запросов.')
        ttk.Label(bench_page,textvariable=self.bench_info,padding=8,wraplength=1300).pack(fill='x')
        self.chart=tk.Canvas(bench_page,bg='white',height=350);self.chart.pack(fill='both',expand=True)
        self.bench_table=ttk.Treeview(bench_page,columns=('extent','depth','build','query','tested','visible'),show='headings',height=13)
        for key,title in zip(('extent','depth','build','query','tested','visible'),('Область ±','Глубина','Построение, с','Запрос + отсечение, мс','Проверено AABB','Видимых')):self.bench_table.heading(key,text=title);self.bench_table.column(key,width=170,anchor='center')
        self.bench_table.pack(fill='x');self.chart.bind('<Configure>',lambda e:self.draw_benchmark())
        ttk.Label(self.root,textvariable=self.status,padding=8).pack(fill='x');self.bench_result=None
    def initial(self):
        self.line_plot.fit((-230,-180,230,180));self.draw_lines();self.load_preset();self.big_plot.scale=1.6
        path=Path(__file__).resolve().parent.parent/'results'/'benchmark.json'
        if path.exists():
            try:self.show_benchmark(json.loads(path.read_text(encoding='utf-8')))
            except (OSError,ValueError,KeyError):pass
    def bind_plot(self,plot,name):
        def resize(e):
            if plot.pending_fit is not None:plot.fit(plot.pending_fit)
            self.repaint(name)
        c=plot.canvas;c.bind('<Configure>',resize);c.bind('<MouseWheel>',lambda e:self.zoom(plot,name,e));c.bind('<ButtonPress-1>',lambda e:self.press(plot,name,e));c.bind('<B1-Motion>',lambda e:self.motion(plot,name,e));c.bind('<ButtonRelease-1>',lambda e:self.release(name));c.bind('<ButtonPress-3>',lambda e:self.pan_start(plot,e));c.bind('<B3-Motion>',lambda e:self.pan_move(plot,name,e))
    def zoom(self,p,name,e):
        before=p.world(e.x,e.y);p.scale=max(.01,min(100,p.scale*(1.12 if e.delta>0 else 1/1.12)));after=p.screen(*before);p.pan=(p.pan[0]+e.x-after[0],p.pan[1]+e.y-after[1]);self.repaint(name)
    def pan_start(self,p,e):self.pan_anchor=(e.x,e.y,p.pan)
    def pan_move(self,p,name,e):x,y,pan=self.pan_anchor;p.pan=(pan[0]+e.x-x,pan[1]+e.y-y);self.repaint(name)
    def repaint(self,name):
        if name=='line' and hasattr(self,'line_table'):self.draw_lines()
        elif name=='poly' and hasattr(self,'poly_result'):self.draw_polygons()
        elif name=='big' and self.big_tree:self.draw_big()
    def press(self,p,name,e):
        point=p.world(e.x,e.y);self.drag=None
        if name=='line':
            for i,s in enumerate(self.segments):
                for k in (0,2):
                    if math.hypot(s[k]-point[0],s[k+1]-point[1])*p.scale<9:self.drag=('endpoint',i,k,point);return
            for i,s in enumerate(self.segments):
                dx,dy=s[2]-s[0],s[3]-s[1];length=dx*dx+dy*dy
                if length>EPS*EPS:
                    t=max(0,min(1,((point[0]-s[0])*dx+(point[1]-s[1])*dy)/length))
                    if math.hypot(point[0]-s[0]-t*dx,point[1]-s[1]-t*dy)*p.scale<6:self.drag=('segment',i,0,point);return
            ring=rect_ring(self.rect) if self.mode.get().startswith('Сазерленд') else self.convex
        elif name=='poly':ring=self.clipper[0] if self.clipper else []
        else:ring=rect_ring(self.big_rect)
        for i,v in enumerate(ring):
            if math.hypot(v[0]-point[0],v[1]-point[1])*p.scale<10:self.drag=('vertex',i,0,point);return
        if name=='poly':
            for j,r in enumerate(self.subject):
                for i,v in enumerate(r):
                    if math.hypot(v[0]-point[0],v[1]-point[1])*p.scale<10:self.drag=('subject',j,i,point);return
        self.drag=('window',0,0,point)
    def motion(self,p,name,e):
        if not self.drag:return
        kind,i,k,previous=self.drag;point=p.world(e.x,e.y);dx,dy=point[0]-previous[0],point[1]-previous[1]
        if name=='line' and kind=='endpoint':
            s=list(self.segments[i]);s[k:k+2]=point;self.segments[i]=tuple(s)
        elif name=='line' and kind=='segment':
            s=self.segments[i];self.segments[i]=(s[0]+dx,s[1]+dy,s[2]+dx,s[3]+dy)
        elif name=='line' and self.mode.get()=='Сайрус—Бек':
            old=self.convex[:]
            if kind=='vertex':self.convex[i]=point
            else:self.convex=[(x+dx,y+dy) for x,y in self.convex]
            try:convex_edges(self.convex)
            except ValueError:self.convex=old;return
        elif name=='poly':
            if kind=='subject':self.subject[i][k]=point
            elif kind=='vertex':self.clipper[0][i]=point
            else:self.clipper=[[(x+dx,y+dy) for x,y in r] for r in self.clipper]
        else:
            rect=self.rect if name=='line' else self.big_rect;a,b,c,d=rect
            if kind=='vertex':
                corners=rect_ring(rect);opposite=corners[(i+2)%4];new=(min(opposite[0],point[0]),min(opposite[1],point[1]),max(opposite[0],point[0]),max(opposite[1],point[1]))
                if new[2]-new[0]<EPS or new[3]-new[1]<EPS:return
            else:new=(a+dx,b+dy,c+dx,d+dy)
            if name=='line':self.rect=new
            else:self.big_rect=new
        self.drag=(kind,i,k,point)
        if name=='poly':self.compute_polygons()
        else:self.repaint(name)
    def release(self,name):
        self.drag=None
        if name=='line':
            for var,value in zip(self.rect_vars,self.rect):var.set(f'{value:.5g}')
        if name=='poly':self.write_editor()
    def apply_rect(self):
        try:self.rect=validate_rect(tuple(float(v.get()) for v in self.rect_vars));self.draw_lines()
        except ValueError as e:messagebox.showerror('Окно',str(e))
    def draw_lines(self):
        p=self.line_plot;p.grid();self.line_table.delete(*self.line_table.get_children());self.line_results=[]
        edges=convex_edges(self.convex) if self.mode.get()=='Сайрус—Бек' else None
        for entry in [*self.rect_entries,self.rect_button]:entry.configure(state='disabled' if edges else 'normal')
        for i,s in enumerate(self.segments):
            stats=Operations();trace=[];result=cyrus_beck(s,edges,stats,trace) if edges else cohen_sutherland(s,self.rect,stats,trace)
            self.line_results.append((result,stats,trace));p.line(s,'#b8c2cd',2)
            if result is not None:p.line(result,'#128467',4)
            self.line_table.insert('','end',iid=str(i),values=(i+1,self.format_s(s),self.format_s(result) if result is not None else 'Отброшен',stats.multiplications,stats.divisions))
        self.draw_window(p,self.convex if edges else rect_ring(self.rect));self.status.set(f'{self.mode.get()} • отрезков: {len(self.segments)} • видимых: {sum(r[0] is not None for r in self.line_results)} • ε = 10⁻⁷')
    def draw_window(self,p,ring):
        p.ring(ring,'#d88b15',3)
        for v in ring:
            x,y=p.screen(*v);p.canvas.create_rectangle(x-4,y-4,x+4,y+4,fill='#d88b15',outline='white')
    def format_s(self,s):return ' ; '.join(f'{v:.4g}' for v in s)
    def describe_line(self,e=None):
        selected=self.line_table.selection()
        if not selected:return
        _,stats,trace=self.line_results[int(selected[0])]
        if self.mode.get().startswith('Сазерленд'):text=' → '.join(f'коды {a:04b}/{b:04b}' for a,b,_ in trace)
        else:text=' → '.join(f'ребро {i+1}: t ∈ [{lo:.4g}, {hi:.4g}]' for i,_,_,lo,hi in trace)
        self.trace.set(text+f'. Итераций: {stats.iterations}; умножений: {stats.multiplications}; делений: {stats.divisions}.')
    def add_segment(self):
        self.segments.append((-180.,-20.,180.,60.));self.draw_lines()
    def open_file(self):
        path=filedialog.askopenfilename(filetypes=(('Отрезки','*.txt'),('Все файлы','*.*')))
        if not path:return
        depth=int(self.depth.get())
        def task():
            store,rect=load_segments(path)
            if len(store)>20000:return ('big',store,Quadtree(store,depth),rect)
            return ('lines',[store.get(i) for i in range(len(store))],rect)
        self.job(task)
    def save_lines(self):
        path=filedialog.asksaveasfilename(defaultextension='.txt')
        if path:
            visible=[s for s,_,_ in self.line_results if s is not None]
            Path(path).write_text(str(len(visible))+'\n'+'\n'.join(' '.join(f'{v:.12g}' for v in s) for s in visible)+'\n'+' '.join(map(str,self.rect))+'\n',encoding='utf-8')
    def load_preset(self):
        self.subject,self.clipper=load_scene(json.dumps(SCENES[self.scene.get()]));self.write_editor();self.compute_polygons();self.poly_plot.fit((-250,-200,250,200));self.draw_polygons()
    def write_editor(self):self.editor.delete('1.0','end');self.editor.insert('1.0',json.dumps({'subject':self.subject,'clipper':self.clipper},ensure_ascii=False,indent=2))
    def apply_scene(self):
        try:self.subject,self.clipper=load_scene(self.editor.get('1.0','end'));self.compute_polygons()
        except (ValueError,KeyError,TypeError) as e:messagebox.showerror('JSON',str(e))
    def compute_polygons(self):
        try:
            start=time.perf_counter();self.poly_result,metrics=weiler_atherton(self.subject,self.clipper)
            self.poly_info.set(f"Компонентов: {metrics['components']} • отверстий: {metrics['holes']} • площадь: {sum(signed_area(r) for r in self.poly_result):.5g} • {(time.perf_counter()-start)*1000:.2f} мс");self.draw_polygons()
        except (ValueError,ArithmeticError) as e:self.poly_info.set(str(e))
    def draw_polygons(self):
        p=self.poly_plot;p.grid()
        for r in sorted(self.poly_result,key=lambda r:-signed_area(r)):p.ring(r,'#128467',3,'#bfe7da' if signed_area(r)>EPS*EPS else '#fcfdff')
        for r in self.subject:p.ring(r,'#b05d71',1)
        for r in self.clipper:self.draw_window(p,r)
        for r in self.poly_result:p.ring(r,'#128467',3)
    def save_polygons(self):
        path=filedialog.asksaveasfilename(defaultextension='.json')
        if path:Path(path).write_text(json.dumps({'rings':self.poly_result,'fill_rule':'even-odd'},indent=2),encoding='utf-8')
    def job(self,function):
        if self.busy:messagebox.showinfo('Задача','Дождитесь завершения текущей задачи');return
        self.busy=True;self.status.set('Выполняется фоновая задача…')
        def task():
            try:self.events.put(('result',function()))
            except Exception as e:self.events.put(('error',str(e)))
        threading.Thread(target=task,daemon=True).start()
    def poll(self):
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='progress':self.bench_info.set(data);continue
                self.busy=False
                if kind=='error':messagebox.showerror('Ошибка',data);self.status.set(data);continue
                if data[0]=='big':
                    _,self.big_store,self.big_tree,self.big_rect=data;self.big_plot.fit(self.big_rect);self.draw_big();self.tabs.select(2);self.status.set('База загружена. Индекс готов.')
                elif data[0]=='lines':_,self.segments,self.rect=data;self.line_plot.fit(tuple(v*1.6 for v in self.rect));self.draw_lines()
                else:self.show_benchmark(data[1]);self.status.set('Измерения завершены')
        except queue.Empty:pass
        if not self.closing:self.root.after(50,self.poll)
    def create_big(self):
        try:
            count,depth=int(self.big_count.get()),int(self.depth.get())
            if not 500000<=count<=2000000 or not 0<=depth<=12:raise ValueError('Количество: 500000…2000000; глубина: 0…12')
        except (ValueError,tk.TclError) as e:messagebox.showerror('Параметры',str(e));return
        def task():
            store=generate(count);return ('big',store,Quadtree(store,depth,extent=6040),(-120.,-120.,120.,120.))
        self.job(task)
    def start_frames(self):
        self.last_frame=None;self.frame_times=[]
        if sys.platform=='win32':
            if self.animation.get() and not self.timer_active:self.timer_active=ctypes.windll.winmm.timeBeginPeriod(1)==0
            elif not self.animation.get() and self.timer_active:ctypes.windll.winmm.timeEndPeriod(1);self.timer_active=False
        if self.animation.get():self.big_plot.fit((-300.,-300.,300.,300.))
        if self.animation.get() and not self.frame_pending:self.frame_pending=True;self.root.after_idle(self.frame)
    def frame(self):
        self.frame_pending=False
        if not self.animation.get() or self.closing:return
        started=time.perf_counter()
        if self.big_tree:
            self.tick+=1;t=self.tick*.015;cx,cy=150*math.sin(t),150*math.cos(t*.8)
            self.big_rect=(cx-120,cy-120,cx+120,cy+120)
            if self.dynamic.get():
                for _ in range(100):
                    i=self.big_counter%len(self.big_store);self.big_counter+=1;s=self.big_store.get(i)
                    dx=.1 if s[0]<5990 else -.1
                    try:self.big_tree.update(i,(s[0]+dx,s[1],s[2]+dx,s[3]))
                    except ValueError:pass
            now=time.perf_counter()
            if self.last_frame is not None:self.frame_times.append(now-self.last_frame);self.frame_times=self.frame_times[-120:]
            self.last_frame=now;self.draw_big()
        self.frame_pending=True;self.root.after_idle(self.frame)
    def draw_big(self):
        if not self.big_tree:return
        started=time.perf_counter();ids,metrics=self.big_tree.query(self.big_rect);results=[]
        for i in ids:
            s=self.big_store.get(i);result=cohen_sutherland(s,self.big_rect)
            if result is not None:results.append((s,result))
        compute=(time.perf_counter()-started)*1000;p=self.big_plot
        grid_key=(p.scale,p.pan,p.canvas.winfo_width(),p.canvas.winfo_height())
        if getattr(self,'big_grid_key',None)!=grid_key:p.grid(preserve=True);self.big_grid_key=grid_key
        stride=max(1,math.ceil(len(results)/1500))
        visible=results[::stride];c=p.canvas
        scale=p.scale;ox=c.winfo_width()/2+p.pan[0];oy=c.winfo_height()/2+p.pan[1]
        while len(self.big_items)<len(visible):self.big_items.append((c.create_line(0,0,0,0,fill='#b8c2cd',width=1),c.create_line(0,0,0,0,fill='#128467',width=2)))
        for i,(source_id,result_id) in enumerate(self.big_items):
            if i>=len(visible):c.itemconfigure(source_id,state='hidden');c.itemconfigure(result_id,state='hidden');continue
            for item,s in zip((source_id,result_id),visible[i]):
                c.coords(item,ox+s[0]*scale,oy-s[1]*scale,ox+s[2]*scale,oy-s[3]*scale);c.itemconfigure(item,state='normal')
        c.delete('window');ring=rect_ring(self.big_rect);points=[v for point in ring for v in p.screen(*point)];c.create_polygon(*points,fill='',outline='#d88b15',width=3,tags='window')
        for point in ring:
            x,y=p.screen(*point);c.create_rectangle(x-4,y-4,x+4,y+4,fill='#d88b15',outline='white',tags='window')
        full=(time.perf_counter()-started)*1000
        fps=len(self.frame_times)/sum(self.frame_times) if self.frame_times else 0
        self.big_info.set(f'База: {len(self.big_store):,} • узлов: {metrics["nodes"]} • проверено AABB: {metrics["tested"]:,} • кандидатов: {len(ids)} • видимых: {len(results)} • показано: {len(results[::stride])} • запрос + отсечение: {compute:.2f} мс • кадр: {full:.2f} мс • FPS: {fps:.1f}')
    def run_benchmark(self):
        output=Path(sys.executable).resolve().parent/'results' if getattr(sys,'frozen',False) else Path(__file__).resolve().parent.parent/'results'
        self.job(lambda:('benchmark',benchmark(output,lambda s:self.events.put(('progress',s)))))
    def show_benchmark(self,result):
        self.bench_result=result;self.bench_table.delete(*self.bench_table.get_children())
        for row in result['spatial']:self.bench_table.insert('','end',values=(row['extent'],row['depth'],f"{row['build_s']:.3f}",f"{row['query_clip_ms']:.3f}",f"{row['tested']:.0f}",f"{row['visible']:.0f}"))
        self.bench_info.set(' • '.join(f"{r['method']}: × {r['multiplications']:,}, ÷ {r['divisions']:,}, {r['seconds']:.3f} с / {r['count']:,} отрезков" for r in result['operations']));self.draw_benchmark()
    def draw_benchmark(self):
        if not self.bench_result:return
        c=self.chart;c.delete('all');w,h=max(600,c.winfo_width()),max(280,c.winfo_height());rows=self.bench_result['spatial'];maximum=max(r['query_clip_ms'] for r in rows)
        left,top,right,bottom=75,40,w-40,h-75;c.create_line(left,top,left,bottom,right,bottom,fill='#697c90')
        c.create_text(left,18,text='Время запроса + отсечения, мс; построение индекса исключено',anchor='w',font=('Segoe UI',11,'bold'))
        for i in range(5):
            y=bottom-(bottom-top)*i/4;c.create_line(left,y,right,y,fill='#e1e8ef');c.create_text(left-8,y,text=f'{maximum*i/4:.2f}',anchor='e')
        for depth in (0,4,7,10):x=left+depth/10*(right-left);c.create_text(x,bottom+15,text=str(depth))
        c.create_text(right,bottom+35,text='Глубина дерева',anchor='e')
        for j,(extent,color) in enumerate(zip((2000,6000,12000),('#b05d71','#2769b0','#128467'))):
            coords=[]
            for row in rows:
                if row['extent']==extent:coords.extend((left+row['depth']/10*(right-left),bottom-row['query_clip_ms']/max(maximum,EPS)*(bottom-top)))
            if len(coords)>=4:c.create_line(*coords,fill=color,width=3)
            c.create_text(left+j*240,bottom+50,text=f'Область ±{extent}',fill=color,anchor='w')
    def close(self):
        self.closing=True;self.animation.set(False)
        if self.timer_active:ctypes.windll.winmm.timeEndPeriod(1)
        self.root.destroy()
    def run(self):self.root.mainloop()
