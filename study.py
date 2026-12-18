"""Paired, independent-world Monte Carlo experiment. Python + NumPy only."""
import argparse, csv, hashlib, json, platform, secrets, time
from pathlib import Path
import numpy as np
from engine import (estimate, joint, benefit, conditional_scores, decide,
                    two_step, belief, RESPONSE, HALF)
from worlds import SCENARIOS, draw

METHODS = ("filter","fresh","best","discount","odds","all_copies","slow","fast","low_prior")
POLICIES = ("evsi","plan","none","both","random","entropy","switch","two_step",
            "greedy2","one_free")
THRESHOLDS = (0.,.5,.6,.7,.8,.85,.9,.95)

def choose(x,idx):
    return x[np.arange(len(idx)),idx]

def fact(x,f):
    return choose(x.transpose(0,2,1),f)

def outcome(a,good,value,penalty=60):
    selected = a>0
    i=(a-1).clip(0)
    hit=selected & choose(good,i)
    miss=selected & ~hit
    u=hit*choose(value,i)-miss*penalty
    oracle=(good*value).max(1)
    return dict(hit=hit, miss=miss, lead=selected, utility=u,
                regret=oracle-u, oracle=oracle, feasible=good.any(1))

def literal(w):
    """Last observation wins. Prefer two 'yes', then unknowns, then reported 'no'."""
    r=w.reports
    use=r.seen & ~r.copied
    i=np.where(use,r.age,np.inf).argmin(-1,keepdims=True)
    y=np.take_along_axis(r.yes,i,-1)[...,0]
    vote=np.where(use.any(-1),np.where(y,1,-2),0)
    return fact(vote[...,:2],w.family[:,0])+vote[...,2]

def ranking(w,good,value,est_value,gate):
    outputs={}
    for m in METHODS+("listed_near","listed_value"):
        if m in METHODS:
            if m in ("slow","fast"):
                post=estimate(w.reports,half=HALF*(4 if m=="slow" else .25))
            elif m=="low_prior":
                post=estimate(w.reports,base=np.array([.25,.25,.25]))
            else:
                post=estimate(w.reports,m)
            p=fact(joint(post),w.family[:,0])
            score=p*(est_value+60)-60
        else:
            p=None
            score=literal(w)*1000+(-w.drive if m=="listed_near" else est_value)
        idx=score.argmax(1)
        result=outcome(idx+1,good,value)
        top3=np.argsort(-score,axis=1,kind="stable")[:,:3]
        result['any3']=np.take_along_axis(good,top3,1).any(1)
        if p is not None:
            selected=choose(p,idx)
            result.update(brier=((p-good)**2).mean(1),
                          pred=selected,gap=selected-result["hit"],
                          select_brier=(selected-result['hit'])**2)
            if m=="filter":
                result["high"]=selected>=.8
        outputs["rank",m]=result
        # Uniform gate, allow no lead. No probability cutoff on this comparison.
        masked=np.where(gate,score,-np.inf)
        action=np.where(gate.any(1),masked.argmax(1)+1,0)
        outputs["gated",m]=outcome(action,good,value)
        gated_top=np.argsort(-masked,axis=1,kind="stable")[:,:3]
        outputs["gated",m]["any3"]=np.take_along_axis(good&gate,gated_top,1).any(1)
        outputs["gated",m]["slots"]=np.minimum(3,gate.sum(1))
        if m=="filter":
            for t in THRESHOLDS:
                keep=gate & (p>=t) & (score>0)
                a=np.where(keep.any(1),np.where(keep,score,-np.inf).argmax(1)+1,0)
                out=outcome(a,good,value)
                out['pred_sum']=choose(p,(a-1).clip(0))*(a>0)
                outputs["threshold",str(t)]=out
            # Decision-weighted calibration among first choices, equal-width bins.
            for j in range(10):
                active=(selected*10).astype(int).clip(0,9)==j
                outputs["bin",str(j)]=dict(count=active,
                    pred_sum=selected*active, hit=(result["hit"]&active))
    return outputs

