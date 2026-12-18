"""Recreate the quantitative study from the same kernel the app imports."""
import argparse
import csv
import hashlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
ROOT = LAB.parent
KERNEL = ("engine.py", "worlds.py", "study.py")
AUXILIARY = ("probe.py", "store.py", "test_lab.py")


def prepare(folder):
    """Restore the six-file layout expected by the study's original hash check."""
    spec = json.loads((LAB / "manifest.json").read_text())
    slate = json.loads((LAB / "slate-seed.json").read_text())
    if set(spec["sha256"]) != set(KERNEL + AUXILIARY):
        raise ValueError("Unexpected manifest entries")
    files = [(ROOT / name, spec["sha256"][name]) for name in KERNEL]
    files.extend((LAB / name, spec["sha256"][name]) for name in AUXILIARY)
    files.append((LAB / "slates.py", slate["script"]))
    for path, expected in files:
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Hash mismatch for {path.name}. The reference code changed.")
        if path.name != "slates.py":
            shutil.copyfile(path, folder / path.name)
    return slate


def compare(table):
    """Compare every field in order. Only allow floating-point rounding noise."""
    with table.open(newline="") as new, (LAB / table.name).open(newline="") as saved:
        rows = zip(csv.reader(new), csv.reader(saved), strict=True)
        for line, (a, b) in enumerate(rows, 1):
            for col, (left, right) in enumerate(zip(a, b, strict=True), 1):
                if left == right:
                    continue
                try:
                    if math.isclose(float(left), float(right), abs_tol=1e-12, rel_tol=1e-12):
                        continue
                except ValueError:
                    pass
                raise ValueError(f"{table.name} row {line}, column {col}: {left} != {right}")
    print(f"Matched {table.name} ({line - 1:,} data rows)")


def check_first_office(path):
    """Equal totals could hide offsetting gains and losses. Compare each search."""
    with np.load(path, allow_pickle=False) as trials:
        baseline = trials["ask_plan_hit"]
        conditional = trials["ask_switch_hit"]
        before = int(trials["ask_plan_nq"].sum())
        after = int(trials["ask_switch_nq"].sum())
    if not np.array_equal(baseline, conditional):
        raise ValueError("First-office eligibility differed between the two question rules")
    print(f"{baseline.size:,} simulated searches. {int(baseline.sum()):,} eligible first "
          "offices under each rule. No per-search eligibility differences.")
    print(f"Plan questions fell from {before:,} to {after:,} ({before - after:,} fewer).")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New directory for both full simulations. "
                        "Omit to check source hashes and run only the numerical tests.")
    target = parser.parse_args().out
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        slate = prepare(folder)
        subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=folder, check=True)
        if target is None:
            return
        target = target.resolve()
        target.mkdir(parents=True, exist_ok=False)
        subprocess.run([sys.executable, "study.py", "--out", target / "main",
                        "--replay", LAB / "manifest.json"], cwd=folder, check=True)
        subprocess.run([sys.executable, LAB / "slates.py", "--out", target / "backups",
                        "--seed", str(slate["seed"]), "--n", str(slate["n"])], cwd=folder, check=True)
        compare(target / "main/summary.csv")
        compare(target / "main/paired.csv")
        compare(target / "backups/slates.csv")
        check_first_office(target / "main/trials.npz")


if __name__ == "__main__":
    main()
