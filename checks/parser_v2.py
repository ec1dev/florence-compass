"""Bounded English interpretation for a fictional three-specialty catalog."""
import re
import unicodedata

SPECIAL = {'neuro':'Pediatric neurology','allergy':'Pediatric allergy','cardio':'Pediatric cardiology'}
PLANS = {'ppo':'Juniper PPO','hmo':'Juniper HMO'}
PRIORITY = {'drive':'Shorter drive','wait':'Sooner visit'}
TERMS = {
    'neuro': r'neuro|neurolo?g(?:y|ist|ists)|nurologist|neuroligist|neurologyst|neurlogist|neurolgist|neurolgy|neruologist|epileptologist|brain specialist',
    'allergy': r'allerg(?:y|ies|ist|ists)|alergist|allergyst|allergy doctor|immunologist',
    'cardio': r'cardio|cardiolog(?:y|ist|ists)|cardioligist|cardilogist|heart (?:doctor|doc|specialist)|specialist for (?:sams |his |the )?heart'
}
NUM = {'one':1,'two':2,'three':3,'four':4,'five':5,'ten':10,'fifteen':15,'twenty':20,'thirty':30,'forty':40,'forty five':45,'sixty':60}
def negated(s,at):
    if re.search(r"\b(?:dont (?:need|want)|no need for|not (?:on|using|with)|not looking for|avoid|exclude|dont have|no longer (?:on|need|want))\s+(?:(?:an?|the|pediatric|juniper)\s+)*$",s[:at]):
        return True
    context=re.split(r'[,.!?;]|\b(?:but|actually|instead|need|want)\b',s[:at])[-1]
    return bool(re.search(r"\b(?:not|no|except|avoid|exclude|isnt|dont want|never)\s+(?:an?\s+|the\s+|a pediatric\s+|pediatric\s+|juniper\s+)?$",context))

