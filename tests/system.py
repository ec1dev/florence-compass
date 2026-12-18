"""Black-box tests against real Uvicorn with temporary private storage."""
import sys, tempfile, subprocess, os, time, json, socket, statistics, uuid, sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import httpx
from statistics import median

ROOT=Path(__file__).resolve().parents[1]
@contextmanager
def service(path):
    sock=socket.socket()
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
    sock.close()
    url=f'http://127.0.0.1:{port}'
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","server:app","--host","127.0.0.1",
                          "--port",str(port),"--no-access-log","--log-level","error"],cwd=ROOT,
              env={**os.environ,"COMPASS_DB":str(path),"COMPASS_TIMEOUT":"0.45"})
    try:
        with httpx.Client(base_url=url,timeout=8,trust_env=False) as c:
            for _ in range(150):
                try:
                    if c.get('/api/health').status_code==200: break
                except httpx.ConnectError: pass
                if proc.poll()!=None: raise RuntimeError("Server startup failed")
                time.sleep(.05)
            else: raise TimeoutError("Server failed to start")
            yield c
    finally:
        proc.kill()
        proc.wait(timeout=6)
def op(v,**kw):
    return dict(key=str(uuid.uuid4()),revision=v,**kw)
def read(c):
    return c.get('/api/state').raise_for_status().json()
def search(c,v,text):
    return c.post('/api/search',json=op(v,text=text)).raise_for_status().json()
def change(c,v,a,value=''):
    return c.post('/api/action',json=op(v,action=a,value=value)).raise_for_status().json()
def dist(ts):
    return dict(n=len(ts),median_ms=round(median(ts),3),p95_ms=round(statistics.quantiles(ts,n=100,method='inclusive')[94],3),maximum_ms=round(max(ts),3))
def timed(f):
    t=time.perf_counter_ns()
    r=f()
    return (time.perf_counter_ns()-t)/1e6,r

