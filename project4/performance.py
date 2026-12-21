"""Sampled placement benchmark. Run separately from interactive inference."""
import argparse
import csv
from pathlib import Path
from model import scenario
from placement import assign, optimal
from research import timed


def samples(name,n,seed):
    data=scenario(name,n,seed)
    paths=[f['path'] for f in data['flows']]
    (best,_),search_ms=timed(optimal,paths,len(data['nodes']))
    capacities={0,best//4,best//2,3*best//4,best-1,best,min(n,best+1)}
    for c in sorted(capacities):
        for method in ('random','greedy','max'):
            plan,ms=timed(assign,paths,c,method,seed)
            if method=='max' and (len(plan)==n)!=(c>=best):
                raise AssertionError('inconsistent optimal capacity')
            yield dict(topology=name,n=n,seed=seed,c=c,best=best,relative_capacity=c/best,
                       method=method,measured=len(plan),coverage=len(plan)/n,
                       placement_ms=ms,optimal_ms=search_ms)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--sizes',nargs='+',type=int,default=[100,200,500,1000])
    parser.add_argument('--topology',choices=['grid','star','barbell','ring'],default='grid')
    parser.add_argument('--seed',type=int,default=42)
    args=parser.parse_args()
    if not all(1<=n<=1000 for n in args.sizes):
        parser.error('sizes must be between 1 and 1000')
    target=Path(__file__).with_name('performance.csv')
    tmp=target.with_suffix('.csv.tmp')
    with tmp.open('w',newline='') as f:
        writer=None
        for n in args.sizes:
            for row in samples(args.topology,n,args.seed):
                if writer is None:
                    writer=csv.DictWriter(f,fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
    tmp.replace(target)
