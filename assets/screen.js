"use strict";

// Render views with no access to storage or network. Only static SVG is trusted.
const screens = (() => {
  const specialty = {
    neuro: "Pediatric neurology",
    cardio: "Pediatric cardiology",
    allergy: "Pediatric allergy",
  };
  const plans = {ppo:"Juniper PPO", hmo:"Juniper HMO", unsure:"I’m not sure", other:"Another plan"};
  const priorities = {drive:"Shorter drive", wait:"Sooner visit"};
  const examples = [
    ["heart", "A heart doctor who can see Sam soon"],
    ["neuro", "Find a neurologist near us"],
    ["leaf", "Allergist within 30 minutes"],
  ];
  const paths = {
    heart: "M20.8 5.7a5.35 5.35 0 0 0-7.6 0L12 7l-1.2-1.3a5.35 5.35 0 0 0-7.6 7.55L12 21l8.8-7.75a5.35 5.35 0 0 0 0-7.55Z",
    neuro: "M10.5 3a4 4 0 0 0-5 4 4.4 4.4 0 0 0-1.2 7.6A4.5 4.5 0 0 0 12 19V5q-.1-1.6-1.5-2ZM13.5 3a4 4 0 0 1 5 4 4.4 4.4 0 0 1 1.2 7.6A4.5 4.5 0 0 1 12 19M5.5 7q2.4-.2 3.2 2.2M19.7 14.6q-2.2.2-3.2-1.8M8 14a4.5 4.5 0 0 1 4-2M16 8a4.5 4.5 0 0 1-4 2",
    leaf: "M5 18C0 8 12 4 21 3c-.6 10-3.7 20.3-14 16M3 22l12-12",
    clock: "M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0ZM12 6v6l4 2.6",
    drive: "m3 11 2.7-6h12.6l2.7 6M3 11h18a1 1 0 0 1 1 1v6H2v-6a1 1 0 0 1 1-1ZM4 18v2m16-2v2M6 14.5h1m10 0h1",
    calendar: "M6 5h12q3 0 3 3v10q0 3-3 3H6q-3 0-3-3V8q0-3 3-3ZM8 3v4m8-4v4M3 10h18m-12 5 2 2 4-4",
    check: "m4 12.5 5 5 11-11",
    right: "m9 5 7 7-7 7",
    card: "M5 5h14q3 0 3 3v8q0 3-3 3H5q-3 0-3-3V8q0-3 3-3ZM2 10h20M6 15h4",
    copy: "M10 8h9q2 0 2 2v9q0 2-2 2h-9q-2 0-2-2v-9q0-2 2-2ZM15 5q0-2-2-2H5Q3 3 3 5v8q0 2 2 2",
  };
  const icon = key => `<svg class="icon ${key}" viewBox="0 0 24 24" aria-hidden="true">
    <path d="${paths[key]}"/></svg>`;
  const escape = value => String(value).replace(/[&<>"']/g, ch =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  const button = (action, text, value="", style="", suffix="") =>
    `<button type="button" data-action="${action}" data-value="${escape(value)}" class="${style}">${escape(text)}${suffix?`<span class="sr"> ${escape(suffix)}</span>`:""}</button>`;
  const grid = (action, labels, current) => `<div class="options">
    ${Object.entries(labels).map(([v,t]) => `<button type="button" data-action="${action}"
      data-value="${v}" ${current?'aria-pressed="'+(current===v)+'"':""}>${escape(t)}</button>`).join("")}
  </div>`;
  const displayDate = date => new Date(date+"T12:00:00Z").toLocaleDateString("en-US",
    {month:"short", day:"numeric", year:"numeric", timeZone:"UTC"});
  const limits = q => [
    q.minutes && `Up to ${q.minutes} min drive`,
    q.days && `Visit within ${q.days} ${q.days===1?"day":"days"}`,
    priorities[q.priority],
  ].filter(Boolean);

  function chooseSpecialty(q, options) {
    if (!q.branches) {
      return grid("specialty", Object.fromEntries(options.map(k=>[k,specialty[k]])));
    }
    return `<p>Pick one to start. I’ll use the limits shown with it.</p>
      <div class="stack">${options.map(k=>`
        <button type="button" data-action="specialty" data-value="${k}" class="branch">
          <span><strong>${specialty[k]}</strong>
          <span class="sub">${escape(limits(q.branches[k]).join(" · "))}</span></span>
          ${icon("right")}
        </button>`).join("")}</div>`;
  }

  function form(value="", home=false) {
    return `<form id="query" class="field">
      <label for="words" class="${home?'sr':''}">Describe the care you need</label>
      <textarea id="words" maxlength="600" rows="2" required aria-describedby="prompt"
        placeholder="A neurologist within 30 minutes who takes our insurance">${escape(value)}</textarea>
      <p id="prompt" class="small">Neurology, cardiology or allergy. Use fictional details only.</p>
      <button class="primary" type="submit">Find care <span aria-hidden="true">→</span></button>
    </form>`;
  }

  function planOptions(q, preview) {
    if (!preview) {
      return `<p>Which plan should I use?</p>${grid("plan",plans,q.skipped?"unsure":q.plan)}
        <p class="small">“Another plan” clears your saved choice.</p>`;
    }
    const label = ["First choice","First backup","Second backup"][preview.position-1];
    return `<div class="plan-list">
      ${["ppo","hmo"].map(k=>`<button type="button" data-action="plan" data-value="${k}"
        aria-labelledby="choose-${k}" aria-describedby="preview-${k}">
        <span>
          <strong id="choose-${k}">${plans[k]}</strong>
          <span id="preview-${k}" class="sub">${label} · ${escape(preview[k]||"No office I can suggest")}</span>
        </span>
        ${icon("right")}
      </button>`).join("")}
      </div>
      <p class="small">I’ll remember the plan you select in this browser.</p>
      <div class="alternatives">
        ${button("plan","I’m not sure","unsure","wide")}
        <p class="small">Only show offices with evidence for both plans.</p>
        ${button("plan","Another plan","other","link")}
        ${q.plan ? '<p class="small">Clears your previous choice.</p>' : ""}
      </div>`;
  }

  function sourceDetails(office) {
    const trace = office.trace.map(fact => `<section class="detail">
      <h3>${escape(fact.label)}</h3>
      ${fact.sources.map(r=>`<p class="report"><span>${escape(r.label)}</span>
        <time datetime="${escape(r.date)}">${displayDate(r.date)}</time>
        <strong class="${r.yes?"positive":"negative"}">${r.yes?"Yes":"No"}</strong></p>`).join("") || "<p>No dated report.</p>"}
    </section>`).join("");
    return `<details><summary>Where this came from<span class="sr"> for ${escape(office.name)}</span></summary>${trace}
      <p class="small">Age limits, drive times and wait estimates come from the fictional Dec 17 directory.</p>
    </details>`;
  }

  function facts(o) {
    const insurance=o.trace.slice(0,-1);
    const intake=o.trace.at(-1);
    const latest=intake.sources[0];
    const both=insurance.length===2;
    const standard=insurance.every(f=>f.status==="Listed");
    let planText=both?"Both Juniper plans listed":insurance[0].label+" listed";
    if(!standard) planText=both?"Check the plan reports":insurance[0].label+" · "+insurance[0].status;
    return `<dl class="metrics">
        <div><dt>${icon("drive")}Drive from home</dt><dd>${o.minutes} <span>min</span></dd></div>
        <div><dt>${icon("calendar")}Estimated wait</dt><dd>${o.days} <span>${o.days===1?"day":"days"}</span></dd></div>
      </dl>
      <div class="facts">
        <p>${icon("card")}${escape(planText)}</p>
        <p>${icon("clock")}${intake.status==="Listed"?"New patients listed":`New patients · ${escape(intake.status)}`}
          ${latest?`<span class="dated"> · <time datetime="${escape(latest.date)}">${displayDate(latest.date)}</time></span>`:""}
        </p>
      </div>`;
  }

  function officeDetails(o, state) {
    const unknown=o.trace.length===3;
    const plan=unknown?"my exact plan":o.trace[0].label;
    const script=`My child is 7 and needs a ${o.specialty.toLowerCase()} visit. Are you taking new patients? Is this office in network for ${plan}? When is the next opening?`;
    return `<div class="disclosures">
      ${o.comparison?`<details><summary>Why this office?<span class="sr"> ${escape(o.name)}</span></summary>
        <p>${escape(o.comparison)}</p>
        <p class="small">I weigh who reported each detail and when, along with the drive and wait.
        ${state.eligible_count} of ${state.candidate_count} offices made the shortlist.</p>
        ${state.search?.plan_source?`<p class="small">Plan source · ${escape(state.search.plan_source)}</p>`:""}
      </details>`:""}
      ${sourceDetails(o)}
      <details class="call"><summary>What to ask<span class="sr"> ${escape(o.name)}</span></summary>
        <p class="script">${escape(script)}</p>
        <button type="button" data-action="copy" class="copy">${icon("copy")}Copy questions</button>
        <span role="status" class="small"></span>
      </details></div>`;
  }

  function card(o, s, i=0, bookmarked=false) {
    const saved=s.saved.some(f=>f.id===o.id);
    const lead=!bookmarked && !s.search.expanded;
    const id=`site-${bookmarked?"saved-":""}${escape(o.id)}`;
    const warning=!o.supported
      ?"This saved office doesn’t pass the current checks. Check coverage and new patient openings again."
      :o.caution?"Some reports are old or disagree. Check the sources before you call."
      :"Confirm coverage and openings with the office.";
    const heading=lead?`<h1 tabindex="-1" id="${id}">${escape(o.name)}</h1>`:
      `<h2 id="${id}">${escape(o.name)}</h2>`;
    const noPlan=lead && !s.search.plan && !s.search.skipped;
    const more=lead && (s.eligible_count>1 || (!s.search.plan && !s.search.skipped));
    return `<article class="card ${lead?"lead":"option-card"}" aria-labelledby="${id}">
      ${bookmarked?`<span id="${id}" class="sr">${escape(o.name)}</span>`:`
        <p class="kicker">${i?`Backup ${i}`:"First choice for Sam"}</p>${heading}`}
      <p class="specialty">${escape(o.specialty)} · Ages ${escape(o.age)}</p>
      ${noPlan?`<p class="reason">I checked ${s.candidate_count} ${s.candidate_count===1?"office":"offices"}. This one came first with either Juniper plan.</p>`:""}
      ${facts(o)}
      <p class="${o.caution?"alert":"small caution"}">${warning}</p>
      <div class="office-actions">
        ${button(saved?"unsave":"save",saved?"Remove from saved":"Save this office",o.id,"save-office",o.name)}
        ${more?button("more","See backup options","","more"):""}
      </div>
      ${officeDetails(o,s)}
    </article>`;
  }

  function queries(title, items) {
    return `<h2 class="section-label">${title}</h2><div class="examples">
      ${items.map(([kind,t])=>`<button type="button" data-action="example" data-value="${escape(t)}">
        ${icon(kind)}<span>${escape(t)}</span>${icon("right")}</button>`).join("")}</div>`;
  }
  function home(s,draft,paused) {
    return `<div class="home">
      <div class="welcome">
        <img class="hero" src="/assets/trail.svg" alt="" width="600" height="200">
        <h1 tabindex="-1">Find a specialist for Sam</h1>
        <p>Tell me what Sam needs. I’ll compare nearby offices by insurance, drive and wait time.</p>
      </div>
      <div class="start">${paused}
        ${s.plan?`<p class="remembered">${icon("card")}${escape(plans[s.plan])} ${button("forget","Clear","","link","remembered plan")}</p>`:""}
        ${form(draft,true)}
        ${s.recent.length?queries("Recent searches",s.recent.map(t=>["clock",t])):""}
        ${queries("Try a search",examples)}
      </div>
    </div>`;
  }
  function edit(text) {
    return `<h1 tabindex="-1">What should I change?</h1>${form(text)}${button("cancel","Keep current search","","link")}`;
  }
  function page(s,draft="") {
    const q=s.search;
    const paused=s.plan_paused?`<p class="note">I’ve paused your saved plan. Choose it again when you’re sure.
      ${button("forget","Clear saved plan","","link")}</p>`:"";
    if(!q) return home(s,draft,paused);
    const fields=[specialty[q.specialty], ...limits(q), q.plan ? plans[q.plan] : "Exact plan unknown"].filter(Boolean);
    const nav=`<div class="between">${button("home","← New search","","link") }${button("edit","Edit request","","link")}</div>`;
    const skipped=q.review_terms && !q.problem ? `<p class="alert">Left out with your approval · ${escape(q.review_terms.join(", "))}</p>` : "";
    const recap=`<p class="note recap">${fields.map(escape).join(" · ")}</p>`;
    const heading=t=>`<h1 tabindex="-1">${escape(t)}</h1>`;
    let body="";
    if(s.stage==="specialty"){
      body=heading(s.message)+(q.branches?"":recap)+chooseSpecialty(q,s.options);
    }
    if(s.stage==="plan"){
      body=`<div class="plan-view">
        <p class="kicker">${escape(specialty[q.specialty])} · Sam, 7</p>
        ${heading(s.message)}
        <p class="reason">${escape(s.reason)}</p>
        ${limits(q).length?`<p class="context">${limits(q).map(escape).join(" · ")}</p>`:""}
        ${planOptions(q,s.plan_preview)}
      </div>`;
    }
    if(s.stage==="revise"){
      const review=q.review_terms?`${recap}<p>I’ll leave out “${escape(q.review_terms.join(", "))}”.</p>
          ${button("use_known","Use only these details","","primary")}`:"";
      body=`${heading("Let’s adjust the search")}<p>${escape(s.message)}</p>${review}${form(draft||q.query)}`;
    }
    if(s.stage==="empty"){
      body=`${heading("No clear match")}${recap}<p>${escape(s.message)}</p>
        ${button("edit","Adjust this request","","primary")}`;
    }
    if(s.stage==="results"){
      const context=[...limits(q),q.plan?plans[q.plan]:"Exact plan unknown"].filter(Boolean);
      const summary=q.expanded?heading("Offices to check")+recap:
        `<p class="note recap">${context.map(escape).join(" · ")}</p>`;
      body=summary+s.results.map((o,i)=>card(o,s,i)).join("");
    }
    if(["empty","results"].includes(s.stage)){
      body+=`<details class="settings"><summary>Change plan or priorities</summary>
        ${planOptions(q)}<h2 class="section-label">What matters more?</h2>${grid("priority",priorities,q.priority)}</details>`;
    }
    return nav+paused+skipped+body;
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
    const actions={use_known:"Approved search details",home:"New search",plan:"Plan choice",priority:"Priority",save:"Saved office",
      unsave:"Removed office",more:"Requested backups",forget:"Cleared plan",specialty:"Type of care"};
    return rows.map(({revision,recorded,change:c})=>{
      const value=plans[c.value]||specialty[c.value]||priorities[c.value]||c.value;
      const what=c.text||[actions[c.action],value].filter(Boolean).join(" · ");
      return `<div class="detail"><p class="small">Change ${revision} · ${escape(new Date(recorded).toLocaleString())}</p>
        <p>${escape(what)}</p></div>`;
    }).join("")||"<p>No changes yet.</p>";
  }
  return {button,card,page,library,edit,history};
})();
