# Designing the first call

[Florence Compass](README.md) · Mobile web · Finding care · Specialist matching

The most expensive mistake for Dana is a wasted call. A close second is having to dig out an insurance card before she knows whether it will help. I wanted Compass to explain its first choice, show what could change it and let Dana leave and come back.

## What Dana sees

```mermaid
flowchart TD
    A[Describe care] --> B{Clear request for Sam?}
    B -->|No| C[Edit or choose a specialty]
    C --> B
    B -->|Yes| D{Would the plan change the list?}
    D -->|Yes| E[Show the difference and ask]
    D -->|No| F{Enough evidence?}
    E -->|Choose or skip| F
    F -->|No| G[Explain the gap]
    F -->|Yes| H[Check sources and save]
    H -->|Ask for backups| D
    H --> I[Copy questions for the call]
```

## What happens underneath

```mermaid
flowchart TD
    A[Mobile browser] --> B[FastAPI]
    B <--> C[(SQLite state and events)]
    B --> D[English parser]
    D --> E[Eligibility checks]
    F[108 fictional offices] --> E
    E --> G[Bayesian filter and ranking]
    G --> H[Compare requested lists]
    H --> B
    I[Separate evaluation lab] --> J[Seeded simulator]
    J --> G
```

A search records the original words, interpreted constraints and source of the plan. A saved office points back to dated reports. Reopening it checks the current plan again. A revision number protects against stale tabs and a command key makes retries safe. The [study](lab/README.md) uses the same ranking math and separate simulated data.

## How I built it

I started with a model of how insurance and intake reports go stale. I compared ways of ranking offices and deciding when to ask a question on identical random draws. Finding a failure in the backup experiment changed the product. I then used Codex to help build the mobile flow, generate adversarial examples, replay failures against the API and test Chromium and WebKit. I reviewed the rendered screens for touch targets, wording and evidence a parent could verify.

## Where it breaks

- **Language.** The English parser can miss an unfamiliar constraint or ask about harmless phrasing. Test free-form requests from independent reviewers and measure wrong completions separately from extra questions.
- **Directory.** Three specialties and two plans limit the search. Reports can share errors. Add independent network and intake checks before considering real use. Compass makes no appointments or coverage guarantees.
- **Memory.** A seven-day browser cookie identifies a local session. Clearing a plan stops reuse but leaves its history. A deployed service would need account controls, retention limits and deletion.
- **Access.** Automated tests cover small screens, enlarged text and keyboard focus. Check VoiceOver, the on-screen keyboard and one-handed use with parents on physical devices.
