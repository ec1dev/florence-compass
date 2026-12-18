"use strict";
const $=s=>document.getElementById(s);
const pct=x=>(x*100).toFixed(1)+"%";
const rate=x=>(x*100).toFixed(1);
const signed=x=>(x>0?"+":"")+rate(x);
const bar=(caption,value,unit=true,primary=false)=>`
  <div class="bars ${primary?'active':''}">
    <div><span>${caption}</span><strong>${unit?pct(value):rate(value)}</strong></div>
    <progress aria-label="${caption}" max="1" value="${value}"></progress>
  </div>`;

function fresh(){
  $("seed").value=crypto.getRandomValues(new Uint32Array(1))[0];
}

function interval(v){
  if(v.better+v.worse===0) return "No paired outcomes differed.";
  return `95% paired interval from ${signed(v.lower)} to ${signed(v.upper)} points.`;
}

function render({rank,ask,paired}){
  const first=paired.filter_vs_fresh;
  const saved=paired.questions_saved;
  const choices=paired.switch_vs_plan;
  const takeaway=choices.better+choices.worse===0?
    "Both rules found an eligible first office on exactly the same searches.":
    `Eligible first choices changed by ${signed(choices.delta)} percentage points. ${interval(choices)}`;
  return `<section class="card">
    <h2>Eligible first leads</h2>
    <p>Can the first office take the plan and new patients? Here each method must choose one.</p>
    <p class="metric">${signed(first.delta)} <span>percentage points</span></p>
    <p class="small">Time-aware filter vs. newest report</p>
    ${bar("Time-aware filter",rank.filter.hit,true,true)}
    ${bar("Newest single report",rank.fresh.hit)}
    ${bar("Age-weighted log odds",rank.discount.hit)}
    ${bar("Counting copies",rank.all_copies.hit)}
    <p class="reading">The filter gained ${first.better} eligible first choices and lost ${first.worse}. ${interval(first)}</p>
    <details><summary>How well calibrated was it?</summary>
      <p>At the first office the filter predicted ${pct(rank.filter.pred)} eligibility. The simulated rate was ${pct(rank.filter.hit)}. The Brier score across all offices was ${rank.filter.brier.toFixed(3)}. Lower scores mean smaller squared errors.</p>
    </details>
  </section>
  <section class="card">
    <h2>Questions per 100 searches</h2>
    <p>What if we ask about insurance only when the answer changes the first office?</p>
    <p class="metric">${rate(saved.delta)} <span>fewer questions</span></p>
    <p class="small">Compared with asking whenever the plan is missing</p>
    ${bar("Ask when the first choice changes",ask.switch.nq,false,true)}
    ${bar("Ask for every missing plan",ask.plan.nq,false)}
    ${bar("Ask by value of information",ask.evsi.nq,false)}
    ${bar("Never ask",ask.none.nq,false)}
    <p class="reading">${takeaway} This experiment scores the first choice only.</p>
    <details><summary>Compare outcomes and costs</summary>
      ${Object.entries({switch:"Ask if the choice changes",plan:"Ask for a missing plan",evsi:"Value of information",none:"Never ask"}).map(([k,name])=>{
        const v=ask[k];
        return `<div class="detail"><h3>${name}</h3>
          <p>${rate(v.hit)} eligible · ${rate(v.miss)} ineligible · ${rate(Math.max(0,1-v.hit-v.miss))} without a lead</p>
          <p class="small">${v.net.toFixed(2)} net points per search</p></div>`;
      }).join("")}
    </details>
  </section>`;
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