def policy_choices(scores,w,gate,cost,full):
    """Every policy uses the same posterior, gate and realized answers."""
    k=w.known
    unknown=k<0
    a,q,gain,_=decide(scores,k,gate,cost)
    none=np.zeros_like(q)-1
    plan=np.where(unknown[:,0],0,-1)
    if not full:
        return {"none":none,"plan":plan,"evsi":q,"both":plan}
    other=np.where(unknown[:,1],1,-1)
    any_q=np.where(unknown[:,0],plan,other)
    random=np.where(unknown.all(1), (w.coin<.5).astype(int), any_q)
    b=belief(k).clip(1e-12,1-1e-12)
    entropy=(-b*np.log2(b)-(1-b)*np.log2(1-b))*RESPONSE
    ent=np.where(unknown.any(1),entropy.argmax(1),-1)
    actions=[]
    for v in [0,1]:
        tmp=k.copy()
        tmp[:,0]=v
        actions.append(decide(scores,tmp,gate,cost)[0])
    switch=np.where(actions[0]!=actions[1],plan,-1)
    return dict(none=none,plan=plan,both=plan,random=random,entropy=ent,
                switch=switch,evsi=q,greedy2=q,
                two_step=two_step(scores,k,gate,cost),
                one_free=np.where(gain.max(1)>1e-10,gain.argmax(1),-1))

def questioning(w,good,value,prob,est_values,penalty=60,cost=3,strict=True,full=True):
    gate=w.reports.gate() if strict else None
    scores=conditional_scores(prob,est_values,penalty)
    choices=policy_choices(scores,w,gate,cost,full)
    outs={}
    for policy,q in choices.items():
        k=w.known.copy()
        asked=np.zeros_like(k,dtype=bool)
        def answer(index):
            mask=(index[:,None]==np.arange(2))
            if np.any(mask & ((k>=0)|asked)):
                raise AssertionError("Repeated question")
            k[mask]=w.answers[mask]
            asked[mask]=True
        answer(q)
        if policy=="both":
            answer(np.where(k[:,1]<0,1,-1))
        if policy in ("two_step","greedy2"):
            _,_,gain,_=decide(scores,k,gate,cost)
            more=np.where(asked | (k>=0),-np.inf,gain-cost)
            answer(np.where(more.max(1)>1e-10,more.argmax(1),-1))
        a=decide(scores,k,gate,cost)[0]
        out=outcome(a,good,value,penalty)
        count=asked.sum(1)
        out.update(nq=count,ask_plan=asked[:,0],ask_pref=asked[:,1],
                   unresolved=(k[:,0]<0)&(a>0),
                   wrong_plan=(k[:,0]>=0)&(k[:,0]!=w.family[:,0]),
                   net=out["utility"]-cost*count,
                   net_regret=out["regret"]+cost*count)
        outs[policy]=out
    return outs

def verification(good,val,p,est_val,gate,coin):
    """Counterfactual only. Check the first supported, positive-value lead.
    Independent response errors at a known symmetric rate; no ground truth
    goes into the choice itself. On a 'no' use next candidate or abstain.
    """
    score=p*(est_val+60)-60
    viable=gate & (score>0)
    order=np.argsort(-np.where(viable,score,-np.inf),axis=1,kind="stable")
    first=np.where(viable.any(1),order[:,0]+1,0)
    next_site=np.where(viable.sum(1)>1,order[:,1]+1,0)
    outs={"none":outcome(first,good,val)}
    label=choose(good,order[:,0])
    for rate in [.5,.7,.8,.9,.95,1.]:
        yes=(coin<rate)==label
        a=np.where(yes,first,next_site)
        outs[str(rate)]=outcome(a,good,val)
        outs[str(rate)]["checks"]=(first>0)
    # If the office just repeats the positive directory flags, action is unchanged.
    outs["echo"]=outcome(first,good,val)
    return outs

def run_batch(seed,n,scenario):
    w=draw(seed,n,scenario)
    plan,pref=w.family.T
    good=fact(w.truth[...,:2],plan)&w.truth[...,2]
    val=fact(benefit(w.drive,w.actual_wait),pref)
    ev=benefit(w.drive,w.wait)
    p=joint(estimate(w.reports))
    out=ranking(w,good,val,fact(ev,pref),fact(w.reports.gate(),plan))
    def add(label,**kw):
        vals=questioning(w,good,val,p,ev,**kw)
        out.update({(label,m):v for m,v in vals.items()})
    # If both branches give the same top action, skipping plan has
    # identical immediate utility for honest, wrong or missing responses.
    add("ask")
    assert np.array_equal(out["ask","switch"]["utility"],out["ask","plan"]["utility"])
    for name,stats in verification(good,val,fact(p,plan),fact(ev,pref),
            fact(w.reports.gate(),plan),w.coin).items():
        out["check",name]=stats
    add("ungated",strict=False,full=False)
    if scenario in ("reference","unreliable_answers","different_families","low_access"):
        for c in (0,1,3,6,10,15):
            if c!=3: add(f"cost{c}",cost=c,full=False)
        for loss in (20,120): add(f"loss{loss}",penalty=loss,full=False)
    # Conditional on parent knowledge at the start, no peeking at outcomes.
    for j,label in enumerate(("missing_plan","known_plan","both_missing","both_known")):
        mask=[w.known[:,0]<0,w.known[:,0]>=0,(w.known<0).all(1),(w.known>=0).all(1)][j]
        for m in ("none","plan","evsi","both","switch"):
            out[label,m]={k:x[mask] for k,x in out["ask",m].items()}
    for j in (0,1):
        mask=plan==j
        for m in ("none","plan","evsi","switch"):
            out["plan_"+str(j),m]={k:x[mask] for k,x in out["ask",m].items()}
    return out

