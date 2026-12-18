from datetime import date
from pathlib import Path
import json
import numpy as np
from interpret import AGE, SPECIAL, PLANS, PRIORITY, parse
from engine import Reports, estimate, joint, benefit, conditional_scores, marginal, belief

SNAP=json.loads(Path(__file__).with_name('snapshot.json').read_text())
SITES={r['id']:r for r in SNAP['sites']}
SOURCES=['Office','Insurer','Directory']
LABELS=[*PLANS.values(),'New patients']
ASOF=date.fromisoformat(SNAP['as_of'])

def blank():
    return dict(revision=0,plan=None,plan_paused=False,plan_source=None,saved=[],recent=[],search=None)

def active_plan(state):
    return None if state.get('plan_paused') else state['plan']

def start(state,query):
    r=parse(query)
    # A search can invalidate our basis for relying on an old choice.
    # It cannot confirm a new choice. Retain prior events and pause reuse.
    if state['plan'] and (r['uncertain_plan'] or (r['plan_hint'] and r['plan_hint']!=state['plan'])):
        state['plan_paused']=True
    plan=None if r['problem'] == AGE else (r['plan_hint'] or active_plan(state))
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

def decision(q):
    """Compare the requested result list across plans before asking anything."""
    sites=[s for s in SITES.values() if s['specialty']==q['specialty']
           and s['min_age']<=7<=s['max_age']
           and (q['minutes'] is None or s['minutes']<=q['minutes'])
           and (q['days'] is None or s['days']<=q['days'])]
    if not sites:
        return [],False,0,[],None
    r=records(sites)
    posterior=joint(estimate(r))
    v=benefit(np.array([[s['minutes'] for s in sites]]),np.array([[s['days'] for s in sites]]))
    raw=conditional_scores(posterior,v)
    pri=list(PRIORITY).index(q['priority']) if q['priority'] else -1
    plan=list(PLANS).index(q['plan']) if q['plan'] else -1
    b=belief(np.array([[plan,pri]]))
    conditional=marginal(raw.swapaxes(1,2),b[:,1])
    allowed=r.gate()[0].T
    count=3 if q['expanded'] else 1

    def order(scores,ok):
        return [sites[i]['id'] for i in np.argsort(-scores,kind='stable')
                if ok[i] and scores[i]>0]

    options=[order(conditional[0,i],allowed[i]) for i in [0,1]]
    if plan>=0:
        eligible=options[plan]
    elif options[0][:count]!=options[1][:count] and not q['skipped']:
        # Explain exactly which slot changes, including a missing backup.
        # Use the same eligible lists as the decision, never an unfiltered site.
        pos = next(i for i in range(count)
                   if options[0][i:i+1] != options[1][i:i+1])
        names = {key: SITES[ids[pos]]["name"] if pos < len(ids) else None
                 for key, ids in zip(PLANS, options, strict=True)}
        first = SITES[options[0][0]]["name"] if pos else None
        reason = ("Your plan changes which office I’d try first." if pos == 0 else
                  f"{first} comes first either way. Your plan changes "
                  f"the {'first' if pos == 1 else 'second'} backup.")
        return [], True, len(sites), [], {
            "reason": reason,
            "plan_preview": {"position": pos + 1, **names},
        }
    else:
        eligible=order(marginal(conditional,b[:,0])[0],allowed.all(0))
    return eligible[:count],False,len(sites),eligible,None

def rank(q):
    return decision(q)[:3]

def comparison(k,eligible,plan):
    """Explain a lead relative to its closest competitor in the ordering."""
    site=SITES[k]
    if len(eligible)==1:
        return 'This was the only office I could recommend within your limits.'
    first=k==eligible[0]
    other=SITES[eligible[1] if first else eligible[0]]
    parts=[]
    for field,unit,less,more in [('minutes','minute','shorter','longer'),
                                 ('days','day','sooner','later')]:
        d=site[field]-other[field]
        if d:
            parts.append(f"{abs(d)} {unit}{'s' if abs(d)!=1 else ''} {less if d<0 else more}")
        else:
            parts.append('the same' if field=='minutes' else 'at the same time')
    insight=''
    # Compare evidence at the same prior as the actual scoring path.
    if first:
        p=joint(estimate(records([site,other])))[0]
        index=list(PLANS).index(plan) if plan else -1
        prior=belief(np.array([[index,-1]]))[0,0]
        likelihood=p[:,0]*(1-prior)+p[:,1]*prior
        if likelihood[0]>likelihood[1]:
            insight='The reports here give me more confidence about insurance and openings. '
    return (insight+f"Compared with {other['name']}, the drive is {parts[0]} "
            f"and the estimated appointment is {parts[1]}.")

