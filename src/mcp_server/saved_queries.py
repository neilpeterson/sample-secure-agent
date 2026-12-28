"""Runs the saved query of a control, for one service, in Log Analytics.

The query text comes only from the queries folder in this container. Callers
choose a control and a service, and never send query text.
"""

import os
import re
from datetime import timedelta
from pathlib import Path

from azure.monitor.query import LogsQueryStatus
from azure.monitor.query.aio import LogsQueryClient

# "LC-101.public-storage.kql" -> "LC-101": ("public-storage", the text)
QUERIES = {
    file.name.split(".")[0]: (file.name.split(".")[1], file.read_text(encoding="utf-8"))
    for file in Path(__file__).with_name("queries").glob("*.kql")
}

# The made-up logs were all loaded at one moment. The queries look back from that
# moment instead of from today, so they keep giving the same answer.
START = """
let Now = toscalar(ServiceEvents_CL | summarize max(Loaded));
let Events = ServiceEvents_CL | where Loaded == Now and Service == "{service}";
"""


class SavedQueries:
    def __init__(self, credential) -> None:
        self._logs = LogsQueryClient(credential)

    async def run(self, control: str, service: str) -> dict:
        name, text = QUERIES[control]
        # The store has already checked that this service exists. This makes sure
        # that its name can't end the text it is put into.
        if not re.fullmatch(r"[a-z0-9-]{1,40}", service):
            raise ValueError("This isn't a valid service name.")
        result = await self._logs.query_workspace(
            os.environ["SERVICE_LOGS_WORKSPACE_ID"],
            START.replace("{service}", service) + text,
            timespan=timedelta(days=30),
        )
        if result.status != LogsQueryStatus.SUCCESS:
            raise RuntimeError("The saved query failed.")
        table = result.tables[0]
        return {"query": name, "rows": [dict(zip(table.columns, map(_plain, row), strict=True)) for row in table.rows]}


def _plain(value):
    return value if isinstance(value, (int, float, str, bool, type(None))) else str(value)
