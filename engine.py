"""Vectorized Compass research kernel. No simulator, hidden labels or RNG here."""
from dataclasses import dataclass
import numpy as np

# Each row is one (search, site, fact); columns are feeds.
# Facts: exact plan A at this site, exact plan B at this site, new intake.
# Feeds: office, insurer, directory, directory mirrors 1 and 2.
BASE = np.array([.55, .55, .55])
HALF = np.array([180., 180., 45.])  # days
SE = np.array([.96, .92, .86, .86, .86])
SP = np.array([.96, .90, .78, .78, .78])
FAMILY = np.array([.60, .50])  # probabilities of plan B and prioritizing wait
RESPONSE = np.array([.80, .95])  # probability of an answer instead of "unsure"

@dataclass(frozen=True)
class Reports:
    age: np.ndarray      # days since original observation, never since republication
    yes: np.ndarray      # binary observation
    seen: np.ndarray     # present
    copied: np.ndarray   # known republication of an included original

    def validate(self):
        arrays = [self.yes, self.seen, self.copied]
        if self.age.ndim != 4 or self.age.shape[-2:] != (3, 5):
            raise ValueError("Expected [search, site, fact, feed]")
        if any(a.dtype != bool or a.shape != self.age.shape for a in arrays):
            raise ValueError("Invalid evidence masks")
        if not np.isfinite(self.age).all() or np.any(self.age < 0):
            raise ValueError("Invalid observation date")

    def gate(self):
        """Conservative eligibility for a *lead*, independent of model score."""
        use = self.seen & ~self.copied
        veto = (self.age <= np.array([30,30,7])[:,None]) & (
            np.arange(5) < np.array([2,2,1])[:,None])
        ok = (use & self.yes).any(-1) & ~(use & ~self.yes & veto).any(-1)
        return ok[..., :2] & ok[..., 2:]

def estimate(reports, method="filter", base=BASE, half=HALF):
    """Probability of each fact today. Origins must be resolved before calling."""
    reports.validate()
    age, y = reports.age, reports.yes
    use = reports.seen if method == "all_copies" else reports.seen & ~reports.copied
    a = np.where(y, SE, 1-SE)
    b = np.where(y, 1-SP, SP)
    pi = base[:,None]
    retain = np.exp2(-age/half[:,None])
    if method in {"odds", "discount"}:
        # Original proposed heuristic. All reports point directly at today's state.
        w = retain if method == "discount" else 1
        z = np.log(base/(1-base)) + (use*w*np.log(a/b)).sum(-1)
        return 1/(1+np.exp(-z))
    if method in {"fresh", "best"}:
        # Best single uses expected variance reduction *before* seeing the label.
        py = pi*SE+(1-pi)*(1-SP)
        quality = (retain*(SE+SP-1))**2/(py*(1-py))
        key = -age if method == "fresh" else quality
        pick = np.where(use, key, -np.inf).argmax(-1, keepdims=True)
        post = pi + retain*(pi*a/(pi*a+(1-pi)*b) - pi)
        return np.where(use.any(-1), np.take_along_axis(post,pick,-1)[...,0], base)
    if method not in {"filter","all_copies"}:
        raise ValueError(method)
    # Sort oldest to newest. Ignore missing feeds by leaving the state and
    # previous update time unchanged. Propagate once more to the present.
    order = np.argsort(-age,axis=-1,kind="stable")
    ts, lr = [np.take_along_axis(v,order,-1)
              for v in (age,np.where(use,a/b,0))]
    prev = ts[...,0]
    p = np.broadcast_to(base, prev.shape)
    for j in range(ts.shape[-1]):
        r = lr[...,j]
        prior = base + (p-base)*np.exp2(-(prev-ts[...,j])/half)
        p = np.where(r>0, prior*r/(prior*r+1-prior), p)
        prev = np.where(r>0,ts[...,j],prev)
    return base + (p-base)*np.exp2(-prev/half)

def joint(p):
    """Assumes plan and intake independent conditional on reports."""
    return p[...,:2]*p[...,2:]

def benefit(drive,wait):
    """Points for successful contact. Priority 0 = drive, 1 = wait."""
    weights = np.array([.20,.80])
    return 100 - 60*((1-weights)*np.minimum(drive[...,None]/75,1)
                     + weights*np.minimum(wait[...,None]/90,1))

def conditional_scores(prob, value, penalty=60):
    """[world, plan, preference, site], before applying evidence rules."""
    return (prob[...,None]*(value[:,:,None,:]+penalty)-penalty).transpose(0,2,3,1)

def belief(known):
    """[-1 unknown, 0, 1] for plan and priority. Independent model priors."""
    if known.ndim != 2 or known.shape[1] != 2 or not np.isin(known,[-1,0,1]).all():
        raise ValueError("Invalid family evidence")
    return np.where(known<0,FAMILY,known).astype(float)

def marginal(x,p):
    # Collapse the first uncertain dimension.
    w = p.reshape((len(p),)+(1,)*(x.ndim-2))
    return (1-w)*x[:,0]+w*x[:,1]

def decide(scores,known,gate=None,cost=3,reply=RESPONSE):
    """Compute best action and gross one-step EVSI, including no-answer.

    Index 0 is 'no lead'. With the strict gate an unknown plan requires
    support for BOTH plans. Thus information can also unlock actions.
    """
    b = belief(known)
    if gate is None:
        gate = np.ones((len(scores),scores.shape[-1],2),bool)
    allowed = gate.transpose(0,2,1)
    allowed_now = np.where(known[:,0,None]<0, allowed.all(1),
                           allowed[np.arange(len(b)),known[:,0].clip(0)])
    by_plan = marginal(scores.swapaxes(1,2),b[:,1])
    by_pref = marginal(scores,b[:,0])
    now = marginal(by_plan,b[:,0])
    now = np.where(allowed_now,now,-np.inf)
    now = np.column_stack((np.zeros(len(b)),now))
    action = now.argmax(1)
    baseline = now.max(1)
    after_plan = np.maximum(0,np.where(allowed,by_plan,-np.inf).max(-1))
    after_pref = np.maximum(0,np.where(allowed_now[:,None],by_pref,-np.inf).max(-1))
    after = np.column_stack([marginal(after_plan,b[:,0]),marginal(after_pref,b[:,1])])
    gains = (after-baseline[:,None])*reply
    gains = np.where(known<0,gains,0)
    if np.any(gains < -1e-8):
        raise ArithmeticError("Expected value of information cannot be negative")
    net = np.where(known<0,gains-cost,-np.inf)
    question = np.where(net.max(1)>1e-10,net.argmax(1),-1)
    return action, question, gains, baseline

def two_step(scores,known,gate=None,cost=3,reply=RESPONSE):
    """Exact first choice with two binary questions, no repeats, honest answers
    or an independent refusal. Next step uses decide with asked field masked.
    """
    _,_,gain,base = decide(scores,known,gate,cost,reply)
    b = belief(known)
    net = gain-cost
    for q in range(2):
        other = 1-q
        future = (1-reply[q])*np.maximum(0,gain[:,other]-cost)
        for v in range(2):
            k = known.copy()
            k[:,q]=v
            _,_,g,_ = decide(scores,k,gate,cost,reply)
            future += reply[q]*(b[:,q] if v else 1-b[:,q])*np.maximum(0,g[:,other]-cost)
        net[:,q] += np.where(known[:,other]<0,future,0)
    net = np.where(known<0,net,-np.inf)
    return np.where(net.max(1)>1e-10,net.argmax(1),-1)
