"""World generator. All input distributions are synthetic design choices."""
from dataclasses import dataclass
import numpy as np
from engine import Reports

SCENARIOS = ("reference","matched","clean","old","sparse","hidden_copies",
             "stale_positives","shared_error","fast_turnover","shock",
             "small_pool","low_access","unreliable_answers","different_families",
             "wait_noise","coupled","bad_sources")

@dataclass
class World:
    reports: Reports
    drive: np.ndarray
    wait: np.ndarray
    known: np.ndarray
    # Held back by the evaluator
    truth: np.ndarray
    actual_wait: np.ndarray
    family: np.ndarray
    answers: np.ndarray
    coin: np.ndarray

def draw(seed, n, scenario="reference", k=None):
    if scenario not in SCENARIOS:
        raise ValueError(scenario)
    k = (3 if scenario=="small_pool" else 12) if k is None else k
    rng = np.random.default_rng(seed)
    rand = rng.random
    shape = (n,k,3)
    # No numerical imports from the inference model.
    prevalence = np.array([.63,.44,.60])
    half = np.array([240.,165.,36.])
    sens = np.array([.965,.91,.87])
    spec = np.array([.95,.87,.72])
    feed = np.array([.22,.55,.76])
    mean_age = np.array([10.,60.,105.])
    family_prob = [.54,.45]
    responds = [.78,.93]
    if scenario=="matched":
        prevalence[:] = .55
        half[:] = [180,180,45]
        sens[:] = [.96,.92,.86]
        spec[:] = [.96,.90,.78]
        family_prob,responds = [.60,.50],[.80,.95]
    if scenario=="clean":
        sens[:] = spec[:] = .995
        mean_age[:] = 1
        feed[:] = .95
    if scenario=="old": mean_age *= 4
    if scenario=="sparse": feed *= .28
    if scenario=="fast_turnover": half *= .15
    if scenario=="low_access": prevalence[:] = [.28,.18,.26]
    if scenario=="bad_sources":
        sens[:] = [.70,.78,.84]
        spec[:] = [.59,.67,.78]
    if scenario=="different_families":
        family_prob,responds = [.10,.90],[.45,.95]
    # An independent pool per family. Reversible two-state process sampled
    # backwards: each interval preserves the state or refreshes from baseline.
    truth = rand(shape)<prevalence
    age = rng.exponential(mean_age,shape+(3,))
    observed = np.empty_like(age,dtype=bool)
    order = age.argsort(-1)
    state = truth.copy()
    prev = np.zeros(shape)
    for j in range(3):
        t = np.take_along_axis(age,order[...,j:j+1],-1)[...,0]
        refresh = rand(shape) < 1-np.exp(-np.log(2)*(t-prev)/half)
        state = np.where(refresh,rand(shape)<prevalence,state)
        np.put_along_axis(observed,order[...,j:j+1],state[...,None],-1)
        prev=t
    # Alternative DGP: correlated facts, same-day latent site quality,
    # hard reset at a fixed age instead of exponential persistence.
    if scenario=="coupled":
        easy = rand((n,k,1))<.50
        truth = rand(shape)<np.where(easy,[.90,.72,.89],[.26,.14,.22])
        observed = np.where(age<np.array([110,110,25]),truth[...,None],
                            rand(age.shape)<prevalence[:,None])
    yes = rand(age.shape)<np.where(observed,sens,1-spec)
    seen = rand(age.shape)<feed
    if scenario=="stale_positives":
        # A stale directory tends to leave out "no" answers.
        seen &= yes | (rand(age.shape)<.12)
    if scenario=="shared_error":
        # One bad upstream flag pollutes every feed for a site/fact.
        corrupt = rand(shape)<.22
        yes = np.where(corrupt[...,None],True,yes)
    if scenario=="shock":
        # Unannounced overnight closure after last publication.
        truth[...,2] &= rand((n,k))>.35
    # Two possible exact reposts, with or without identifiable lineage.
    origin = np.array([0,1,2,2,2])
    age,yes,seen = [a[...,origin].copy() for a in (age,yes,seen)]
    seen[...,3:] &= rand(shape+(2,))<.85
    copies = np.zeros_like(seen)
    copies[...,3:] = scenario!="hidden_copies"
    reports = Reports(age,yes,seen,copies)
    drive = rng.gamma(2.3,13,size=(n,k)).clip(2,130)
    actual_wait = rng.lognormal(np.log(29),.78,(n,k)).clip(1,180)
    wait = actual_wait.copy()
    if scenario=="wait_noise":
        wait = (actual_wait*rng.lognormal(0,1,(n,k))).clip(1,180)
    family = (rand((n,2))<family_prob).astype(int)
    known = np.where(rand((n,2))<[.40,.25],family,-1)
    answers = np.where(rand((n,2))<responds,family,-1)
    if scenario=="unreliable_answers":
        # Deliberate violation: often unable to answer, some wrong answers.
        answers = np.where(rand((n,2))<[.35,.70],
                           family^(rand((n,2))<[.22,.12]),-1)
    return World(reports,drive,wait,known,truth,actual_wait,family,answers,rand(n))
