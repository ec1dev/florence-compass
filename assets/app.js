"use strict";
const $=id=>document.getElementById(id);
const area=$("content"), modal=$("drawer"), notice=$("notice"), updates=$("updates");
let state, scope, pending, busy=false, drawerRequest=0;
const fallback=new Map();

// Keep transport receipts and drafts separate from durable family facts.
function local(key, value) {
  const name="compass.v2."+key;
  if (value===undefined) {
    try { return sessionStorage.getItem(name) ?? fallback.get(name); }
    catch { return fallback.get(name); }
  }
  if (value===null) fallback.delete(name);
  else fallback.set(name,value);
  try {
    if (value===null) sessionStorage.removeItem(name);
    else sessionStorage.setItem(name,value);
  } catch { /* memory-only fallback */ }
}
function remember(item) {
  pending=item;
  local("pending",item?JSON.stringify(item):null);
}
function draftKey() { return "draft."+scope; }
function render(focus=true, savedSite="") {
  $("saved").textContent=state.saved.length?"Saved · "+state.saved.length:"Saved";
  area.innerHTML=screens.page(state,local(draftKey())??"");
  if(focus) {
    const selected=savedSite && [...area.querySelectorAll(".save-office")].find(x=>x.dataset.value===savedSite);
    (selected||area.querySelector("h1"))?.focus();
    if (!selected && typeof window !== "undefined") window.scrollTo(0, 0);
  }
}
async function request(path,body) {
  const control=new AbortController(), timer=setTimeout(()=>control.abort(),10000);
  try {
    const headers={};
    if(path!=="/api/state" && scope)headers["X-Compass-Scope"]=scope;
    if(body)headers["Content-Type"]="application/json";
    const response=await fetch(path,{headers,signal:control.signal,
      method:body?"POST":"GET",body:body?JSON.stringify(body):undefined});
    if(!response.ok)throw Object.assign(new Error("Request failed"),{status:response.status});
    const data=await response.json();
    if(path==="/api/state") {
      const next=response.headers.get("X-Compass-Scope");
      if(!next)throw new Error("Missing session tag");
      scope=next;
    }
    return data;
  } finally { clearTimeout(timer); }
}
function alertUser(message,actions) {
  notice.innerHTML=message+'<div class="row">'+actions.map(([a,t,v])=>screens.button(a,t,v)).join("")+"</div>";
  notice.querySelector("button")?.focus();
}
function pendingNotice(){
  alertUser("I couldn’t confirm the change. Retry it once, or check what’s saved.",
    [["retry","Retry"],["reload","Check saved state"]]);
}
function activity(on) {
  busy=on;
  area.setAttribute("aria-busy",String(on));
  for(const item of area.querySelectorAll("button,textarea"))item.disabled=on;
  if(on) {
    notice.textContent="";
    updates.textContent="";
    drawerRequest++;
    if(modal.open)modal.close();
  }
}
async function refresh(initial=false) {
  if(busy)return;
  activity(true);
  try {
    state=await request("/api/state");
    const old=pending;
    const otherSession=!!(old && scope!==old.scope);
    if(!initial || otherSession)remember(null);
    render(!initial);
    if(otherSession)updates.textContent="Your session changed. I didn’t repeat the previous request.";
    else if(pending)pendingNotice();
    else if(old)updates.textContent="Showing the latest saved state. I didn’t repeat the request.";
    else if(local(draftKey()) && state.search && state.stage!=="revise") {
      updates.innerHTML="Your draft is still here. "+screens.button("restore","Review draft");
    }
  } catch {
    alertUser("I couldn’t open the latest search. Check your connection.",[["refresh","Try again"]]);
  } finally { activity(false); }
}
async function submit(body) {
  if(busy||!state)return;
  if(pending && pending.body.key!==body.key){ pendingNotice(); return; }
  activity(true);
  remember({scope,body});
  try {
    state=await request(body.text!==undefined?"/api/search":"/api/action",body);
    remember(null);
    if(body.text!==undefined)local(draftKey(),null);
    const bookmark=["save","unsave"].includes(body.action);
    render(true,bookmark?body.value:"");
    if(state.replayed)updates.textContent="That change was already received. Here’s the latest saved version.";
    else if(bookmark)updates.textContent=body.action==="save"?"Office saved.":"Office removed from saved.";
    else if(body.action==="forget")updates.textContent="Saved plan cleared.";
  } catch(e) {
    if(e.status>=400 && e.status<500 && e.status!==429){
      remember(null);
      const problem=({401:"This session ended. Reopen the search.",
        409:"This search changed in another tab. I didn’t apply your change.",
        422:"I couldn’t use that input. Check the text or reopen the search."})[e.status];
      alertUser(problem||"This request couldn’t be applied.",[["reload","Reload latest"]]);
    } else pendingNotice();
  } finally { activity(false); }
}
function key(){
  if(crypto.randomUUID)return crypto.randomUUID();
  const bytes=crypto.getRandomValues(new Uint8Array(16));
  bytes[6]=bytes[6]&15|64;
  bytes[8]=bytes[8]&63|128;
  return Array.from(bytes,(v,i)=>([4,6,8,10].includes(i)?"-":"")+v.toString(16).padStart(2,"0")).join("");
}
function send(fields){
  if(!state||busy)return;
  if(pending){ pendingNotice(); return; }
  return submit({key:key(),revision:state.revision,...fields});
}
function drawer(title,content){
  $("drawer-title").textContent=title;
  $("detail").innerHTML=content;
  if(!modal.open)modal.showModal();
  $("drawer-title").focus();
}
async function openDrawer(action,value){
  const id=++drawerRequest;
  if(action==="library"){
    drawer("Saved offices",screens.library(state));
    return;
  }
  const back=screens.button("library","← Back to saved","","link");
  const office=action==="open";
  drawer(office?"Saved office":"Changes",back+"<p>Loading…</p>");
  try {
    const data=await request(office?"/api/saved/"+encodeURIComponent(value):"/api/history");
    if(!modal.open||id!==drawerRequest)return;
    drawer(office?data.name:"Changes",back+(office?screens.card(data,state,0,true):screens.history(data)));
  } catch {
    if(modal.open && id===drawerRequest)drawer("Couldn’t load this",back+"<p>Close and refresh to see the latest version.</p>");
  }
}
$("close").onclick=()=>{ drawerRequest++;modal.close(); };
document.addEventListener("input",e=>{
  if(scope && e.target.id==="words")local(draftKey(),e.target.value);
});
document.addEventListener("submit",e=>{
  e.preventDefault();
  const words=$("words"),text=words.value.trim();
  if(!text || !/[\p{L}\p{N}]/u.test(text)){
    notice.textContent="Describe the care you’re looking for.";
    words.focus();
    return;
  }
  local(draftKey(),text);
  return send({text});
});
async function copyQuestions(target) {
  // The script stays on this device. Never send it or include the child's name.
  const area = target.closest(".call");
  const message = area.querySelector('[role="status"]');
  const text = area.querySelector(".script").textContent;
  try {
    await navigator.clipboard.writeText(text);
    message.textContent = "Copied to clipboard.";
  } catch {
    message.textContent = "Select the questions above to copy them.";
  }
}

