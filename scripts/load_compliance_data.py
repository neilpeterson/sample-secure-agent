"""Puts back the made-up findings, the made-up request and the made-up logs.

It clears the compliance table first, so every request, approval and change is
gone afterwards. Logs can't be deleted, so each run adds a new set, and the saved
queries use only the newest one.
"""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
from azure.core.exceptions import HttpResponseError
from azure.data.tables import TableClient
from azure.identity import AzureCliCredential
from dotenv import load_dotenv

from load_documents import with_retries

DATA_FOLDER = Path(__file__).parents[1] / "data"
DAYS_TO_FIX = {"Critical": 2, "High": 7, "Medium": 30, "Low": 90}


def main() -> None:
    load_dotenv(os.environ.get("ENV_FILE", ".env"))
    with_retries(load_table)
    # Azure says that this role can take 30 minutes to work the first time.
    with_retries(send_logs, attempts=30)


def table_client() -> TableClient:
    """The compliance table, with your own storage role. Only the scripts and the MCP server use it."""
    credential = AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"])
    return TableClient(os.environ["TABLE_ENDPOINT"], "compliance", credential=credential)


def load_table() -> None:
    data = json.loads((DATA_FOLDER / "findings.json").read_text(encoding="utf-8"))
    today = datetime.now(timezone.utc).date()
    table = table_client()
    for row in table.list_entities(select=["PartitionKey", "RowKey"]):
        table.delete_entity(row)
    for finding in data["findings"]:
        found = today - timedelta(days=finding.pop("found_days_ago"))
        table.create_entity(
            {
                "PartitionKey": finding["service"],
                "RowKey": f"finding-{finding['control']}",
                **finding,
                "status": "open",
                "found": found.isoformat(),
                "fix_by": (found + timedelta(days=DAYS_TO_FIX[finding["severity"]])).isoformat(),
            }
        )
    for number, request in enumerate(data["requests"], start=1):
        table.create_entity(
            {
                "PartitionKey": request["service"],
                "RowKey": f"request-made-up-{number}",
                **request,
                "status": "pending",
                "requester_id": f"made-up-{number}",
                "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
        )
    print(f"Loaded {len(data['findings'])} findings and {len(data['requests'])} made-up request.")


def send_logs() -> None:
    now = datetime.now(timezone.utc)
    rows = []
    for line in (DATA_FOLDER / "logs.jsonl").read_text(encoding="utf-8").splitlines():
        event = json.loads(line)
        time = now - timedelta(hours=event.pop("hours_ago"))
        rows.append(
            {"TimeGenerated": now.isoformat(), "Loaded": now.isoformat(), "Time": time.isoformat()}
            | {name.capitalize(): value for name, value in event.items()}
        )
    token = AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"]).get_token("https://monitor.azure.com/.default")
    response = requests.post(
        f"{os.environ['SERVICE_LOGS_ENDPOINT']}/dataCollectionRules/{os.environ['SERVICE_LOGS_RULE_ID']}"
        "/streams/Custom-ServiceEvents_CL?api-version=2023-01-01",
        headers={"Authorization": f"Bearer {token.token}"},
        json=rows,
        timeout=60,
    )
    if not response.ok:
        error = HttpResponseError(f"Azure Monitor refused the log rows: {response.text}")
        error.status_code = response.status_code
        raise error
    print(f"Sent {len(rows)} log rows. They can take 15 minutes to show up in the saved queries.")


if __name__ == "__main__":
    main()
