# Is the next question worth the effort?

A parent can lose an afternoon to an outdated listing. Asking for every possible detail up front has a cost too. These experiments separate two decisions. Which office has the best evidence today? When does an answer change what we would recommend?

[Research paper](Compass-research.pdf) · [LaTeX source](Compass-research.tex) · [Model and derivations](MATH.md) · [Study protocol](protocol.md) · [Application](../README.md)

## Reproduce the results

Use Python 3.12 and the pinned NumPy version in [requirements.txt](../requirements.txt). From the repository root, with that environment active, run either command.

```sh
python lab/replay.py
python lab/replay.py --out .replay
```

The first command verifies seven source hashes and runs 19 numerical and storage tests. The second also regenerates all three tables and checks every field in order, allowing absolute or relative floating-point differences up to `1e-12`. It also compares the two first-office eligibility outcomes search by search and prints how often each rule asks about insurance. Choose a new output directory for each run. No network or app server is needed.

- The [main manifest](manifest.json) records the OS-generated seed, versions and source hashes. The [backup study](slate-seed.json) has its own seed and hash. NumPy expands these seeds into pseudorandom draws. The original draws can be replayed without depending on a language model for numbers.
- The app and study import the same [filter](../engine.py). Replay assembles the original study layout in a temporary directory, keeping one copy of the kernel. Raw per-trial arrays are regenerated under `.replay/main/trials.npz`.
- The [local lab](http://127.0.0.1:8000/eval) runs smaller paired comparisons with a fresh or chosen seed. It does not read the family database. The app itself uses a fixed [directory](../snapshot.json) so that a saved office remains recognizable. Its seed regenerates the dated observations via [catalog.py](../catalog.py). Simulated truth is withheld from the ranker.

## Results and decisions

The main study drew 100,000 reference searches and 12,500 in each of 16 other scenarios. Every method saw the same cases within a scenario. An eligible lead accepts the precise plan and new patients in the simulated world. The intervals below describe Monte Carlo noise conditional on the generator. They say nothing about accuracy in a real directory.

| Comparison in the reference simulation | Paired estimate | 95% interval |
| --- | ---: | ---: |
| Time-aware filter vs freshest adjusted report, eligible first lead | +2.565 percentage points | +2.378 to +2.752 |
| One question by expected value of information vs ask for a missing plan, net points | +0.506 | +0.408 to +0.604 |
| Same value rule vs ask only if the first choice changes, net points | +0.055 | −0.043 to +0.152 |

In the first comparison every method must choose one office with plan and priority known. The filter hit 72.710% and the freshest report hit 70.145%. The app can abstain. Even in simulation the filter overestimated success at the selected office by 2.27 percentage points. Its advantage depends on assumptions about report quality, changing status and shared sources.

With missing family information, the simpler switch rule asked 44.858 questions per 100 searches against 59.889 for asking whenever the plan was missing. Both returned an eligible first lead in 69.586% of searches. I used the switch rule because the estimated extra value of the more complex rule was small and uncertain, and the simpler one gives Dana a concrete reason for each question.

**Why check again on expansion?** In an exploratory follow-up with two independently drawn plans and 20,000 searches, asking only when the first choice changed reduced the chance of at least one eligible office in a list of up to three from 83.295% to 82.410%. Checking the entire requested list restored 83.295%. The follow-up spans six settings, 120,000 searches total.

## Inspect the tables

| File | How to read it |
| --- | --- |
| [summary.csv](summary.csv) | One row per scenario, comparison group and method. `hit` and `miss` use all searches as denominator. `lead` measures reach, `precision` conditions on offering a lead, `nq` is mean questions, and `net` subtracts question cost. Empty fields are inapplicable. |
| [paired.csv](paired.csv) | For each metric, `delta` is the mean of within-search left minus right differences. `se` is the standard error of that mean. `lo` and `hi` use ±1.96 standard errors. Multiply probability differences by 100 for percentage points. |
| [slates.csv](slates.csv) | `first_hit` scores the first office. `any_hit` scores the full list. `delta` compares the latter with always asking at the same plan count and overlap. |

Only the two primary comparisons in the protocol were specified as primary. The switch and backup analyses are exploratory. Question costs, preferences, plan overlap and report quality are assumptions. Testing with independent directory checks and measuring actual parent effort would be necessary before using this policy for real families.
