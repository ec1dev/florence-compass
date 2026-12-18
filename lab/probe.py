"""Local warm read-to-decision latency, no HTTP, model calls or concurrency."""
import tempfile,time,json,sys
from pathlib import Path
import numpy as np
from worlds import draw
from store import connect,ingest,search,remember,DAY

def probe(seed,k,reps=300):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"demo.sqlite"
        db=connect(path)
        w=draw(seed,1,k=k)
        now=1000*DAY
        rows=[]
        with db:
            for i in range(k):
                db.execute("INSERT INTO site VALUES(?,?,?)",(i+1,w.drive[0,i],w.wait[0,i]))
        for i,f,s in np.argwhere(w.reports.seen[0,:,:,:3]).tolist():
            key=(0,i,f,s)
            rows.append((f"src-{i}-{f}-{s}",i+1,f,s,now-round(w.reports.age[key]*DAY),
                         now,int(w.reports.yes[key])))
        ingest(db,rows)
        ingest(db,rows)
        remember(db,"F",0,"v1",0,1)
        before=search(db,"F",now)
        db.close()
        db=connect(path)
        assert search(db,"F",now)==before
        assert db.execute("SELECT count(*) FROM report").fetchone()[0]==len(rows)
        times=[]
        for _ in range(reps):
            t=time.perf_counter_ns()
            search(db,"F",now)
            times.append((time.perf_counter_ns()-t)/1e6)
        db.close()
        return dict(sites=k,reports=len(rows),n=reps,p50_ms=float(np.median(times)),
                    p95_ms=float(np.percentile(times,95)),restart_equal=True)

if __name__=="__main__":
    seed=json.loads(Path(sys.argv[1]).read_text())["seed"] if len(sys.argv)>1 else 0
    print(json.dumps([probe(np.random.SeedSequence(seed,spawn_key=(100,k)),k)
                      for k in [12,100,500]],indent=2))
