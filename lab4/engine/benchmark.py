import csv
import json
import math
import platform
import random
import sys
import time
from pathlib import Path

from engine.grid import VirtualGrid
from engine.raster import LINE_METHODS, bresenham_circle


def line_workload(count, length, seed=410):
    rng = random.Random(seed)
    lines = []
    for index in range(count):
        major = rng.randint(max(1, length // 2), length)
        minor = rng.randint(1, max(1, major - 1))
        octant = index % 8
        x, y = (major, minor) if octant % 2 == 0 else (minor, major)
        if octant in (2, 3, 4, 5):
            x = -x
        if octant in (4, 5, 6, 7):
            y = -y
        lines.append((0, 0, x, y))
    return lines


def run_benchmark(progress=None, cancelled=None, line_count=100000, circle_count=50000):
    grid = VirtualGrid(513, 513)
    lines = line_workload(line_count, 64)
    rng = random.Random(411)
    circles = [(rng.randint(-24,24), rng.randint(-24,24), rng.randint(1,96)) for _ in range(circle_count)]
    checkpoints = sorted({max(1, line_count // 10), max(1, line_count // 2), line_count})
    results = []
    jobs = len(LINE_METHODS) * 4 + 1
    done = 0

    def check():
        if cancelled and cancelled():
            raise InterruptedError("Бенчмарк отменен")

    for name, function in LINE_METHODS.items():
        grid.clear()
        started = time.perf_counter_ns()
        for index, coordinates in enumerate(lines, 1):
            function(grid, *coordinates)
            if index in checkpoints:
                seconds = (time.perf_counter_ns() - started) / 1e9
                results.append(dict(series="count", method=name, count=index, length=64, seconds=seconds))
            if index % 1000 == 0:
                check()
        done += 1
        if progress:
            progress(done, jobs, name)
    grid.clear()
    started = time.perf_counter_ns()
    for index, coordinates in enumerate(circles,1):
        bresenham_circle(grid, *coordinates)
        if index % 1000 == 0:
            check()
    results.append(dict(series="circles", method="Брезенхем — окружность", count=circle_count, length=96, seconds=(time.perf_counter_ns()-started)/1e9))
    done += 1
    if progress:
        progress(done, jobs, "Окружности")
    for length in (8,32,128):
        sample_count = min(10000, line_count)
        sample = line_workload(sample_count, length)
        for name, function in LINE_METHODS.items():
            check()
            grid.clear()
            started = time.perf_counter_ns()
            for index, coordinates in enumerate(sample):
                function(grid,*coordinates)
                if index % 1000 == 0:
                    check()
            results.append(dict(series="length",method=name,count=sample_count,length=length,seconds=(time.perf_counter_ns()-started)/1e9))
            done += 1
            if progress:
                progress(done,jobs,f"{name}, длина до {length}")
    return {"metadata":{"python":sys.version,"platform":platform.platform(),"seed":410,"timer":"perf_counter_ns", "line_count":line_count,"circle_count":circle_count,"timing":"Only raster generation; random input and clearing excluded. One cumulative run per count series."},"results":results}


def save_results(result, folder):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    (folder / "benchmark.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    with (folder / "benchmark.csv").open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=("series","method","count","length","seconds"))
        writer.writeheader()
        writer.writerows(result["results"])
