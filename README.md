# Florence Compass

A mobile web app to help Dana choose the first pediatric office to check for Sam. It considers dated insurance and intake reports, travel and waiting time. Dana can see why an office came first, check the sources and save it. **Everything is fictional.** Nothing is sent to an office.

## Run locally

Use Python 3.12. Run these commands in the project directory.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000 --workers 1
```

On Windows activate with `.venv\Scripts\Activate.ps1`. Open [Compass](http://127.0.0.1:8000/) or the separate [simulation lab](http://127.0.0.1:8000/eval). No API key or JavaScript build is needed. Only enter made-up requests. Use a private window to start a separate session.

Try **A heart doctor who can see Sam soon**. The first office stays the same across both plans. Ask for backups to see why the exact plan matters. Choose **I’m not sure** to keep only options with evidence under both. [Demo and break tests](docs/DEMO.md)

## Parent flow

```mermaid
flowchart TD
  A[Describe care] --> B{Requirements understood?}
  B -->|No| C[Clarify or edit]
  C --> B
  B -->|Yes| D{Does the plan change the list?}
  D -->|Yes| E[Choose a plan or skip]
  D -->|No| F[Rank supported offices]
  E --> F
  F --> G{Enough evidence?}
  G -->|No| H[Explain the gap]
  G -->|Yes| I[Compare and save]
  I -->|Backups or correction| D
```

## System

```mermaid
flowchart TD
  A[Mobile web] --> B[FastAPI]
  B <--> C[(SQLite state and events)]
  B --> D[English interpreter]
  D --> E[Evidence checks and ranking]
  F[108 fictional offices] --> E
  E --> G[Time-aware probability filter]
  H[Evaluation page] --> I[Seeded simulation]
  I --> G
```

## How it was built

I started with a simulation of changing listings and noisy reports, then compared ranking and clarification rules on the same searches. The first-choice and backup experiments shaped the interface. I used AI assistance to implement the prototype, design failure cases and replay them through HTTP and the JavaScript client. The simulator draws from code using recorded random seeds. The wording challenges are separate, authored fixtures.

## Limits and next steps

- **Language.** Familiar words in unexpected combinations can still hide a requirement. Extra checks can also interrupt a tired parent. Test new fictional wording with independent reviewers.
- **Coverage.** Three specialties and two Juniper plans are modeled. A listed office can still be wrong. A live system would need exact network IDs and independent confirmation.
- **Memory.** A seven-day browser cookie points to local state. Clearing a plan stops reuse and keeps history. Real deployment needs family authentication, retention rules, backups and recovery.
- **Accessibility.** [Chromium and WebKit passed](https://github.com/ec1dev/florence-compass/actions/runs/50206311447) at 320 CSS pixels with 200% text. Next, test one-handed use, keyboard navigation and VoiceOver on a physical phone.

## Check the build

With Node 20+ available, run `python -m pip install -r requirements-dev.txt` followed by `python checks/verify.py`. [Measured results](docs/Compass-review.md) · [Reproduction guide](checks/README.md) · [API](docs/operations.md) · [Mathematics](lab/MATH.md)
