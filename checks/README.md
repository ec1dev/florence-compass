# Run the current checks

Use Python 3.12 and Node 20 or later. From the project root, run

```sh
python -m pip install -r requirements-dev.txt
python checks/verify.py
```

The check command runs the 19 numerical and storage unit tests, contract and JavaScript syntax checks, saved language fixture comparisons, live API tests, restart and concurrency checks, seeded multi-session operations and the client logic against a temporary server. Some deliberately hard prompts are expected to miss. Exact comparison to the saved scores detects behavioral changes. This command excludes browser tests, load comparisons and the long Monte Carlo sweep.

## Interpreting the second round

See [the review](../docs/Compass-review.md) for the results. Each script in round2/ accepts the indicated arguments below. The corresponding JSON files contain observed output. The initial runs are historical. Rerunning current code produces the retests. Seeds were generated at runtime and recorded as decimal strings to preserve all digits.

```sh
python checks/round2/utterances.py --hand
python checks/round2/probes.py
python checks/round2/release.py
python checks/round2/utterances.py --seed 227790888024831774148235719287374873368
python checks/round2/scope.py 108937236674062433995873013919191173011
python checks/round2/sequences.py 101854832446888689039743970070862912544
python checks/round2/saved.py
python checks/round2/family.py
python checks/round2/invalid.py
python checks/round2/lab.py
python checks/round2/ui.py
```

For a fresh draw omit the seed from the generated utterances, scope or sequences command. The two scope modes use the same base interpreter. The review mode adds a check for unsupported wording. The first scope run came before the explicit home-care rule and additional courtesy phrases. A changed rule can affect both modes. The lab check recomputes the paired differences with Python statistics over the same draws. It does not independently validate the simulator.

### Add independent fictional cases

Have someone unfamiliar with the rules create a JSON array. Each entry is a request followed by an array of expected fields. Use specialty, maximum whole drive minutes, maximum whole wait days, plan, and priority in that order. Use null for missing fields. The alternatives are a specialty question or a revision. Do not use real medical or insurance information.

```json
[
  ["closest allergist in under 2 weeks", ["allergy", null, 13, null, "drive"]],
  ["neuro and cardio", ["clarify"]],
  ["allergy with a Mandarin interpreter", ["revise"]]
]
```

Run `python checks/round2/release.py cases.json`. Keep the initial scores before tuning. A wrong completed interpretation is reported separately from an extra question. VoiceOver and caregiver comprehension are separate manual checks.

## Earlier study and optional long runs

The top-level JSON files and the architecture PDF record the original prototype. Use round2/ for the current measurements. The original archived variants use the shared current parser and ranking code when the storage comparison is rerun. Response timing will vary. The first mathematical study has its own archived scripts below.

Run from the application root after installing requirements.txt. All inputs are fictional. The load tests bind only to loopback and use temporary databases. They start their own servers. Python assertions must be enabled.

```sh
python -m pip install httpx==0.28.1
python checks/language.py 293642643486138961683575720186419451629
python checks/holdout.py
python checks/optional_model.py
python checks/invariants.py
python checks/plan_memory.py
python checks/system.py
python checks/load.py
python checks/interference.py
node checks/client.mjs
```

The last command requires Node 20 or newer and runs the Python client integration harness. Use python checks/round2/ui.py directly on Windows. The web app needs no Node runtime. The current client test provides fake storage and elements, forwarding fetch calls over HTTP to the running server. It checks key reuse across a simulated reload, a lost response, double taps, conflicts, escaped request text and uncertainty copy. It does not paint a screen. JSON files in this directory record measured runs. Timings vary by filesystem and host.

## Interpreting scores

