# Checking Compass

## Run the checks

From the repository root with the [app environment](../README.md) active and Node 20+ installed, run the following. Each test server uses a temporary database.

```sh
python -m pip install -r requirements-dev.txt
python tests/verify.py
```

The [manual GitHub workflow](../.github/workflows/review.yml) also runs both browser engines. To run those locally, install the browser dependencies for your platform and run the following.

```sh
python -m pip install playwright
python -m playwright install chromium webkit
python tests/browser.py chromium
python tests/browser.py webkit
python tests/tour.py
```

The [browser walkthrough](tour.py) captures seven screens in a fresh session and writes them to `captures/`. Set `CAPTURE=captures` for additional browser layout screenshots. Browser checks include 320 CSS pixels, 200% text, 44-pixel minimum button sizes, focus after clarification, draft recovery, a dropped reply after a successful save, and an outdated saved office. These checks cannot establish screen reader usability.

## What passed and what it cost

The [runner](verify.py) pins the seeds used here. “Exact” means the expected interpretation or the expected pause. An incorrect completed interpretation is scored separately from a request to edit. Each script prints its mismatches or fails on a violated invariant.

| Exercise | Result |
| --- | --- |
| Five authored regression sets | 238 of 252 exact, zero incorrect completions |
| Shuffled requests with typos | 1,783 of 2,000 exact, zero incorrect completions |
| Controlled combinations of requests and corrections | 3,940 of 4,000 exact, zero incorrect completions |
| Paired wording test across 2,048 base requests | All unsupported additions paused. 256 harmless additions also triggered a question. |
| [Dialogue boundaries](boundaries.py) | 480 specialty selections kept the right limit. 225 other-person requests, 504 unknown-plan requests and 18 access requirements paused. |
| [Ranking](invariants.py) | 3,024 combinations checked against eligibility and ordering rules. All 521 plan questions previewed the correct first difference, including changes at ranks two and three. The fixed directory regenerated from its seed. |
| [Session replay](sequences.py) | 600 operations across three sessions, including 79 retries, 70 stale commands and 65 invalid actions |

The [insurance cases](boundaries.py) cross eight invented names, 21 phrasings and three previous plan states. The test checks the next search too. “We just switched to First Care” used to slip through because both words could appear in ordinary requests. The parser now checks plan declarations and changes as well as “takes” and “accepts”. Unfamiliar sentence structures can still require manual correction.

The [paired wording test](scope.py) repeats 16 phrases per class with different base requests. Disabling the final wording check let 896 unsupported requests through. With it enabled, phrases like “had a rough night” occasionally cost another tap. The authored cases have been used during development, and the generated examples share templates. These figures measure regression behavior on those cases. Novel phrases can still break the parser.

For a new draw, run `python tests/utterances.py` or `python tests/boundaries.py`. Each prints the OS-generated seed. Replay with `python tests/utterances.py --seed NUMBER` or `python tests/boundaries.py NUMBER`. The [quantitative study](../lab/README.md) evaluates different questions about ranking and information value.

After the carrier changes, a fresh OS seed gave 1,786 of 2,000 exact typo cases and 9,862 of 10,000 exact mixed requests, with zero incorrect completions under the same scoring rules. Replay that draw with the commands below.

```sh
python tests/language.py 258610649182101135882460114172340256797
python tests/utterances.py --seed 258610649182101135882460114172340256797 --n 10000
```

## Try to break it by hand

1. Choose Juniper PPO. Search for “a doctor who takes Acorn Gold”, then “neuro”. The first search should pause without offering a specialty shortcut. The second should ask for a plan again.
2. Ask for “an allergist for my second child”. Check that Sam’s plan is neither applied to that search nor forgotten for Sam.
3. Enter “neuro within 25 minutes or a cardiologist in 2 weeks”. Reload before choosing. Only the selected limit should appear in the recap. Try “cardio or allergy within 2 weeks” for an ambiguous version.
4. Save an office, change plan, and reopen it. If the evidence no longer qualifies, the saved entry should explain why. Open two tabs and make a different change from the older tab. The older change should be refused.
5. For a usability review, ask someone to find a lead with one hand, identify the source and date of the plan claim, explain what still needs checking, and recover a draft. Record hesitations, mistaken assumptions and extra taps. This human evaluation is still outstanding.

## API and memory

[OpenAPI schema](http://127.0.0.1:8000/openapi.json) · [Request handlers](../server.py) · [Response types](../contracts.py) · [Browser client](../assets/app.js)

| Method and path | Purpose |
| --- | --- |
| `GET /api/state` | Create or resume a browser session, returning the current view, revision and a scope tag in `X-Compass-Scope`. |
| `POST /api/search` | Interpret a fictional request in `text` (1–600 characters). |
| `POST /api/action` | Apply an available `action` and optional `value`, such as `plan` and `ppo`. |
| `GET /api/saved/{site}` | Recheck a bookmarked office against the active plan and return dated reports. |
| `GET /api/history` | Read this session’s event history. |
| `POST /api/eval` | Run a separate seeded simulation with `scenario`, `seed` and `n` of 250 or 1,000. |
| `GET /api/health` | Check service and database availability. |

Use JSON, keep the session cookie and echo the scope tag. Both search and action require the current integer `revision` and a fresh UUID `key`. After a lost reply, resend the identical command. The server returns the current view with `replayed` set and writes nothing twice. A stale revision or reused key with different data returns 409. Refresh the view before deciding whether to make a new change.

SQLite stores the session snapshot and original commands in one transaction per change. A browser cookie expires after seven days. Its expiry does not delete records. Use a private window for a separate session or set `COMPASS_DB` to a fresh path before starting the single worker. Use only fictional data on localhost.