def supported(site_id,plan):
    """Use the exact ranking evidence rule even after a bookmark changes context."""
    ok=records([SITES[site_id]]).gate()[0,0]
    return bool(ok[list(PLANS).index(plan)] if plan else ok.all())

def card(site_id,plan,explanation=None):
    site=SITES[site_id]
    facts=[list(PLANS).index(plan),2] if plan else [0,1,2]
    trace=[]
    passes=supported(site_id,plan)
    caution=not passes
    for f in facts:
        rows=sorted([e for e in site['evidence'] if e['fact']==f],
                    key=lambda e:e['observed'],reverse=True)
        disagree=len({e['yes'] for e in rows})>1
        old=not rows or (ASOF-date.fromisoformat(rows[0]['observed'])).days>(45 if f==2 else 180)
        caution |= disagree or old
        status=('Reports disagree' if disagree else 'No report' if not rows else
                'Listed as unavailable' if not rows[0]['yes'] else
                'Older listing' if old else 'Listed')
        trace.append(dict(label=LABELS[f],status=status,
                     sources=[dict(label=SOURCES[e['source']],date=e['observed'],yes=e['yes'],
                                   root=e['root']) for e in rows]))
    return dict(id=site_id,name=site['name'],specialty=SPECIAL[site['specialty']],
                minutes=site['minutes'],days=site['days'],trace=trace,
                age=f"{site['min_age']}–{site['max_age']}",caution=caution,
                supported=passes,comparison=explanation)

def view(state):
    q=state['search']
    v=dict(revision=state['revision'],plan=active_plan(state),plan_paused=state.get('plan_paused',False),
           plan_source=state['plan_source'] if active_plan(state) else None,
           saved=[dict(id=k,name=SITES[k]['name'],specialty=SPECIAL[SITES[k]['specialty']],
                       supported=supported(k,active_plan(state)))
                  for k in state['saved']],recent=state['recent'],as_of=SNAP['as_of'],
           stage='home',results=[],search=q,options=[])
    if not q:return v
    if q['problem']:return {**v,'stage':'revise','message':q['problem']}
    if not q['specialty']:
        return {**v,'stage':'specialty','options':q['choices'],
                'message':'Which type of care should I look for first?'}
    ordered,ask,n,eligible,preview=decision(q)
    if ask:
        return {**v, **preview, "stage": "plan", "options": ["ppo", "hmo", "unsure", "other"],
                "message": "Which Juniper plan does Sam have?"}
    if not ordered:
        msg=('No offices fit those limits. Try a wider travel or wait time.' if not n else
             'I couldn’t find an office with enough support for both plans and new patients. You can add your plan or revise the search.' if not q['plan'] else
             'No office has enough support for both this plan and new patients within your limits. Try changing the search.')
        return {**v,'stage':'empty','message':msg}
    return {**v,'stage':'results','candidate_count':n,
            'eligible_count':len(eligible), 'results':[card(k,q['plan'],comparison(k,eligible,q["plan"])) for k in ordered]}

def advance(state,action,value):
    """Commands validate against the current view, not a client-supplied result."""
    q=state['search']
    v=view(state)
    if action=='home' and not value:
        state['search']=None
    elif action=='use_known' and v['stage']=='revise' and q.get('review_terms') and not value:
        q['problem']=None
    elif action=='specialty' and v['stage']=='specialty' and value in v['options']:
        if q.get('branches'):
            q.update(q['branches'][value])
            del q['branches']
        q['specialty']=value
    elif action=='plan' and q and v['stage'] in ('results','plan','empty') and value in ('ppo','hmo','unsure','other'):
        if value!='unsure': state['plan_paused']=False
        if value=='other':
            q['problem']='Only Juniper PPO and HMO are in this sample directory. I can’t verify another plan.'
            q['plan']=q['plan_source']=None
            state['plan']=state['plan_source']=None
        elif value=='unsure':
            if state['plan']: state['plan_paused']=True
            q['plan']=q['plan_source']=None
            q['skipped']=True
        else:
            state['plan']=q['plan']=value
            state['plan_source']=q['plan_source']=f"Your selection · change {state['revision']+1}"
            q['skipped']=False
    elif action=='forget' and state['plan'] and not value:
        state['plan_paused']=False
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
