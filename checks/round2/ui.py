"""Integration checks using a local HTTP subprocess and Node with DOM stand-ins."""
import json, os, re, subprocess, sys, tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'checks'))
from system import service

class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=set()
        self.refs=set()
        self.controls=[]
        self.open=None
        self.h1=0
        self.text=''
    def handle_starttag(self,tag,attrs):
        data=dict(attrs)
        assert tag not in ('script','iframe','style')
        assert not any(k.startswith('on') for k in data)
        if tag=='img':assert 'alt' in data
        if tag=='h1':
            self.h1+=1
            assert data['tabindex']=='-1'
        if 'id' in data:
            assert data['id'] not in self.ids
            self.ids.add(data['id'])
        for key in ['aria-labelledby','aria-describedby','for']:
            if key in data:self.refs.update(data[key].split())
        if tag in ['button','summary']:
            assert self.open is None
            if tag=='button': assert data['type'] in ('button','submit')
            self.open=tag
            self.text=''
    def handle_data(self,t):
        if self.open:self.text+=t
    def handle_endtag(self,tag):
        if tag in ['button','summary']:
            assert self.open==tag and self.text.strip()
            self.controls.append(self.text.strip())
            self.open=None

def run():
    with tempfile.TemporaryDirectory() as d,service(Path(d)/'demo.sqlite') as c:
        out=subprocess.run(['node','checks/client.mjs',str(c.base_url)],check=True,stdout=subprocess.PIPE,cwd=ROOT)
        report=json.loads(out.stdout)
    views=report.pop('views')
    count=0
    for view in views:
        audit=Audit()
        audit.feed(view['html'])
        audit.close()
        assert audit.refs.issubset(audit.ids),view['name']
        if view['name'] not in ['saved','history','saved-card']:assert audit.h1==1,view['name']
        assert audit.open is None
        count+=len(audit.controls)
    if os.environ.get('CAPTURE_HTML'):
        Path(os.environ["CAPTURE_HTML"]).write_text(json.dumps(views,indent=2))
    return dict(http_and_client=report,screen_states=len(views),named_buttons_and_summaries=count,
                browser_rendered=False,screen_reader_checked=False)
if __name__=='__main__':print(json.dumps(run(),indent=2))
