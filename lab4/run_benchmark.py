from pathlib import Path

from engine.benchmark import run_benchmark, save_results


if __name__=='__main__':
    result=run_benchmark(progress=lambda done,total,name:print(f'{done}/{total}: {name}',flush=True))
    save_results(result,Path(__file__).resolve().parent/'results')
