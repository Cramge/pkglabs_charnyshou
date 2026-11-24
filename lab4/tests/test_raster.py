import math
import unittest

from engine.grid import TraceTarget, VirtualGrid
from engine.raster import LINE_METHODS, bresenham_circle, pitteway_ellipse, wu_line
from engine.benchmark import line_workload, run_benchmark


class RasterTests(unittest.TestCase):
    def test_all_octants_endpoints_and_distance(self):
        for name,function in LINE_METHODS.items():
            for x,y in ((17,6),(6,17),(-6,17),(-17,6),(-17,-6),(-6,-17),(6,-17),(17,-6),(0,17),(17,0),(0,-17),(-17,0)):
                for start,end in (((0,0),(x,y)),((x,y),(0,0))):
                    with self.subTest(name=name,start=start,end=end):
                        trace=TraceTarget()
                        function(trace,*start,*end)
                        coordinates={(a,b) for a,b,_ in trace.points}
                        self.assertIn(start,coordinates)
                        self.assertIn(end,coordinates)
                        for a,b,alpha in trace.points:
                            distance=abs(y*a-x*b)/math.hypot(x,y)
                            self.assertLessEqual(distance,1.01)
                            self.assertGreater(alpha,0)
                            self.assertLessEqual(alpha,1)

    def test_degenerate_line(self):
        for function in LINE_METHODS.values():
            target=TraceTarget()
            function(target,3,-2,3,-2)
            self.assertEqual([(3,-2,1.0)],target.points)

    def test_line_connectivity(self):
        for name,function in LINE_METHODS.items():
            if name.startswith("Ву"):
                continue
            target=TraceTarget()
            function(target,-7,12,17,-9)
            for (x,y,_),(xx,yy,_) in zip(target.points,target.points[1:]):
                self.assertEqual(1,max(abs(x-xx),abs(y-yy)))

    def test_wu_coverage(self):
        target=TraceTarget()
        wu_line(target,0,0,8,3)
        for x in range(1,8):
            self.assertAlmostEqual(1,sum(a for xx,_,a in target.points if xx==x))
        self.assertTrue(any(0<a<1 for _,_,a in target.points))
        self.assertAlmostEqual(.5,sum(a for x,_,a in target.points if x==0))

    def test_circle_symmetry_and_radius(self):
        for radius in (0,1,2,7,19):
            trace=TraceTarget()
            bresenham_circle(trace,3,-2,radius)
            points={(x-3,y+2) for x,y,_ in trace.points}
            for x,y in points:
                self.assertIn((-x,y),points)
                self.assertIn((y,x),points)
                self.assertLessEqual(abs(math.hypot(x,y)-radius),.75)

    def test_ellipse_axes_and_symmetry(self):
        for a,b in ((15,8),(8,15),(1,1),(30,1),(1,30),(0,5),(5,0)):
            trace=TraceTarget()
            pitteway_ellipse(trace,0,0,a,b)
            points={(x,y) for x,y,_ in trace.points}
            self.assertIn((a,0),points)
            self.assertIn((0,b),points)
            for x,y in points:
                self.assertIn((-x,y),points)
                self.assertIn((x,-y),points)

    def test_grid_clipping_and_alpha(self):
        grid=VirtualGrid(5,5)
        grid.set_pixel(0,0,.5)
        grid.set_pixel(99,99,1)
        self.assertEqual(128,grid.data[2][2])
        grid.set_pixel(0,0,.25)
        self.assertEqual(128,grid.data[2][2])
        self.assertEqual(1,len(list(grid.pixels())))
        grid.clear()
        self.assertFalse(list(grid.pixels()))

    def test_euclidean_pattern_repeats(self):
        function=LINE_METHODS['Кастл—Питвей — отрезок']
        trace=TraceTarget()
        function(trace,0,0,18,6)
        first=trace.points[:3]
        second=trace.points[3:6]
        self.assertEqual([(x+3,y+1,a) for x,y,a in first],second)

    def test_benchmark_small_and_deterministic(self):
        self.assertEqual(line_workload(16,8),line_workload(16,8))
        result=run_benchmark(line_count=16,circle_count=8)
        self.assertEqual(31,len(result['results']))
        self.assertEqual(8,next(r['count'] for r in result['results'] if r['series']=='circles'))
        self.assertTrue(all(r['seconds']>0 for r in result['results']))


if __name__=='__main__':
    unittest.main()
