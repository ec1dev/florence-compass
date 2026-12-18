"""Exploratory replication after the main study. Eligibility of backup options."""
import argparse, hashlib, json, secrets, sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from worlds import draw
from engine import estimate,benefit
from study import write

def shortlist(score,gate):
    viable=gate & (score>0)
    order=np.argsort(-np.where(viable,score,-np.inf),axis=-1,kind="stable")[...,:3]
    return np.where(np.take_along_axis(viable,order,-1),order+1,0)

def batch(seed,n,m,overlap):
    rng=np.random.default_rng(seed)
    seq=seed.spawn(m//2)
    parts=[draw(part,n) for part in seq]
    w=parts[0]
    post=[estimate(item.reports) for item in parts]
    planp=np.concatenate([pp[...,:2] for pp in post],axis=2)
    # Gates are computed for each extra pair using only its plan reports,
    # with intake always taken from the first world.
    gates=[]
    for item in parts:
        r=item.reports
        for field in ("age","yes","seen","copied"):
            getattr(r,field)[:,:,2,:]=getattr(w.reports,field)[:,:,2,:]
        gates.append(r.gate())
    ok=np.concatenate(gates,axis=2)
    truth=np.concatenate([part.truth[...,:2] for part in parts],axis=2)
    # With probability overlap, one common benefit and common evidence applies
    # to all plans at this site. Choose the shared column uniformly.
    idx=rng.integers(0,m,(n,12,1))
    tied=rng.random((n,12,1))<overlap
    planp,ok,truth=[np.where(tied,np.take_along_axis(x,idx,2),x) for x in (planp,ok,truth)]
    joint=planp*post[0][...,2:]
    eligible=truth & w.truth[...,2:]
    prob=np.array([.4,.6]*(m//2))/(m//2)
    actual=rng.integers(m//2,size=n)*2+w.family[:,0]
    known=w.known[:,1]
    val=benefit(w.drive,w.wait)
    benefit_pred=np.where(known[:,None]==-1,val.mean(2),
                          np.where(known[:,None]==0,val[:,:,0],val[:,:,1]))
    score=joint*(benefit_pred[:,:,None]+60)-60
    if_known=shortlist(score.transpose(0,2,1),ok.transpose(0,2,1))
    provisional=shortlist((score*prob).sum(2),ok.all(2))
    plan_slate=if_known[np.arange(n),actual]
    answer=(w.answers[:,0]>=0)
    good=np.column_stack([np.zeros(n,bool),eligible[np.arange(n),:,actual]])
    ask_first=(if_known[:,:,0]!=if_known[:,:1,0]).any(axis=1)
    ask_slate=(if_known!=if_known[:,:1]).any(axis=(1,2))
    policies={"always":np.ones(n,bool),"first":ask_first,"slate":ask_slate,
              "never":np.zeros(n,bool)}
    chosen={}
    out={}
    for name,ask in policies.items():
        choices=np.where((ask&answer)[:,None],plan_slate,provisional)
        chosen[name]=choices
        success=np.take_along_axis(good,choices,1)
        out[name]=dict(questions=ask,first_hit=success[:,0],any_hit=success.any(1),
                       slots=(choices>0).sum(1),any_lead=choices[:,0]>0,
                       different=(choices!=chosen["always"]).any(1))
    np.testing.assert_array_equal(chosen['first'][:,0],chosen['always'][:,0])
    np.testing.assert_array_equal(chosen['slate'],chosen['always'])
    return out

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--seed",type=int)
    ap.add_argument("--n",type=int,default=20000)
    args=ap.parse_args()
    seed=secrets.randbits(128) if args.seed is None else args.seed
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"seed.json").write_text(json.dumps(dict(seed=seed,n=args.n,
        script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),indent=2))
    rows=[]
    for m in (2,4,8):
        for j,shared in enumerate((0,.75)):
            chunks={}
            for i in range(0,args.n,1000):
                data=batch(np.random.SeedSequence(seed,spawn_key=(m,j,i)),min(1000,args.n-i),m,shared)
                for policy,metrics in data.items():
                    for key,v in metrics.items():
                        chunks.setdefault(policy,{}).setdefault(key,[]).append(v)
            for policy,metrics in chunks.items():
                means={key:np.concatenate(v).mean() for key,v in metrics.items()}
                delta=np.concatenate(metrics["any_hit"])*1.-np.concatenate(chunks["always"]["any_hit"])
                se=delta.std(ddof=1)/np.sqrt(args.n)
                rows.append(dict(plans=m,overlap=shared,policy=policy,n=args.n,**means,
                                 delta=delta.mean(),lo=delta.mean()-1.96*se,hi=delta.mean()+1.96*se))
            print(m,shared,"done",flush=True)
    write(args.out/"slates.csv",rows)
