# Florence Compass · What broke in the second round

**Decision.** Use the existing ranking engine. Put more effort into checking what the parent actually requested and making changes reversible. The largest failures in this round happened before ranking and when reusing earlier information.

## What a parent would notice

- A twenty-five minute drive used to become five. Compound number words now stay together. “Under” and “within” have distinct meanings on the whole-minute and whole-day grid.
- The tested unfamiliar insurer names now trigger a revision even when the request says PPO. Unsupported wording can still slip through. For example, a new plan name composed entirely of ordinary words may pass the vocabulary check.
- When a request contains extra wording, Florence can show the smaller set of details it understood and ask before proceeding. A recognized hard restriction requires an edit. A saved plan can be paused by a correction and stays paused through a restart.
- Saved offices use the same evidence rules as new searches. One of 19 lost-support cases previously displayed disagreement without the explicit warning. All 19 now warn, with no false warnings among the 18 remaining plan switches in that grid.
- A parent can inspect the comparison with another office, open dated reports and read a short question for the front desk. No message is sent. Estimates are synthetic.
- A lost save response offers either a retry with the original key or a read of the latest state. An old tab cannot use the browser client to replay the command under a replacement session.

## Language results

Exact means the correct outcome and, for a completed parse, the correct specialty, drive ceiling, wait ceiling, plan and priority. An incorrect completed parse means the request could enter ranking with a wrong detail, missing requirement or inappropriate intent. It does not necessarily produce a returned office. A request to revise and a request to choose a specialty count as different outcomes.

| New fictional phrasings | First exact | Incorrect completed on first pass | Retest exact | Incorrect completed on retest |
|---|---:|---:|---:|---:|
| Durations, exclusions and access needs | 29/60 | 26 | 59/60 | 0 |
| Extra service, insurer and location constraints | 15/40 | 20 | 38/40 | 0 |
| Last set, after the review step was added | 26/32 | 1 | 28/32 | 0 |

The final first-pass error involved applying Sam’s record to a request for two children. A follow-up check varied eight family phrasings, three specialties and three starting plan states. All 72 combinations stopped without returning an office or changing the active plan. Four of the 32 retest prompts still requested unnecessary edits. “Pretty please” on a two-specialty request is one example.

All these examples were authored during development. **The retests are regression checks.** They do not measure accuracy on independent parent language. First runs are recorded in `checks/round2/`. A separate 4,000-draw generator passed all cases from eight controlled patterns. Its vocabulary is too narrow to imply comparable performance on free text.

## What did the extra check cost?

I compared identical requests with the last language review enabled and disabled. The generator drew 2,048 base requests. Each received a clean version, an incidental phrase and an unsupported requirement. The same 16 phrases per class recur across many combinations, so the useful denominator for wording is 16.

| Outcome | First run without review | First run with review | With review after changes |
|---|---:|---:|---:|
| Clean requests interpreted correctly | 2,048/2,048 | 2,048/2,048 | 2,048/2,048 |
| Unsupported phrase types silently accepted | 11/16 | 1/16 | 0/16 |
| Harmless phrase types interrupted | 0/16 | 5/16 | 2/16 |

“Pediatric home care only” exposed a problem with interpreting individual words. The phrase now blocks matching. “I’m wrecked” and “had a rough night” still cost one extra confirmation. This is a real usability cost. The next independent test should collect both wrong completions and extra taps.

## Backend and client evidence

| Experiment | Observation |
|---|---|
| 600 randomized operations across three cookies | 416 committed writes, 83 exact replays, 53 stale edits and 48 invalid actions. Checked 331 displayed cards against the source rows. |
| 24 copies of a command, then 24 distinct commands at one revision | One event for the duplicate batch. One winner and 23 conflicts for the competing batch. |
| Forced process stop after commit | The plan, saved office and revision survived. Retrying the key produced no additional event. |
| 13 malformed bodies | Six originally caused an error or invalid commit. All 13 now return a client error with no revision change. |
| 3,024 combinations of plan, priority, limits, specialty and list size | 2,765 returned cards passed evidence checks. The grid included 1,422 searches with no lead. |
| JavaScript against a real local server | 14 HTML states and 113 named buttons or summaries examined. Storage and DOM stand-ins simulated reload, double taps, lost replies and stale tabs. |
| [Chromium and WebKit on GitHub Actions](https://github.com/ec1dev/florence-compass/actions/runs/50206311447) | Both engines passed ten layout checks each, including three views at 320 CSS pixels with 200% text. After the server saved an office, the browser lost the response. Retrying and reloading left one saved office in each run. |
| Eight lab scenarios | Checked 24 paired intervals against a second calculation from the same trial outcomes. Lab calls left family state unchanged. |

### Contention

Four rotated blocks per design, eight clients, 30 writes per client per block, local HTTP, 450 ms SQLite timeout. The application normally waits up to two seconds. Session creation retries are separate. Figures are medians of block medians or block p95s. They include failed writes and exclude browser rendering.

| Storage strategy | Failed writes / 960 | Median | p95 |
|---|---:|---:|---:|
| Rank inside write | 9 | 10.9 ms | 136.7 ms |
| Rank outside write | 8 | 16.6 ms | 151.9 ms |
| Coordinate writers | 0 | 47.0 ms | 80.5 ms |
| Coordinate all database access | 0 | 46.5 ms | 65.1 ms |

The selected single-worker design trades median latency for fewer timeouts and shorter tails on this machine. The first design also had four unsuccessful session starts, all retried successfully. With a simulation running, the median of three 100-search block p95s rose from 6.7 to 8.5 ms. One machine and a few blocks cannot establish a production reliability guarantee.

## What remains unchecked

The browser tests ran on Linux with simulated mobile viewports. Physical-device testing, VoiceOver and a full keyboard walkthrough remain open. There was no independent human evaluation, external model call, live directory or production deployment. Session cookies are a local demo convenience. Use fictional inputs only.

The most informative next test would be a fresh reviewer narrating a fictional request while using the app one-handed. Record any dropped requirement, whether they can tell what Florence inferred, whether they can correct it, and whether they understand that coverage still needs confirmation.
