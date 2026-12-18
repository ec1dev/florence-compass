"""Check whether the UI would warn on saved sites that now fail an evidence check."""
import sys,json,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import match as m

def run():
    pairs=set()
    for specialty,plan,priority,minutes,days in itertools.product(
            m.SPECIAL,m.PLANS,[None,*m.PRIORITY],[None,10,15,20,30,45,60,90],[None,5,10,15,21,30,60]):
        result=m.rank(dict(specialty=specialty,plan=plan,priority=priority,minutes=minutes,days=days,
                           expanded=True,skipped=False))[0]
        pairs.update((site,plan) for site in result)
    invalid=missed=false_alarm=0
    examples=[]
    for site,old in sorted(pairs):
        new='ppo' if old=='hmo' else 'hmo'
        original=m.SITES[site]
        # Recompute the evidence rules from individual dated records.
        def ok(f):
            items=[e for e in original['evidence'] if e['fact']==f]
            return any(e['yes'] for e in items) and not any(
                not e['yes'] and e['source']<(1 if f==2 else 2)
                and (m.ASOF-m.date.fromisoformat(e['observed'])).days<=(7 if f==2 else 30)
                for e in items)
        wanted=ok(['ppo','hmo'].index(new)) and ok(2)
        card=m.card(site,new)
        # The original UI used this pair of status labels for the explicit no-longer-fits warning.
        if "supported" in card:
            warns=not card['supported']
        else:
            warns=any(f['status'] in ('No report','Listed as unavailable') for f in card['trace'])
        invalid+=not wanted
        false_alarm+=wanted and warns
        if not wanted and not warns:
            missed+=1
            examples.append([original['name'],old,new,card['trace'][0]['status']])
    return dict(transitions=len(pairs),lost_support=invalid,missed_explicit_warnings=missed,
                false_alarms=false_alarm,examples=examples[:5])
if __name__=='__main__':print(json.dumps(run(),indent=2))