- **language.py** scores exact equality on stage, specialty, maximum drive in minutes, maximum wait in days and search-local plan hint. Soft priority, rationale and caregiver comprehension are outside this score. A revise response has no applied slots. Baseline uses literal substrings and digit-based minute and day extraction. It is deliberately basic and cannot parse weeks. The 80 cases are development fixtures. The generated 2,000 cases are a controlled vocabulary, with order and punctuation varied, and a 32% chance of dropping a character from the specialty. The output holds the first 25 errors. To rerun historical versions, copy language.py, holdout.py and the desired parser into a throwaway folder containing checks, with the parser renamed interpret.py one level above checks. Seed 0 generated the first development comparison.
- **holdout.py** contains 40 further prompts. The first run on parser_v2.py is recorded in holdout-original.json. Those misses informed fixes in interpret.py. The retest is a regression score, not a fresh generalization estimate. The same author created the parser and fixtures. Unknown plan semantics and unsupported constraints remain risks.
- **plan_memory.py** compares the pre-pause state transition (with the snapshot path adjusted) and the revised one. It saves each of two plans, varies three specialties and 12 statements of insurance change, then searches again. Six unaffected phrasings provide 36 controls. These 108 combinations share templates. The changes were informed by the first run. An HTTP restart test additionally covers saved cards, confirmation of a new plan, and clearing the paused choice. Single-message parser results above measure parse() before the memory guard.
- **invariants.py** enumerates 3 × 8 × 7 × 3 × 3 × 2 combinations of specialty, travel, wait, priority, plan and result count. It regenerates the directory, checks the first choice against the lab implementation and checks each returned card against the original fields and dated vetoes. This is an exhaustive small grid over one fixture. It does not prove real-world eligibility.
- **system.py** uses sockets to a real Uvicorn subprocess. It forces lock contention, sends duplicate keys and competing revisions, kills the server after commit, respawns it and replays the same command. It checks history, a second family, expansion, abstention, payload validation and bounded simulations. The lost reply here means deliberately ignoring a successful response. The separate JS test simulates fetch rejection after commit.
- **load.py** rotates four persistence designs across four blocks each. Eight clients submit 30 writes each per block, with the same request mix. SQLite timeout was 450 ms in this stress test compared with two seconds at app default. Errors include HTTP 503, counted separately for session creation. The experiment includes failed writes in latency measurements. Summary statistics are medians of run statistics, not a pooled p95. Four blocks are insufficient for a precise tail estimate. pilot-load.json, second-load.json and pre-schema-load.json capture earlier iterations before API schemas were finalized. The pre-pause files are an earlier run with the typed APIs, before the new memory guard. The selected implementation serializes database sections using a process-local mutex, leaving ranking outside it.
- **interference.py** compares six blocks of 100 parent searches with or without a second client repeatedly running 1,000-world simulations. This is a small local contention test. The lab and app share a runtime.
- **optional_model.py** validates fabricated examples of structured-output replies and demonstrates a negation failure. It makes no network calls and supplies no performance evidence for any language model.

## Browser verification

[Review Compass on `1ea5435`](https://github.com/ec1dev/florence-compass/actions/runs/50206311447) passed in Chromium and WebKit on Linux. Each engine ran ten layout checks. The script checks for horizontal overflow, offscreen controls and visible buttons or summaries smaller than 44 × 44 CSS pixels. It sets the root font size to 200% on the 320-pixel results, saved-office dialog and home views.

The test drops a successful save response, retries and reloads. Exactly one office should still be saved. It also checks draft recovery, focus after search, plan changes, the Escape key and repeatability of the simulation. Physical-device testing with VoiceOver and a full keyboard walkthrough remain open.

To repeat, run [Review Compass](https://github.com/ec1dev/florence-compass/actions/workflows/review.yml) manually on GitHub, or use these commands from the project root after installing the development dependencies.

```sh
python -m pip install playwright
python -m playwright install chromium webkit
python checks/browser.py chromium
python checks/browser.py webkit
```

## Full mathematical study

```sh
python lab/original/study.py --out .replay --replay lab/manifest.json
python lab/original/followup/slates.py --out .slate-replay --seed 339606853369542355556368981726054716422
(cd lab/original && python -m unittest -v)
```

The six original Python files live together so their hashes match the archived manifest. The live service uses identical copies of engine.py, worlds.py and study.py. Compare generated summary.csv and paired.csv against lab/. The full sweep also regenerates the large per-trial arrays, omitted from the ZIP. The separate follow-up writes slates.csv. The browser lab uses smaller samples and a separately chosen seed. See lab/Compass-research.pdf and lab/MATH.md for assumptions and interpretation.

## Interrupted stress run

After the memory change, the first repeat completed six of sixteen blocks. In block seven, the original long transaction variant failed to create a session on both its first request and its single retry. The harness stopped on the second 503. None of those six blocks are combined with the complete runs. The revised runner allows up to eight additional attempts for a 503 during session setup and records their return codes separately. Mutating search requests receive no retries in this comparison. All four variants use the same retry policy.
