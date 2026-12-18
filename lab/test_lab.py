import unittest, tempfile, sqlite3, concurrent.futures
from itertools import product
from pathlib import Path
import numpy as np
import engine as e
from worlds import draw
from study import run_batch
from store import connect, ingest, remember, search, DAY

class Model(unittest.TestCase):
    def setUp(self):
        self.w=draw(4,120)
        self.r=self.w.reports
        self.p=e.estimate(self.r)
        self.s=e.conditional_scores(e.joint(self.p),e.benefit(self.w.drive,self.w.wait))
    def test_enumerate_state_paths(self):
        # Compare a scalar sum over all 16 latent paths against the vector filter.
        for fact in range(3):
            times=[102,15,3,0]
            src=[2,0,1]
            y=[True,False,True]
            num=den=0
            pi=e.BASE[fact]
            for path in product([0,1],repeat=4):
                weight=pi if path[0] else 1-pi
                for j,source in enumerate(src):
                    py=e.SE[source] if path[j] else 1-e.SP[source]
                    weight*=py if y[j] else 1-py
                    prob=pi+(path[j]-pi)*2**(-(times[j]-times[j+1])/e.HALF[fact])
                    weight*=prob if path[j+1] else 1-prob
                den+=weight
                num+=weight*path[-1]
            key=(0,0,fact,src)
            self.r.age[key]=times[:-1]
            self.r.seen[key]=True
            self.r.yes[key]=y
            self.assertAlmostEqual(e.estimate(self.r)[0,0,fact],num/den,places=12)
    def test_copy_invariance(self):
        self.r.seen[...,3:]=False
        np.testing.assert_array_equal(self.p,e.estimate(self.r))
    def test_no_observations(self):
        self.r.seen[:]=False
        np.testing.assert_allclose(e.estimate(self.r),np.broadcast_to(e.BASE,self.p.shape))
        self.assertFalse(self.r.gate().any())
    def test_old(self):
        self.r.age[:]+=50000
        np.testing.assert_allclose(e.estimate(self.r),np.broadcast_to(e.BASE,self.p.shape))
    def test_invalid_date(self):
        for v in [-1,np.nan,np.inf]:
            self.r.age[0,0,0,0]=v
            with self.assertRaises(ValueError): e.estimate(self.r)
    def test_recent_veto(self):
        self.r.seen[:]=self.r.yes[:]=True
        self.r.yes[0,0,0,0]=False
        self.r.age[0,0,0,0]=30
        self.assertEqual(self.r.gate()[0,0].tolist(),[False,True])
        self.r.age[0,0,0,0]=31
        self.assertTrue(self.r.gate()[0,0].all())
    def test_enumerate_question(self):
        # Independent brute force averaging over possible family worlds.
        k=np.array([[-1,-1]])
        for mat,gate in zip(self.s[:35],self.r.gate()[:35]):
            def best(plan=None,pref=None):
                pp=[.40,.60] if plan is None else [int(plan==i) for i in (0,1)]
                pr=[.5,.5] if pref is None else [int(pref==i) for i in (0,1)]
                v=[0.]
                for i in range(len(gate)):
                    if any(pp[x] and not gate[i,x] for x in (0,1)): continue
                    v.append(sum(pp[x]*pr[y]*mat[x,y,i] for x,y in product((0,1),repeat=2)))
                return max(v)
            base=best()
            manual=[.8*(.4*best(0)+.6*best(1)-base),
                    .95*(.5*best(pref=0)+.5*best(pref=1)-base)]
            a,q,gain,b=e.decide(mat[None],k,gate[None])
            self.assertAlmostEqual(b[0],base)
            np.testing.assert_allclose(gain[0],manual,atol=1e-12)
    def test_no_repeat(self):
        a,q,g,b=e.decide(self.s,self.w.family)
        self.assertTrue((q==-1).all() and (g==0).all())
        self.assertTrue((e.two_step(self.s,self.w.family)==-1).all())
    def test_skip_response(self):
        a,q,g,b=e.decide(self.s,self.w.known,reply=np.array([0,0]))
        self.assertTrue((q==-1).all())
    def test_no_action(self):
        for s,gate in [(-np.ones_like(self.s),None),(self.s,np.zeros_like(self.r.gate()))]:
            a,q,g,b=e.decide(s,self.w.known,gate)
            self.assertTrue((a==0).all() and (q==-1).all())
    def test_complementarity(self):
        # Only knowing both bits lets us profit. One-step is not globally optimal.
        x=np.array([[[[80.],[-150.]],[[-150.],[-150.]]]])
        k=np.array([[-1,-1]])
        self.assertEqual(e.decide(x,k)[1][0],-1)
        self.assertIn(e.two_step(x,k)[0],(0,1))
    def test_matched_calibration_in_mean(self):
        w=draw(984,2000,"matched")
        p=e.joint(e.estimate(w.reports))
        y=w.truth[...,:2]&w.truth[...,2:]
        self.assertLess(abs((p-y).mean()),.013)
    def test_replay_and_same_lead_utility(self):
        x=run_batch(686,256,"reference")
        y=run_batch(686,256,"reference")
        for key in x:
            for k in x[key]: np.testing.assert_array_equal(x[key][k],y[key][k])
        np.testing.assert_array_equal(x["ask","plan"]["utility"],x["ask","switch"]["utility"])

