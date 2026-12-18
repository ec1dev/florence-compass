"""Local, single-instance Compass service. Synthetic data only."""
import unicodedata
import hashlib, json, os, secrets, sqlite3, threading
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Literal
from uuid import UUID
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import field_validator, BaseModel, Field, ConfigDict, StringConstraints
from typing_extensions import Annotated
import match
import contracts as api
from study import run_batch

HERE=Path(__file__).parent
PATH=os.environ.get("COMPASS_DB",str(HERE/"compass.sqlite"))
TOKEN="compass_session"
slots=threading.BoundedSemaphore(1)
storage=threading.Lock()
class Command(BaseModel):
    model_config=ConfigDict(extra='forbid')
    key:UUID
    revision:int=Field(ge=0,le=10**8,strict=True)
class Search(Command):
    text:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=600)]
    @field_validator('text')
    @classmethod
    def visible(cls, value):
        if not any(c.isalnum() for c in value):
            raise ValueError("Enter a question")
        return value

class Change(Command):
    action:Literal['home','use_known','specialty','plan','forget','more','priority','save','unsave']
    value:str=Field(default="",max_length=32)
class Trial(BaseModel):
    model_config=ConfigDict(extra='forbid')
    seed:int=Field(ge=0,le=2**32-1,strict=True)
    scenario:Literal['reference','old','shared_error','shock','hidden_copies','low_access','clean','sparse']
    n:Literal[250,1000]=1000

def paired(out, group, left, right, metric):
    delta=out[group,left][metric].astype(float)-out[group,right][metric].astype(float)
    center=float(delta.mean())
    error=float(delta.std(ddof=1)/len(delta)**.5)
    return dict(delta=center,lower=center-1.96*error,upper=center+1.96*error,
                better=int((delta>0).sum()),worse=int((delta<0).sum()))

def db():
    conn=sqlite3.connect(PATH,timeout=float(os.environ.get("COMPASS_TIMEOUT","2")))
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

@asynccontextmanager
async def lifespan(app):
    with storage,closing(db()) as conn:
        conn.executescript("""
        PRAGMA journal_mode=DELETE;
        CREATE TABLE IF NOT EXISTS family(
          id TEXT PRIMARY KEY, revision INTEGER NOT NULL, body TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS event(
          family_id TEXT NOT NULL REFERENCES family(id), revision INTEGER NOT NULL,
          op_key TEXT NOT NULL, digest TEXT NOT NULL, command TEXT NOT NULL,
          recorded TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
          PRIMARY KEY(family_id, revision), UNIQUE(family_id, op_key));
        """)
    yield

app=FastAPI(title="Compass | Synthetic matching study",version="0.1",lifespan=lifespan,
            docs_url=None,redoc_url=None,
            responses={401:{"description":"Start a session"},409:{"description":"Stale revision or key reused"},
                       503:{"description":"Retry the same command after lock timeout"}})


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Repeated JSON key")
    return fields

def reject_number(value):
    raise ValueError("Non-finite number")

def check_envelope(raw):
    """All three command types are flat JSON objects. Reject ambiguous keys early."""
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields,
                       parse_constant=reject_number)
    if not isinstance(value,dict):
        raise ValueError("Object required")
    for key, item in value.items():
        key.encode("utf-8")
        if isinstance(item,str):
            item.encode("utf-8")
            if any(unicodedata.category(c)=='Cc' and c not in '\t\n\r' for c in item):
                raise ValueError("Control character")
        elif type(item) is not int:
            raise ValueError("Expected string or integer")

@app.exception_handler(RequestValidationError)
async def invalid(request,exc):
    return JSONResponse({"detail":"Check the request fields and try again."},422)

@app.middleware("http")
async def local(request:Request,call_next):
    if request.method=="POST":
        if request.headers.get("content-type","").split(";")[0].strip()!="application/json":
            return JSONResponse({"detail":"Expected JSON."},415)
        if request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({"detail":"Use this app directly."},403)
        length=request.headers.get('content-length','')
        if not length.isascii() or not length.isdigit() or len(length)>6 or int(length)>8192:
            return JSONResponse({"detail":"Request exceeds the demo limit."},413)
        try:
            check_envelope(await request.body())
        except (ValueError,RecursionError):
            return JSONResponse({"detail":"Expected a simple JSON object with unique fields."},422)
    r=await call_next(request)
    r.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                      'Content-Security-Policy':"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
                      'Referrer-Policy':'no-referrer'})
    return r

@app.exception_handler(sqlite3.OperationalError)
async def contention(req,exc):
    if getattr(exc,"sqlite_errorname","").startswith(("SQLITE_BUSY","SQLITE_LOCKED")):
        return JSONResponse({"detail":"Busy. Retry the same request."},503,headers={"Retry-After":"1"})
    return JSONResponse({"detail":"Storage unavailable."},500)

def identity(token):
    return hashlib.sha256(token.encode()).hexdigest()
def scope_for(fid):
    # A public, non-authorizing tag. It prevents a stale tab from applying an old
    # command to a new cookie at the same revision. The cookie remains HttpOnly.
    return identity("tab:"+fid)[:32]

def find(conn,req):
    fid=identity(req.cookies.get(TOKEN,""))
    row=conn.execute("SELECT revision,body FROM family WHERE id=?",(fid,)).fetchone()
    return fid,json.loads(row[1]) if row else None

