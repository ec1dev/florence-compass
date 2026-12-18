"""One command for the reproducible checks. It never opens an existing family DB."""
from pathlib import Path
import json,sys,subprocess,os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from server import app

def read(name):
    return json.loads((ROOT/'checks'/'round2'/name).read_text())

def run(script,*args):
    print("  "+script,flush=True)
    result=subprocess.run([sys.executable,'checks/'+script,*args],cwd=ROOT,check=True,
                          stdout=subprocess.PIPE,text=True)
    return json.loads(result.stdout)

def verify():
    if not __debug__ or os.environ.get('PYTHONOPTIMIZE'):
        raise SystemExit("Run with Python assertions enabled.")
    print("Contracts, numerical kernel and syntax")
    assert app.openapi()==json.loads((ROOT/'docs'/'openapi.json').read_text())
    for file in ['study.py','worlds.py','engine.py']:
        assert (ROOT/file).read_bytes()==(ROOT/'lab'/'original'/file).read_bytes()
    subprocess.run([sys.executable,'-m','unittest','-q'],cwd=ROOT/'lab'/'original',check=True)
    for script in (ROOT/'assets').glob('*.js'):
        subprocess.run(['node','--check',str(script)],check=True)
    print("Seeded and hand-authored interpretation tests")
    for script,key in [('language.py','language-current.json'),('holdout.py','regression40.json'),
                       ('round2/utterances.py','phrasing-after.json'),('round2/probes.py','probes-retest.json'),
                       ('round2/release.py','release-retest.json'),
                       ('round2/utterances.py','generated-current.json'),('round2/scope.py','scope-retest.json')]:
        expected=read(key)
        args=[]
        if script.endswith('utterances.py'):
            args=['--seed',expected['seed']] if 'seed' in expected else ['--hand']
        elif 'seed' in expected:args=[expected['seed']]
        assert run(script,*args)==expected, key
    print("Evidence, transport, session and state checks")
    assert run('invariants.py')==read('invariants.json')
    assert run('round2/saved.py')==read('saved-after.json')
    assert run('round2/family.py')==read('family.json')
    assert run('round2/invalid.py')==read('invalid-after.json')
    assert run('plan_memory.py')['survives_restart']
    assert run('optional_model.py')['negation_counterexample']
    stats=run('system.py')
    assert stats['log_equals_revisions'] and stats['kill_restart_replay']
    seq=read('sequences.json')
    assert run('round2/sequences.py',seq['seed'])==seq
    assert run('round2/lab.py')==read('lab.json')
    ui=run('round2/ui.py')
    assert ui==read('ui.json')
    print(f"Passed. {seq['steps']} scripted operations. {ui['screen_states']} JS views checked.")
    print("Includes expected clarifications and misses in the language fixtures.")
    print("Browser layout and assistive technology are separate checks.")
if __name__=='__main__':
    verify()
