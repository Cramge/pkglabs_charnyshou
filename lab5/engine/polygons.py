import math
from collections import defaultdict
from engine.geometry import EPS,cross,near,signed_area,sub

def edges(rings):return [(a,b) for ring in rings for a,b in zip(ring,ring[1:]+ring[:1]) if not near(a,b)]

def inside(p,rings):
    x,y=p;result=False
    for a,b in edges(rings):
        ay=a[1]-y;by=b[1]-y
        ay=0. if abs(ay)<=EPS else ay;by=0. if abs(by)<=EPS else by
        if (ay>0)!=(by>0) and a[0]+(-ay)*(b[0]-a[0])/(by-ay)>x+EPS:result=not result
    return result

def parameters(a,b,c,d):
    r,s=sub(b,a),sub(d,c);length=math.hypot(*r);other=math.hypot(*s)
    den=cross(r,s);q=sub(c,a)
    if abs(den)>EPS*max(length,other):
        t,u=cross(q,s)/den,cross(q,r)/den
        if -EPS/length<=t<=1+EPS/length and -EPS/other<=u<=1+EPS/other:return [(max(0.,min(1.,t)),max(0.,min(1.,u)))]
        return []
    if abs(cross(q,r))>EPS*length:return []
    axis=0 if abs(r[0])>=abs(r[1]) else 1;second=0 if abs(s[0])>=abs(s[1]) else 1
    found=[]
    for p in (a,b,c,d):
        t=(p[axis]-a[axis])/r[axis];u=(p[second]-c[second])/s[second]
        if -EPS/length<=t<=1+EPS/length and -EPS/other<=u<=1+EPS/other:found.append((max(0.,min(1.,t)),max(0.,min(1.,u))))
    return found

def weiler_atherton(subject,clipper):
    all_edges=edges(subject)+edges(clipper)
    if len(all_edges)>1200:raise ValueError('Допускается до 1200 рёбер')
    split=[[0.,1.] for _ in all_edges];intersections=0
    for i,(a,b) in enumerate(all_edges):
        for j in range(i+1,len(all_edges)):
            for t,u in parameters(a,b,*all_edges[j]):split[i].append(t);split[j].append(u);intersections+=1
    nodes=[];cells=defaultdict(list);step=EPS*4
    def node(p):
        key=(math.floor(p[0]/step),math.floor(p[1]/step))
        for x in range(key[0]-1,key[0]+2):
            for y in range(key[1]-1,key[1]+2):
                for index in cells[x,y]:
                    if math.hypot(nodes[index][0]-p[0],nodes[index][1]-p[1])<=step:return index
        index=len(nodes);nodes.append(p);cells[key].append(index);return index
    boundary=set()
    for (a,b),cuts in zip(all_edges,split):
        r=sub(b,a);length=math.hypot(*r);cuts=sorted(cuts);unique=[cuts[0]]
        for t in cuts[1:]:
            if (t-unique[-1])*length>EPS:unique.append(t)
        for t,u in zip(unique,unique[1:]):
            p=(a[0]+t*r[0],a[1]+t*r[1]);q=(a[0]+u*r[0],a[1]+u*r[1]);middle=((p[0]+q[0])/2,(p[1]+q[1])/2)
            delta=max(EPS*8,min(1e-5,(u-t)*length*.001));nx,ny=-r[1]/length*delta,r[0]/length*delta
            left=(middle[0]+nx,middle[1]+ny);right=(middle[0]-nx,middle[1]-ny)
            l=inside(left,subject) and inside(left,clipper);rr=inside(right,subject) and inside(right,clipper)
            if l==rr:continue
            i,j=node(p),node(q)
            if i!=j:boundary.add((i,j) if l else (j,i))
    outgoing=defaultdict(list)
    for a,b in boundary:outgoing[a].append(b)
    used=set();rings=[]
    for first in sorted(boundary):
        if first in used:continue
        path=[];edge=first
        for _ in range(len(boundary)+1):
            if edge in used:break
            used.add(edge);a,b=edge;path.append(nodes[a])
            if b==first[0]:
                if len(path)>=3 and abs(signed_area(path))>EPS*EPS:rings.append(path)
                break
            choices=[c for c in outgoing[b] if (b,c) not in used]
            if not choices:raise ArithmeticError('Незамкнутая граница: слишком близкие вершины')
            reverse=math.atan2(nodes[a][1]-nodes[b][1],nodes[a][0]-nodes[b][0])
            c=min(choices,key=lambda c:(reverse-math.atan2(nodes[c][1]-nodes[b][1],nodes[c][0]-nodes[b][0]))%(2*math.pi))
            edge=(b,c)
    return rings,{'intersections':intersections,'boundary_edges':len(boundary),'components':sum(signed_area(r)>EPS*EPS for r in rings),'holes':sum(signed_area(r)<-EPS*EPS for r in rings)}
