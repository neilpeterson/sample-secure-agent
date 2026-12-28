"""Keeps the findings, requests, approvals and changes, in one Azure Storage table.

Everything about one service is in one partition, so that a change and the
request it belongs to are always updated together, or not at all.

A request is pending, approved, rejected or fulfilled. This file holds the rule
that matters most: apply() works only for an approved request of the same person,
service, control and change, and only once.
"""

import os
import uuid
from datetime import datetime, timedelta, timezone

from azure.core import MatchConditions
from azure.core.exceptions import HttpResponseError, ResourceNotFoundError
from azure.data.tables import TableTransactionError, UpdateMode
from azure.data.tables.aio import TableClient

from auth import Person

EXCEPTION_DAYS = 90


class Refused(Exception):
    """A rule says no. The message is safe to show to anyone."""


class Store:
    def __init__(self, credential) -> None:
        self._table = TableClient(os.environ["TABLE_ENDPOINT"], "compliance", credential=credential)

    async def findings(self, service: str) -> list[dict]:
        rows = await self._rows(service, "finding")
        if not rows:
            raise Refused(f"There is no service called '{service}' with findings.")
        return [
            {
                "control": row["control"],
                "resource": row["resource"],
                "severity": row["severity"],
                "status": row["status"],
                "found": row["found"],
                "fix_by": row["fix_by"],
                "exception_until": row.get("exception_until") or None,
            }
            for row in rows
        ]

    async def finding(self, service: str, control: str):
        for row in await self._rows(service, "finding"):
            if row["control"] == control:
                return row
        raise Refused(f"There is no finding for {control} on a service called '{service}'.")

    async def own_requests(self, person: Person, service: str) -> list[dict]:
        rows = await self._rows(service, "request")
        return [
            {"control": row["control"], "change": row["change"], "status": row["status"]}
            for row in rows
            if row["requester_id"] == person.id
        ]

    async def create_request(self, person: Person, service: str, control: str, change: str, reason: str) -> str:
        finding = await self.finding(service, control)
        # Someone with an exception may still ask to fix it.
        if finding["status"] == "fixed" or (change, finding["status"]) == ("exception", "exception"):
            raise Refused(f"The finding for {control} on {service} already has the status '{finding['status']}'.")
        if change == "exception" and not finding["exceptions_allowed"]:
            raise Refused(f"{control} never allows an exception.")
        for row in await self._own(person, service, control, change):
            if row["status"] in ("pending", "approved"):
                return row["status"]
        await self._table.create_entity(
            {
                "PartitionKey": service,
                "RowKey": f"request-{uuid.uuid4().hex[:12]}",
                "control": control,
                "change": change,
                # Approvers see this text in a terminal, where hidden characters could change what they see.
                "reason": "".join(letter for letter in reason if letter.isprintable()),
                "status": "pending",
                "requester_id": person.id,
                "requester_name": person.name,
                "created": _now(),
            }
        )
        return "pending"

    async def pending_requests(self) -> list[dict]:
        """Every request that waits for a decision. Only for approvers."""
        rows = self._table.query_entities("status eq 'pending'")
        return [
            {
                "id": row["RowKey"],
                "service": row["PartitionKey"],
                "control": row["control"],
                "change": row["change"],
                "reason": row["reason"],
                "requested_by": row["requester_name"],
            }
            async for row in rows
        ]

    async def decide(self, approver: Person, service: str, request_id: str, decision: str) -> None:
        try:
            row = await self._table.get_entity(service, request_id)
        except ResourceNotFoundError:
            row = None
        if not row or not request_id.startswith("request-") or row["status"] != "pending":
            raise Refused("There is no such request waiting for a decision.")
        if row["requester_id"] == approver.id:
            raise Refused("You can't decide on your own request.")
        row.update(status=decision, decided_by_id=approver.id, decided_by_name=approver.name, decided=_now())
        try:
            await self._table.update_entity(row, UpdateMode.REPLACE, **_if_unchanged(row))
        except HttpResponseError as error:
            raise _changed_meanwhile(error)

    async def apply(self, person: Person, service: str, control: str, change: str) -> str:
        """Make the change, if and only if there is an approval for exactly this."""
        finding = await self.finding(service, control)
        requests = await self._own(person, service, control, change)
        approved = [row for row in requests if row["status"] == "approved" and _decided_by_someone_else(row)]
        if not approved:
            if any(row["status"] == "fulfilled" for row in requests):
                raise Refused("This change was already made. Nothing was done.")
            if any(row["status"] == "pending" for row in requests):
                raise Refused("The request is still waiting for a decision. Nothing was changed.")
            raise Refused("There is no approved request from you for this change. Nothing was changed.")

        if finding["status"] == "fixed":
            raise Refused("This is already fixed. Nothing was changed.")

        request = approved[0]
        request.update(status="fulfilled", fulfilled=_now())
        if change == "fix":
            finding["status"] = "fixed"
        else:
            finding["status"] = "exception"
            finding["exception_until"] = (datetime.now(timezone.utc) + timedelta(days=EXCEPTION_DAYS)).date().isoformat()
        try:
            await self._table.submit_transaction(
                [("update", row, {"mode": UpdateMode.REPLACE, **_if_unchanged(row)}) for row in (request, finding)]
            )
        except (HttpResponseError, TableTransactionError) as error:
            raise _changed_meanwhile(error)
        return "Marked as fixed in the compliance database." if change == "fix" else f"Exception until {finding['exception_until']}."

    async def _own(self, person: Person, service: str, control: str, change: str) -> list:
        return [
            row
            for row in await self._rows(service, "request")
            if (row["requester_id"], row["control"], row["change"]) == (person.id, control, change)
        ]

    async def _rows(self, service: str, kind: str) -> list:
        # The values are passed separately, so that they can't change the query.
        rows = self._table.query_entities(
            "PartitionKey eq @service and RowKey ge @start and RowKey lt @end",
            parameters={"service": service, "start": f"{kind}-", "end": f"{kind}."},
        )
        return [row async for row in rows]


def _decided_by_someone_else(row) -> bool:
    return bool(row.get("decided_by_id")) and row["decided_by_id"] != row["requester_id"]


def _if_unchanged(row) -> dict:
    """Refuse the update if someone changed the row after it was read."""
    return {"etag": row.metadata["etag"], "match_condition": MatchConditions.IfNotModified}


def _changed_meanwhile(error: HttpResponseError) -> Exception:
    return Refused("Someone else changed this at the same time. Try again.") if error.status_code == 412 else error


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
