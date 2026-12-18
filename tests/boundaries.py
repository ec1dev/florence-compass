"""Test complete synthetic dialogues, including the turn *after* clarification."""
import itertools
import json
import secrets
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import match
from system import service, read, search, change, op

SUBJECTS = (
    "Sam and his sister", "his cousin", "both kids", "Sam and my daughter",
    "my kids", "our twins", "Sam plus me", "Sam and his brother at once",
    "my second child", "our 2nd kid", "my other one", "a friend",
    "my second", "Sam + me", "our son and me", "someone else",
    "my older son", "another child", "both of my children", "a different kid",
)
ACCESS = ("with a hearing loop", "who offers in-person visits only", "with a lift",
          "with a sensory room", "with evening appointments", "who signs in ASL")
CARRIERS = ("Acorn Gold", "First Care", "Meadow Basic", "Green Pond PPO", "Clear Path Health")
WORDS = {"neuro": "a neurologist", "cardio": "a cardiologist", "allergy": "an allergist"}


def remembered(plan):
    state = match.blank()
    if plan:
        match.start(state, "neuro")
        match.advance(state, "plan", plan)
    return state


def blocked(state, text):
    match.start(state, text)
    view = match.view(state)
    assert view["stage"] == "revise" and not view["results"], text
    assert not view["search"].get("review_terms"), text


def grid(seed, draws=240):
    counts = {}
    plans = (None, *match.PLANS)
    for who, spec, plan in itertools.product(SUBJECTS, WORDS, plans):
        s = remembered(plan)
        blocked(s, f"{spec} for {who}")
        assert match.active_plan(s) == plan, who
    counts["other_person"] = len(SUBJECTS) * len(WORDS) * len(plans)
    for carrier, prompt, plan in itertools.product(CARRIERS,
            ("find a doctor who takes", "anyone who accepts", "neurologist who takes"), plans):
        s = remembered(plan)
        blocked(s, f"{prompt} {carrier}")
        assert s["search"]["plan"] is None
        match.start(s, "neuro")
        assert s["search"]["plan"] is None
    counts["carrier"] = len(CARRIERS) * 3 * len(plans)
    for need, plan in itertools.product(ACCESS, plans):
        blocked(remembered(plan), f"Find a doctor {need}")
    counts["access"] = len(ACCESS) * len(plans)
    for text in ("cardio or allergy within 2 weeks", "neuro under 20 minutes or cardio",
                 "cardio and allergy, 1 hour and 2 weeks", "neuro HMO or allergy PPO",
                 "neuro I can't wait 2 weeks", "cardio I cannot drive 30 minutes",
                 "not a neurologist in 10 minutes, find an allergist"):
        blocked(remembered("ppo"), text)

    rng = np.random.default_rng(seed)
    for _ in range(draws):
        first, second = rng.choice(list(WORDS), size=2, replace=False).tolist()
        m, w = int(rng.integers(5, 95)), int(rng.integers(1, 12))
        plan = rng.choice(plans)
        a = (f"{WORDS[first]} within {m} minutes", first, m, None)
        b = (f"{WORDS[second]} in {w} weeks", second, None, 7 * w)
        left, right = (a, b) if rng.integers(2) else (b, a)
        text = left[0] + rng.choice([" or ", " and ", "; ", " / "]) + right[0]
        for _, key, minutes, days in (a, b):
            s = remembered(plan)
            match.start(s, text)
            assert match.view(s)["stage"] == "specialty", text
            assert s["search"]["minutes"] is None and s["search"]["days"] is None
            match.advance(s, "specialty", key)
            q = s["search"]
            assert (q["specialty"], q["minutes"], q["days"], q["plan"]) == (key, minutes, days, plan), text
            for card in match.view(s)["results"]:
                assert minutes is None or card["minutes"] <= minutes
                assert days is None or card["days"] <= days
    return {**counts, "mixed_choices": 2 * draws, "seed": str(seed)}


def dialogue():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "test.sqlite"
        with service(path) as client:
            read(client)
            search(client, 0, "neuro")
            change(client, 1, "plan", "ppo")
            wrong = search(client, 2, "allergist for my second child")
            assert wrong["stage"] == "revise" and wrong["plan"] == "ppo"
            assert not wrong["search"]["plan"] and not wrong["results"]
            plan = search(client, 3, "find a doctor who takes Acorn Gold")
            assert plan["stage"] == "revise" and plan["plan_paused"] and not plan["plan"]
            for action, value in [("specialty", "neuro"), ("use_known", ""), ("plan", "ppo")]:
                attempt = client.post("/api/action", json=op(4, action=action, value=value))
                assert attempt.status_code == 422 and read(client)["revision"] == 4
            assert search(client, 4, "neuro")["stage"] == "plan"
            change(client, 5, "plan", "ppo")
            text = "neuro within 25 minutes or a cardiologist in 2 weeks"
            choice = search(client, 6, text)
            assert choice["stage"] == "specialty" and set(choice["options"]) == {"neuro", "cardio"}
            token = client.cookies["compass_session"]
        with service(path) as client:
            client.cookies.set("compass_session", token)
            assert read(client)["search"]["branches"] == choice["search"]["branches"]
            for i, (spec, minutes, days) in enumerate([("neuro", 25, None), ("cardio", None, 14)]):
                if i:
                    search(client, 8, text)
                chosen = change(client, 7 + i * 2, "specialty", spec)
                q = chosen["search"]
                assert (q["specialty"], q["minutes"], q["days"]) == (spec, minutes, days)
                assert chosen["results"] and q["query"] == text
            assert len(client.get("/api/history").json()) == 10


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else secrets.randbits(128)
    print(json.dumps(grid(seed)))
    dialogue()
