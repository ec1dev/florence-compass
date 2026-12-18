"""Generate a dated snapshot once. Only observable facts go to the API."""
from datetime import date,timedelta
from pathlib import Path
import json, secrets
import numpy as np
from interpret import SPECIAL
from worlds import draw

def make_catalog(seed):
    rng=np.random.default_rng(seed)
    first="Willow Moss Poppy Birch Maple Sage Briar Cedar Wren Cloud Lily Amber Laurel Iris Elm River Clover Coral Grove Hazel Pine Meadow Brook Spruce".split()
    second="Hill Harbor Hollow Vale Glen Orchard Field Ridge Landing Point Park Bay Falls Bend".split()
    pool=rng.permutation([a+' '+b for a in first for b in second])
    asof=date(2026,12,17)
    sites=[]
    world=draw(seed ^ 0x4b3,3,k=36)
    r=world.reports
    for i,spec in enumerate(SPECIAL):
        for j in range(36):
            ix=len(sites)
            site=dict(id=f"s{ix:03}",name=str(pool[ix])+" Pediatrics",specialty=spec,
                      min_age=int(rng.choice([0,2,4,6,10])),max_age=18,
                      minutes=round(world.drive[i,j]),days=round(world.wait[i,j]),evidence=[])
            for fact,src in np.argwhere(r.seen[i,j,:,:3]).tolist():
                age=int(r.age[i,j,fact,src])
                site["evidence"].append(dict(root=f"{ix}-{fact}-{src}",fact=fact,source=src,
                    observed=(asof-timedelta(days=age)).isoformat(),yes=bool(r.yes[i,j,fact,src])))
            sites.append(site)
    return {"seed":str(seed),"as_of":asof.isoformat(),"sites":sites}
if __name__=="__main__":
    import sys
    seed=int(sys.argv[1]) if len(sys.argv)>1 else secrets.randbits(128)
    print(json.dumps(make_catalog(seed),indent=2))
