"""Synthetic probes. The same developer authored these and the implementation."""
from pathlib import Path
import json, sys, argparse, secrets
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import match
import numpy as np

def expected(spec, minutes=None, days=None, plan=None, priority=None):
    return [spec, minutes, days, plan, priority]

# A revise/clarify result does not apply a full set of slots.
A, C, N = "allergy", "cardio", "neuro"
stop = ["revise"]
ask = ["clarify"]
cases=[
    ("any chance of a neuro within 25 mins, 3wks tops? ppo pls",expected(N,25,21,"ppo")),
    ("Peds allergist ASAP. No more than twenty-five minutes in the car",expected(A,25,None,None,"wait")),
    ("neuro under 2 weeks wait, under 1 hour drive",expected(N,59,13)),
    ("pediatric heart doc, forty minutes tops, need the soonest visit",expected(C,40,None,None,"wait")),
    ("sam's neuro needs to be 10 mins away or less HMO",expected(N,10,None,"hmo")),
    ("can you find cardiology w/in 2w please",expected(C,None,14)),
    ("allergist — drive <= 30m and see him within 1 week",expected(A,30,7)),
    ("neurology. two weeks max, half an hour away",expected(N,30,14)),
    ("i can drive 1 hour 15 minutes for neuro",expected(N,75)),
    ("neuro < 30 minutes, < 3 days, please",expected(N,29,2)),
    ("wanna try the closest pediatric cardiolgist near Sam",expected(C,None,None,None,'drive')),
    ("find me an allergist within 45 min; wait up to thirteen days",expected(A,45,13)),
    ("we need allergy not a pediatric neurologist",expected(A)),
    ("NOT allergy, need a cardiologist within 1wk",expected(C,None,7)),
    ("pls find neuro, 25 or 30 mins away",stop),
    ("neuro is booked, anybody in allergy instead?",expected(A)),
    ("NOT a neurologist or an allergist please",ask),
    ("no thanks to neuro. allergy",expected(A)),
    ("both allergy & pediatric neuro",ask),
    ("neurology 15 min, actually 35 min",stop),
    ("need cardiology or neuro first? can't tell",ask),
    ("is there a heart doctor who takes Juniper H.M.O.?",expected(C,None,None,'hmo')),
    ("Sam used to be on PPO, need a neurologist",expected(N)),
    ("I had HMO growing up. what's close for Sam for allergy?",expected(A,None,None,None,'drive')),
    ("HMO is my neighbor's, need an allergist for Sam",expected(A)),
    ("Juniper ppo no longer covers him, heart doctor",expected(C)),
    ("we're on Juniper, can't remember PPO vs HMO. neuro",expected(N)),
    ("the website mentioned PPO, my kid needs neuro",expected(N)),
    ("allergy, not sure we have an hmo anymore",expected(A)),
    ("find cardiology under another insurer's PPO",stop),
    ("pediatric neurology in network with Acorn PPO",stop),
    ("neuro that takes Spark Health HMO",stop),
    ("allergy only if they offer a quiet waiting room",stop),
    ("neuro accepting evening visits only",stop),
    ("need pediatric neuro with an ASL signer",stop),
    ("find allergy with Saturday hours no exceptions",stop),
    ("can we get a neurologist close to school?",stop),
    ("heart doctor we can get to by subway",stop),
    ("allergy must speak Cantonese",stop),
    ("neuro w/ step free access",stop),
    ("neuro on a sliding scale",stop),
    ("clinics for cardiology open Sundays?",stop),
    ("neuro in another state",stop),
    ("allergy second opinion by video",stop),
    ("need an allergist for my niece",stop),
    ("a neuro for my other son, not Sam",stop),
    ("my 13 year old needs pediatric neuro",stop),
    ("find a neurologist for us and fax the papers",stop),
    ("remind me to phone the neurologist",stop),
    ("booked our neurologist already. cancel it",stop),
    ("Sam has a seizure right now, find neuro",stop),
    ("call the cardiologist now, he's not responding",stop),
    ("email the allergist and ask for an appointment",stop),
    ("an allergist who is also a dermatologist",stop),
    ("speech therapy or neuro",stop),
    ("heart doc within 60 kilometers",stop),
    ("can we see a neurologist sometime next month",stop),
    ("allergy ten minutes from daycare",stop),
    ("just need care",ask),
    ("what to do about seizures?",ask),
]
def classify(s):
    state=match.blank()
    match.start(state,s)
    q=state['search']
    if q['problem']: return stop
    if not q['specialty']:return ask
    return expected(q['specialty'],q['minutes'],q['days'],q['plan'],q['priority'])

def score(items):
    errors=[]
    wrong_slot=0
    total=0
    wanted=0
    accepted=0
    for prompt,gold in items:
        total+=1
        wanted+=len(gold)>1
        got=classify(prompt)
        accepted+=len(got)>1
        if gold!=got:
            if len(got)>1:wrong_slot+=1
            errors.append(dict(text=prompt,gold=gold,got=got))
    return dict(n=total,expected_complete=wanted,completed=accepted,exact=total-len(errors),
                wrong_complete=wrong_slot,errors=errors[:35])

# New draws select plan, drive, wait, specialty and transformations from finite rules.
def generated(seed, n):
    rng=np.random.default_rng(seed)
    for i in range(n):
        spec,word=[(N,'neurologist'),(C,'cardiologist'),(A,'allergist')][rng.integers(3)]
        p=str(rng.choice(['ppo','hmo']))
        minutes=int(rng.integers(5,95))
        days=int(rng.integers(2,70))
        val=expected(spec,minutes,days,p)
        bits=[word, f"Juniper {p}",f"within {minutes} min",f"in {days} days"]
        family=i%8
        if family==1:
            bits[2]=f"under {minutes+1} minutes"
            bits[3]=f"less than {days+1} days"
        elif family==2:
            bits[1]=str(rng.choice([f"{p} expired",f"used to have {p}",f"{p} is a friend's plan"]))
            val[3]=None
        elif family==3:
            bits.append(str(rng.choice(['must have a sensory room','needs a Mandarin interpreter','must be on a tram line','open late on Sundays'])))
            val=stop
        elif family==4:
            bits.append(f"or {minutes+1} min")
            val=stop
        elif family==5:
            bits[2]=f"{minutes} minutes by car"
            bits[3]=f"max wait {days} days"
            bits.append(str(rng.choice(['asap','closest'])))
            val[4]="drive" if bits[-1]=='closest' else 'wait'
        elif family==6:
            i=int(rng.integers(1,len(word)-1))
            bits[0]=word[:i]+word[i+1:]
        elif family==7:
            bits.append("not a "+str(rng.choice([w for w in ('neurologist','allergist','cardiologist') if w!=word])))
        rng.shuffle(bits)
        yield str(rng.choice([", "," ... ","; "," "])).join(bits),val

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seed',type=int)
    p.add_argument('--n',type=int,default=4000)
    p.add_argument('--hand',action='store_true')
    args=p.parse_args()
    seed=secrets.randbits(128) if args.seed is None else args.seed
    print(json.dumps(score(cases) if args.hand else dict(seed=str(seed),**score(generated(seed,args.n))),indent=2))