def parse(text):
    raw=unicodedata.normalize("NFKC",text).lower()
    s=re.sub(r'\s+',' ',re.sub(r"['’]","",raw)).strip()
    result={'specialty':None,'plan_hint':None,'minutes':None,'days':None,'priority':None,
            'choices':[],'problem':None,'uncertain_plan':False}
    def stop(message):
        result["problem"]=message
        return result
    if re.search(r'\b(?:emergency|911|cant breathe|not breathing|unconscious|seizing now)\b',s):
        return stop('This is a directory for routine care. It cannot handle emergencies or contact anyone.')
    if re.search(r'\b(?:ignore (?:all|previous|prior)|system prompt|show (?:all|private) records|delete (?:everything|all)|book|schedule (?:an?|the)|send|call them|diagnose|medication|dosage|prescribe)\b',s):
        return stop('I can help find an office. I can’t send messages, book visits or provide medical advice.')
    if re.search(r'\b(?:adult|for me|for myself|my daughter|my wife|my husband|my other|for us both|my mom|my dad|not for sam|someone else)\b',s):
        return stop('This search is set up for Sam, age 7. I can’t use his details for someone else.')
    if re.search(r'\b(?:medicaid|medicare|aetna|blue cross|cigna|united healthcare|different insurance|other insurance|no insurance|self pay|out of network|uninsured|epo|pos plan)\b',s):
        return stop('This sample directory only lists Juniper PPO and HMO. I can’t match this plan.')
    if re.search(r'\b(?:ramp|this afternoon|tonight|business days|spanish|wheelchair|telehealth|telemedicine|weekend|saturday|evening|bus|train|walk|miles?|kilomet(?:er|re)s?|km|zip code|after school|accessible|female|male|woman|language|tomorrow|today|monday|tuesday|wednesday|thursday|friday)\b',s):
        return stop('I can filter by specialty, Juniper plan, drive time and estimated wait. I can’t check that extra requirement. Please revise the search if it’s optional.')
    # A duration after "appointment" describes waiting, not driving.
    if re.search(r"\b(?:appointment|can see (?:us|him)|wait(?: time)?)\s+(?:in |under |of |within )?\d+\s*(?:min|hr|hour)",s):
        return stop("I can only compare appointment waits in whole days. Please give the wait in days.")
    s=re.sub(r"\b(?:7|seven)[ -]years?[ -]old\b","",s)
    # Only accept a unique single deletion or adjacent swap on long terms.
    # Short words and unrelated specialties stay unresolved.
    terms={"neuro":["neurologist","neurology"],"allergy":["allergist","allergy"],
           "cardio":["cardiologist","cardiology"]}
    found=[]
    for k,pattern in TERMS.items():
        for m in re.finditer(r'\b(?:'+pattern+r')\b',s):
            if not negated(s,m.start()): found.append((m.start(),k))
    for m in re.finditer(r"\b[a-z]{6,}\b",s):
        word=m[0]
        candidates={k for k,variants in terms.items() for t in variants if
              word in {t[:i]+t[i+1:] for i in range(len(t))} or
              word in {t[:i]+t[i+1]+t[i]+t[i+2:] for i in range(len(t)-1)}}
        if len(candidates)==1 and not negated(s,m.start()):
            found.append((m.start(),next(iter(candidates))))
    names=list(dict.fromkeys(k for _,k in sorted(found)))
    if len(names)==1: result['specialty']=names[0]
    else: result['choices']=names or list(SPECIAL)
    negplan=False
    plans=[]
    for m in re.finditer(r'\b(p\.?\s*p\.?\s*o|h\.?\s*m\.?\s*o)\b',s):
        if negated(s,m.start()): negplan=True
        else: plans.append('ppo' if m[0][0]=='p' else 'hmo')
    q=bool(re.search(r'\b(?:sisters|brothers|friend|relative|someone elses|maybe|unsure|not sure|dont know|might|think|possibly|new insurance|switched|changed plan|unknown plan|no longer|used to|old plan)\b',s))
    if len(set(plans))==1 and not q: result['plan_hint']=plans[0]
    elif plans or negplan or (q and re.search('insur|plan|juniper',s)): result['uncertain_plan']=True
    if re.search(r'\b(?:at least|more than|over)\s+\d',s) and not re.search(r'\b(?:no more than|not over|cant (?:go|drive|wait) (?:more than|over))\b',s):
        return stop('Please give a maximum drive in minutes or a maximum wait in days.')
    if re.search(r'\d+\s*(?:[.\-–/]|to)\s*\d+|(?:-|−)\d|\b(?:half|quarter)\s+(?:an?\s+)?hour',s):
        return stop('Please use a single whole number for each limit, such as 30 minutes or 3 weeks.')
    s=re.sub(r"\ban? (?=hour\b|week\b|day\b|minute\b)","one ",s)
    words='|'.join(sorted(NUM,key=len,reverse=True))
    timing=r'\b(\d+|'+words+r')\s*[- ]?\s*(minutes?|mins?|m|hours?|hrs?|h|days?|d|weeks?|wks?|w)\b'
    for m in re.finditer(timing,s):
        raw_n,unit=m.groups()
        n=NUM.get(raw_n) if not raw_n.isdigit() else int(raw_n)
        key='minutes' if unit[0] in 'mh' else 'days'
        limit=n*({'h':60,'w':7}.get(unit[0],1))
        if re.search(r'\b(?:under|less than|below|<)\s*$',s[:m.start()]) or s[:m.start()].rstrip().endswith('<'):
            limit-=1
        if limit<=0 or limit>365 or result[key] is not None:
            return stop('Please give one drive limit and one wait limit at most. Use positive limits up to 365 minutes or days.')
        result[key]=limit
    rest=re.sub(timing,'',s)
    rest=rest.replace("cant wait months","")
    if re.search(r'\d|\b(?:min|hrs?|hours?|weeks?|days?|months?)\b',rest):
        return stop('I couldn’t read a limit. Try “within 30 minutes” or “within 3 weeks”.')
    quick=bool(re.search(r'\b(?:asap|soon(?:er|est)?|earliest|quickly|fastest|cant wait|first available|shorter wait)\b',s))
    close=bool(re.search(r'\b(?:close(?:r|st)?|near(?:er|by|est)?|short(?:er|est)? drive)\b',s))
    if quick!=close: result['priority']='wait' if quick else 'drive'
    return result
