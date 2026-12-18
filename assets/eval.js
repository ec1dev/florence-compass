"use strict";
const $=s=>document.getElementById(s);
const pct=x=>(x*100).toFixed(1)+"%";
const rate=x=>(x*100).toFixed(1);
const bar=(caption,value)=>`<div class="bars"><strong>${caption}</strong><progress class="bar" aria-label="${caption}" max="1" value="${value}"></progress><span class="value">${pct(value)}</span></div>`;
function fresh(){
  $("seed").value=crypto.getRandomValues(new Uint32Array(1))[0];
}
function contrast(v){
  if(v.better+v.worse===0)return "No difference observed on these draws.";
  return `Difference of ${rate(v.delta)} percentage points. Approximate 95% paired interval from ${rate(v.lower)} to ${rate(v.upper)} points.`;
}
function render({rank,ask,paired}){
  const first=paired.filter_vs_fresh;
  return `<section class="card"><p class="eyebrow">01 · Ranking</p><h2>Eligible first leads</h2>
    <p>Each method knows the plan and priority and must pick one office. A hit means it accepts the plan and new patients.</p>
    ${bar("Newest single report",rank.fresh.hit)}${bar("Age-weighted log odds",rank.discount.hit)}
    ${bar("Time-aware filter",rank.filter.hit)}${bar("Counting copies",rank.all_copies.hit)}
    <div class="note"><h3>Filter versus newest report</h3>
      <p class="metric">${first.delta>0?"+":""}${rate(first.delta)} pp</p>
      <p>The filter gained an eligible first choice in ${first.better} searches and lost one in ${first.worse}. ${contrast(first)}</p></div>
    <p>The filter predicted ${pct(rank.filter.pred)} success. Actual simulated eligibility was ${pct(rank.filter.hit)}. The Brier score across all offices was ${rank.filter.brier.toFixed(3)}. Lower means smaller squared errors.</p></section>
    <section class="card"><p class="eyebrow">02 · Clarification</p><h2>What did another question buy?</h2>
    <p>These policies can decline to suggest a lead. Counts below are per 100 searches.</p>
    ${Object.entries({none:"Ask nothing",plan:"Ask for a missing plan",switch:"Ask if the first choice changes",evsi:"One-step value of information"}).map(([k,name])=>{
      const v=ask[k];
      return `<div class="detail"><h3>${name}</h3>
        <p>${rate(v.nq)} prompts · ${rate(v.hit)} eligible · ${rate(v.miss)} ineligible · ${rate(Math.max(0,1-v.hit-v.miss))} without a lead</p>
        <p class="small">${v.net.toFixed(2)} net points per search</p></div>`;
    }).join("")}
    <div class="note"><h3>Ask only when the first choice changes</h3>
    <p class="metric">${rate(paired.questions_saved.delta)} fewer</p>
    <p>Plan questions saved per 100 searches compared with asking whenever a plan is missing.</p>
    <p>Eligible first choices · ${contrast(paired.switch_vs_plan)}</p></div>
    <p class="small">The parent app also checks whether the backup list would change when you expand it. This experiment measures the first choice only.</p></section>`;
}
$("shuffle").onclick=()=>{fresh();$("run").requestSubmit();};
$("run").onsubmit=async event=>{
  event.preventDefault();
  const body={scenario:$("world").value,n:+$("size").value,seed:+$("seed").value};
  const label=$("world").selectedOptions[0].textContent;
  const items=[...$("run").elements];
  items.forEach(x=>x.disabled=true);
  $("status").textContent="Drawing families and comparing policies…";
  $("out").replaceChildren();
  const control=new AbortController(), timer=setTimeout(()=>control.abort(),20000);
  try{
    const r=await fetch("/api/eval",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify(body),signal:control.signal});
    if(!r.ok)throw Error(String(r.status));
    const data=await r.json();
    $("out").innerHTML=render(data);
    $("status").textContent=label+" · "+data.params.n.toLocaleString()+" searches · seed "+data.params.seed;
  } catch(e) {
    $("status").textContent=e.message==="429"?"A study is already running. Try again shortly.":"The study couldn’t finish. Check the connection and try again.";
  } finally {
    clearTimeout(timer);
    items.forEach(x=>x.disabled=false);
  }
};
fresh();
$("run").requestSubmit();
