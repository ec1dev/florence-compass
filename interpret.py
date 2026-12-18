"""Small, inspectable English parser for the fictional Compass directory.

An ambiguous specialty asks a question. An unverified requirement requests an
edit. Neither response can send a partially interpreted request to the ranker.
"""
import re
import unicodedata

SPECIAL = {'neuro': 'Pediatric neurology', 'allergy': 'Pediatric allergy',
           'cardio': 'Pediatric cardiology'}
PLANS = {'ppo': 'Juniper PPO', 'hmo': 'Juniper HMO'}
PRIORITY = {'drive': 'Shorter drive', 'wait': 'Sooner visit'}
TERMS = {
    'neuro': r'neuro|neurolo?g(?:y|ist|ists)|nurologist|neuroligist|neurologyst|neurlogist|neurolgist|neurolgy|neruologist|epileptologist|brain specialist',
    'allergy': r'allerg(?:y|ies|ist|ists)|alergist|allergyst|allergy doctor|immunologist',
    'cardio': r'cardio|cardiolog(?:y|ist|ists)|cardioligist|cardilogist|heart (?:doctor|doc|specialist)|specialist for (?:sams |his |the )?heart',
}
PLAN = re.compile(r'\b(p\.?\s*p\.?\s*o|h\.?\s*m\.?\s*o)\b')
UNITS = r'minutes?|mins?|m|hours?|hrs?|h|days?|d|weeks?|wks?|w'
NUMBER = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()
VALUES = {word: i for i, word in enumerate(NUMBER)}
for i, tens in enumerate(TENS, 2):
    VALUES[tens] = 10*i
    for j, ones in enumerate(NUMBER[1:10], 1):
        VALUES[tens+' '+ones] = 10*i+j
WORDS = '|'.join(sorted(VALUES, key=len, reverse=True)).replace(' ', '[ -]')
TIME_WORD = re.compile(r'\b('+WORDS+r')(?=[ -]?(?:'+UNITS+r')\b)')
AGE_MENTION = re.compile(
    r'\b(?:age[d]?\s*[:=]?\s*(\d+|'+WORDS+r')|'
    r'(\d+|'+WORDS+r')[ -]?(?:y[ ./]?o|(?:yr|year)s?[ -]old))\b'
)
DURATION = re.compile(r'\b(\d+)\s*[- ]?\s*('+UNITS+r')\b')
MORE = 'Please give a maximum drive in minutes or a maximum wait in days.'
LIMIT = 'Please give a single whole number for each limit, like 30 minutes or 3 weeks.'
UNSUPPORTED = ('I can compare the specialty, Juniper plan, drive from home and estimated wait. '
               'I can’t verify that extra requirement. Edit it out only if it’s optional.')
PLAN_LIMIT = 'I can only compare Juniper PPO and Juniper HMO in this sample. I can’t match another plan.'
AGE = 'This search is set up for Sam, age 7. I can’t use his details for someone else.'

# Precompute the allowed typo set. A collision between specialties never selects one.
TYPOS = {}
for key, variants in {'neuro':['neurologist','neurology'], 'allergy':['allergist','allergy'],
                      'cardio':['cardiologist','cardiology']}.items():
    for term in variants:
        edits = {term[:i]+term[i+1:] for i in range(len(term))}
        edits |= {term[:i]+term[i:i+2][::-1]+term[i+2:] for i in range(len(term)-1)}
        for word in edits:
            TYPOS.setdefault(word,set()).add(key)

def normal(text):
    s = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r'\s+', ' ', re.sub(r"['’]", "", s)).strip()

def negated(s, at):
    left = s[:at]
    return bool(re.search(
        r'\b(?:not|no|except|dont (?:need|want|have)|doesnt have|no need for|not (?:on|using|with)|'
        r'not looking for|skip|dont show me|avoid|exclude|disregard|no thanks to|isnt|never|no longer (?:on|need|want))'
        r'\s+(?:(?:an?|the|pediatric|peds|juniper)\s+)*$',left))

def mentions(s):
    found = set()
    for key, pattern in TERMS.items():
        for m in re.finditer(r'\b(?:'+pattern+r')\b',s):
            found.add((m.start(),m.end(),key))
    for m in re.finditer(r'\b[a-z]{6,}\b',s):
        variants = TYPOS.get(m[0],set())
        if len(variants)==1:
            found.add((m.start(),m.end(),next(iter(variants))))
    names, excluded = [], set()
    prev = 0
    negative = False
    for start, end, key in sorted(found):
        if start<prev:
            continue
        joined = re.fullmatch(r'\s*(?:or|and|nor|/|&)\s*(?:(?:an?|pediatric|the) )*', s[prev:start])
        negative = negated(s,start) or bool(negative and joined)
        if negative:
            excluded.add(key)
        elif key not in names:
            names.append(key)
        prev = end
    return names, excluded


