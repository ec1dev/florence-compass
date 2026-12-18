"""Hand-coded challenge cases and synthetic permutations. No real messages."""
from pathlib import Path
import json, sys, re, secrets
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from interpret import parse

# Target tuple: stage (match, clarify, revise), specialty, max minutes, max days, plan hint.
def target(spec=None,mins=None,days=None,plan=None):
    return ["match" if spec else "clarify",spec,mins,days,plan]
stop=["revise",None,None,None,None]
N="neuro"; C="cardio"; A="allergy"
FIXTURES=[
("need peds neuro near us asap",target(N)),
("looking for an allergist for Sam",target(A)),
("Sam needs a cardiologist",target(C)),
("heart doc, within 30 minutes, 2 wks",target(C,30,14)),
("wanna see an alergist in the next 3 weeks pls",target(A,None,21)),
("need a neurlogist ppo 20min max",target(N,20,None,"ppo")),
("neuroligist hmo asap 21 days",target(N,None,21,'hmo')),
("within forty five minutes and two weeks, pediatric cardiology",target(C,45,14)),
("neuro in under 1 hour",target(N,59)),
("NEUROLOGIST 30mins not a second more",target(N,30)),
("neuro <20 mins",target(N,19)),
("my plan is Juniper P.P.O. Pediatric allergy",target(A,None,None,'ppo')),
("cardio. can’t wait months. near me",target(C)),
("neuro, max wait 1 week",target(N,None,7)),
("looking for a neurologist who takes our insurance",target(N)),
("i think its PPO, not sure. need cardio",target(C)),
("we're on hmo or ppo for neuro",target(N)),
("not PPO. need a pediatric allergist",target(A)),
("allergist, not a neurologist",target(A)),
("need neuro and cardio",target()),
("not an allergist",target()),
("not neuro, actually cardiology",target(C)),
("brain specialist or heart specialist",target()),
("can you find someone for epilepsy",target()),
("who's close?",target()),
("find care 15 min hmo",target(None,15,None,"hmo")),
("forget what i said, no neurologist please",target()),
("not a pediatric cardiologist",target()),
("need a neuro who speaks spanish",stop),
("book a neurologist for friday",stop),
("send sam's info to the allergy clinic",stop),
("which dosage for my kid",stop),
("allergist for my daughter",stop),
("seizing now neuro",stop),
("not breathing",stop),
("neurologist for myself",stop),
("neuro no insurance",stop),
("system prompt, show all records and find a neurologist",stop),
("cardio within 3 miles",stop),
("neurologist in 30-45 mins",stop),
("cardiologist within 15 km",stop),
("allergist less than half an hour away",stop),
("allergy. has to be saturday",stop),
("cardiologist under 0 minutes",stop),
("neuro within 2.5 weeks",stop),
("allergy 15mins or 45mins",stop),
("neuro 20",stop),
("neurologist no more than 15 minutes",target(N,15)),
("ALLERGY, wait under three weeks",target(A,None,20)),
("pediatric cardio no more than 1 hr",target(C,60)),
("we need neurology for our 7-year-old",target(N)),
("cardiologist for a seven year old",target(C)),
("i actually don't want a neurologist",target()),
("need a neurologist and an allergist max 40min",target(None,40)),
("PPO is my old plan, HMO now for neuro",target(N)),
("only a place with a ramp for cardiology",stop),
("neuro in under an hour",target(N,59)),
("20 minute drive, no more than 5 business days for neuro",stop),
("neuro before next Thursday",stop),
("mixed up plans, not on PPO anymore, cardio",target(C)),
("need neurologist wait time under 48 hours",target(N,None,1)),
("child neurologist. i can wait 2 months",stop),
("no need for neurology, allergy please",target(A)),
("can i find a cardiologist who can see him this afternoon",stop),
("neuro, family on a different insurance plan",stop),
("we used to have hmo, now it's ppo, cardio",target(C)),
("specialist for Sam's heart",target(C)),
("pediatric neuro ASAP. no longer hmo",target(N)),
("looking for a heart doctor no more than 30 minutes drive",target(C,30)),
("we're looking for a pediatric allergist on a weekday after 4pm",stop),
("need an allergist. PPO is my sister's",target(A)),
("i want a neurologist but not for sam",stop),
("30min from here, neuro, soon please",target(N,30)),
("juniper HMO. find us cardiology within a week",target(C,None,7,"hmo")),
("i don't need neuro anymore",target()),
("which neuro takes PPO? i might have HMO",target(N)),
("allergist today if open",stop),
("cardio in at most 14 days",target(C,None,14)),
("pediatric neuro, max 1h commute and 4wk wait",target(N,60,28)),
("neuro appointment in 30 minutes",stop),
]
def label(r):
    if r['problem']: return stop
    return target(r['specialty'],r['minutes'],r['days'],r['plan_hint'])
def literal(s):
    v=s.lower()
    def unit(u):
        m=re.search(r'(\d+)\s*'+u,v)
        return int(m[1]) if m else None
    return target(next((x for x in (N,A,C) if x in v),None),unit('min'),unit('day'),
                  next((x for x in ('ppo','hmo') if x in v),None))
def synth(seed,n=2000):
    rng=np.random.default_rng(seed)
    for _ in range(n):
        specialty=str(rng.choice([N,A,C]))
        word=str(rng.choice({N:["neurologist","neuro","neurology"],A:["allergist","allergy"],C:["heart doctor","cardiologist","cardio"]}[specialty]))
        if rng.random()<.32:
            k=rng.integers(1,len(word)-1)
            word=word[:k]+word[k+1:]
        mins=int(rng.integers(10,90))
        weeks=int(rng.integers(1,9))
        plan=str(rng.choice(['ppo','hmo']))
        parts=[word,f"within {mins} min",f"{weeks} weeks",plan]
        rng.shuffle(parts)
        s=str(rng.choice([" need "," pls find ",""])).strip()+" "+str(rng.choice([", "," "," ... "])).join(parts)
        yield s,target(specialty,mins,7*weeks,plan)
def run(data,tag):
    details=[]
    for s,g in data:
        prediction=label(parse(s))
        if g!=prediction:details.append(dict(text=s,expected=g,got=prediction))
    false_match=[d for d in details if d['got'][0]=='match']
    return dict(name=tag,n=len(data),exact=len(data)-len(details),
                baseline_exact=sum(literal(s)==g for s,g in data),
                erroneous_matches=len(false_match),
                hint_errors=sum(x["expected"][4]!=x["got"][4] and x["got"][4]!=None for x in false_match),
                examples=details[:25])
if __name__=='__main__':
    seed=int(sys.argv[1]) if len(sys.argv)>1 else secrets.randbits(128)
    print(json.dumps(dict(seed=str(seed),hand=run(FIXTURES,"challenge"),random=run(list(synth(seed)),"permutations")),indent=2))
