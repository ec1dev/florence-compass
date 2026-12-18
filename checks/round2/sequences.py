"""Seeded black-box search sequences. Independently verify data and transitions."""
import json, secrets, sys, tempfile, sqlite3
from pathlib import Path
from itertools import product
from collections import Counter
import numpy as np
import httpx
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root),str(root/'checks')]
from system import service, op, read
from match import SITES,ASOF,date
from interpret import PLANS, SPECIAL

QUERIES=[
    'neuro', 'allergy, Juniper HMO', 'cardio in 21 days', 'allergy or neurology',
    'neuro speech therapy','allergy with a quiet room','cardiologist within 5 min',
    'neuro my insurance just changed', 'neuro I’m exhausted','A heart doctor who can see Sam soon',
    'neuro or cardiology, ~25 min','allergist Juniper PPO', 'neurology 15m or 45m',
    'neuro hold on typo','allergist with a lift','xxx','cardio 5min', 'HMO. new patients neuro',
]

def evidence(site,plan):
    def passes(f):
        reports=[e for e in site['evidence'] if e['fact']==f]
        return any(r['yes'] for r in reports) and not any(
            not r['yes'] and r['source']<(1 if f==2 else 2) and
            (ASOF-date.fromisoformat(r['observed'])).days<=(7 if f==2 else 30)
            for r in reports)
    return all(passes(f) for f in ([0,1,2] if not plan else [2,0 if plan=='ppo' else 1]))

def check(v):
    q=v['search']
    if v['plan_paused']: assert v['plan'] is None
    assert len(v['recent'])<=5 and len(v['recent'])==len(set(v['recent']))
    assert len({x['id'] for x in v['saved']})==len(v['saved'])
    for item in v['saved']:
        assert item['supported']==evidence(SITES[item['id']],v['plan'])
    if v['stage']!='results':assert not v['results']
    if not q:return
    if q['skipped']: assert v['stage']!='plan'
    if q['problem']:assert not v['results']
    if v['stage']=='results':
        assert 1<=len(v['results'])<=(3 if q['expanded'] else 1)
        assert len(v['results'])<=v['eligible_count']<=v['candidate_count']
    for item in v['results']:
        ref=SITES[item['id']]
        assert item['supported'] and evidence(ref,q['plan'])
        assert item['minutes']==ref['minutes'] and item['days']==ref['days']
        assert not q['minutes'] or item['minutes']<=q['minutes']
        assert not q['days'] or item['days']<=q['days']
        assert q['specialty']==ref['specialty'] and ref['min_age']<=7<=ref['max_age']
        assert item['comparison']
        expected=[0,1,2] if not q['plan'] else [0 if q['plan']=='ppo' else 1,2]
        assert len(item['trace'])==len(expected)
        for fact,trace in zip(expected,item['trace']):
            supplied={(r['root'],r['date'],r['yes']) for r in trace['sources']}
            actual={(e['root'],e['observed'],e['yes']) for e in ref['evidence'] if e['fact']==fact}
            assert supplied==actual

def valid_actions(v):
    actions=[('home','')]
    q=v['search']
    stage=v['stage']
    if stage=='plan':actions.extend(('plan',x) for x in ['ppo','hmo','unsure','other'])
    if stage=='specialty':actions.extend(('specialty',x) for x in v['options'])
    if stage=='revise' and q.get('review_terms'):actions.extend([('use_known','')]*4)
    if stage in ('results','empty'):
        actions.extend([('priority','drive'),('priority','wait'),('plan','ppo'),('plan','hmo'),('plan','unsure')])
        if stage=='results' and not q['expanded']:actions.extend([('more','')]*3)
    if v['plan'] or v['plan_paused']:actions.append(('forget',''))
    saved={x['id'] for x in v['saved']}
    if saved:actions.extend(('unsave',k) for k in sorted(saved)[:2])
    for item in v['results']:
        if item['id'] not in saved:actions.extend([('save',item['id'])]*3)
    return actions

def run(seed,steps=600):
    stats=Counter()
    stages=Counter()
    actions=Counter()
    rng=np.random.default_rng(seed)
    with tempfile.TemporaryDirectory() as d,service(Path(d)/'data.sqlite') as worker:
        clients=[httpx.Client(base_url=worker.base_url,timeout=10,trust_env=False) for _ in range(3)]
        try:
            states=[read(c) for c in clients]
            log=[[] for _ in clients]
            for i in range(steps):
                who=int(rng.integers(len(clients)))
                c,v,history=clients[who],states[who],log[who]
                draw=rng.random()
                before=v['revision']
                if draw<.13 and history:
                    route,body=history[int(rng.integers(len(history)))]
                    got=c.post(route,json=body).raise_for_status().json()
                    assert got.pop('replayed') and got==v
                    stats['replays']+=1
                elif draw<.23 and before:
                    assert c.post('/api/action',json=op(before-1,action='home')).status_code==409
                    assert read(c)==v
                    stats['stale']+=1
                elif draw<.31:
                    assert c.post('/api/action',json=op(before,action='save',value='s999')).status_code==422
                    assert read(c)==v
                    stats['invalid']+=1
                else:
                    if draw<.55 or v['stage']=='home':
                        body=op(before,text=str(rng.choice(QUERIES)))
                        route='/api/search'
                    else:
                        choices=valid_actions(v)
                        a,value=choices[int(rng.integers(len(choices)))]
                        body=op(before,action=a,value=value)
                        route='/api/action'
                        actions[a]+=1
                    new=c.post(route,json=body).raise_for_status().json()
                    assert not new.pop('replayed') and new['revision']==before+1
                    history.append((route,body))
                    states[who]=new
                    check(new)
                    stats['writes']+=1
                    stats['cards']+=len(new['results'])
                    stages[new['stage']]+=1
                if i%41==0:
                    assert all(read(cl)==st for cl,st in zip(clients,states))
            with sqlite3.connect(Path(d)/'data.sqlite') as db:
                assert db.execute('pragma integrity_check').fetchone()==('ok',)
                assert db.execute('select count(*) from event').fetchone()[0]==stats['writes']
                assert sorted([s['revision'] for s in states])==sorted(r[0] for r in db.execute('select revision from family'))
            assert all(read(cl)==st for cl,st in zip(clients,states))
        finally:
            for c in clients:c.close()
    return dict(seed=str(seed),steps=steps,sessions=len(clients),**stats,stages=stages,actions=actions)
if __name__=='__main__':
    seed=int(sys.argv[1]) if len(sys.argv)>1 else secrets.randbits(128)
    print(json.dumps(run(seed),indent=2))
