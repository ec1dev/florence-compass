"""Paired multi-turn stress test. Use fictional plans, no real messages."""
import sys, json, itertools, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import match, match_before_pause
from system import service,change,search,read

# Each challenge invalidates our basis for assuming the previously selected plan.
# Each control leaves it applicable. These are repeated templates, not independent observations.
CHANGED=[
    "we're no longer on {p}", "our {p} expired", "we dropped the {p}",
    "we lost coverage", "my insurance just changed", "we have a new plan",
    "Sam doesn't have {p} anymore", "we used to have {p}",
    "not {p}", "I don't know our plan anymore",
    "our {p} was cancelled", "we switched insurance last month",
]
CONTROL=["we still have {p}", "can we use our plan", "takes our insurance",
         "same insurance as before", "want the shortest drive", "we moved last week"]

def trial(engine):
    summary={}
    for tag,cases in [('changed',CHANGED),('control',CONTROL)]:
        n=now=later=0
        bad=[]
        for p,spec,template in itertools.product(('ppo','hmo'),('neuro','allergy','cardio'),cases):
            state=engine.blank()
            engine.start(state,"neuro")
            engine.advance(state,'plan',p)
            assert state['plan']==p
            phrase=template.format(p=p.upper())
            engine.start(state,spec+', '+phrase)
            expected=None if tag=='changed' else p
            wrong=state['search']['plan']!=expected
            now+=int(wrong)
            engine.start(state,"neuro nearby")
            returned=state['search']['plan']!=expected
            later+=int(returned)
            n+=1
            if (wrong or returned) and len(bad)<8:
                bad.append(dict(phrase=phrase,specialty=spec,immediate_error=wrong,next_error=returned))
        summary[tag]=dict(n=n,current_errors=now,next_errors=later,examples=bad)
    return summary

def durable():
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'test.sqlite'
        with service(f) as c:
            read(c)
            search(c,0,'neuro')
            office=change(c,1,'plan','ppo')['results'][0]['id']
            change(c,2,'save',office)
            q=search(c,3,'neuro, my insurance just changed')
            assert q['plan_paused'] and not q['plan'] and not q['search']['plan']
            token=c.cookies['compass_session']
        with service(f) as c:
            c.cookies.set('compass_session',token)
            assert read(c)['plan_paused']
            assert len(c.get('/api/saved/'+office).raise_for_status().json()['trace'])==3
            q=search(c,4,'neuro')
            assert q['stage']=='plan' and not q['search']['plan']
            q=change(c,5,'plan','hmo')
            assert q['plan']=='hmo' and not q['plan_paused']
            assert search(c,6,'allergist')['search']['plan']=='hmo'
            assert not search(c,7,'neuro, we lost coverage')['plan']
            assert not change(c,8,'forget')['plan_paused']
            assert not search(c,9,'neuro')['search']['plan']
    return True

if __name__=='__main__':
    before=trial(match_before_pause)
    after=trial(match)
    print(json.dumps(dict(before=before,after=after,survives_restart=durable()),indent=2))
    assert all(x['current_errors']==x['next_errors']==0 for x in after.values())