document.addEventListener("click",e=>{
  const target=e.target.closest("[data-action]");
  if(!target||busy)return;
  const {action,value=""}=target.dataset;
  if(action==="copy")return copyQuestions(target);
  if(action==="reload")return refresh();
  if(action==="refresh")return refresh(true);
  if(!state)return;
  if(action==="retry" && pending?.scope===scope)return submit(pending.body);
  if(pending){pendingNotice();return;}
  if(["library","open","history"].includes(action))return openDrawer(action,value);
  if(action==="edit"||action==="restore"){
    const text=action==="restore"?local(draftKey()):state.search?.query;
    area.innerHTML=screens.edit(text||"");
    $("words").focus();
    return;
  }
  if(action==="cancel"){local(draftKey(),null);updates.textContent="";render();return;}
  if(action==="home" && !state.search){render();return;}
  if(action==="example"){
    const draft=local(draftKey());
    if(draft && draft.trim() && draft.trim()!==value){
      // Opening an example should never replace an unsent request.
      alertUser("You have a draft. Keep it, or replace it with this example.",
        [["keep","Keep draft"],["replace","Use example",value]]);
      return;
    }
    return send({text:value});
  }
  if(action==="keep"){notice.textContent="";$("words")?.focus();return;}
  if(action==="replace")return send({text:value});
  if(action!=="retry")return send({action,value});
});
try {
  const item=JSON.parse(local("pending")||"null");
  if(item?.scope && item?.body?.key)pending=item;
} catch { remember(null); }
refresh(true);
