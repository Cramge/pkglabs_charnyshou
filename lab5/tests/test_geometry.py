import random
import tempfile
import unittest
from pathlib import Path
from engine.geometry import EPS,Operations,cohen_sutherland,convex_edges,cyrus_beck,rect_ring,signed_area
from engine.polygons import inside,weiler_atherton
from engine.spatial import Quadtree,generate
from engine.io import load_segments,load_scene

class GeometryTests(unittest.TestCase):
    def setUp(self):self.rect=(-1.,-1.,1.,1.);self.edges=convex_edges(rect_ring(self.rect))
    def same(self,a,b):
        self.assertEqual(a is None,b is None)
        if a is not None:
            for x,y in zip(a,b):self.assertAlmostEqual(x,y,places=6)
    def test_boundaries(self):
        for s in ((-1,-1,1,-1),(-1,1,1,1),(-1,-1,-1,1),(1,-1,1,1)):
            self.same(s,cohen_sutherland(s,self.rect));self.same(s,cyrus_beck(s,self.edges))
    def test_vertex_points(self):
        for x,y in rect_ring(self.rect):
            s=(x,y,x,y);self.same(s,cohen_sutherland(s,self.rect));self.same(s,cyrus_beck(s,self.edges))
    def test_parallel_outside_and_point(self):
        for s in ((-3,2,3,2),(2,-3,2,3),(2,2,2,2)):
            self.assertIsNone(cohen_sutherland(s,self.rect));self.assertIsNone(cyrus_beck(s,self.edges))
    def test_epsilon_near_border(self):
        for s in ((-1,-1-EPS/2,1,-1-EPS/2),(1+EPS/2,0,1+EPS/2,0)):
            self.assertIsNotNone(cohen_sutherland(s,self.rect));self.assertIsNotNone(cyrus_beck(s,self.edges))
    def test_tangent_corner(self):
        s=(-2,0,0,2);self.same((-1,1,-1,1),cohen_sutherland(s,self.rect));self.same((-1,1,-1,1),cyrus_beck(s,self.edges))
    def test_random_equivalence(self):
        rng=random.Random(5)
        for _ in range(5000):
            s=tuple(rng.uniform(-5,5) for _ in range(4));self.same(cohen_sutherland(s,self.rect),cyrus_beck(s,self.edges))
    def test_clockwise_window(self):
        self.same(cyrus_beck((-5,0,5,0),self.edges),cyrus_beck((-5,0,5,0),convex_edges(list(reversed(rect_ring(self.rect))))))
    def test_nonconvex_window_rejected(self):
        with self.assertRaises(ValueError):convex_edges([(0,0),(2,0),(1,.5),(2,2),(0,2)])
    def test_operation_counts(self):
        a,b=Operations(),Operations();cohen_sutherland((-2,0,2,0),self.rect,a);cyrus_beck((-2,0,2,0),self.edges,b)
        self.assertEqual((2,2),(a.multiplications,a.divisions));self.assertEqual((20,2),(b.multiplications,b.divisions))
    def test_spatial_query_and_update(self):
        store=generate(3000,100);tree=Quadtree(store,7,extent=150)
        from engine.geometry import aabb_mask
        def check():
            expected={i for i in range(len(store)) if not aabb_mask(store.box(i),(-20,-20,20,20))}
            actual,_=tree.query((-20,-20,20,20));self.assertEqual(expected,set(actual));self.assertEqual(len(actual),len(set(actual)))
        check()
        for i in range(50):tree.update(i,(-1,-1,1,1))
        check()
    def test_txt_and_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'a.txt';p.write_text('1\n-2 0 2 0\n-1 -1 1 1\n',encoding='utf-8');s,r=load_segments(p);self.assertEqual(1,len(s));self.assertEqual(self.rect,r)
            p.write_text('1\nnan 0 2 0\n-1 -1 1 1\n',encoding='utf-8')
            with self.assertRaises(ValueError):load_segments(p)
    def area(self,rings):return sum(signed_area(r) for r in rings)
    def test_polygon_hole(self):
        outer=rect_ring((-3,-3,3,3));hole=rect_ring((-1,-1,1,1));result,m=weiler_atherton([outer,hole],[rect_ring((-2,-2,2,2))]);self.assertAlmostEqual(12,self.area(result));self.assertEqual(1,m['holes']);self.assertFalse(inside((0,0),result))
    def test_polygon_split(self):
        s=[(-3,-3),(3,-3),(3,3),(1,3),(1,-1),(-1,-1),(-1,3),(-3,3)]
        result,m=weiler_atherton([s],[rect_ring((-4,0,4,2))]);self.assertEqual(2,m['components']);self.assertAlmostEqual(8,self.area(result))
    def test_polygon_self_crossing(self):
        result,m=weiler_atherton([[(-2,-2),(2,2),(-2,2),(2,-2)]],[rect_ring(self.rect)]);self.assertEqual(2,m['components']);self.assertAlmostEqual(2,self.area(result))
    def test_polygon_crosses_clipper_vertices(self):
        result,_=weiler_atherton([[(0,-2),(2,0),(0,2),(-2,0)]],[rect_ring(self.rect)]);self.assertAlmostEqual(4,self.area(result))
    def test_polygon_coincident_and_disjoint(self):
        r=rect_ring(self.rect);result,_=weiler_atherton([r],[r]);self.assertAlmostEqual(4,self.area(result))
        result,_=weiler_atherton([r],[rect_ring((3,3,4,4))]);self.assertFalse(result)
    def test_polygon_collinear_touch(self):
        result,_=weiler_atherton([rect_ring(self.rect)],[rect_ring((1,-1,3,1))]);self.assertFalse(result)
    def test_polygon_point_membership(self):
        s=[(-3,-3),(3,-3),(3,3),(1,3),(1,-1),(-1,-1),(-1,3),(-3,3)];c=rect_ring((-2,-2,2,2));result,_=weiler_atherton([s],[c])
        for ix in range(-39,40,2):
            for iy in range(-39,40,2):
                p=(ix/10+.013,iy/10+.017);self.assertEqual(inside(p,[s]) and inside(p,[c]),inside(p,result))

if __name__=='__main__':unittest.main()