def summary(scenario,original,summary_rows,diffs,raw):
    for (group,method),metrics in original.items():
        n=len(metrics["hit"])
        if n==0: continue
        mean={k:float(x.mean()) for k,x in metrics.items()}
        if group=="bin":
            if mean["count"]>0:
                mean.update(bin_n=int(metrics['count'].sum()),bin_pred=mean["pred_sum"]/mean["count"],
                            bin_rate=mean["hit"]/mean["count"])
        elif mean["lead"]>0:
            mean["precision"]=mean["hit"]/mean["lead"]
            if group=="threshold": mean["mean_forecast"]=mean["pred_sum"]/mean["lead"]
        summary_rows.append(dict(scenario=scenario,group=group,method=method,n=n,**mean))
        if group=="bin": continue
        primary="filter" if group in ("rank","gated") else "evsi"
        if group=="check": primary="none"  # delta = none minus check
        if group=="threshold" or method==primary: continue
        for metric in ("hit","miss","utility","net","nq","brier","lead","any3"):
            if metric not in metrics: continue
            d=original[group,primary][metric].astype(float)-metrics[metric]
            se=float(d.std(ddof=1)/np.sqrt(n)) if n>1 else np.nan
            delta=float(d.mean())
            diffs.append(dict(scenario=scenario,group=group,left=primary,right=method,
                       metric=metric,n=n,delta=delta,se=se,lo=delta-1.96*se,hi=delta+1.96*se))
    raw[scenario+"_rank"]=original["rank","filter"]["hit"].astype(int)-original["rank","fresh"]["hit"]
    raw[scenario+"_ask"]=original["ask","evsi"]["net"]-original["ask","plan"]["net"]
    if scenario=="reference":
        for (group,method),metrics in original.items():
            if group in ("ask","rank","threshold","check"):
                for k,x in metrics.items():
                    if k in ("hit","miss","utility","net","nq","brier","pred","any3","ask_plan","ask_pref","unresolved"):
                        raw[f"{group}_{method}_{k}"]=x

def write(file,rows):
    with open(file,"w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)

def hashes():
    return {f.name:hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(Path(__file__).parent.glob("*.py"))}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--replay",type=Path)
    p.add_argument("--n",type=int,default=100000)
    p.add_argument("--stress",type=int,default=12500)
    p.add_argument("--seed",type=int)
    p.add_argument("--scenarios",nargs="+",choices=SCENARIOS,default=SCENARIOS)
    args=p.parse_args()
    if args.replay:
        spec=json.loads(args.replay.read_text())
        if spec["sha256"]!=hashes(): print("Warning: script hashes differ",flush=True)
    else:
        spec=dict(seed=secrets.randbits(128) if args.seed is None else args.seed,
                  n=args.n,stress=args.stress,scenarios=args.scenarios,batch=2000,
                  sha256=hashes(),numpy=np.__version__,python=platform.python_version())
    args.out.mkdir(exist_ok=False,parents=True)
    (args.out/"manifest.json").write_text(json.dumps(spec,indent=2))
    rows,diffs,raw=[],[],{}
    t=time.perf_counter()
    for s in spec["scenarios"]:
        total=spec["n"] if s=="reference" else spec["stress"]
        chunks={}
        for i in range(0,total,spec["batch"]):
            seq=np.random.SeedSequence(spec["seed"],spawn_key=(SCENARIOS.index(s),i))
            result=run_batch(seq,min(spec["batch"],total-i),s)
            for key,metrics in result.items():
                for k,x in metrics.items():
                    chunks.setdefault(key,{}).setdefault(k,[]).append(x)
        original={key:{k:np.concatenate(x) for k,x in d.items()} for key,d in chunks.items()}
        summary(s,original,rows,diffs,raw)
        print(s,total,round(time.perf_counter()-t,2),"s elapsed",flush=True)
    write(args.out/"summary.csv",rows)
    write(args.out/"paired.csv",diffs)
    np.savez_compressed(args.out/"trials.npz",**raw)
