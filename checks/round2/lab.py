"""Compare each interval to an independent calculation from paired trial outcomes."""
from pathlib import Path
import math, statistics, sys, json, tempfile
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root),str(root/'checks')]
from system import service, read
from study import run_batch

def check():
    scenarios=['reference','old','shared_error','shock','hidden_copies','low_access','clean','sparse']
    checks=0
    with tempfile.TemporaryDirectory() as d,service(Path(d)/'x.sqlite') as client:
        state=read(client)
        for i,scenario in enumerate(scenarios):
            n=250 if i%2==0 else 1000
            seed=[0,4294967295,4154776929,1323321988,89269748,84237650,324905479,2238360884][i]
            req=dict(seed=seed,scenario=scenario,n=n)
            a=client.post('/api/eval',json=req).raise_for_status().json()
            assert a['params']==req and set(a)=={'params','paired','ask','rank'}
            raw=run_batch(seed,n,scenario)
            for key,group,first,second,metric in [
                ('filter_vs_fresh','rank','filter','fresh','hit'),
                ('switch_vs_plan','ask','switch','plan','hit'),
                ('questions_saved','ask','plan','switch','nq')]:
                vals=[int(x)-int(y) for x,y in zip(raw[group,first][metric],raw[group,second][metric])]
                delta=statistics.mean(vals)
                half=1.96*statistics.stdev(vals)/math.sqrt(n)
                item=a['paired'][key]
                for f,v in zip(('delta','lower','upper'),(delta,delta-half,delta+half)):
                    assert math.isclose(item[f],v,abs_tol=1e-12)
                assert item['better']==vals.count(1) and item['worse']==vals.count(-1)
                checks+=1
            assert read(client)==state
        assert a==client.post('/api/eval',json=req).raise_for_status().json()
        for bad in (dict(n=99999),dict(seed=-1),dict(seed=2**32),dict(scenario='na'),dict(revision=1)):
            assert client.post('/api/eval',json={**req,**bad}).status_code==422
        assert read(client)==state
        return dict(scenarios=len(scenarios),paired_intervals_checked=checks,
                    repeatable=True,isolated=True,invalid_requests_rejected=5)
if __name__=="__main__":
    print(json.dumps(check(),indent=2))
