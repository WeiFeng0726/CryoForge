"""Canonical staged repair policy package."""

from .stage_policy import (
    FORMAL_STAGE0_PASS_ROUTES,
    ROUTE_PREFLIGHT_ACTIONS,
    REPAIR_ACTIONS,
    stage_for_action,
    stage_for_region,
)

__all__ = [
    "FORMAL_STAGE0_PASS_ROUTES",
    "ROUTE_PREFLIGHT_ACTIONS",
    "REPAIR_ACTIONS",
    "stage_for_action",
    "stage_for_region",
]


