"""Malformed requests to the local app must neither commit nor trigger a 500."""
from pathlib import Path
import sys,json,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from system import service, read, op

def probes():
    cmd=op(0,text='neuro')
    encoded=json.dumps(cmd)
    samples=[
      ('parse',b'{'),
      ('unicode',encoded.replace('neuro',chr(92)+'ud800').encode()),
      ('control',json.dumps({**cmd,'text':'\x00'}).encode()),
      ('empty',json.dumps({**cmd,'text':'\u200b'}).encode()),
      ('object',json.dumps({**cmd,'text':{'text':'neuro'}}).encode()),
      ('decimal',json.dumps({**cmd,'revision':0.0}).encode()),
      ('not finite',json.dumps({**cmd,'revision':float('nan')}).encode()),
      ('duplicate',('{"text":"allergy",'+encoded[1:]).encode()),
      ('too long',b' '*8193),
      ('invalid utf8',b'{"text":"\xff"}'),
      ('binary',b'\x00\x00'),
      ('deep',b'['*1100+b']'*1100),
      ('reserved',json.dumps({**cmd,'site':'s021'}).encode()),
    ]
    results={}
    with tempfile.TemporaryDirectory() as d,service(Path(d)/'db.sqlite') as c:
        for name,payload in samples:
            c.cookies.clear()
            read(c)
            try:
                response=c.post('/api/search',content=payload,headers={'Content-Type':'application/json'})
                results[name]=dict(status=response.status_code,revision=read(c)['revision'])
            except Exception as exc:
                results[name]=dict(error=type(exc).__name__)
    failures=[k for k,v in results.items() if v.get('status') not in (400,413,422) or v.get('revision')!=0]
    return dict(requests=len(results),failures=failures,results=results)
if __name__=='__main__':
    response=probes()
    print(json.dumps(response,indent=2))
    if response['failures']:sys.exit(1)