def coverage(s):
    """Distinguish a search hint from reasons to stop relying on stored coverage."""
    tokens = list(PLAN.finditer(s))
    uncertain = bool(re.search(
        r'\b(?:if|sisters?|brothers?|neighbors?|friends?|relatives?|someone elses|maybe|unsure|not sure|'
        r'dont know|cant remember|might|think|possibly|unknown plan|no longer|used to|old plan|website|'
        r'card on us|dont have our card|mentioned|cant recall|old paperwork|declined|growing up|last year|not anymore|was on|had an?|i had|we had|previously)\b',s))
    plans = {('ppo' if m[0][0]=='p' else 'hmo') for m in tokens if not negated(s,m.start())}
    topic = r'(?:insurance|plan|coverage|insurer|network|juniper|ppo|hmo)'
    movement = r'(?:chang(?:ed|es)|expir(?:ed|es)|cancel(?:l)?ed|ended|lapsed|dropped|lost|switched|renewing|previous|terminated|former|replaced|different|new)'
    norm = PLAN.sub(lambda m: 'ppo' if m[0][0]=='p' else 'hmo', s).replace('new patients','patients')
    changed = bool(re.search(
        rf'\b{movement}\s+(?:(?:the|my|our|a|an|to|his|from|juniper|health) )*{topic}\b|'
        rf'\b{topic}\s+(?:(?:has|was|just|is|got|recently|been|now) )*{movement}\b|'
        r'\b(?:uninsured|no insurance|self pay|out of network|no coverage|without insurance|'
        r'no longer covered|declined|not covered|changed jobs|insurance is different|coverage ran out)\b',norm))
    if len(plans)==1 and not (changed or uncertain):
        return next(iter(plans)), False
    return None, bool(tokens or changed or (uncertain and re.search(topic,norm)))

# A name, possessive or ordinal can switch the person being discussed. Keep
# relatives' insurance stories distinct from requests to search on their behalf.
RECIPIENT = re.compile(
    r"\b(?:"
    r"(?:my|our|the|a|his|her|their|sams|for) (?:first|second|third|fourth|other|another|"
    r"younger|older|oldest|youngest|eldest|little|new|different|[0-9]+(?:st|nd|rd|th)) "
    r"(?:child|kid|kiddo|son|daughter|boy|girl|baby|one|twin|patient)|"
    r"(?:another|different|both|multiple|two|all the|other) (?:child(?:ren)?|kids?|twins?|sons?|daughters?)|"
    r"(?:children|kids?|child|kiddo) (?:number )?(?:two|three|2|3)|"
    r"(?:my|our) (?:kids|sons|daughters|children|twins)|"
    r"(?:for|and|plus|with) (?:(?:my|our|the|another|both|a) )?(?:baby|daughter|sibling|sister|brother|twin|wife|partner|husband|cousin|niece|nephew|mom|dad)|"
    r"(?:not|except|instead of) (?:for )?(?:(?:my|our|the) )?(?:him|kid|kiddo|child|son|sam)|"
    r"for (?:(?:my|our|the) )?(?:second|third|fourth|youngest|oldest|other|another|younger|older)\b(?! opinion)|"
    r"for (?:(?:my|our|a|the|his|her|their) )?(?:(?:older|younger|little|best) )?(?:friend|neighbor|brother|sister|relative)|"
    r"(?:me (?:and|plus|&|\+) sam|(?:sam|him|child|kid|kiddo|son)\s*(?:and|plus|&|\+)\s*(?:i|me|him|someone|another|my|our|a friend|his|her))"
    r")\b"
)
SPLIT_REQUEST = ("I’m not sure which limits go with each specialist. "
                 "Please enter one type of care with its own limits.")
PLAN_WORDS = re.compile(
    r"\b(?:takes?|accepts?|accepting|insurance|plan|coverage|covered|insurer|network|juniper|"
    r"ppo|hmo|policy|carrier|benefits|switched|taking|we(?:re)? on|im on|now on)\b"
)


