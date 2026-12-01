import json
import math
from pathlib import Path
from engine.geometry import validate_rect
from engine.spatial import SegmentStore

def load_segments(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        first=stream.readline().strip()
        try:count=int(first)
        except ValueError:raise ValueError('Первая строка должна содержать число отрезков')
        if not 0<=count<=2000000:raise ValueError('Допускается от 0 до 2 000 000 отрезков')
        store=SegmentStore()
        for i in range(count):
            values=stream.readline().split()
            if len(values)!=4:raise ValueError(f'Строка {i+2}: требуется четыре координаты')
            s=tuple(map(float,values))
            if not all(math.isfinite(v) and abs(v)<=1e7 for v in s):raise ValueError('Координаты должны быть конечными, модуль до 10⁷')
            store.add(s)
        rect=validate_rect(tuple(map(float,stream.readline().split())))
        if stream.read().strip():raise ValueError('Лишние данные после окна')
    return store,rect

def validate_rings(rings):
    if not isinstance(rings,list) or not rings:raise ValueError('Нужен непустой список контуров')
    for ring in rings:
        if len(ring)<3:raise ValueError('В контуре должно быть минимум три вершины')
        for p in ring:
            if len(p)!=2 or not all(isinstance(v,(int,float)) and math.isfinite(v) and abs(v)<=10000 for v in p):raise ValueError('Вершина: два конечных числа, модуль до 10000')
    if sum(map(len,rings))>1200:raise ValueError('Допускается до 1200 вершин')
    return [[tuple(p) for p in ring] for ring in rings]

def load_scene(text):
    value=json.loads(text)
    return validate_rings(value['subject']),validate_rings(value['clipper'])
