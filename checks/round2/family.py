"""Do not silently use one child's record for several people."""
from pathlib import Path
import itertools,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import match
phrases=['Sam and his sister','his cousin','both kids','Sam and my daughter',
         'my kids','our twins','Sam plus me','Sam and his brother at once']
def run():
    count=0
    for spec,other,plan in itertools.product(match.SPECIAL,phrases,[None,*match.PLANS]):
        s=match.blank()
        if plan:
            match.start(s,'neuro')
            match.advance(s,'plan',plan)
        match.start(s,spec+' for '+other)
        view=match.view(s)
        assert view['stage']=='revise' and not view['results'] and view['plan']==plan
        assert not s['search'].get('review_terms')
        count+=1
    return dict(phrases=len(phrases),cases=count,violations=0)
if __name__=='__main__':print(json.dumps(run(),indent=2))