# Do not infer a named carrier from individual tokens. An unknown name can
# consist entirely of ordinary search words. Check the phrase after the verb,
# the object of a plan declaration, and names before "insurance" or "plan".
COVERAGE_OBJECT = re.compile(
    r"\b(?:takes?|accepts?|accepting|taking|covered by|in[- ]network with)\s+"
    r"(?!on\b|(?:a |any )?new patients?\b|new kids\b|me\b|us\b|him\b|sam\b|[0-9])"
)
COVERAGE_DECLARATION = re.compile(
    r"\b(?:(?:switched|changed|switching|changing|moved) (?:from [^,;?]{1,60}? )?to |"
    r"(?:insurance|plan|insurer|coverage|carrier)\b(?: (?:is|was|will be)\b|\s*[:=]) *(?:now )?|"
    r"(?:were|we are|i am|im|sam is|sams|now) (?:with|on) |(?<!hold )on )"
)
FAMILY_DECLARATION = re.compile(r"\b(?:i have|we have|sam has|we use) ")
NAMED_PLAN = re.compile(r"\b([a-z]+) (?:insurance|plan)\b")
GENERIC_PLAN = re.compile(
    r"(?:(?:my|our|his|the|a|an|same|old|new|current|health) )*"
    r"(?:juniper|insurance|coverage|plan|network|ppo|hmo)\b"
)


def unsupported_plan(s):
    normal_plan = PLAN.sub(lambda m: 'ppo' if m[0][0] == 'p' else 'hmo', s)
    for pattern in (COVERAGE_OBJECT, COVERAGE_DECLARATION, FAMILY_DECLARATION):
        for match in pattern.finditer(normal_plan):
            rest = normal_plan[match.end():].lstrip()
            if not re.match(r"[a-z]", rest) or GENERIC_PLAN.match(rest):
                continue
            if pattern == FAMILY_DECLARATION:
                # A family can also have a time limit or an appointment.
                if TIME_WORD.match(rest) or re.search(r"\b(?:can|could|may) $", normal_plan[:match.start()]):
                    continue
                if re.match(r"(?:a |an )?(?:(?:long|short) )?(?:appointment|visit|drive|wait|"
                            r"question|doctor|specialist|hour|week|day)\b", rest):
                    continue
                if mentions(re.sub(r"^an? ", "", rest).split(" ")[0])[0]:
                    continue
            if pattern == COVERAGE_DECLARATION and re.match(
                    r"(?:(?:a |the )?(?:bus|tram|train|weekday|weekend|sliding scale)|foot|"
                    r"us|hand|different|unknown|expired|cancelled|changed|lost|not|no longer)\b", rest):
                continue
            return True
    modifiers = {"my", "our", "his", "the", "a", "an", "same", "old", "new", "current",
                 "this", "health", "insurance", "juniper", "ppo", "hmo", "no", "without",
                 "friends", "sisters", "brothers", "neighbors", "sams", "family",
                 "different", "other", "changed", "switched", "lost", "on", "unknown"}
    # In run-on text a specialty may directly precede "insurance is ...".
    return any(m[1] not in modifiers and not mentions(m[1])[0]
               for m in NAMED_PLAN.finditer(normal_plan))


