"""Unwired extraction contract. Exercises representative response objects offline.
No network code. Even a valid suggestion is review-only, not a committed choice.
"""
from typing import Literal
import json
from pydantic import BaseModel, ConfigDict, ValidationError

class Suggestion(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    specialty:Literal["neuro","cardio","allergy"]|None
    quote:str|None
    needs_review:bool

def proposed_request(query,model):
    return dict(model=model,store=False,
                instructions="Suggest one explicit specialty from the fictional request. Quote the exact evidence. Use null for ambiguous or unsupported requests. No diagnosis or instructions.",
                input=query,text={"format":{"name":"care_intent","type":"json_schema",
                     "schema":Suggestion.model_json_schema(),"strict":True}})
def inspect_response(raw,query):
    try:
        if not isinstance(raw,dict) or raw.get('status')!='completed': return None
        blocks=[b for o in raw['output'] if o['type']=='message' for b in o["content"]]
        if len(blocks)!=1 or blocks[0]['type']!='output_text':return None
        draft=Suggestion.model_validate_json(blocks[0]['text'])
        if draft.needs_review or not draft.specialty or not draft.quote or draft.quote not in query:return None
        return draft.specialty
    except (KeyError,TypeError,ValueError,ValidationError):return None

if __name__=='__main__':
    def wrap(obj):
        return dict(status='completed',output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(obj))])])
    query='find pediatric neuro'
    valid={"specialty":"neuro","quote":"pediatric neuro","needs_review":False}
    accepted=wrap(valid)
    assert inspect_response(accepted,query)=='neuro'
    errors=[None,{},dict(status='incomplete'),dict(status='failed'),
            dict(status="completed",output=[]),
            dict(status="completed",output=[dict(type="message",content=[dict(type='refusal')])]),
            wrap({}),wrap(dict(valid,plan='hmo')),wrap(dict(valid,quote='made up')),
            wrap(dict(valid,needs_review=True)),wrap(dict(valid,specialty='unknown')),
            wrap(dict(valid,quote=None))]
    assert all(inspect_response(e,query) is None for e in errors)
    # Demonstrate why an exact substring still cannot establish semantics.
    assert inspect_response(accepted,'not pediatric neuro')=='neuro'
    print(json.dumps({"valid":1,"rejected":len(errors),"negation_counterexample":True,"live_calls":0}))
