// Execute both production JS files against real HTTP. Only DOM surfaces and tab
// storage are simulated. Run via "python checks/round2/ui.py".
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import {webcrypto} from "node:crypto";
import assert from "node:assert/strict";
import {spawnSync} from "node:child_process";
if(!process.argv[2]){
  const call=spawnSync(process.env.PYTHON || 'python3',['checks/round2/ui.py'],{stdio:'inherit'});
  process.exit(call.status??1);
}
const url=process.argv[2];
const js=["screen.js","app.js"].map(s=>readFileSync(new URL("../assets/"+s,import.meta.url),"utf8")).join("\n");
const views=[], requests=[];
let cookie="", failure=null;
const session=new Map();
const tabStorage={
  getItem:k=>session.get(k), setItem:(k,v)=>session.set(k,v), removeItem:k=>session.delete(k)
};
async function deliver(path,options={}){
  const replay=failure;
  failure=null;
  if(options.body)requests.push(JSON.parse(options.body));
  if(replay==="offline")throw Error("no connection");
  const response=await fetch(url+path,{...options,headers:{...options.headers,...(cookie?{Cookie:cookie}:{})}});
  if(response.headers.has("set-cookie"))cookie=response.headers.get("set-cookie").split(";")[0];
  if(replay==="lost"){
    assert.equal(response.status,200);
    await response.text(); // Server completed the write. Drop it at the client boundary.
    throw Error("lost answer");
  }
  return response;
}
async function boot(storage=tabStorage){
  const nodes={},hooks={};
  class Surface{
    constructor(id){this.id=id;this.html="";this.value="";this.open=false;}
    set textContent(t){this.html=t}
    get textContent(){return this.html}
    set innerHTML(t){this.html=t}
    get innerHTML(){return this.html}
    focus(){nodes.focused=this.id}
    setAttribute(){}
    querySelector(sel){return get(sel)}
    querySelectorAll(){return []}
    showModal(){this.open=true}
    close(){this.open=false}
  }
  const get=id=>nodes[id]??=new Surface(id);
  const ctx={crypto:webcrypto,document:{getElementById:get,addEventListener:(k,f)=>hooks[k]=f},
    fetch:deliver,sessionStorage:storage,setTimeout,clearTimeout,AbortController,console};
  const code=js.replace(/refresh\(true\);\s*$/, "globalThis.ready=refresh(true);");
  runInNewContext(code+'\n;globalThis.probe=()=>({state,scope,pending});',ctx);
  await ctx.ready;
  const click=(action,value="")=>hooks.click({target:{closest:()=>({dataset:{action,value}})}});
  const search=value=>{
    get("words").value=value;
    hooks.input({target:get("words")});
    return hooks.submit({preventDefault(){}});
  };
  const capture=(name,target="content")=>views.push({name,html:get(target).innerHTML});
  return {get,click,search,capture,probe:ctx.probe};
}
let ui=await boot();
ui.capture("home");
assert.match(ui.get("content").innerHTML,/What kind of care/);
assert.ok(ui.probe().scope);
await ui.search("neurlogist nearby pls");
ui.capture("plan");
assert.equal(ui.probe().state.stage,"plan");
await ui.click("plan","ppo");
ui.capture("first");
assert.match(ui.get("content").innerHTML,/Coral Point/);
assert.match(ui.get("content").innerHTML,/Poppy Falls/);
assert.match(ui.get("content").innerHTML,/What to ask/);
const id=ui.probe().state.results[0].id;
failure="lost";
const before=requests.length;
await Promise.all([ui.click("save",id),ui.click("save",id)]);
assert.equal(requests.length,before+1);
assert.match(ui.get("notice").innerHTML,/Retry/);
const receipt=ui.probe().pending.body.key;
ui=await boot();
assert.equal(ui.probe().state.saved.length,1);
assert.equal(requests.length,before+1); // No automatic write on reload.
await ui.click("retry");
assert.equal(requests.at(-1).key,receipt);
assert.equal(ui.probe().state.revision,3);
assert.equal(ui.probe().state.replayed,true);
assert.equal(ui.probe().pending,null);
await ui.click("more");
ui.capture("backups");
assert.equal(ui.probe().state.results.length,3);
await ui.click("plan","hmo");
await ui.click("library");
ui.capture("saved","detail");
await ui.click("open",id);
ui.capture("saved-card","detail");
assert.match(ui.get("detail").innerHTML,/doesn’t pass/);
await ui.click("history");
ui.capture("history","detail");
assert.match(ui.get("detail").innerHTML,/Juniper HMO/);
await ui.search("i used to have HMO, neuro nearby");
ui.capture("paused");
assert.ok(ui.probe().state.plan_paused);
await ui.click("plan","unsure");
assert.equal(ui.probe().state.search.skipped,true);
assert.match(ui.get("content").innerHTML,/Exact plan unknown/);
await ui.click("forget");
await ui.search("A heart doctor who can see Sam soon");
assert.equal(ui.probe().state.stage,"results");
await ui.click("more");
assert.equal(ui.probe().state.stage,"plan");
await ui.click("plan","unsure");
ui.capture("shared");
await ui.search("neuro and cardio");
ui.capture("choice");
assert.equal(ui.probe().state.stage,"specialty");
await ui.click("specialty","neuro");
await ui.search("neuro under 2 minutes");
ui.capture("empty");
assert.equal(ui.probe().state.stage,"empty");
await ui.search("neuro must have an interpreter");
ui.capture("revise");
assert.equal(ui.probe().state.stage,"revise");
await ui.search("nearby neuro, I’m exhausted");
assert.equal(ui.probe().state.stage,"revise");
ui.capture("review");
assert.match(ui.get("content").innerHTML,/Use only these details/);
await ui.click("use_known");
assert.equal(ui.probe().state.stage,"plan");
assert.match(ui.get("content").innerHTML,/Left out with your approval/);
await ui.click("plan","ppo");
assert.equal(ui.probe().state.stage,"results");
assert.match(ui.get("content").innerHTML,/exhausted/);
await ui.search('<b id="oops">x</b> allergy');
await ui.click("home");
ui.capture("escaped");
assert.ok(!ui.get("content").innerHTML.includes('<b id="oops">'));
assert.ok(ui.get("content").innerHTML.includes("&lt;b"));
const stale=await boot(new MapStorage());
await ui.search("cardio");
await stale.search("my allergy draft");
assert.match(stale.get("notice").innerHTML,/another tab/);
await stale.click("reload");
assert.match(stale.get("updates").innerHTML,/Review draft/);
await stale.click("restore");
assert.match(stale.get("content").innerHTML,/my allergy draft/);
failure="offline";
const latest=ui.probe().state.revision;
await ui.search("allergist");
assert.ok(ui.probe().pending);
await ui.click("reload");
assert.equal(ui.probe().state.revision,latest);
assert.equal(ui.probe().pending,null);
failure="offline";
await ui.search("allergy for Sam");
const oldScope=ui.probe().scope;
cookie="";
const newTab=await boot();
assert.notEqual(oldScope,newTab.probe().scope);
assert.equal(newTab.probe().pending,null);
assert.equal(newTab.probe().state.revision,0);
assert.ok(!newTab.get("content").innerHTML.includes("allergy for Sam"));
// Same numeric revision, different owner. The stale tag must block the write.
const res=await deliver("/api/search",{method:"POST",
  headers:{"Content-Type":"application/json","X-Compass-Scope":oldScope},
  body:JSON.stringify({key:webcrypto.randomUUID(),text:"neuro",revision:0})});
assert.equal(res.status,409);
assert.equal((await (await deliver("/api/state")).json()).revision,0);
const noStore=await boot(new Proxy({},{get(){throw Error("disabled")}}));
await noStore.search("allergist");
assert.equal(noStore.probe().state.revision,1);
const report={views,duplicate_tap:true,reply_lost_after_commit:true,read_back:true,stale_edit:true,
  owner_change:true,no_storage:true,checked_history:true,plan_switch:true,escaped:true};
console.log(JSON.stringify(report));
function MapStorage(){
  const items=new Map();
  this.getItem=k=>items.get(k);
  this.setItem=(k,v)=>items.set(k,v);
  this.removeItem=k=>items.delete(k);
}
