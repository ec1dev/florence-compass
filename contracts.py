"""Response allowlists and documentation. The lab has no family fields."""
from typing import Literal
from pydantic import BaseModel,ConfigDict

class Output(BaseModel):
    model_config=ConfigDict(extra="forbid")

class Branch(Output):
    priority:Literal["wait","drive"]|None
    minutes:int|None
    days:int|None

class Criteria(Output):
    branches:dict[str,Branch]|None=None
    review_terms:list[str]|None=None
    query:str
    specialty:Literal["neuro","cardio","allergy"]|None
    choices:list[str]
    problem:str|None
    plan:Literal["hmo","ppo"]|None
    plan_source:str|None
    plan_hint:str|None
    uncertain_plan:bool
    priority:Literal["wait","drive"]|None
    minutes:int|None
    days:int|None
    expanded:bool
    skipped:bool

class Source(Output):
    label:str
    date:str
    root:str
    yes:bool

class Fact(Output):
    label:str
    status:str
    sources:list[Source]

class Office(Output):
    supported:bool
    id:str
    name:str
    specialty:str

class Card(Office):
    comparison:str|None=None
    minutes:int
    days:int
    age:str
    trace:list[Fact]
    caution:bool

class PlanPreview(Output):
    position: Literal[1, 2, 3]
    ppo: str | None
    hmo: str | None


class View(Output):
    plan_preview: PlanPreview | None = None
    plan_paused:bool
    stage:Literal["home","specialty","plan","revise","results","empty"]
    revision:int
    results:list[Card]
    saved:list[Office]
    as_of:str
    plan:str|None
    plan_source:str|None
    search:Criteria|None
    recent:list[str]
    options:list[str]
    reason:str|None=None
    message:str|None=None
    candidate_count:int|None=None
    eligible_count:int|None=None
    replayed:bool|None=None

class Event(Output):
    revision:int
    recorded:str
    change:dict[str,str]

class Contrast(Output):
    delta:float
    lower:float
    upper:float
    better:int
    worse:int

class Evaluation(Output):
    paired:dict[str,Contrast]
    params:dict[str,str|int]
    rank:dict[str,dict[str,float]]
    ask:dict[str,dict[str,float]]

class Health(Output):
    status:str
    as_of:str