def experiment(path):
    result={}
    with service(path) as c:
        # A reviewer can scrub through the local film without creating a session.
        clip=c.head('/demo').raise_for_status()
        assert clip.headers['content-type']=='video/mp4'
        assert int(clip.headers['content-length'])==(ROOT/'preview'/'compass.mp4').stat().st_size
        start=c.get('/demo',headers={'Range':'bytes=0-31'})
        assert start.status_code==206 and len(start.content)==32
        assert start.content[4:8]==b'ftyp' and not c.cookies
        result['video_ranges']=True
        assert c.post('/api/search',json=op(0,text="neuro")).status_code==401
        initial=read(c)
        assert initial['revision']==0
        body=op(0,text="neuro")
        with ThreadPoolExecutor(max_workers=12) as pool:
            def attempt(x):
                return c.post('/api/search',json=x)
            replies=list(pool.map(attempt,[body]*24))
            assert all(r.status_code==200 for r in replies)
            result['duplicate_replays']=sum(r.json()['replayed'] for r in replies)
            assert result['duplicate_replays']==23 and read(c)['revision']==1
            assert attempt(dict(body,text="allergy")).status_code==409
            edits=list(pool.map(attempt,[op(1,text='neuro') for _ in range(24)]))
            result['race_winners']=sum(r.status_code==200 for r in edits)
            result['race_rejected']=sum(r.status_code==409 for r in edits)
            assert result['race_winners']==1 and result['race_rejected']==23
        assert read(c)['stage']=='plan'
        r=change(c,2,"plan","ppo")
        assert r['stage']=='results'
        site=r['results'][0]['id']
        z=change(c,3,'save',site)
        assert c.get('/api/saved/'+site).status_code==200
        assert c.post('/api/action',json=op(4,action="save",value=site)).status_code==422
        with httpx.Client(base_url=c.base_url,trust_env=False) as other:
            assert read(other)['plan'] is None
            assert other.get('/api/saved/'+site).status_code==404
            assert other.get('/api/history').json()==[]
            assert other.post('/api/search',json=body).json()['replayed']==False
            assert read(other)['revision']==1
        result['isolation']=True
        for k,v in [('','empty'),('    ','spaces'),('x'*601,'long')]:
            assert c.post('/api/search',json=op(4,text=k)).status_code==422,v
        assert c.post('/api/search',json=op(4,text="neuro",plan="ppo")).status_code==422
        assert c.post('/api/search',json=op(4,text="neuro"),headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
        assert read(c)['revision']==4
        blocked=op(4,text="neuro")
        db=sqlite3.connect(path)
        db.execute("BEGIN IMMEDIATE")
        b=c.post('/api/search',json=blocked)
        assert b.status_code==503 and b.headers['retry-after']=='1'
        db.rollback();db.close()
        assert read(c)['revision']==4
        assert c.post('/api/search',json=blocked).json()['revision']==5
        result['locked_retry']=True
        # Simulate a commit whose response was never processed by the parent.
        lost=op(5,text='allergist')
        c.post('/api/search',json=lost).raise_for_status()
        token=c.cookies.get('compass_session')
    # Process killed above with SIGKILL. Reopen the same disk.
    with service(path) as c:
        c.cookies.set('compass_session',token)
        r=c.post('/api/search',json=lost).json()
        assert r['revision']==6 and r['replayed'] and r['plan']=='ppo'
        assert r['saved'][0]['id']==site
        assert c.post('/api/search',json=body).json()['revision']==6
        assert len(c.get('/api/history').json())==6
        result['kill_restart_replay']=True
        r=change(c,6,'plan','hmo')
        assert r['plan']=='hmo' and read(c)['revision']==7
        r=change(c,7,'forget')
        assert r['plan'] is None
        r=search(c,8,"cardio")
        assert r['stage']=='results'
        r=change(c,9,'more')
        assert r['stage']=='plan'
        r=change(c,10,'plan','unsure')
        assert r['stage']=='results' and r['plan'] is None
        result['backup_prompt']=True
        r=search(c,11,'cardio under 2 min')
        assert r['stage']=='empty'
        r=search(c,12,'neuro or allergy 30 mins')
        assert r['stage']=='revise' and not r['results']
        r=search(c,13,'neuro 30 minutes or allergy in 2 weeks')
        assert r['stage']=='specialty'
        r=change(c,14,'specialty','neuro')
        if r['stage']=='plan': r=change(c,15,'plan','hmo')
        assert r['search']['days'] is None and r['search']['minutes']==30
        assert r['results'] and all(x['minutes']<=30 for x in r['results'])
        rev=r['revision']
        data={'scenario':'reference','n':250,'seed':41}
        lab=c.post('/api/eval',json=data).raise_for_status().json()
        assert lab==c.post('/api/eval',json=data).json() and read(c)['revision']==rev
        assert c.post('/api/eval',json={**data,'n':999999}).status_code==422
        assert c.post('/api/eval',json={**data,'n':250,'query':'my profile'}).status_code==422
        result['lab_separation']=True
        with ThreadPoolExecutor(max_workers=5) as pool:
            jobs=list(pool.map(lambda _:c.post('/api/eval',json={**data,'n':1000}).status_code,range(5)))
            assert set(jobs)<={200,429} and 200 in jobs and 429 in jobs
            result['lab_concurrent_http']=jobs
        reads=[];writes=[];sessions=[]
        for i in range(200):
            ms,r=timed(lambda:read(c));reads.append(ms)
            ms,r=timed(lambda:search(c,rev,('cardio','neuro','allergist')[i%3]))
            writes.append(ms);rev+=1
            assert r['revision']==rev
        result['state_http']=dist(reads)
        result['search_http']=dist(writes)
        def stream(i):
            with httpx.Client(base_url=c.base_url,trust_env=False,timeout=10) as other:
                assert read(other)['revision']==0
                ts=[]
                for j in range(25):
                    ms,r=timed(lambda:search(other,j,'neuro 30mins Juniper HMO'))
                    ts.append(ms)
                    assert r['revision']==j+1
                return ts
        with ThreadPoolExecutor(max_workers=8) as pool:
            t=time.perf_counter()
            ts=sum(pool.map(stream,range(8)),[])
            result['eight_writers_http']=dist(ts)
            result['writes_per_sec']=round(200/(time.perf_counter()-t),1)
        with sqlite3.connect(path) as db:
            assert db.execute('pragma integrity_check').fetchone()==('ok',)
            assert db.execute('''SELECT count(*) FROM family f WHERE revision !=
                          (SELECT count(*) FROM event e WHERE e.family_id=f.id)''').fetchone()[0]==0
            result['log_equals_revisions']=True
            result['events']=db.execute('select count(*) from event').fetchone()[0]
    return result

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps(experiment(Path(d)/'study.sqlite'),indent=2))
