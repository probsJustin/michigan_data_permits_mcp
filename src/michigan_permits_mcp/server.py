from __future__ import annotations

import asyncio
import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from .counties import MICHIGAN_COUNTIES, normalize
from .registry import PROVIDERS, get_provider, providers_for_county

mcp = FastMCP("michigan-permits")


def _json(obj: Any) -> str:
    return json.dumps(obj, indent=2, default=str)


@mcp.tool()
def list_counties() -> str:
    """List all 83 Michigan counties and whether permit data is available.

    A county is "supported" when at least one provider is registered for it.
    Live reachability is not checked here — use `check_county` for that.
    """
    rows = []
    for county in MICHIGAN_COUNTIES:
        provs = providers_for_county(county)
        rows.append(
            {
                "county": county,
                "supported": bool(provs),
                "providers": [p.name for p in provs],
            }
        )
    supported = sum(1 for r in rows if r["supported"])
    return _json(
        {
            "total_counties": len(rows),
            "supported_counties": supported,
            "unsupported_counties": len(rows) - supported,
            "counties": rows,
        }
    )


@mcp.tool()
def list_providers() -> str:
    """List every registered permit-data provider with its source URL."""
    return _json(
        [
            {
                "name": p.name,
                "jurisdiction": p.jurisdiction,
                "counties": p.counties,
                "source_url": p.source_url,
            }
            for p in PROVIDERS
        ]
    )


@mcp.tool()
async def check_county(county: str) -> str:
    """Check permit-data support for a county and live-probe each provider.

    Returns `supported=false` if no provider is registered for the county.
    For registered providers, runs a reachability check against the data
    source so stale dataset IDs or outages surface immediately.
    """
    name = normalize(county)
    if name not in MICHIGAN_COUNTIES:
        return _json({"error": f"'{county}' is not a Michigan county"})
    provs = providers_for_county(name)
    if not provs:
        return _json({"county": name, "supported": False, "providers": []})
    checks = await asyncio.gather(*(p.healthcheck() for p in provs))
    return _json(
        {
            "county": name,
            "supported": True,
            "providers": [
                {
                    "name": p.name,
                    "jurisdiction": p.jurisdiction,
                    "source_url": p.source_url,
                    "reachable": ok,
                    "status": msg,
                }
                for p, (ok, msg) in zip(provs, checks)
            ],
        }
    )


@mcp.tool()
async def search_permits(county: str, query: str | None = None, limit: int = 20) -> str:
    """Search permits in a supported Michigan county.

    `query` is passed through to each provider as a free-text search. If
    omitted, recent records are returned (up to `limit`). Errors from any
    single provider are captured and returned alongside other results.
    """
    name = normalize(county)
    if name not in MICHIGAN_COUNTIES:
        return _json({"error": f"'{county}' is not a Michigan county"})
    provs = providers_for_county(name)
    if not provs:
        return _json(
            {"error": f"No permit data provider registered for {name} County"}
        )

    async def run(p):
        try:
            permits = await p.search(query, limit)
            return {"provider": p.name, "permits": [x.to_dict() for x in permits]}
        except Exception as exc:
            return {"provider": p.name, "error": f"{type(exc).__name__}: {exc}"}

    results = await asyncio.gather(*(run(p) for p in provs))
    return _json({"county": name, "query": query, "results": results})


@mcp.tool()
async def get_permit(provider: str, permit_id: str) -> str:
    """Fetch a single permit by ID from a named provider.

    Use `list_providers` to discover provider names.
    """
    p = get_provider(provider)
    if not p:
        return _json({"error": f"Unknown provider '{provider}'"})
    try:
        permit = await p.get(permit_id)
    except Exception as exc:
        return _json({"error": f"{type(exc).__name__}: {exc}"})
    if not permit:
        return _json(
            {"error": f"No permit '{permit_id}' found at {provider}"}
        )
    return _json(permit.to_dict())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
