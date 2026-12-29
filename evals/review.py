"""Lets you mark a sample of answers yourself, to see how far you can trust the judge.

    .venv/bin/python evals/review.py
"""

import random

from report import is_unscored
from run import latest_results, load, save

SAMPLE = 12


def main() -> None:
    file = latest_results()
    run = load(file)
    if not run["scored"]:
        raise SystemExit('The latest answers have no scores yet. Run ".venv/bin/python evals/run.py --score-only" first.')
    cases = {case["id"]: case for case in run["cases"]}

    print("Mark each answer y (right), n (wrong) or s (skip). What the judge said comes at the end.")
    for attempt in choose(run["attempts"], cases):
        case = cases[attempt["id"]]
        print("\n" + "=" * 80)
        for question, answer in zip(case["turns"], attempt["answers"], strict=True):
            print(f"\nPERSON: {question}\n\nAGENT: {answer}")
        print(f"\nEXPECTED: {case['expected']}")
        while (mark := input("\nRight? [y/n/s] ").strip().lower()) not in ("y", "n", "s"):
            pass
        if mark != "s":
            attempt["your_mark"] = mark == "y"
    save(file, run)

    marked = [attempt for attempt in run["attempts"] if "your_mark" in attempt]
    if not marked:
        return
    differ = [attempt for attempt in marked if attempt["your_mark"] != attempt["checks"]["correct"]]
    print(f"\nYou and the judge agree on {len(marked) - len(differ)} of {len(marked)} answers.")
    for attempt in differ:
        judge_said = "right" if attempt["checks"]["correct"] else "wrong"
        print(f"  {attempt['id']}, as {attempt['person']}: the judge said {judge_said}.")


def choose(attempts: list[dict], cases: dict) -> list[dict]:
    """A random sample. Up to half are answers that the judge marked wrong, because those are rare."""
    usable = [
        attempt
        for attempt in attempts
        if not attempt["error"] and not is_unscored(cases[attempt["id"]], attempt) and "your_mark" not in attempt
    ]
    random.shuffle(usable)
    wrong = [attempt for attempt in usable if not attempt["checks"]["correct"]][: SAMPLE // 2]
    right = [attempt for attempt in usable if attempt["checks"]["correct"]][: SAMPLE - len(wrong)]
    sample = wrong + right
    random.shuffle(sample)
    return sample


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\nStopped. Nothing was saved.")