def current(conn,req):
    fid,state=find(conn,req)
    if not state: raise HTTPException(401,"Open the app to start a session.")
    tag=req.headers.get('x-compass-scope')
    if tag is not None and tag!=scope_for(fid):
        raise HTTPException(409,"This tab belongs to an older session.")
    return fid,state

@app.get("/api/state",response_model=api.View,response_model_exclude_unset=True)
def state(request:Request,response:Response):
    with storage,closing(db()) as conn,conn:
        fid,s=find(conn,request)
        if s is None:
            token=secrets.token_urlsafe(32)
            fid=identity(token)
            s=match.blank()
            conn.execute("INSERT INTO family VALUES(?,0,?)",(identity(token),json.dumps(s)))
            response.set_cookie(TOKEN,token,httponly=True,samesite="strict",
                                secure=os.environ.get("COMPASS_HTTPS")=="1",max_age=7*86400)
    response.headers["X-Compass-Scope"]=scope_for(fid)
    return match.view(s)

def existing(conn,fid,state,body,digest):
    prev=conn.execute("SELECT digest FROM event WHERE family_id=? AND op_key=?",
                      (fid,str(body.key))).fetchone()
    if prev:
        if prev[0]!=digest: raise HTTPException(409,"This key belongs to a different change.")
        return True
    if state["revision"]!=body.revision:
        raise HTTPException(409,"This search changed in another tab. Reload the current version.")
    return False

def mutate(req,body):
    raw=body.model_dump_json()
    digest=identity(raw)
    # Non-mutating interpretation and computation outside SQLite's write lock.
    with storage,closing(db()) as conn,conn:
        conn.execute("BEGIN")
        fid,state=current(conn,req)
        retry=existing(conn,fid,state,body,digest)
    if retry: return {**match.view(state),"replayed":True}
    if isinstance(body,Search):
        match.start(state,body.text)
    else:
        try: match.advance(state,body.action,body.value)
        except ValueError as e: raise HTTPException(422,"Please use an available option.") from e
    state['revision']+=1
    result=match.view(state)
    # The second check handles a retry or a competing edit during computation.
    with storage,closing(db()) as conn,conn:
        conn.execute("BEGIN IMMEDIATE")
        fid,latest=current(conn,req)
        retry=existing(conn,fid,latest,body,digest)
        if not retry:
            conn.execute("INSERT INTO event(family_id,revision,op_key,digest,command) VALUES(?,?,?,?,?)",
                         (fid,state['revision'],str(body.key),digest,raw))
            conn.execute("UPDATE family SET revision=?,body=? WHERE id=?",
                         (state['revision'],json.dumps(state),fid))
    return {**(match.view(latest) if retry else result),"replayed":retry}

@app.post("/api/search",response_model=api.View,response_model_exclude_unset=True)
def search(body:Search,request:Request):
    return mutate(request,body)

@app.post("/api/action",response_model=api.View,response_model_exclude_unset=True)
def change(body:Change,request:Request):
    return mutate(request,body)

@app.get("/api/history",response_model=list[api.Event],response_model_exclude_unset=True)
def history(request:Request):
    with storage,closing(db()) as conn:
        fid,_=current(conn,request)
        rows=conn.execute("""SELECT revision,recorded,command FROM event WHERE family_id=?
                        ORDER BY revision DESC LIMIT 30""",(fid,)).fetchall()
    return [dict(revision=r,recorded=t,change={k:v for k,v in json.loads(body).items()
                                             if k not in ('revision','key')}) for r,t,body in rows]

@app.get("/api/saved/{site}",response_model=api.Card,response_model_exclude_unset=True)
def saved(site:str, request:Request):
    with storage,closing(db()) as conn:
        _,s=current(conn,request)
    if site not in s['saved']: raise HTTPException(404,"No saved office here.")
    return match.card(site,match.active_plan(s))

@app.post("/api/eval",response_model=api.Evaluation,response_model_exclude_unset=True)
def evaluate(body:Trial):
    if not slots.acquire(blocking=False):
        raise HTTPException(429,"A simulation is running. Try again shortly.",headers={"Retry-After":"1"})
    try:
        out=run_batch(body.seed,body.n,body.scenario)
        def means(k,names):
            return {name:{m:float(out[k,name][m].mean()) for m in
                          (['hit','pred','brier','any3'] if k=='rank' else ['nq','hit','miss','net'])}
                    for name in names}
        return dict(params=body.model_dump(),paired={
                     'filter_vs_fresh':paired(out,'rank','filter','fresh','hit'),
                     'switch_vs_plan':paired(out,'ask','switch','plan','hit'),
                     'questions_saved':paired(out,'ask','plan','switch','nq')},
                    rank=means('rank',['fresh','discount','filter','all_copies']),
                    ask=means('ask',['plan','switch','evsi','none']))
    finally: slots.release()

@app.get("/api/health",response_model=api.Health,response_model_exclude_unset=True)
def health():
    with storage,closing(db()) as conn:
        conn.execute("SELECT 1 FROM family LIMIT 1")
    return {"status":"ready","as_of":match.SNAP['as_of']}

app.mount("/assets",StaticFiles(directory=HERE/"assets"),name="assets")
@app.get("/",include_in_schema=False)
def index(): return FileResponse(HERE/"assets"/"index.html")
@app.get("/eval",include_in_schema=False)
def evaluation(): return FileResponse(HERE/"assets"/"eval.html")

@app.api_route("/demo",methods=["GET","HEAD"],include_in_schema=False)
def demo():
    return FileResponse(HERE/"preview"/"compass.mp4",media_type="video/mp4")
