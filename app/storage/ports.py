from typing import Protocol

from pydantic import JsonValue


class ProjectStore(Protocol):
    def get(self, project_id: str) -> dict[str, JsonValue] | None: ...

    def put(self, project_id: str, document: dict[str, JsonValue], *, expected_version: int) -> int: ...


class SalesWorkflowStore(ProjectStore, Protocol):
    def create_sales_import(self, project_id, document, *, token, payload_hash, compatible_payload_hashes=()) -> bool: ...

    def migrate_sales(self, document, original, *, expected_version: int) -> str: ...
