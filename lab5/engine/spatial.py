import math
import random
from array import array
from engine.geometry import EPS,aabb_mask,bounds

class SegmentStore:
    def __init__(self):self.data=array('d');self.boxes=array('d')
    def __len__(self):return len(self.data)//4
    def add(self,s):self.data.extend(s);self.boxes.extend(bounds(s))
    def get(self,i):return tuple(self.data[i*4:i*4+4])
    def box(self,i):return tuple(self.boxes[i*4:i*4+4])
    def set(self,i,s):self.data[i*4:i*4+4]=array('d',s);self.boxes[i*4:i*4+4]=array('d',bounds(s))

def generate(count=500000,extent=6000,seed=510):
    rng=random.Random(seed);store=SegmentStore()
    for _ in range(count):
        x,y=rng.uniform(-extent,extent),rng.uniform(-extent,extent)
        angle=rng.random()*math.tau;length=rng.uniform(2,35)
        store.add((x,y,x+length*math.cos(angle),y+length*math.sin(angle)))
    return store

class Node:
    __slots__=('rect','level','ids','children')
    def __init__(self,rect,level):self.rect=rect;self.level=level;self.ids=array('I');self.children=None

class Quadtree:
    def __init__(self,store,depth=8,capacity=64,extent=None):
        self.store=store;self.depth=depth;self.capacity=capacity;self.locations=[None]*len(store)
        if extent is None:
            boxes=store.boxes
            extent=max((abs(v) for v in boxes),default=1)+1
        self.root=Node((-extent,-extent,extent,extent),0)
        for i in range(len(store)):self._insert(self.root,i,store.box(i))
    def _child(self,node,b):
        a,c,d,e=node.rect;mx,my=(a+d)/2,(c+e)/2
        ix=0 if b[2]<mx-EPS else 1 if b[0]>mx+EPS else -1
        iy=0 if b[3]<my-EPS else 1 if b[1]>my+EPS else -1
        return ix+2*iy if ix>=0 and iy>=0 else -1
    def _insert(self,node,i,b):
        if node.children:
            child=self._child(node,b)
            if child>=0:return self._insert(node.children[child],i,b)
        node.ids.append(i);self.locations[i]=node
        if not node.children and len(node.ids)>self.capacity and node.level<self.depth:
            a,b0,c,d=node.rect;mx,my=(a+c)/2,(b0+d)/2
            node.children=[Node(r,node.level+1) for r in ((a,b0,mx,my),(mx,b0,c,my),(a,my,mx,d),(mx,my,c,d))]
            previous=node.ids;node.ids=array('I')
            for index in previous:self._insert(node,index,self.store.box(index))
    def query(self,rect):
        found=[];nodes=0;tested=0;stack=[self.root]
        while stack:
            node=stack.pop();nodes+=1
            if aabb_mask(node.rect,rect):continue
            for i in node.ids:
                tested+=1
                if not aabb_mask(self.store.box(i),rect):found.append(i)
            if node.children:stack.extend(node.children)
        return found,{'nodes':nodes,'tested':tested}
    def update(self,i,s):
        b=bounds(s)
        if b[0]<self.root.rect[0]-EPS or b[1]<self.root.rect[1]-EPS or b[2]>self.root.rect[2]+EPS or b[3]>self.root.rect[3]+EPS:
            raise ValueError('Обновлённый отрезок вышел за область дерева')
        node=self.locations[i];node.ids.remove(i);self.store.set(i,s);self._insert(self.root,i,b)
