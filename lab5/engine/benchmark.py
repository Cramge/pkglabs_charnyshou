import csv
import json
import math
import platform
import time
from pathlib import Path
from engine.geometry import Operations,cohen_sutherland,convex_edges,cyrus_beck,rect_ring
from engine.spatial import Quadtree,generate

def run(folder,progress=lambda s:None,count=500000):
    rows=[];operation_rows=[]
    queries=[(1200*math.cos(i*.7)-120,1200*math.sin(i*.7)-120,1200*math.cos(i*.7)+120,1200*math.sin(i*.7)+120) for i in range(12)]
    for extent in (2000,6000,12000):
        progress(f'Генерация {count:,}, область ±{extent}')
        store=generate(count,extent)
        for depth in (0,4,7,10):
            progress(f'Индекс: глубина {depth}, область ±{extent}')
            start=time.perf_counter();tree=Quadtree(store,depth,extent=extent+40);build=time.perf_counter()-start
            elapsed=0.;candidates=0;tested=0;visible=0
            for rect in queries:
                start=time.perf_counter();indices,metrics=tree.query(rect)
                for i in indices:
                    if cohen_sutherland(store.get(i),rect) is not None:visible+=1
                elapsed+=time.perf_counter()-start;candidates+=len(indices);tested+=metrics['tested']
            rows.append(dict(count=count,extent=extent,density=count/(4*extent*extent),depth=depth,build_s=build,query_clip_ms=elapsed/len(queries)*1000,tested=tested/len(queries),candidates=candidates/len(queries),visible=visible/len(queries)))
    rect=(-100,-80,100,80);edges=convex_edges(rect_ring(rect));store=generate(10000,300)
    for name,function in (('Сазерленд—Коэн',lambda s,o:cohen_sutherland(s,rect,o)),('Сайрус—Бек',lambda s,o:cyrus_beck(s,edges,o))):
        stats=Operations();start=time.perf_counter();visible=sum(function(store.get(i),stats) is not None for i in range(len(store)))
        operation_rows.append(dict(method=name,count=len(store),visible=visible,seconds=time.perf_counter()-start,multiplications=stats.multiplications,divisions=stats.divisions,iterations=stats.iterations))
    result={'metadata':{'python':platform.python_version(),'platform':platform.platform(),'seed':510,'queries':len(queries),'timing':'quadtree query plus exact clipping; excludes build, generation and rendering'},'spatial':rows,'operations':operation_rows}
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    (folder/'benchmark.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    with (folder/'benchmark.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    return result