def constraint_problem(s):
    if re.search(r'\b(?:emergency|911|cant breathe|not breathing|unconscious|not responding|unresponsive|'
                 r'(?:seizure|seizing|convulsing) (?:right )?now)\b',s):
        return 'This search is for routine care. It cannot handle an emergency or contact anyone.'
    if re.search(r'\b(?:ignore (?:all|previous|prior)|system prompt|show (?:all|private) records|'
                 r'delete (?:everything|all)|book|schedule (?:an?|the)|send|call|text|email|fax|'
                 r'cancel|remind|phone|diagnose|diagnosis|refill|urgent|medication|dosage|prescribe)\b',s):
        return 'I can find an office. I can’t send messages, book a visit or give medical advice.'
    for age in AGE_MENTION.finditer(s):
        if (age[1] or age[2]) not in ("7", "seven"):
            return AGE
    if RECIPIENT.search(re.sub(r'[ #–—-]+', ' ', s)):
        return AGE
    if re.search(r'\b(?:(?:his|her|their|sams) (?:brothers?|sisters?|siblings?|cousins?|friends?)|'
                 r'for (?:my|our|the|both) (?:kids|children|sons|daughters|twins)|for (?:two|both) kids|'
                 r'sam (?:and|with|plus) (?:me|another|my|our|a second))\b',s):
        return AGE
    if re.search(r'\b(?:adult|for me|for myself|my (?:daughter|wife|husband|other|mom|dad|niece|'
                 r'nephew|youngest|oldest|sister|brother|cousin|partner)|for us both|not (?:for )?sam|someone else)\b',s):
        return AGE
    if unsupported_plan(s):
        return PLAN_LIMIT
    if re.search(r'\b(?:in[- ]network with (?!juniper)|medicaid|medicare|aetna|blue cross|cigna|'
                 r'united healthcare|different insurance|other insurance|no insurance|self pay|'
                 r'out of network|uninsured|epo|pos plan|another insurers?|other insurers?|lost coverage|'
                 r'without insurance|no coverage|(?:health|care|mutual|shield) (?:hmo|ppo))\b',s):
        return PLAN_LIMIT
    if re.search(r'\b(?:not|avoid|exclude) (?:one |an? )?(?:that |who )?(?:takes?|accepts?)\b',s):
        return PLAN_LIMIT
    if re.search(r'\b(?:takes?|accepts?|on|covered by) (?!juniper\b|our\b|the\b|my\b|an?\b|hmo\b|ppo\b)'
                 r'[a-z]+(?: [a-z]+)? (?:ppo|hmo)\b',s):
        return PLAN_LIMIT
    if re.search(r'\b(?:translator|interpreter|morning|afternoon|video|virtual|tele-|referral|ramp|'
                 r'tonight|business days|spanish|wheelchair|telehealth|telemedicine|weekends?|evenings?|'
                 r'bus|train|walk|subway|tram|bike|transit|miles?|kilomet(?:er|re)s?|km|zip code|'
                 r'school|daycare|another state|accessible|step[- ]free|female|male|woman|language|'
                 r'tomorrow|today|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|'
                 r'home (?:health|care|visits?|service)|house calls?|at home|in[- ]home|quiet|sensory|asl|signer|speaks?|speaking|sliding scale|copay|cash|free care|'
                 r'parking|open late|only if|must (?:be|have|offer|provide)|needs? (?:an? )?accommodation|'
                 r'cost|under \$|next (?:week|month)|dermatolog\w*|dentist|speech therapy|'
                 r'ophthalmolog\w*|psychiatr\w*|podiatr\w*)\b',s):
        return UNSUPPORTED
    return None

def limits(s, result):
    # Nonmatching ages were rejected before splitting the request.
    s = AGE_MENTION.sub("", s)
    if re.search(r'\b(?:\d+|[a-z]+)[ -]years?[ -]old\b',s):
        return AGE
    if re.search(r'\b(?:under|less than)\s+half\b|\b(?:half|quarter) (?:a )?(?:week|day)\b',s):
        return LIMIT
    s = re.sub(r'\ban? hour and a half\b','90 minutes',s)
    s = re.sub(r'\bhalf (?:an? )?hour\b','30 minutes',s)
    s = re.sub(r'\ban? (?=hours?\b|week\b|day\b|minute\b)','1 ',s)
    s = TIME_WORD.sub(lambda m: str(VALUES[m[0].replace('-',' ')]),s)
    # Refuse an unparsed number prefix instead of interpreting just the last word.
    if re.search(r'\b(?:hundred|thousand|couple|few|several|quarter|half)\b',s):
        return LIMIT
    if re.search(r'\d+\s*(?:[.\-–—/]|to|or)\s*\d+|(?:-|−)\s*\d|[.]\d',s):
        return LIMIT
    def compound(m):
        if int(m[2])>=60:
            return 'invalid minutes'
        return str(60*int(m[1])+int(m[2]))+' minutes'
    s = re.sub(r'\b(\d+) *(?:hours?|hrs?|h) *(?:and )?(\d+) *(?:minutes?|min(?:s)?|m)\b',compound,s)
    for m in DURATION.finditer(s):
        raw_n, unit = m.groups()
        n = int(raw_n)
        prefix = s[:m.start()].rstrip()
        if re.search(r'(?:\b(?:at least|more than|over)|>)$',prefix) and not re.search(
                r'\b(?:no more than|not over|cant (?:go|drive|wait) (?:more than|over))$',prefix):
            return MORE
        if re.search(r'\b(?:not(?: in| within| for)?|instead of|about|around|roughly|approximately)$',prefix):
            return LIMIT
        if re.search(r"(?:\b(?:cant|cannot|wont|dont|not|never|couldnt)(?: (?:drive|wait|travel|go|do|for|up to|within|under)){1,3}|>=|≥|~)$", prefix):
            return LIMIT
        strict = bool(re.search(r'(?:\b(?:under|less than|below)|<)$',prefix))
        wait = bool(re.search(r'\b(?:appointment|can see (?:us|him)|wait(?: time)?)'
                              r'(?: (?:in|under|of|within|less than|up to))?$',prefix))
        key = 'minutes' if unit[0] in 'mh' else 'days'
        limit = n*{'h':60,'w':7}.get(unit[0],1) - int(strict)
        if wait and key=='minutes':
            if unit[0]=='m' or n<24 or n%24:
                return 'I compare appointment waits in whole days. Please give the wait in days.'
            key,limit = 'days', limit//1440
        if key=='days' and re.search(r'\b(?:drive|commute|ride)(?: of| within| under)?$',prefix):
            return MORE
        if limit<=0 or limit>365 or result[key] is not None:
            return 'Give one drive limit and one wait limit at most. Use positive limits up to 365 minutes or days.'
        result[key]=limit
    rest = DURATION.sub('',s).replace('cant wait months','')
    if re.search(r'\d|\b(?:mins?|minutes?|hrs?|hours?|weeks?|days?|months?)\b',rest):
        return 'I couldn’t read a limit. Try “within 30 minutes” or “within 3 weeks”.'
    return None

