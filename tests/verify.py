"""Run against temporary sessions. The default seeds give a reproducible review."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server import app

# OS draws recorded before the corresponding evaluations.
SEEDS = {
    "language": 155303745781227287589723652651139619584,
    "utterances": 214191472694630444373904470636490617955,
    "scope": 201493847966505106322204409653995845845,
    "sequences": 158588820225303095964093088424834748615,
    "boundaries": 187138410984884969045611901354248447439,
}


def run(name, *args):
    print(f"  {name}", flush=True)
    result = subprocess.check_output([sys.executable, ROOT / "tests" / f"{name}.py",
                                      *map(str, args)], cwd=ROOT, text=True)
    return json.loads(result)


def check_phrasing():
    base = run("language", SEEDS["language"])
    samples = [
        (base["hand"], 78), (run("holdout"), 35),
        (run("utterances", "--hand"), 58), (run("probes"), 36), (run("release"), 31),
        (base["random"], 1783), (run("utterances", "--seed", SEEDS["utterances"]), 3940),
    ]
    for result, minimum in samples:
        errors = result.get("erroneous_matches", result.get("wrong_complete"))
        assert errors == 0 and result["exact"] >= minimum, result
        print(f'    {result["exact"]}/{result["n"]} exact, {errors} wrong completions')
    scope = run("scope", SEEDS["scope"])
    reviewed = scope["scores"]["with_review"]
    assert reviewed["clean"]["right_core_slots"] == scope["bases"]
    assert reviewed["unsupported"]["paused"] == scope["bases"]
    assert reviewed["unsupported"]["one_tap_offered"] == 0
    assert reviewed["harmless"]["paused"] <= 256
    print("  Dialogue boundaries", run("boundaries", SEEDS["boundaries"]))


def verify():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    schema = app.openapi()
    assert {"search", "action", "state", "saved/{site}", "history", "eval", "health"} == {
        route.removeprefix("/api/") for route in schema["paths"]
    }
    assert "branches" in schema["components"]["schemas"]["Criteria"]["properties"]
    subprocess.run([sys.executable, ROOT / "lab" / "replay.py"], cwd=ROOT, check=True)
    for script in (ROOT / "assets").glob("*.js"):
        subprocess.run(["node", "--check", script], check=True)
    check_phrasing()
    evidence = run("invariants")
    assert evidence["combinations"] == 3024 and evidence["snapshot_reproduced"]
    saved = run("saved")
    assert saved["lost_support"] > 0 and not saved["missed_explicit_warnings"] and not saved["false_alarms"]
    assert not run("invalid")["failures"]
    assert run("plan_memory")["survives_restart"]
    stats = run("system")
    assert stats["log_equals_revisions"] and stats["kill_restart_replay"]
    seq = run("sequences", SEEDS["sequences"])
    assert seq["steps"] == 600 and seq["replays"] and seq["stale"] and seq["invalid"]
    assert run("lab")["paired_intervals_checked"] == 24
    ui = run("ui")
    assert ui["screen_states"] >= 14 and all(ui["http_and_client"].values())
    print(f'Passed. {seq["steps"]} operations, {seq["cards"]} cards, {ui["screen_states"]} client views.')
    print("Some requests need extra clarification. Browser rendering is tested separately.")


if __name__ == "__main__":
    verify()