class Store(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"lab.db"
        self.db=connect(self.path)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO site VALUES(1,24,23)")
        self.rows=[("office-plan",1,0,0,10,20,1),("office-open",1,2,0,10,20,1)]
        ingest(self.db,self.rows)
    def test_restart_plan_isolation_and_correction(self):
        remember(self.db,"f",0,"e1",0,0)
        with sqlite3.connect(self.path) as other:
            self.assertEqual(search(other,"f",23)["lead"],1)
            self.assertIsNone(search(other,"g",23)["lead"])
        other.close()
        remember(self.db,"f",1,"e2",0,1)
        self.assertIsNone(search(self.db,"f",23)["lead"])
        self.assertEqual(search(self.db,"f",23)["revision"],2)
    def test_delivery_retry_conflict_and_rollback(self):
        ingest(self.db,self.rows)
        with self.assertRaises(ValueError):
            ingest(self.db,[("extra",1,1,0,10,20,1),("office-plan",1,0,0,10,20,0)])
        self.assertEqual(self.db.execute("SELECT count(*) FROM report").fetchone()[0],2)
        self.assertEqual(remember(self.db,"f",0,"e1",0,1),1)
        self.assertEqual(remember(self.db,"f",0,"e1",0,1),1)
        with self.assertRaises(ValueError): remember(self.db,"f",0,"e1",0,0)
    def test_unsure_no_repeat(self):
        self.assertEqual(search(self.db,"f",23)["question"],0)
        remember(self.db,"f",0,"unsure",0,-1)
        self.assertIsNone(search(self.db,"f",23)["question"])
    def test_cutoff_and_distance(self):
        remember(self.db,"f",0,"e",0,0)
        self.assertIsNone(search(self.db,"f",19)["lead"])
        self.assertIsNone(search(self.db,"f",22,23)["lead"])
        self.assertEqual(search(self.db,"f",22,24)["lead"],1)
    def test_contradictory_same_time(self):
        remember(self.db,"f",0,"e",0,0)
        ingest(self.db,[("opposite",1,0,0,10,21,0),("insurer",1,0,1,11,21,1)])
        self.assertIsNone(search(self.db,"f",22)["lead"])
    def test_concurrent_writers(self):
        def writer(j):
            db=connect(self.path)
            try: return remember(db,"f",0,"event"+str(j),0,j)
            except ValueError: return 0
            finally: db.close()
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(writer,[0,1])),[0,1])

if __name__=="__main__": unittest.main()
