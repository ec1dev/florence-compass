# <img src="assets/mark.svg" width="30" height="30" alt=""> Florence Compass

**Which pediatric office should I call in the morning?** Compass compares nearby specialists, shows parents the dated reports behind each choice and gives them questions to ask on the call.

**Before the offices open** · 65 seconds · Unmute for narration

https://github.com/user-attachments/assets/c3af0005-ed59-47b0-a784-060a032895cb

[Run locally](#run-locally) · [Design and architecture](BUILD.md) · [Study](lab/README.md) · [Tests](tests/README.md)

## A question worth skipping

Dana wants a heart doctor who can see her seven-year-old soon. Compass checks 29 offices. Both Juniper plans put Willow Falls first, so Dana can leave her insurance card in her bag.

When Dana asks for a backup, the plan changes the answer. **Meadow Landing** comes next for the PPO. **Cedar Landing** comes next for the HMO. Compass shows her that difference before asking. If she’s unsure, she can stick to offices with evidence for both plans.

<details>
<summary>See the search on a phone</summary>

![Willow Falls has a 23-minute drive and an estimated 11-day wait. The next screen shows how the plan changes the backup. The saved office includes questions Dana can copy.](.github/compass.png)

</details>

## Run locally

Use Python 3.12. The mobile web app runs on FastAPI and SQLite without API keys. The directory has **108 fictional offices** across three specialties. Use made-up details only. Compass never calls or sends messages.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8000 --workers 1
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1`.

1. Open [Compass](http://127.0.0.1:8000/) in a fresh browser session. Tap **A heart doctor who can see Sam soon**, then **See backup options** and **Juniper PPO**.
2. Save Willow Falls. Reload and open **Saved**. Check the dates under **Where this came from** and copy the call questions. Sam’s name stays out of the text.
3. Try `neuro within 25 minutes or a cardiologist in 2 weeks`. Choose a specialty and check which limit carries over. [More cases to try](tests/README.md#try-to-break-it-by-hand).

## Why the plan question works this way

Compass [weighs reports by source and age](lab/MATH.md), separately for insurance and new patients. It can withhold a weak lead. I tested when a missing plan was worth asking about on the same 100,000 simulated searches.

| Rule | Questions asked | Eligible first offices |
| --- | ---: | ---: |
| Ask for every missing plan | 59,889 | 69,586 |
| Ask if the first office changes | 44,858 | 69,586 |

That’s **15,031 fewer questions**. Both rules succeeded and failed on exactly the same searches. Here, eligibility means accepting the exact plan and new patients in the simulation.

A separate 20,000-search experiment exposed a flaw. Applying that rule to backups reduced the share of lists with any eligible office from 83.295% to 82.410%. **Compass now compares every requested position.** That restored 83.295% in that experiment.

[Run a small simulation](http://127.0.0.1:8000/eval) · [Reproduce all 420,000 searches](lab/README.md) · [Read the paper](lab/Compass-research.pdf)
