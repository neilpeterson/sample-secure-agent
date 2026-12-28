"""Searches the compliance guides in Foundry IQ, as the person who is asking.

Two identities are used on every search:
  - the agent's own identity, which is allowed to use the search service
  - the person's token, which decides which restricted documents come back
"""

import json
import os
from typing import Annotated
from urllib.parse import unquote, urlparse

from agent_framework import FunctionTool, tool
from azure.core.credentials_async import AsyncTokenCredential
from azure.search.documents.knowledgebases.aio import KnowledgeBaseRetrievalClient
from azure.search.documents.knowledgebases.models import (
    AzureBlobKnowledgeSourceParams,
    KnowledgeBaseRetrievalRequest,
    KnowledgeRetrievalMinimalReasoningEffort,
    KnowledgeRetrievalSemanticIntent,
)

SEARCH_API_VERSION = "2026-10-01"


def create_search_tool(credential: AsyncTokenCredential, user_token: str) -> FunctionTool:
    """Make a search tool that is tied to one person for one request."""

    @tool(approval_mode="never_require")
    async def search_guides(
        query: Annotated[str, "What to look for, as a full question or sentence."],
    ) -> str:
        """Search the compliance controls and troubleshooting guides. Returns passages with the name of the document each came from."""
        client = KnowledgeBaseRetrievalClient(
            endpoint=os.environ["SEARCH_ENDPOINT"],
            credential=credential,
            knowledge_base_name=os.environ["KNOWLEDGE_BASE"],
            api_version=SEARCH_API_VERSION,
        )
        async with client:
            result = await client.retrieve(
                build_request(query, os.environ["KNOWLEDGE_SOURCES"].split(",")),
                query_source_authorization=user_token,
            )
        return format_passages(result)

    return search_guides


def build_request(query: str, source_names: list[str]) -> KnowledgeBaseRetrievalRequest:
    """Ask every source for matching passages, without a model rewriting the question."""
    return KnowledgeBaseRetrievalRequest(
        intents=[KnowledgeRetrievalSemanticIntent(search=query)],
        retrieval_reasoning_effort=KnowledgeRetrievalMinimalReasoningEffort(),
        output_mode="extractiveData",
        knowledge_source_params=[
            AzureBlobKnowledgeSourceParams(knowledge_source_name=name, include_references=True)
            for name in source_names
        ],
    )


def format_passages(result) -> str:
    """Turn the search result into JSON that pairs each passage with its document."""
    documents = {
        str(reference.id): document_name(getattr(reference, "blob_url", None))
        for reference in result.references or []
    }
    passages = []
    for message in result.response or []:
        for part in message.content or []:
            for item in json.loads(part.text or "[]"):
                source = documents.get(str(item.get("ref_id")), "unknown")
                passages.append({"document": source, "text": item.get("content", "")})
    return json.dumps(passages) if passages else "No matching documents."


def document_name(blob_url: str | None) -> str:
    """'https://.../shared/a-guide.md' becomes 'a-guide.md'."""
    return unquote(urlparse(blob_url).path.rsplit("/", 1)[-1]) if blob_url else "unknown"
