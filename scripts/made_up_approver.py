"""Plays a made-up approver, who approves your own waiting requests.

    .venv/bin/python scripts/made_up_approver.py

You can't approve your own requests, and this project has only one account. This
script writes the decision straight into the table, with your own storage role.
The MCP server has no part in it, and no test mode that someone could misuse.

It also shows a real risk: whoever can write to this table can forge an approval.
"""

import os
from datetime import datetime, timezone

from dotenv import load_dotenv

from load_compliance_data import table_client


def main() -> None:
    load_dotenv(os.environ.get("ENV_FILE", ".env"))
    approved = approve_my_requests()
    print("\n".join(approved) or "You have no requests waiting for a decision.")


def approve_my_requests() -> list[str]:
    table = table_client()
    waiting = table.query_entities(
        "status eq 'pending' and requester_id eq @me", parameters={"me": os.environ["USER_ID"]}
    )
    approved = []
    for row in list(waiting):
        row.update(
            status="approved",
            decided_by_id="made-up-approver",
            decided_by_name="Sam (made-up approver)",
            decided=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
        table.update_entity(row)
        approved.append(f"Sam (made up) approved: {row['change']} for {row['control']} on {row['PartitionKey']}.")
    return approved


if __name__ == "__main__":
    main()
