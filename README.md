# michigan-permits-mcp

An [MCP](https://modelcontextprotocol.io) server that exposes Michigan permit
data on a per-county basis.

Michigan has no unified statewide permits API. Coverage is built
jurisdiction-by-jurisdiction via a pluggable provider system, and the server is
explicit about which of the state's 83 counties are supported and which aren't.

## What it does

- Enumerates all 83 Michigan counties and flags each as supported or not.
- Live-probes registered providers so stale dataset IDs or outages surface
  immediately rather than silently returning empty results.
- Runs free-text searches and single-permit lookups against the supported
  jurisdictions.

## Coverage today

| County    | Jurisdiction    | Source                             |
| --------- | --------------- | ---------------------------------- |
| Wayne     | City of Detroit | `data.detroitmi.gov` (Socrata)     |
| Washtenaw | City of Ann Arbor | `data.a2gov.org` (Socrata)       |

The other 81 counties report `supported: false`. Adding a new one is a single
entry in [`registry.py`](src/michigan_permits_mcp/registry.py) — see
[Adding a provider](#adding-a-provider).

## Install

Requires Python 3.10+.

```bash
pip install -e .
```

Optional: set a [Socrata app token](https://dev.socrata.com/docs/app-tokens.html)
to raise rate limits.

```bash
export SOCRATA_APP_TOKEN=your_token_here
```

## Run

The server speaks MCP over stdio.

```bash
michigan-permits-mcp
# or:
python -m michigan_permits_mcp
```

### Wire it into Claude Code

Add to your Claude Code MCP config:

```json
{
  "mcpServers": {
    "michigan-permits": {
      "command": "michigan-permits-mcp"
    }
  }
}
```

## Tools

| Tool              | Description                                                     |
| ----------------- | --------------------------------------------------------------- |
| `list_counties`   | All 83 counties with a `supported` flag and provider names.     |
| `list_providers`  | Every registered provider plus its source URL.                  |
| `check_county`    | Live-probes the providers for a county and reports reachability. |
| `search_permits`  | Free-text search across providers for a county.                 |
| `get_permit`      | Look up a single permit by ID on a named provider.              |

### Example output

`list_counties` (abbreviated):

```json
{
  "total_counties": 83,
  "supported_counties": 2,
  "unsupported_counties": 81,
  "counties": [
    { "county": "Wayne",     "supported": true,  "providers": ["detroit_building_permits"] },
    { "county": "Washtenaw", "supported": true,  "providers": ["ann_arbor_permits"] },
    { "county": "Alcona",    "supported": false, "providers": [] }
  ]
}
```

`check_county("Wayne")`:

```json
{
  "county": "Wayne",
  "supported": true,
  "providers": [
    {
      "name": "detroit_building_permits",
      "jurisdiction": "City of Detroit",
      "source_url": "https://data.detroitmi.gov/resource/but4-ky7y.json",
      "reachable": true,
      "status": "OK"
    }
  ]
}
```

## Architecture

```
src/michigan_permits_mcp/
├── counties.py          # all 83 counties + normalize()
├── registry.py          # which providers serve which counties
├── server.py            # FastMCP entry, tool definitions
└── providers/
    ├── base.py          # Permit dataclass, PermitProvider protocol
    └── socrata.py       # generic SODA client
```

A `PermitProvider` is anything with `healthcheck`, `search`, and `get` coroutines
and a `counties: list[str]` of the counties it serves. A county is "supported"
iff at least one registered provider lists it.

## Adding a provider

Most Michigan jurisdictions that publish permits do so via Socrata, so the
generic `SocrataPermitProvider` handles them with a domain, dataset ID, and a
field map. Append to `PROVIDERS` in `registry.py`:

```python
SocrataPermitProvider(
    name="grand_rapids_permits",
    jurisdiction="City of Grand Rapids",
    counties=["Kent"],
    domain="data.grandrapidsmi.gov",
    dataset_id="XXXX-XXXX",
    field_map={
        "id": "permit_number",
        "type": "permit_type",
        "status": "status",
        "issued_date": "issue_date",
        "address": "address",
        "description": "description",
    },
),
```

Run `check_county("Kent")` — if the dataset ID or field names are off, the
healthcheck will say so.

For non-Socrata sources (ArcGIS, Accela, custom portals), implement the
`PermitProvider` protocol in a new module under `providers/` and register it
the same way.

## Caveats

- Dataset IDs and field names can change; `check_county` is the source of truth.
- Some jurisdictions publish only via paginated HTML portals. Those need
  bespoke providers — not Socrata — and have been left out rather than scraped.
- There is no reliable single source for statewide environmental (EGLE/MiWaters)
  permits as a queryable API; this may be added later as a stub provider with
  links rather than structured data.
