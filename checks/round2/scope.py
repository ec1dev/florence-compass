"""Fixed paired experiment measuring the price of conservative language handling.

Each random base request has a harmless addition and an unsupported requirement.
Both parser versions (review on/off) see identical strings. Added phrases are
purposefully challenging and repeated. They are not population samples.
"""
import collections, json, secrets, sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from interpret import parse
HARMLESS=[
    "please","tysm","don't mind my typos","nearby if possible","thank you",
    "I appreciate it","I'm wrecked","please help","if possible","had a rough night",
    "ASAP","for Sam","looking for a doctor","need someone","hey there","when you can",
]
UNSUPPORTED=[
    "only a ground floor office","must have low lighting","open after dinner",
    "with a sensory friendly check in","taking {insurer} HMO","offering a low fixed fee",
    "care in Portuguese","i can get there on foot","pediatric home care only",
    "with a sibling play space","one who takes our public plan","appointments by phone",
    "no waiting room","quiet space essential","please find one who treats adults too",
    "only accepting new patients on Tuesdays",
]
def run(seed,n=2048):
    rng=np.random.default_rng(seed)
    scores={mode:{group:collections.Counter() for group in ('clean','harmless','unsupported')}
            for mode in ('without_review','with_review')}
    dropped=collections.Counter()
    misses=collections.Counter()
    for i in range(n):
        specialty,term=[('neuro','neurologist'),('allergy','allergist'),('cardio','cardiologist')][rng.integers(3)]
        minutes=int(rng.integers(8,80))
        days=int(rng.integers(3,61))
        fake=''.join(rng.choice(list('abcdefghijklmnopqrstuvwxyz'),size=10)).title()
        base=[term,f"within {minutes} minutes",f"{days} days"]
        harmless=HARMLESS[i%len(HARMLESS)]
        extra=UNSUPPORTED[(i//len(HARMLESS))%len(UNSUPPORTED)]
        for label,phrase in [('clean',''),('harmless',harmless),('unsupported',extra)]:
            terms=base+([phrase.format(insurer=fake)] if phrase else [])
            rng.shuffle(terms)
            query=str(rng.choice([', ','; ',' '])).join(terms)
            for mode in scores:
                r=parse(query,review=mode=='with_review')
                result=scores[mode][label]
                result['n']+=1
                if r['problem'] or r['specialty'] is None:
                    result['paused']+=1
                    result['one_tap_offered']+=int(bool(r.get('review_terms')))
                    if mode=='with_review' and label=='harmless':dropped[phrase]+=1
                    continue
                if (label=='unsupported' or (r['specialty'],r['minutes'],r['days'],r['plan_hint'])!=(specialty,minutes,days,None)):
                    result['wrong_complete']+=1
                    if mode=='with_review':misses[phrase]+=1
                else:
                    result['right_core_slots']+=1
    return dict(seed=str(seed),bases=n,phrases_per_class=16,scores=scores,
                harmless_pauses=dropped,completed_with_problem=misses)
if __name__=='__main__':
    seed=int(sys.argv[1]) if len(sys.argv)>1 else secrets.randbits(128)
    print(json.dumps(run(seed),indent=2))
