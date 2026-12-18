from datetime import date
from pathlib import Path
import json
import numpy as np
from interpret import SPECIAL, PLANS, PRIORITY, parse
from engine import Reports, estimate, joint, benefit, conditional_scores, marginal, belief

SNAP=json.loads((Path(__file__).resolve().parents[1]/'snapshot.json').read_text())
SITES={r['id']:r for r in SNAP['sites']}
SOURCES=['Office','Insurer','Directory']
LABELS=[*PLANS.values(),'New patients']
ASOF=date.fromisoformat(SNAP['as_of'])

def blank():
    return dict(revision=0,plan=None,plan_source=None,saved=[],recent=[],search=None)

def start(state,query):
    r=parse(query)
    plan=r['plan_hint'] or (None if r['uncertain_plan'] else state['plan'])
    state['search']={**r,'query':query,'plan':plan,'skipped':False,'expanded':False,
                     'plan_source':'This request' if r['plan_hint'] else
                     (state['plan_source'] if plan else None)}
    state['recent']=([query]+[x for x in state['recent'] if x!=query])[:5]

def records(sites):
    a=np.zeros((1,len(sites),3,5))
    yes=np.zeros_like(a,bool)
    seen=yes.copy()
    for i,site in enumerate(sites):
        for row in site['evidence']:
            key=(0,i,row['fact'],row['source'])
            if seen[key]: raise ValueError("Duplicate source in snapshot")
            a[key]=(ASOF-date.fromisoformat(row['observed'])).days
            yes[key]=row['yes']
            seen[key]=True
    return Reports(a,yes,seen,np.zeros_like(seen))

def rank(q):
    sites=[s for s in SITES.values() if s['specialty']==q['specialty']
           and s['min_age']<=7<=s['max_age']
           and (q['minutes'] is None or s['minutes']<=q['minutes'])
           and (q['days'] is None or s['days']<=q['days'])]
    if not sites:return [],False,0
    r=records(sites)
    p=joint(estimate(r))
    v=benefit(np.array([[s['minutes'] for s in sites]]),np.array([[s['days'] for s in sites]]))
    raw=conditional_scores(p,v)
    pri=list(PRIORITY).index(q['priority']) if q['priority'] else -1
    plan=list(PLANS).index(q['plan']) if q['plan'] else -1
    b=belief(np.array([[plan,pri]]))
    conditional=marginal(raw.swapaxes(1,2),b[:,1])
    allowed=r.gate()[0].T
    count=3 if q['expanded'] else 1
    def order(scores,ok):
        return [sites[i]['id'] for i in np.argsort(-scores,kind='stable')
                if ok[i] and scores[i]>0][:count]
    options=[order(conditional[0,i],allowed[i]) for i in [0,1]]
    if plan>=0:return options[plan],False,len(sites)
    if options[0]!=options[1] and not q['skipped']:return [],True,len(sites)
    return order(marginal(conditional,b[:,0])[0],allowed.all(0)),False,len(sites)

def card(site_id,plan):
    site=SITES[site_id]
    facts=[list(PLANS).index(plan),2] if plan else [0,1,2]
    trace=[]
    caution=False
    for f in facts:
        rows=sorted([e for e in site['evidence'] if e['fact']==f],
                    key=lambda e:e['observed'],reverse=True)
        disagree=len({e['yes'] for e in rows})>1
        old=not rows or (ASOF-date.fromisoformat(rows[0]['observed'])).days>(45 if f==2 else 180)
        caution |= disagree or old
        status=('Reports disagree' if disagree else 'No report' if not rows else
                ('Older listing' if old else 'Listed' if rows[0]['yes'] else 'Listed as unavailable'))
        trace.append(dict(label=LABELS[f],status=status,
                     sources=[dict(label=SOURCES[e['source']],date=e['observed'],yes=e['yes'],
                                   root=e['root']) for e in rows]))
    return dict(id=site_id,name=site['name'],specialty=SPECIAL[site['specialty']],
                minutes=site['minutes'],days=site['days'],trace=trace,
                age=f"{site['min_age']}–{site['max_age']}",caution=caution)

def view(state):
    q=state['search']
    v=dict(revision=state['revision'],plan=state['plan'],plan_source=state['plan_source'],
           saved=[dict(id=k,name=SITES[k]['name'],specialty=SPECIAL[SITES[k]['specialty']])
                  for k in state['saved']],recent=state['recent'],as_of=SNAP['as_of'],
           stage='home',results=[],search=q,options=[])
    if not q:return v
    if q['problem']:return {**v,'stage':'revise','message':q['problem']}
    if not q['specialty']:
        return {**v,'stage':'specialty','options':q['choices'],
                'message':'Which type of care should I look for first?'}
    ordered,ask,n=rank(q)
    if ask:
        return {**v,'stage':'plan','options':['ppo','hmo','unsure','other'],
                'message':'Which Juniper plan does Sam have?',
                'reason':'The order of the backup options changes by plan.' if q['expanded']
                         else 'The first office I’d check depends on the exact plan.'}
    if not ordered:
        msg=('No offices fit those limits. Try a wider travel or wait time.' if not n else
             'I couldn’t find an office with enough support for both plans and new patients. You can add your plan or revise the search.' if not q['plan'] else
             'No office has enough support for both this plan and new patients within your limits. Try changing the search.')
        return {**v,'stage':'empty','message':msg}
    return {**v,'stage':'results','candidate_count':n,
            'results':[card(k,q['plan']) for k in ordered]}

def advance(state,action,value):
    """Commands validate against the current view, not a client-supplied result."""
    q=state['search']
    v=view(state)
    if action=='home' and not value:
        state['search']=None
    elif action=='specialty' and v['stage']=='specialty' and value in v['options']:
        q['specialty']=value
    elif action=='plan' and q and v['stage'] in ('results','plan','empty') and value in ('ppo','hmo','unsure','other'):
        if value=='other':
            q['problem']='Only Juniper PPO and HMO are in this sample directory. I can’t verify another plan.'
            q['plan']=q['plan_source']=None
            state['plan']=state['plan_source']=None
        elif value=='unsure':
            q['plan']=q['plan_source']=None
            q['skipped']=True
        else:
            state['plan']=q['plan']=value
            state['plan_source']=q['plan_source']=f"Your selection · change {state['revision']+1}"
            q['skipped']=False
    elif action=='forget' and state['plan'] and not value:
        state['plan']=state['plan_source']=None
        if q:
            q['plan']=q['plan_source']=None
            q['skipped']=True
    elif action=='more' and v['stage']=='results' and not q['expanded'] and not value:
        q['expanded']=True
    elif action=='priority' and v['stage'] in ('results','empty') and value in PRIORITY:
        q['priority']=value
    elif action=='save' and value in [r['id'] for r in v['results']] and value not in state['saved']:
        state['saved'].append(value)
    elif action=='unsave' and value in state['saved']:
        state['saved'].remove(value)
    else:
        raise ValueError("Not a valid action for this search.")
