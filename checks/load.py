"""Counterbalanced, real HTTP comparisons. Same SQLite timeout and request mix."""
import sys,json,time,tempfile,shutil
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
import system
from system import service,op,timed,dist

def worker(c,n):
    with httpx.Client(base_url=c.base_url,trust_env=False,timeout=10) as cl:
        seq=0
        codes=Counter()
        t=[]
        for i in range(n):
            body=op(seq,text='neuro 30mins Juniper HMO')
            if i==0:
                init=cl.get('/api/state')
                codes["initial_"+str(init.status_code)]+=1
                for _ in range(8):
                    if init.status_code!=503: break
                    init=cl.get('/api/state')
                    codes['retry_'+str(init.status_code)]+=1
                init.raise_for_status()
            elapsed,resp=timed(lambda:cl.post('/api/search',json=body))
            t.append(elapsed)
            codes[str(resp.status_code)]+=1
            if resp.status_code==200: seq+=1
        assert cl.get('/api/state').json()['revision']==seq
        return codes,t

def run(block,n=30):
    with tempfile.TemporaryDirectory() as d:
        original=system.ROOT
        root=Path(d)
        for name in ['contracts.py','engine.py','interpret.py','match.py','snapshot.json','study.py','worlds.py']:
            shutil.copy(original/name,root/name)
        (root/'assets').mkdir()
        shutil.copy(original/('server.py' if block=='serial' else f'checks/{block}_transaction.py'),root/'server.py')
        system.ROOT=root
        try:
            with service(root/'test.sqlite') as c, ThreadPoolExecutor(max_workers=8) as pool:
                start=time.perf_counter()
                samples=list(pool.map(lambda _:worker(c,n),range(8)))
                elapsed=time.perf_counter()-start
                codes=sum((s[0] for s in samples),Counter())
                ts=sum((s[1] for s in samples),[])
                return dict(variant=block,**dist(ts),http=dict(codes),success_per_second=round(codes["200"]/elapsed,2))
        finally: system.ROOT=original

if __name__=='__main__':
    rows=[]
    for label in ('long','short','queued','serial','short','serial','long','queued','queued','long','serial','short','serial','queued','short','long'):
        rows.append(run(label))
        print(rows[-1],file=sys.stderr,flush=True)
    print(json.dumps(rows,indent=2))
