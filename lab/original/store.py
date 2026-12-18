"""Small, local SQLite adapter to exercise provenance and restart semantics.
One report per site/fact/root, original observation and ingestion timestamps in UTC seconds.
No live data or external actions. Trusted fixture imports only.
"""
import sqlite3
import numpy as np
from engine import Reports, estimate, joint, benefit, conditional_scores, decide

DAY=86400

def connect(path):
    db=sqlite3.connect(path,timeout=5)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS site(
        id INTEGER PRIMARY KEY, minutes REAL NOT NULL CHECK(minutes>=0),
        days REAL NOT NULL CHECK(days>=0)) STRICT;
    CREATE TABLE IF NOT EXISTS report(
        root TEXT PRIMARY KEY, site INTEGER NOT NULL REFERENCES site,
        fact INTEGER NOT NULL CHECK(fact BETWEEN 0 AND 2),
        source INTEGER NOT NULL CHECK(source BETWEEN 0 AND 2),
        observed INTEGER NOT NULL, received INTEGER NOT NULL CHECK(received>=observed),
        yes INTEGER NOT NULL CHECK(yes IN(0,1))) STRICT;
    CREATE INDEX IF NOT EXISTS timeline ON report(site,fact,source,observed DESC);
    CREATE TABLE IF NOT EXISTS answer(
        family TEXT NOT NULL, version INTEGER NOT NULL, event TEXT NOT NULL UNIQUE,
        field INTEGER NOT NULL CHECK(field IN(0,1)), value INTEGER NOT NULL CHECK(value IN(-1,0,1)),
        PRIMARY KEY(family,version)) STRICT;
    """)
    return db

def ingest(db,rows):
    """Exact root redelivery is safe. If payload changes, reject the entire batch.
    Known mirrors must carry original source and event time. Never refresh old evidence.
    """
    with db:
        for root,site,fact,src,obs,recv,y in rows:
            db.execute("INSERT INTO report VALUES(?,?,?,?,?,?,?) ON CONFLICT(root) DO NOTHING",
                       (root,site,fact,src,obs,recv,y))
            rec=db.execute("SELECT site,fact,source,observed,yes FROM report WHERE root=?",(root,)).fetchone()
            if rec!=(site,fact,src,obs,y):
                raise ValueError("Inconsistent evidence for the same root")

def remember(db,family,expected,event,field,value):
    """Append-only parent correction, idempotent by event and optimistic version."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT family,version,field,value FROM answer WHERE event=?",(event,)).fetchone()
        if row:
            if row!=(family,expected+1,field,value):
                raise ValueError("Conflicting event")
            return row[1]
        current=db.execute("SELECT coalesce(max(version),0) FROM answer WHERE family=?",(family,)).fetchone()[0]
        if current!=expected:
            raise ValueError("Stale revision")
        db.execute("INSERT INTO answer VALUES(?,?,?,?,?)",(family,current+1,event,field,value))
        return current+1

def search(db,family,at,max_minutes=None,cost=3):
    """Snapshot of current family state and provider reports available as of at.
    At most one latest report per original feed. Same-time conflicts drop that feed.
    """
    known=np.array([[-1,-1]])
    skipped=set()
    source_of={}
    revision=0
    with db:
        db.execute("BEGIN")
        for revision,field,v,event in db.execute(
                "SELECT version,field,value,event FROM answer WHERE family=? ORDER BY version",(family,)):
            known[0,field]=v
            source_of[field]=event
            if v<0: skipped.add(field)
            else: skipped.discard(field)
        sites=db.execute("SELECT id,minutes,days FROM site WHERE (? IS NULL OR minutes<=?) ORDER BY id",
                         (max_minutes,max_minutes)).fetchall()
        meta=dict(revision=revision,family_sources=source_of,known=known[0].tolist())
        if not sites: return dict(**meta,question=None,lead=None,trace=[])
        records=db.execute("""WITH latest AS (
            SELECT *,dense_rank() OVER(PARTITION BY site,fact,source ORDER BY observed DESC) AS pos
            FROM report WHERE received<=?)
            SELECT site,fact,source,observed,min(yes),max(yes),group_concat(root)
            FROM latest WHERE pos=1 GROUP BY site,fact,source,observed""",(at,)).fetchall()
    ids,drive,wait=zip(*sites)
    index={s:i for i,s in enumerate(ids)}
    age=np.zeros((1,len(sites),3,5))
    yes=np.zeros_like(age,dtype=bool)
    seen=yes.copy()
    trace=[]
    conflict=np.zeros((1,len(sites),3),bool)
    for site,f,src,t,lo,hi,roots in records:
        if site not in index: continue
        trace.append(dict(site=site,fact=f,source=src,observed=t,roots=roots.split(","),
                          answer=lo if lo==hi else None))
        if lo!=hi:
            conflict[0,index[site],f]=True
        else:
            key=(0,index[site],f,src)
            age[key]=(at-t)/DAY
            yes[key]=bool(lo)
            seen[key]=True
    r=Reports(age,yes,seen,np.zeros_like(seen))
    p=joint(estimate(r))
    scores=conditional_scores(p,benefit(np.array([drive]),np.array([wait])))
    gate=r.gate() & ~conflict[...,:2] & ~conflict[...,2:]
    a,_,gain,_=decide(scores,known,gate,cost)
    for f in skipped: gain[:,f]=0
    q=int(gain.argmax()) if gain.max()>cost+1e-10 else None
    return dict(**meta,question=q,lead=ids[a[0]-1] if a[0] else None,
                gross_gain=gain[0].tolist(), trace=trace,
                estimates={site:vals.tolist() for site,vals in zip(ids,p[0])})
