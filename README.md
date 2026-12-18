# <img src="assets/mark.svg" width="30" height="30" alt=""> Florence Compass

**Find the first pediatric office to call.** Describe what your child needs. Compass compares insurance reports, drive times and estimated waits, then gives you an office to check and questions to ask.

[30-second demo (MP4)](preview/compass.mp4?raw=true) · [Screens and transcript](preview/README.md) · [Run locally](#run-locally) · [Design and architecture](BUILD.md) · [Research paper](lab/Compass-research.pdf)

<a href="preview/compass.mp4?raw=true"><picture><source media="(prefers-reduced-motion: no-preference)" srcset="preview/first-call.webp"/><img src="preview/first-call.png" width="100%" alt="Play the 30-second demo. Dana asks for a heart doctor for Sam. Willow Falls comes first on either plan, with a 23-minute drive and an estimated 11-day wait."/></picture></a>

## Why wait to ask about insurance?

Dana doesn't have her insurance card handy. Both Juniper plans put **Willow Falls** first, so she can get a useful answer now. When she wants a backup, the answer changes. Compass shows her the two possible offices before asking her to choose a plan.

<p align="center">
  <a href="preview/office.png"><img src="preview/office.png" width="31%" alt="First choice for Sam. Willow Falls comes first out of 29 offices."></a>
  <a href="preview/plans.png"><img src="preview/plans.png" width="31%" alt="Juniper PPO puts Meadow Landing next. Juniper HMO puts Cedar Landing next."></a>
  <a href="preview/saved.png"><img src="preview/saved.png" width="31%" alt="Saved office at night, with questions Dana can copy before she calls."></a>
</p>

## What the experiments changed

[A time-aware Bayesian filter](lab/MATH.md) weighs each dated report by source and lets older evidence fade toward a baseline. It tracks insurance and intake separately. The app can withhold a recommendation when the evidence is weak.

**15,031 fewer questions in 100,000 simulated searches.** Asking whenever the plan was missing took 59,889 questions. Asking when it changed the first choice took 44,858. Both rules put an eligible office first in the same 69,586 searches. In the simulation, eligible means accepting the exact plan and new patients.

The shortcut broke down for backups. In a separate 20,000-search experiment, checking only the first office lowered the share of lists with any eligible office from 83.295% to 82.410%. **Compass now checks every requested position.** That brought the rate back to 83.295% in that experiment.

[Reproduce the study](lab/README.md) · [Inspect the math](lab/MATH.md) · [Run the tests](tests/README.md) · [Browser checks](https://github.com/ec1dev/florence-compass/actions/workflows/review.yml)

## Run locally

Use Python 3.12. No API keys or frontend build are needed. This mobile web app uses **108 fictional offices**, two fictional plans and one sample child. Use made-up details only. Nothing is sent to an office.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000 --workers 1
```

On Windows, activate with `.venv\Scripts\Activate.ps1`. Open [Compass](http://127.0.0.1:8000/) in a fresh browser session. You can also [play the film locally](http://127.0.0.1:8000/demo) or [run a paired simulation](http://127.0.0.1:8000/eval).

1. Tap **A heart doctor who can see Sam soon**. Open **Why this office?**, then **See backup options**. Pick **Juniper PPO**.
2. Save Willow Falls and reload. Under **Saved**, open **Where this came from** and **What to ask**. Copy the questions. Sam's name stays out of the text.
3. Try `neuro within 25 minutes or a cardiologist in 2 weeks`. Pick one specialty and see which limit survives. [More ways to break it](tests/README.md#try-to-break-it-by-hand).
