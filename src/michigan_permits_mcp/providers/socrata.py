from __future__ import annotations

import os
from typing import Any

import httpx

from .base import Permit


class SocrataPermitProvider:
    """Generic provider for jurisdictions publishing permits via a Socrata Open Data API.

    Socrata SODA endpoints are structured as:
        https://{domain}/resource/{dataset_id}.json

    `field_map` maps the generic Permit fields (id, type, status, issued_date,
    address, description) to the column names used by the specific dataset.
    """

    def __init__(
        self,
        *,
        name: str,
        jurisdiction: str,
        counties: list[str],
        domain: str,
        dataset_id: str,
        field_map: dict[str, str] | None = None,
        app_token_env: str = "SOCRATA_APP_TOKEN",
    ) -> None:
        self.name = name
        self.jurisdiction = jurisdiction
        self.counties = counties
        self.domain = domain
        self.dataset_id = dataset_id
        self.field_map = field_map or {}
        self._app_token_env = app_token_env

    @property
    def source_url(self) -> str:
        return f"https://{self.domain}/resource/{self.dataset_id}.json"

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        token = os.environ.get(self._app_token_env)
        if token:
            headers["X-App-Token"] = token
        return headers

    async def healthcheck(self) -> tuple[bool, str]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    self.source_url,
                    params={"$limit": 1},
                    headers=self._headers(),
                )
        except httpx.HTTPError as exc:
            return False, f"{type(exc).__name__}: {exc}"
        if resp.status_code == 200:
            return True, "OK"
        return False, f"HTTP {resp.status_code}: {resp.text[:200]}"

    def _project(self, row: dict[str, Any]) -> Permit:
        fm = self.field_map

        def pick(key: str, *fallbacks: str) -> Any:
            src = fm.get(key, key)
            if src in row:
                return row[src]
            for fb in fallbacks:
                if fb in row:
                    return row[fb]
            return None

        pid = pick("id", "permit_number", "permit_no", "permit_num") or ""
        return Permit(
            id=str(pid),
            jurisdiction=self.jurisdiction,
            type=pick("type"),
            status=pick("status"),
            issued_date=pick("issued_date"),
            address=pick("address"),
            description=pick("description"),
            raw=row,
        )

    async def search(self, query: str | None, limit: int) -> list[Permit]:
        params: dict[str, Any] = {"$limit": max(1, min(limit, 200))}
        if query:
            params["$q"] = query
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(self.source_url, params=params, headers=self._headers())
            resp.raise_for_status()
            rows = resp.json()
        return [self._project(r) for r in rows if isinstance(r, dict)]

    async def get(self, permit_id: str) -> Permit | None:
        id_field = self.field_map.get("id", "permit_number")
        params = {id_field: permit_id, "$limit": 1}
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(self.source_url, params=params, headers=self._headers())
            resp.raise_for_status()
            rows = resp.json()
        if not rows:
            return None
        return self._project(rows[0])
