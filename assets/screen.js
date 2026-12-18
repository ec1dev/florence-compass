"use strict";
// Templates have no access to session storage or transport. Escape user and directory text.
const screens = (() => {
  const specialty = {neuro:"Pediatric neurology", cardio:"Pediatric cardiology", allergy:"Pediatric allergy"};
  const plans = {ppo:"Juniper PPO", hmo:"Juniper HMO", unsure:"I’m not sure", other:"Another plan"};
  const priorities = {drive:"Shorter drive", wait:"Sooner visit"};
  const examples = ["Find a neurologist near us","Allergist within 30 minutes","A heart doctor who can see Sam soon"];
  const escape = value => String(value).replace(/[&<>"']/g, ch =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  const button = (action, text, value="", style="", suffix="") =>
    `<button type="button" data-action="${action}" data-value="${escape(value)}" class="${style}">${escape(text)}${suffix?`<span class="sr"> ${escape(suffix)}</span>`:""}</button>`;
  const grid = (action, labels, current) => `<div class="options">
    ${Object.entries(labels).map(([v,t]) => `<button type="button" data-action="${action}"
      data-value="${v}" ${current===v?'aria-pressed="true"':current?'aria-pressed="false"':""}>${escape(t)}</button>`).join("")}
  </div>`;
  const displayDate = s => new Date(s+"T12:00:00Z").toLocaleDateString("en-US",
    {month:"short",day:"numeric",year:"numeric",timeZone:"UTC"});
  const formatPlan = q => q.plan ? plans[q.plan] : "Exact plan unknown";

  const limits = q => [
    q.minutes && `Up to ${q.minutes} min drive`,
    q.days && `Visit within ${q.days} ${q.days===1?"day":"days"}`,
    priorities[q.priority],
  ].filter(Boolean);

  function chooseSpecialty(q, options) {
    if (!q.branches) {
      return grid("specialty", Object.fromEntries(options.map(k=>[k,specialty[k]])));
    }
    const choices = options.map(k => `
      <button type="button" data-action="specialty" data-value="${k}" class="branch">
        <strong>${escape(specialty[k])}</strong>
        <span>${escape(limits(q.branches[k]).join(" · "))}</span>
      </button>`).join("");
    return `<p>I’ll use only the limits on the option you choose.</p>
      <div class="stack">${choices}</div>`;
  }

  function form(value="") {
    return `<form id="query" class="field">
      <label for="words">Describe the care you need</label>
      <textarea id="words" maxlength="600" rows="3" required aria-describedby="prompt"
        placeholder="A neurologist within 30 minutes who takes our plan…">${escape(value)}</textarea>
      <p id="prompt" class="small">Neurology, allergy or cardiology. Use made-up details.</p>
      <button class="primary" type="submit">Find care <span aria-hidden="true">→</span></button>
    </form>`;
  }
  function planOptions(q) {
    return `<p class="small">I’ll remember your choice on this device. If you’re unsure, I’ll check both Juniper plans.</p>${grid("plan",plans,q.skipped?"unsure":q.plan)}<p class="small">“Another plan” clears a previous choice.</p>`;
  }
  function sourceDetails(office) {
    const trace = office.trace.map(fact => `<section class="detail">
      <h3>${escape(fact.label)}</h3><p>${escape(fact.status)}</p>
      ${fact.sources.map(r=>`<p class="report"><span>${escape(r.label)}</span>
          <time datetime="${escape(r.date)}">${escape(displayDate(r.date))}</time>
          <strong class="${r.yes?"positive":"negative"}">${r.yes?"Yes":"No"}</strong></p>`).join("")}
    </section>`).join("");
    return `<details><summary>Where this came from<span class="sr"> for ${escape(office.name)}</span></summary>${trace}
      <p class="small">Ages, drive times from home and wait estimates come from the fictional December 17 directory. Openings can change.</p>
    </details>`;
  }
  function card(o, state, i=0, bookmarked=false) {
    const saved=state.saved.some(f=>f.id===o.id);
    const unknown=o.trace.length===3;
    const title=bookmarked?"Saved office":i?"Another option":"First office to check";
    const coverage=unknown ? "Exact plan unknown" : o.trace[0].label;
    const intake=o.trace.at(-1);
    const planDetail=unknown ? "Check your network with the office." : o.trace[0].status+".";
    const warning=!o.supported
      ? "This saved office doesn’t pass the current checks. I can’t verify both coverage and new patient openings."
      : o.caution ? "Some reports are older or disagree. Check the dated sources before relying on this."
      : "Confirm the plan and openings with the office.";
    return `<article class="card ${i?"":"lead"}" aria-labelledby="site-${bookmarked?"saved-":""}${escape(o.id)}">
      <p class="eyebrow">${title}</p>
      <h2 id="site-${bookmarked?"saved-":""}${escape(o.id)}">${escape(o.name)}</h2>
      <p>${escape(o.specialty)} · Ages ${escape(o.age)}</p>
      <dl class="metrics">
        <div><dt>Drive from home</dt><dd>${o.minutes} min</dd></div>
        <div><dt>Estimated wait</dt><dd>${o.days} ${o.days===1?"day":"days"}</dd></div>
      </dl>
      <p class="fact"><strong>${escape(coverage)}</strong> · ${escape(planDetail)}</p>
      <p class="fact"><strong>New patients</strong> · ${escape(intake.status)}</p>
      <p class="${o.caution?"alert":"small"}">${warning}</p>
      ${button(saved?"unsave":"save",saved?"Remove from saved":"Save this office",o.id,"save-office",o.name)}
      ${o.comparison?`<details><summary>Why this office?<span class="sr"> ${escape(o.name)}</span></summary>
        <p>${escape(o.comparison)}</p><p class="small">I weigh the age and source of each report alongside the drive and wait. Your selected priority gets more weight.</p></details>`:""}
      ${sourceDetails(o)}
      <details><summary>What to ask<span class="sr"> ${escape(o.name)}</span></summary>
        <p>“My child is 7 and needs a ${escape(o.specialty.toLowerCase())} visit. Are you taking new patients? Is this office in network for ${unknown?"my exact plan":escape(coverage)}? When could we come in?”</p>
      </details>
    </article>`;
  }
  function queries(title, queries) {
    return `<h2 class="section-label">${title}</h2><div class="examples">${queries.map(t=>button("example",t,t)).join("")}</div>`;
  }
  function home(s,draft,paused) {
    return `<div class="home">
      <div class="welcome"><img class="hero" src="/assets/trail.svg" alt="" width="600" height="200">
        <p class="eyebrow">Find care · Sam, age 7</p>
        <h1 tabindex="-1">What kind of care does Sam need?</h1>
        <p>Tell me how far you can drive or how soon you need a visit. I’ll show you which office I’d check first.</p></div>
      <div class="start">${paused}
        ${s.plan?`<p class="small">Remembered · ${escape(plans[s.plan])} ${button("forget","Clear","","link","remembered plan")}</p>`:""}
        ${form(draft)}
        ${s.recent.length?queries("Recent searches",s.recent):""}
        ${queries("Try a search",examples)}</div>
    </div>`;
  }
  function edit(text) {
    return `<h1 tabindex="-1">What should I change?</h1>${form(text)}${button("cancel","Keep current search","","link")}`;
  }
  function page(s,draft="") {
    const q=s.search;
    const paused=s.plan_paused ? `<p class="note">I’ve paused your saved plan because it may have changed. Choose a plan to remember it again. ${button("forget","Clear saved plan","","link")}</p>` : "";
    if(!q) return home(s,draft,paused);
    const fields=[specialty[q.specialty], ...limits(q), formatPlan(q)].filter(Boolean);
    const nav=`<div class="between">${button("home","← New search","","link")}${button("edit","Edit request","","link")}</div>`;
    const skipped = q.review_terms && !q.problem ? `<p class="alert">Left out with your approval · ${escape(q.review_terms.join(", "))}</p>` : "";
    const recap=`<div class="note recap"><p class="strong">${fields.map(escape).join(" · ")}</p>
      ${q.plan_source?`<p class="small">Plan source · ${escape(q.plan_source)}</p>`:""}</div>`;
    let heading=s.message, body="";
    if(s.stage==="specialty"){
      body=chooseSpecialty(q,s.options);
    }
    if(s.stage==="plan") body=`<p>${escape(s.reason)}</p>${planOptions(q)}`;
    if(s.stage==="revise"){
      heading="Let’s adjust the search";
      body=`<p>${escape(s.message)}</p>${form(draft||q.query)}`;
    }
    if(s.stage==="revise" && q.review_terms){
      body=`<p>${escape(s.message)}</p>${recap}
        <p class="small">I’ll leave out “${escape(q.review_terms.join(", "))}”.</p>
        ${button("use_known","Use only these details","","primary")}${form(draft||q.query)}`;
    }
    if(s.stage==="empty"){
      heading="No clear match";
      body=`<p>${escape(s.message)}</p>${button("edit","Adjust this request","","primary")}`;
    }
    if(s.stage==="results"){
      heading=q.expanded?"Offices to check":"A place to start";
      body=`<p class="small">${s.eligible_count} of ${s.candidate_count} offices passed the plan and new patient checks.</p>
        ${s.results.map((o,i)=>card(o,s,i)).join("")}
        ${!q.expanded && (s.eligible_count>1 || (!q.plan && !q.skipped)) ?button("more","See backup options","","primary"):""}`;
    }
    if(["empty","results"].includes(s.stage)){
      body+=`<details class="settings"><summary>Change plan or priorities</summary>
        ${planOptions(q)}<h2 class="section-label">What matters more?</h2>${grid("priority",priorities,q.priority)}</details>`;
    }
    const summary = s.stage==="revise" || q.branches ? "" : recap;
    return nav+`<p class="eyebrow">Sam’s search · Age 7</p>
      <h1 tabindex="-1">${escape(heading)}</h1>${paused}${summary}${skipped}${body}`;
  }
  function library(s) {
    const label=s.plan ? plans[s.plan]+" · "+s.plan_source : s.plan_paused?"Saved plan paused until you choose again.":"No exact plan stored.";
    return `<div class="stack">${s.saved.map(o=>button("open",o.name+" · "+o.specialty+
          (o.supported?"":" · Recheck coverage"),o.id)).join("")||"<p>Tap “Save this office” on a result to find it here later.</p>"}</div>
      <details><summary>What Florence remembers</summary>
        <p>Sam · Age 7 · Fictional profile</p><p>${escape(label)}</p>
        ${s.plan||s.plan_paused?button("forget","Clear remembered plan"):""}
        <p class="small">Clearing stops future use. Earlier entries remain in the local change log.</p>
        ${button("history","View changes","","link")}</details>`;
  }
  function history(rows) {
    const actions={use_known:"Approved the listed search details",home:"New search",plan:"Plan choice",priority:"Priority",save:"Saved office",
      unsave:"Removed office",more:"Requested more options",forget:"Cleared plan",specialty:"Type of care"};
    return rows.map(({revision,recorded,change:c})=>{
      const value=plans[c.value]||specialty[c.value]||priorities[c.value]||c.value;
      const what=c.text||[actions[c.action],value].filter(Boolean).join(" · ");
      return `<div class="detail"><p class="small">Change ${revision} · ${escape(new Date(recorded).toLocaleString())}</p>
        <p>${escape(what)}</p></div>`;
    }).join("")||"<p>No changes yet.</p>";
  }
  return {button,card,page,library,edit,history};
})();
