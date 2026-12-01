import math
from dataclasses import dataclass

EPS = 1e-7

@dataclass(slots=True)
class Operations:
    multiplications: int = 0
    divisions: int = 0
    iterations: int = 0

def cross(a,b): return a[0]*b[1]-a[1]*b[0]
def sub(a,b): return a[0]-b[0],a[1]-b[1]
def near(a,b): return math.hypot(a[0]-b[0],a[1]-b[1])<=EPS
def bounds(s): return min(s[0],s[2]),min(s[1],s[3]),max(s[0],s[2]),max(s[1],s[3])

def code(x,y,r):
    return (1 if x<r[0]-EPS else 2 if x>r[2]+EPS else 0)|(4 if y<r[1]-EPS else 8 if y>r[3]+EPS else 0)

def aabb_mask(b,r):
    return (1 if b[2]<r[0]-EPS else 0)|(2 if b[0]>r[2]+EPS else 0)|(4 if b[3]<r[1]-EPS else 0)|(8 if b[1]>r[3]+EPS else 0)

def validate_rect(r):
    if len(r)!=4 or not all(math.isfinite(v) for v in r):raise ValueError('Окно: четыре конечных числа')
    if r[2]-r[0]<=EPS or r[3]-r[1]<=EPS:raise ValueError('Требуется Xmin < Xmax, Ymin < Ymax')
    return tuple(r)

def cohen_sutherland(s,r,stats=None,trace=None):
    stats=stats if stats is not None else Operations()
    x,y,u,v=s
    for _ in range(12):
        a,b=code(x,y,r),code(u,v,r);stats.iterations+=1
        if trace is not None:trace.append((a,b,(x,y,u,v)))
        if not (a|b):return x,y,u,v
        if a&b:return None
        outside=a or b
        if outside&12:
            bound=r[3] if outside&8 else r[1]
            if abs(v-y)<=EPS:return None
            xx=x+(u-x)*(bound-y)/(v-y);yy=bound
        else:
            bound=r[2] if outside&2 else r[0]
            if abs(u-x)<=EPS:return None
            yy=y+(v-y)*(bound-x)/(u-x);xx=bound
        stats.multiplications+=1;stats.divisions+=1
        if outside==a:x,y=xx,yy
        else:u,v=xx,yy
    raise ArithmeticError('Не удалось сойтись при отсечении')

def signed_area(ring):return sum(cross(a,b) for a,b in zip(ring,ring[1:]+ring[:1]))/2

def convex_edges(ring):
    if len(ring)<3:raise ValueError('Нужно не меньше трёх вершин окна')
    if not all(math.isfinite(v) for p in ring for v in p) or abs(signed_area(ring))<=EPS*EPS:raise ValueError('Вырожденное окно')
    if signed_area(ring)<-EPS:ring=list(reversed(ring))
    result=[]
    for i,a in enumerate(ring):
        b=ring[(i+1)%len(ring)];d=sub(b,a);length=math.hypot(*d)
        if length<=EPS:raise ValueError('Совпадающие вершины окна')
        n=(-d[1]/length,d[0]/length)
        if any(n[0]*(p[0]-a[0])+n[1]*(p[1]-a[1]) < -EPS for p in ring):raise ValueError('Окно должно быть выпуклым')
        result.append((a,n))
    return result

def cyrus_beck(s,edges,stats=None,trace=None):
    stats=stats if stats is not None else Operations()
    x,y,u,v=s;dx,dy=u-x,v-y;lo,hi=0.,1.
    tolerance=EPS/max(math.hypot(dx,dy),EPS)
    for i,(p,n) in enumerate(edges):
        num=n[0]*(x-p[0])+n[1]*(y-p[1]);den=n[0]*dx+n[1]*dy
        stats.multiplications+=4;stats.iterations+=1
        if abs(den)<=EPS:
            if num < -EPS:return None
        else:
            t=-num/den;stats.divisions+=1
            if den>EPS:lo=max(lo,t)
            else:hi=min(hi,t)
        if trace is not None:trace.append((i,num,den,lo,hi))
        if lo>hi+tolerance:return None
    if lo>hi:lo=hi=(lo+hi)/2
    lo=max(0.,min(1.,lo));hi=max(0.,min(1.,hi));stats.multiplications+=4
    return x+lo*dx,y+lo*dy,x+hi*dx,y+hi*dy

def rect_ring(r):
    a,b,c,d=r
    return [(a,b),(c,b),(c,d),(a,d)]
