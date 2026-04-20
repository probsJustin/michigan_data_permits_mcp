from __future__ import annotations

from .providers.base import PermitProvider
from .providers.socrata import SocrataPermitProvider


# Known Michigan jurisdictions with openly-queryable permit datasets.
#
# Coverage is deliberately sparse: there is no unified statewide permit API,
# so each jurisdiction must be onboarded individually. A county counts as
# "supported" only when at least one registered provider serves it.
#
# Dataset IDs are public identifiers but can change; the MCP tool
# `check_county` runs a live healthcheck so callers see the current state.

PROVIDERS: list[PermitProvider] = [
    SocrataPermitProvider(
        name="detroit_building_permits",
        jurisdiction="City of Detroit",
        counties=["Wayne"],
        domain="data.detroitmi.gov",
        dataset_id="but4-ky7y",
        field_map={
            "id": "permit_no",
            "type": "bld_permit_type",
            "status": "bld_permit_desc",
            "issued_date": "permit_issued",
            "address": "site_address",
            "description": "bld_type_use",
        },
    ),
    SocrataPermitProvider(
        name="ann_arbor_permits",
        jurisdiction="City of Ann Arbor",
        counties=["Washtenaw"],
        domain="data.a2gov.org",
        dataset_id="3s9f-k8pf",
        field_map={
            "id": "permit_num",
            "type": "permit_type",
            "status": "status",
            "issued_date": "issued_date",
            "address": "address",
            "description": "description",
        },
    ),
]


def providers_for_county(county: str) -> list[PermitProvider]:
    return [p for p in PROVIDERS if county in p.counties]


def get_provider(name: str) -> PermitProvider | None:
    for p in PROVIDERS:
        if p.name == name:
            return p
    return None