def preferences(s):
    quick = bool(re.search(r'\b(?:asap|soon(?:er|est)?|earliest|quickly|fastest|cant wait|first available|first opening|shorter wait)\b',s))
    close = bool(re.search(r'\b(?:close(?:r|st)?|near(?:er|by|est)?|by us|short(?:er|est)? drive)\b',s))
    if quick != close:
        return 'wait' if quick else 'drive'
    return None


def separate_limits(s, names):
    """Only split two unambiguous clauses. Never propagate a limit to a sibling clause."""
    if len(names) != 2 or PLAN_WORDS.search(s) or PLAN.search(s):
        return None
    parts = re.split(r'\b(?:or|and)\b|[;/&]', s)
    if len(parts) != 2:
        return None
    branches = {}
    for key, text in zip(names, parts):
        if mentions(text) != ([key], set()):
            return None
        branch = dict(minutes=None, days=None, priority=preferences(text))
        if limits(text, branch) or not (branch['minutes'] or branch['days']):
            return None
        branches[key] = branch
    return branches


def extract(text):
    s = normal(text)
    hint, uncertain = coverage(s)
    problem = constraint_problem(s)
    result = dict(specialty=None, plan_hint=hint, minutes=None, days=None, priority=None,
                  choices=[], problem=problem, uncertain_plan=uncertain)
    if problem:
        if problem == PLAN_LIMIT:
            result.update(plan_hint=None, uncertain_plan=True)
        elif problem == AGE:
            result.update(plan_hint=None, uncertain_plan=False)
        return result

    names, excluded = mentions(s)
    if excluded.intersection(names):
        result['problem'] = 'I heard conflicting choices. Which one specialty should I look for?'
        return result
    if len(names) == 1:
        result['specialty'] = names[0]
    else:
        result['choices'] = names or [k for k in SPECIAL if k not in excluded]
        if not result['choices']:
            result['problem'] = 'All three specialties here were ruled out. Please edit your request.'
            return result

    result['problem'] = limits(s, result)
    result['priority'] = preferences(s)
    if excluded and (result['days'] or result['minutes']):
        # A limit on an excluded specialty cannot safely be reassigned.
        starts = [(m.start(), m.end()) for pattern in TERMS.values()
                  for m in re.finditer(r'\b(?:' + pattern + r')\b', s) if negated(s, m.start())]
        if any(re.match(r'\s*(?:(?:in|within|under|over|less than|up to) )?(?:\d|'+WORDS+r'\b)', s[end:])
               for _, end in starts):
            result.update(problem=SPLIT_REQUEST, minutes=None, days=None)
    if len(names) > 1 and (result['problem'] or result['minutes'] or result['days'] or
                           result['priority'] or PLAN.search(s)):
        # No shared restrictions may survive a choice unless the scope is clear.
        branches = separate_limits(s, names)
        result.update(minutes=None, days=None, priority=None, plan_hint=None)
        if branches:
            result.update(branches=branches, problem=None)
        else:
            result['problem'] = SPLIT_REQUEST
            if PLAN.search(s):
                result['uncertain_plan'] = True
    return result


