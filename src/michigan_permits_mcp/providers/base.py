from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Protocol, runtime_checkable


@dataclass
class Permit:
    id: str
    jurisdiction: str
    type: str | None = None
    status: str | None = None
    issued_date: str | None = None
    address: str | None = None
    description: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@runtime_checkable
class PermitProvider(Protocol):
    name: str
    jurisdiction: str
    counties: list[str]
    source_url: str

    async def healthcheck(self) -> tuple[bool, str]: ...
    async def search(self, query: str | None, limit: int) -> list[Permit]: ...
    async def get(self, permit_id: str) -> Permit | None: ...
