"""Post-change fictional prompts. Replace with your own JSON cases for an independent test."""
from utterances import score, expected as want, A, C, N, ask, stop
import json, sys
from pathlib import Path

release=[
 ("ok can we do peds neuro? ideally like 30 minutes away",want(N,30)),
 ("looking for a neurologist within 20 mins and a 2wk wait max",want(N,20,14)),
 ("help find an allergy specialist that takes juniper ppo near home",want(A,None,None,'ppo','drive')),
 ("first available cardiologist in network please",want(C,None,None,None,'wait')),
 ("a place for neurology preferably close",want(N,None,None,None,'drive')),
 ("Closest possible allergist no more than 45 mins drive, can wait 6 weeks",want(A,45,42,None,'drive')),
 ("we need cardiology, but the drive has to be less than twenty two minutes",want(C,21)),
 ("so we're on PPO & i need a heart doc soon",want(C,None,None,"ppo","wait")),
 ("i'm hoping for a neurology visit in 12 days or less",want(N,None,12)),
 ("can we find somebody for allergy? we're with Juniper HMO",want(A,None,None,'hmo')),
 ("cardiology no longer on H.M.O. now",want(C)),
 ("this is for sam, cardio, I think we have a PPO",want(C)),
 ("is there a pediatric neurologist near us who takes our insurance?",want(N,None,None,None,'drive')),
 ("allergy not neuro or cardio thanks",want(A)),
 ("need the shortest drive for a neurologist. hmo",want(N,None,None,'hmo','drive')),
 ("pediatric cardio within an hour please",want(C,60)),
 ("need a local specialist for my kid",ask),
 ("heart doctor and an allergist pretty please",ask),
 ("could someone help?",ask),
 ("do we do neurology or allergy",ask),
 ("neurologist, a doctor who supports AAC users",stop),
 ("i need an allergy appt by the first day of school",stop),
 ("Which cardiologist takes Harborstar Gold",stop),
 ("Someone for neuro with care in Korean",stop),
 ("The allergy clinic has to allow both parents in the room",stop),
 ("somewhere with a low stimulation room and neuro",stop),
 ("we need a cardiologist on the north side of town",stop),
 ("allergy with no out of pocket costs",stop),
 ("neuro who can see Sam and his brother at once",stop),
 ("locate a neuro then submit our intake",stop),
 ("allergist within 15 to 25 mins",stop),
 ("schedule the soonest heart doctor for my aunt",stop),
]
if __name__=='__main__':
    cases=json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv)>1 else release
    print(json.dumps(score(cases),indent=2))
