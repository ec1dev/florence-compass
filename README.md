# <img src="assets/mark.svg" width="30" height="30" alt=""> Florence Compass

**Which pediatric office should I check first?** Compass helps Dana find care for Sam, age seven, on a phone. It compares dated reports about insurance and new patients, shows the tradeoff between travel and wait time, and remembers the offices she saves. Every person, plan, office and report is fictional. No one is contacted.

## Run locally

Use Python 3.12. No API keys, build step or external services are needed.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000 --workers 1
```

Open [Compass](http://127.0.0.1:8000/) in a fresh browser session. On Windows, activate the environment with `.venv\Scripts\Activate.ps1`. Use made-up details only.

1. Tap **A heart doctor who can see Sam soon**. Both Juniper plans give the same first choice. Open **Why this office?** and **Where this came from**.
2. Tap **See backup options**. Now the order depends on the plan. Choose **I’m not sure** to keep only offices with evidence for both. Save one and reload.
3. Try **neuro within 25 minutes or a cardiologist in 2 weeks**. Choose a specialty and check which limit carries over.

## When is a question worth asking?

```mermaid
flowchart TD
  A[Describe care] --> B{Clear request for Sam?}
  B -->|No| C[Edit or choose a specialty]
  C --> B
  B -->|Yes| D{Would the plan change this list?}
  D -->|Yes| E[Choose a plan or skip]
  D -->|No| F[Check evidence]
  E --> F
  F -->|Too little| G[Explain the gap]
  F -->|Enough| H[Inspect and save]
  H -->|Show backups| D
```

In 100,000 simulated searches, asking about a missing plan only when the first choice changed saved **15.03 questions per 100 searches** with the same first-choice outcomes as always asking when missing. A separate experiment showed that this shortcut could hurt backup lists. Compass checks again when Dana expands the list. [See the paired comparisons and limitations.](lab/README.md)

## How it works

```mermaid
flowchart TD
  A[Mobile web] --> B[FastAPI]
  B <--> C[(SQLite state and events)]
  B --> D[English parser]
  D --> E[Scope and evidence checks]
  F[108 fictional offices] --> E
  E --> G[Time-aware filter and ranking]
  H[Evaluation lab] --> I[Seeded simulator]
  I --> G
```

I started with the cost of a wasted call, modeled how listings go stale, and compared policies on identical random draws. I built the mobile flow around the result, then used AI assistance to implement it, generate adversarial cases and replay failures through the API and browser. The [evaluation lab](http://127.0.0.1:8000/eval) runs separately from family searches.

## What can go wrong

- **Language** — The English parser sometimes asks for an unnecessary edit and can miss new wording. Test unfamiliar phrasing with independent reviewers, especially negations and access needs.
- **Evidence** — Three specialties and two plans are modeled. Shared source errors can make a bad lead look convincing. A live version needs exact network IDs and independent confirmation.
- **Memory** — A seven-day browser cookie points to local SQLite history. Clearing a plan stops reuse and leaves the event log intact. Real use needs family accounts, deletion controls and retention limits.
- **Accessibility** — Narrow layouts and enlarged text have automated checks. Test VoiceOver, the on-screen keyboard and one-handed reach on a physical phone next.

[Tests and API](tests/README.md) · [Reproduce the experiments](lab/README.md) · [Research paper](lab/Compass-research.pdf) · [Browser runs](https://github.com/ec1dev/florence-compass/actions/workflows/review.yml)
