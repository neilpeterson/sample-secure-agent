"""Uploads the documents in the data folder, and builds the Foundry IQ knowledge base.

data/shared      -> everyone who can use the agent can find these
data/restricted  -> only people with read access to the storage container can

It starts from nothing each time, so running it again also undoes any changes.
"""

import os
import time
from pathlib import Path

from azure.core.exceptions import HttpResponseError, ResourceNotFoundError
from azure.identity import AzureCliCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    AzureBlobKnowledgeSource,
    AzureBlobKnowledgeSourceParameters,
    AzureOpenAIVectorizerParameters,
    KnowledgeBase,
    KnowledgeSourceReference,
)
from azure.search.documents.knowledgebases.models import (
    KnowledgeSourceAzureOpenAIVectorizer,
    KnowledgeSourceIngestionParameters,
)
from azure.storage.blob import BlobServiceClient
from dotenv import load_dotenv

DATA_FOLDER = Path(__file__).parents[1] / "data"
KNOWLEDGE_BASE = "compliance-guides"
SOURCES = ("shared", "restricted")
ATTEMPTS = 10
WAIT_SECONDS = 60


def main() -> None:
    load_dotenv(os.environ.get("ENV_FILE", ".env"))
    credential = AzureCliCredential(tenant_id=os.environ["AZURE_TENANT_ID"])
    storage = BlobServiceClient(os.environ["STORAGE_ENDPOINT"], credential)
    search = SearchIndexClient(os.environ["SEARCH_ENDPOINT"], credential, api_version="2026-10-01")

    with_retries(lambda: delete_knowledge(search))
    for source in SOURCES:
        with_retries(lambda: upload(storage, source))
        with_retries(lambda: build_source(search, source))
    search.create_or_update_knowledge_base(
        KnowledgeBase(
            name=KNOWLEDGE_BASE,
            knowledge_sources=[KnowledgeSourceReference(name=source) for source in SOURCES],
        )
    )
    print(f"The knowledge base '{KNOWLEDGE_BASE}' is ready.")


def with_retries(step, attempts: int = ATTEMPTS) -> None:
    """Try again every minute, because new Azure access takes time to work."""
    for attempt in range(1, attempts + 1):
        try:
            return step()
        except (HttpResponseError, IngestionError) as error:
            waiting_for_access = isinstance(error, IngestionError) or error.status_code in (401, 403)
            if not waiting_for_access or attempt == attempts:
                raise
            print(f"Access may not be ready yet. Trying again in {WAIT_SECONDS} seconds.")
            time.sleep(WAIT_SECONDS)


def delete_knowledge(search: SearchIndexClient) -> None:
    """Remove the knowledge base first, because it uses the sources."""
    for delete, name in [
        (search.delete_knowledge_base, KNOWLEDGE_BASE),
        *((search.delete_knowledge_source, source) for source in SOURCES),
    ]:
        try:
            delete(name)
        except ResourceNotFoundError:
            pass


def upload(storage: BlobServiceClient, source: str) -> None:
    """Make the container hold exactly the files in data/<source>."""
    container = storage.get_container_client(source)
    files = {path.name: path for path in sorted((DATA_FOLDER / source).glob("*.md"))}
    if not files:
        raise SystemExit(f"There are no documents in data/{source}.")
    for blob in container.list_blobs():
        if blob.name not in files:
            container.delete_blob(blob.name)
    for name, path in files.items():
        container.upload_blob(name, path.read_bytes(), overwrite=True)
    print(f"Uploaded {len(files)} documents to '{source}'.")


def build_source(search: SearchIndexClient, source: str) -> None:
    """Create the knowledge source, and wait until its documents can be searched."""
    try:
        search.delete_knowledge_source(source)
    except ResourceNotFoundError:
        pass
    search.create_or_update_knowledge_source(
        AzureBlobKnowledgeSource(
            name=source,
            azure_blob_parameters=AzureBlobKnowledgeSourceParameters(
                connection_string=f"ResourceId={os.environ['STORAGE_ID']}/;",
                container_name=source,
                is_adls_gen2=False,
                ingestion_parameters=KnowledgeSourceIngestionParameters(
                    content_extraction_mode="minimal",
                    disable_image_verbalization=True,
                    # Search remembers which container each document came from, and
                    # checks at question time whether the person may read it.
                    ingestion_permission_options=["rbacScope"] if source == "restricted" else None,
                    embedding_model=KnowledgeSourceAzureOpenAIVectorizer(
                        azure_open_ai_parameters=AzureOpenAIVectorizerParameters(
                            resource_url=os.environ["OPENAI_ENDPOINT"],
                            deployment_name=os.environ["EMBEDDING_MODEL"],
                            model_name=os.environ["EMBEDDING_MODEL"],
                        )
                    ),
                ),
            ),
        )
    )
    wait_until_loaded(search, source)


def wait_until_loaded(search: SearchIndexClient, source: str) -> None:
    for _ in range(60):
        result = search.get_knowledge_source_status(source).last_synchronization_state
        if result:
            if result.items_updates_failed or not result.items_updates_processed:
                raise IngestionError(f"Search couldn't read the documents in '{source}'.")
            print(f"Search has loaded '{source}'.")
            return
        time.sleep(10)
    raise SystemExit(f"Search was still loading '{source}' after 10 minutes. Look at its indexer in the Azure portal.")


class IngestionError(Exception):
    """The search service couldn't load a source."""


if __name__ == "__main__":
    main()