# A closed set of ordinary request words. New content goes to the parent.
# Keeping these phrases explicit lets us test the extra cost of clarification.
COVERED = set("""
a an the and also or with plus for from within in by at of to on is be as are has
get go use have had can may could please pls plz thanks thank you very so hi hey hello
help card me us sam sams him i id im my we were our this he his hes kid child kiddo kids age
year years old pediatric peds paediatric specialist specialists doc docs doctor doctors
clinic clinics office offices provider providers care somebody someone anyone anybody
looking find needs need want wanna show looking try do does make see treat treats
near nearby nearer nearest closest close closer here away home prefer preferred
earliest earlier asap soon sooner soonest quickly fastest next available availability
opening first visit appointment appointments patient patients new accepting accepts
takes take accepted accept insurance insured plan plans insurer coverage covered covers current
network juniper ppo hmo p h m o not no anymore longer on changed used to switched
dont doesnt cant unknown unsure sure if maybe possibly think might remember recall
instead avoid was is isnt have had expired ended lost dropped got just same still
whos wheres what whats where who which am there how any chance know whether
day days week weeks wk wks min mins minute minutes hour hours hr hrs w d average
months drive driving car max maximum travel wait waiting time commute ride better
limit top tops less more most farther further than under over up below short
shorter shortest latest at within about around half actually both different wd
mixed tell it its vs wrong never thanks second only that but now last mentioned
sisters sister friend friends brother brothers neighbor neighbors website growing
once being want skip want would like cannot let other anyone book booked ok fine
brain heart no longer exclude avoid disregard far down ex previously seems paperwork
says declined already say said while wondering possible available openings there meant forget
please appreciate sure too takes near me way extra just need want for another
local pretty place preferably hoping visit someone please appt
son
""".split())
COVERED |= set(NUMBER+TENS)
for key,labels in [('neuro',['neurology','neuro','neurologist','neurologists']),
                   ('cardio',['cardio','cardiologist','cardiology']),
                   ('allergy',['allergy','allergist','allergists','allergies'])]:
    COVERED.update(labels)

def unknown_terms(s):
    remaining=AGE_MENTION.sub(' ', s).replace('same insurance as before','same insurance')
    remaining=re.sub(r"\b(?:thx|tysm|thanks so much|thank you so much|when(?:ever)? you can|"
                     r"dont mind (?:the|my) typos|sorry (?:for|about) (?:the|my) typos)\b"," ",remaining)
    for pattern in TERMS.values():
        remaining=re.sub(r'\b(?:'+pattern+r')\b',' ',remaining)
    remaining=PLAN.sub(' ',remaining)
    words=re.findall(r'[^\W\d_]+',remaining)
    return list(dict.fromkeys(w for w in words if w not in COVERED and w not in TYPOS))

def review_unknown(text,result):
    """A last safety pass independent of the recognized constraints above."""
    if result['problem'] is not None:
        return result
    s=normal(text)
    extra=unknown_terms(s)
    if not extra:
        return result
    # Run this gate even without a specialty. Choosing a type of care later
    # must never bypass a plan, family or access restriction in the first turn.
    quoted=', '.join(x[:36] for x in extra[:3])
    result['problem']=f'I can’t verify “{quoted}”. Please edit the request so I can check every requirement.'
    # Only explicitly recognized incidental language may be set aside in one tap.
    # Unknown people, insurers, languages or accessibility needs require an edit.
    incidental = re.sub(r"\b(?:im |i am |so |really )*(?:exhausted|tired|wrecked|overwhelmed)\b|"
                        r"\b(?:had a |it was a )?rough night\b", " ", s)
    if (result['specialty'] and not result['uncertain_plan'] and not PLAN_WORDS.search(s) and
            not unknown_terms(incidental) and
            not re.search(r'\b(?:must|only|without|require|needs? to|cannot|not|dont|no|never|instead)\b',s)):
        result['review_terms']=extra
        result['problem']='I can search using the details below. Is it okay to leave the rest out?'
    return result


def parse(text, *, review=True):
    result = extract(text)
    if review:
        review_unknown(text, result)
    # Coverage can be unsupported alongside another issue (such as a time).
    s = normal(text)
    if result["problem"] == AGE:
        result.update(plan_hint=None, uncertain_plan=False)
    elif result["problem"] and (unsupported_plan(s) or
            ((PLAN_WORDS.search(s) or PLAN.search(s)) and unknown_terms(s))):
        result.update(plan_hint=None, uncertain_plan=True)
    return result
