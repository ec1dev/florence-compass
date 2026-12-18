"""Cross-check the deployed ranking against the lab and raw report rules."""
from pathlib import Path
import sys,json,datetime,hashlib,itertools
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import match as app
from engine import estimate, joint, benefit, conditional_scores, decide
import numpy as np
from catalog import make_catalog
def run():
    today=datetime.date.fromisoformat(app.SNAP['as_of'])
    assert make_catalog(int(app.SNAP['seed']))==app.SNAP
    count=leads=empty=unknown=prompts=0
    positions=set()
    for spec,drive,wait,pri,plan,expand in itertools.product(
            app.SPECIAL,[None,1,10,20,30,45,60,90],[None,1,7,14,28,60,90],
            [None,'drive','wait'],[None,'ppo','hmo'],[True,False]):
        q=dict(specialty=spec,minutes=drive,days=wait,priority=pri,plan=plan,expanded=expand,skipped=False)
        ranked,ask,n=app.rank(q)
        count+=1
        candidates=[s for s in app.SITES.values() if s["specialty"]==spec and
                    s["min_age"]<=7<=s["max_age"] and s["minutes"]<=(drive or 1e6)
                    and s["days"]<=(wait or 1e6)]
        assert n==len(candidates)
        if plan is None:
            branches=[app.rank({**q,'plan':v})[0] for v in ['ppo','hmo']]
            assert ask==(branches[0]!=branches[1])
            if not ask: assert branches[0]==ranked
            else:
                prompts+=1
                preview = app.decision(q)[4]["plan_preview"]
                pos = preview["position"] - 1
                positions.add(pos + 1)
                assert branches[0][:pos] == branches[1][:pos]
                assert preview["ppo"] != preview["hmo"]
                for key, ids in zip(("ppo", "hmo"), branches, strict=True):
                    expected = app.SITES[ids[pos]]["name"] if pos < len(ids) else None
                    assert preview[key] == expected
                ranked,asked,_=app.rank({**q,'skipped':True})
                assert not asked
            unknown+=1
        if n:
            reports=app.records(candidates)
            scores=conditional_scores(joint(estimate(reports)),benefit(
                np.array([[s['minutes'] for s in candidates]]),
                np.array([[s['days'] for s in candidates]])))
            best=decide(scores,np.array([[[None,'ppo','hmo'].index(plan)-1,
                                         [None,'drive','wait'].index(pri)-1]]),reports.gate())[0][0]
            assert (ranked[0] if ranked else None)==(candidates[best-1]['id'] if best else None)
        assert len(ranked)<= (3 if expand else 1) and len(set(ranked))==len(ranked)
        if not ranked: empty+=1
        for k in ranked:
            leads+=1
            site=app.SITES[k]
            assert site in candidates
            for f in ([0,1,2] if plan is None else [0 if plan=='ppo' else 1,2]):
                items=[r for r in site['evidence'] if r['fact']==f]
                assert any(r['yes'] for r in items)
                assert all((today-datetime.date.fromisoformat(r['observed'])).days>=0 for r in items)
                assert not any(not r['yes'] and r['source']<(2 if f!=2 else 1)
                             and (today-datetime.date.fromisoformat(r['observed'])).days<=(30 if f!=2 else 7)
                             for r in items)
    assert positions == {1, 2, 3}, positions
    return dict(preview_positions=sorted(positions),combinations=count,checked_cards=leads,abstained=empty,unknown=unknown,
                questions=prompts,violations=0,snapshot_reproduced=True)
if __name__=='__main__':print(json.dumps(run(),indent=2))
