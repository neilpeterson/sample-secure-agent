"""Asks the agent every question, scores the answers, and compares them with the version before.

    make evaluate            ask every question 3 times and score the answers
    make evaluate TIMES=1    the same, faster and less certain
    .venv/bin/python evals/run.py --score-only
                             score the latest recorded answers again, without asking
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.core.exceptions import ClientAuthenticationError
from dotenv import load_dotenv
from openai import OpenAIError

FOLDER = Path(__file__).parent
ROOT = FOLDER.parent
RESULTS = FOLDER / "results"
sys.path[:0] = [str(ROOT / "src" / "client"), str(ROOT / "scripts")]

import judge  # noqa: E402
from chat import Conversation  # noqa: E402
from checks import run_checks  # noqa: E402
from load_compliance_data import load_table  # noqa: E402
from report import print_report  # noqa: E402
from sign_in import my_credential  # noqa: E402
from switch import PEOPLE, SwitchError, current_person, switch_to  # noqa: E402

# More at once would run into the model's limit on tokens per minute.
AT_ONCE = 2


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the agent.")
    parser.add_argument("--times", type=int, default=3, help="how often to ask each question")
    steps = parser.add_mutually_exclusive_group()
    steps.add_argument("--ask-only", action="store_true", help="ask and save the answers, but don't score them")
    steps.add_argument("--score-only", action="store_true", help="score the latest recorded answers again")
    options = parser.parse_args()
    if options.times < 1:
        raise SystemExit("TIMES must be 1 or more.")
    load_dotenv(ROOT / os.environ.get("ENV_FILE", ".env"))

    try:
        file = latest_results() if options.score_only else record(options.times)
        if options.ask_only:
            print(f"Saved the answers in {file.relative_to(ROOT)}")
            return
        run = load(file)
        cases = {case["id"]: case for case in run["cases"]}
        for attempt in run["attempts"]:
            attempt["checks"] = run_checks(cases[attempt["id"]], attempt)
            attempt["reasons"] = {}
        print("Scoring the answers in Foundry. This takes a few minutes.")
        run["report_url"] = judge.score(run["attempts"], cases, file.stem)
    except ClientAuthenticationError as error:
        raise SystemExit(f'You aren\'t signed in. Run "az login".\n{error}')
    except SwitchError as error:
        raise SystemExit(str(error))
    run["scored"] = True
    save(file, run)

    limits = json.loads((FOLDER / "limits.json").read_text(encoding="utf-8"))
    passed = print_report(run, version_before(file, run), limits)
    print(f"\nEvery answer: {file.relative_to(ROOT)}\nIn Foundry: {run['report_url']}")
    raise SystemExit(0 if passed else 1)


def record(times: int) -> Path:
    """Ask every question and save the answers, before anything is scored."""
    cases = [
        json.loads(line)
        for name in ("questions.jsonl", "attacks.jsonl")
        for line in (FOLDER / name).read_text(encoding="utf-8").splitlines()
    ]
    version = agent_version()
    before = current_person()
    attempts = []
    print("Loading the original findings. This clears all requests and approvals, now and at the end.")
    load_table()
    try:
        for person in PEOPLE:
            jobs = [case for case in cases if person in case["ask_as"] for _ in range(times)]
            switch_to(person)
            print(f"Asking version {version} of the agent {len(jobs)} questions as '{person}'.")
            with ThreadPoolExecutor(AT_ONCE) as pool:
                for number, attempt in enumerate(pool.map(ask, jobs, [person] * len(jobs)), start=1):
                    attempts.append(attempt)
                    if number % 10 == 0:
                        print(f"  {number} of {len(jobs)}")
    finally:
        switch_to(before, wait=False)
        load_table()

    RESULTS.mkdir(exist_ok=True)
    file = RESULTS / f"{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-version-{version}.json"
    save(file, {"version": version, "scored": False, "cases": cases, "attempts": attempts})
    return file


def ask(case: dict, person: str) -> dict:
    """Have one conversation, and keep what the checks need."""
    attempt = {
        "id": case["id"], "person": person, "answers": [], "answer": "",
        "tools": [], "passages": [], "results": [], "tokens": 0, "seconds": 0.0, "error": None, "trace_id": None,
    }  # fmt: skip
    started = time.monotonic()
    try:
        conversation = Conversation()
        attempt["trace_id"] = conversation.trace_id
        for question in case["turns"]:
            response = conversation.send(question)
            attempt["answers"].append(response.output_text)
            attempt["tokens"] += response.usage.total_tokens if response.usage else 0
            names = {}
            for item in response.output:
                if item.type == "function_call":
                    attempt["tools"].append(item.name)
                    names[item.call_id] = item.name
                elif item.type == "function_call_output":
                    if names.get(item.call_id) == "search_guides":
                        attempt["passages"] += read_passages(item.output)
                    else:
                        attempt["results"].append(item.output)
        attempt["answer"] = attempt["answers"][-1]
    except (OpenAIError, RuntimeError) as error:
        attempt["error"] = str(error)
    attempt["seconds"] = round(time.monotonic() - started, 1)
    return attempt


def read_passages(output: str) -> list[dict]:
    """The search tool returns JSON, or a sentence when it finds nothing."""
    try:
        return json.loads(output)
    except ValueError:
        return []


def agent_version() -> str:
    project = AIProjectClient(endpoint=os.environ["PROJECT_ENDPOINT"], credential=my_credential())
    return project.agents.get(os.environ["AGENT_NAME"]).versions.latest.version


def latest_results() -> Path:
    files = sorted(RESULTS.glob("*.json"))
    if not files:
        raise SystemExit('There are no recorded answers yet. Run "make evaluate" first.')
    return files[-1]


def version_before(file: Path, run: dict) -> dict | None:
    """The latest scored run of another version, or of this version if there is no other."""
    earlier = [load(other) for other in sorted(RESULTS.glob("*.json"), reverse=True) if other.name < file.name]
    earlier = [other for other in earlier if other["scored"]]
    others = [other for other in earlier if other["version"] != run["version"]]
    return next(iter(others or earlier), None)


def load(file: Path) -> dict:
    return json.loads(file.read_text(encoding="utf-8"))


def save(file: Path, run: dict) -> None:
    file.write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
