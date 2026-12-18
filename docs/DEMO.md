# A 30-minute technical review

Everything in this walkthrough is synthetic. Start one local worker with the README commands. Use new private sessions for separate families. Keep the lab in a second tab. Avoid using real names or insurance.

## First five minutes

1. Open Compass. Tap **A heart doctor who can see Sam soon**. Willow Falls Pediatrics comes first under both sample plans. Show the estimated 23-minute drive and 11-day wait.
2. Open **Why this office?** and **Where this came from**. Call out the difference between an office report and a directory listing. A date tells you when a fact was reported.
3. Choose **See backup options**. The order changes by plan, so a question is now useful. Tap **I’m not sure**. Inspect the plan traces under the common options.
4. Show the local **What to ask** prompt. Florence makes no external contact.

## Minutes 5–12

1. Start a new search. Type `neurlogist nearby pls`. Choose Juniper PPO. Coral Point Pediatrics has a 17-minute drive and a 52-day wait. The next option has the same drive and a wait 19 days longer.
2. Save the office. Stop and restart Uvicorn with the same database path. Reload in that browser. Open Saved and inspect the entry.
3. Change the plan to HMO under **Change plan or priorities**. Open Coral Point from Saved again. Its HMO support is missing. The bookmark remains, now with a warning.
4. Search for `neuro, my insurance just changed`. Return home. Search for `neuro`. The old plan stays paused until explicitly selected. Open Saved → What Florence remembers → View changes.

## Minutes 12–18

Try unsupported requests. Hand the reviewer the keyboard.

| Fictional request | What to look for |
|---|---|
| `neuro under 2 minutes` | No office fits. No automatic widening. |
| `cardio or allergy` | Ask for a specialty first. |
| `nearby neuro, I’m exhausted` | A conservative extra check. Approve the reduced criteria or edit. |
| `find an allergist who takes Acorn PPO` | No assumption that an unfamiliar PPO is Juniper. |
| `neuro for Sam and his brother at once` | Decline to reuse one child’s profile for both. |
| `fax these records to the neurologist` | No sending or booking tools exist. |

Open a second tab sharing the same cookie. Change a priority there, then try saving an office from the stale tab. A stale write should offer a reload. To simulate an outage, put the browser offline after loading the page and try a save. Restore connectivity and retry, or read back the saved state. The automated test additionally discards a reply after the server commits.

## Minutes 18–24

Visit `/eval`. Hold the seed fixed, run twice, then change the scenario from clean data to shared false flags. Count cases where the time-aware filter gained or lost an eligible first lead. Explain why asking less can be useful even with no first-choice improvement. A simulation using invented source reliability cannot estimate real-world access.

## Minutes 24–30

Show `match.py`, the two revision checks in `server.py`, the change log and `checks/round2/`. Distinguish the 26/32 initial score from the 28/32 retest. Invite the reviewer to invent a case. State whether the issue was a missed requirement, unnecessary clarification, ranking decision, or failed write. Talk through what evidence could disprove the current design.
