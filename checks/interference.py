"""Does someone running the evaluation lab slow down a parent's search?"""
from system import service, ThreadPoolExecutor, timed, search, read, dist, tempfile, Path, httpx, json
import threading
def sample(interfere):
    with tempfile.TemporaryDirectory() as d,service(Path(d)/'study.sqlite') as c:
        assert read(c)['revision']==0
        stop=threading.Event()
        start=threading.Event()
        def lab():
            runs=0
            with httpx.Client(base_url=c.base_url,trust_env=False,timeout=10) as other:
                while not stop.is_set():
                    start.set()
                    other.post('/api/eval',json=dict(seed=runs,n=1000,scenario='reference')).raise_for_status()
                    runs+=1
            return runs
        with ThreadPoolExecutor(max_workers=1) as pool:
            if interfere:
                job=pool.submit(lab)
                assert start.wait(timeout=3)
            try:
                ts=[]
                for i in range(100):
                    ms,r=timed(lambda:search(c,i,'cardio 45 min Juniper HMO'))
                    assert r['revision']==i+1
                    ts.append(ms)
            finally: stop.set()
            return dict(**dist(ts),simulations=job.result() if interfere else 0)
if __name__=='__main__':
    print(json.dumps([sample(x) for x in (False,True,True,False,False,True)],indent=2))
