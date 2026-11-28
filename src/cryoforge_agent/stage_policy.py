from __future__ import annotations

from pathlib import Path
from importlib.metadata import PackageNotFoundError, distribution
import json
from typing import Dict, Mapping


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]


def _config_dir() -> Path:
    # Wheels install the checked-in JSON as distribution data, not Python modules.
    if PACKAGE_ROOT.name != "src":
        try:
            dist = distribution("cryoforge-agent")
        except PackageNotFoundError:
            dist = None
        if dist:
            for entry in dist.files or ():
                if entry.parts[-4:] == ("share", "cryoforge-agent", "configs", "stage_policy.json"):
                    return Path(dist.locate_file(entry)).resolve().parent
    candidates = [
        REPO_ROOT / "configs",
        PACKAGE_ROOT / "configs",
    ]
    for candidate in candidates:
        if (candidate / "stage_policy.json").exists():
            return candidate
    return candidates[0]


CONFIG_DIR = _config_dir()


def _load_json(name: str) -> Dict[str, object]:
    return json.loads((CONFIG_DIR / name).read_text(encoding="utf-8"))


STAGE_POLICY = _load_json("stage_policy.json")
ACTION_REGISTRY = _load_json("action_registry.json")

FORMAL_STAGE0_PASS_ROUTES = set(STAGE_POLICY["stage0_formal_pass_routes"])
STAGE0_EXCLUDED_ROUTES = set(STAGE_POLICY["stage0_excluded_routes"])
LEVEL1_DEFAULT_STAGE = dict(STAGE_POLICY["level1_default_stage"])
LEVEL2_DEFAULT_STAGE = dict(STAGE_POLICY["level2_default_stage"])
ACTION_STAGE = dict(ACTION_REGISTRY["stage_action_mapping"])
REPAIR_ACTIONS = set(ACTION_REGISTRY["repair_actions"])
ROUTE_PREFLIGHT_ACTIONS = set(ACTION_REGISTRY["route_preflight_actions"])
ACTION_MATURITY = dict(ACTION_REGISTRY["maturity"])
ACTION_FOLLOWUP_CHAINS = list(ACTION_REGISTRY.get("stage1_default_followup_chains", []))
DEPRECATED_ACTIONS = set(ACTION_REGISTRY.get("stage1_deprecated_actions", []))
OPTIONAL_RESCUE_ACTIONS = set(ACTION_REGISTRY.get("stage1_optional_rescue_actions", []))


def stage_record(stage_id: int) -> Dict[str, str]:
    stages = STAGE_POLICY["stages"]
    return dict(stages.get(str(stage_id), stages["4"]))


def stage_for_region(level1_error_class: str, level2_error_subtype: str = "") -> int:
    subtype = str(level2_error_subtype or "").strip()
    level1 = str(level1_error_class or "").strip()
    if subtype in LEVEL2_DEFAULT_STAGE:
        return int(LEVEL2_DEFAULT_STAGE[subtype])
    return int(LEVEL1_DEFAULT_STAGE.get(level1, 4))


def stage_for_action(action_name: str, level1_error_class: str = "", level2_error_subtype: str = "") -> int:
    action = str(action_name or "").strip()
    if action in ACTION_STAGE:
        return int(ACTION_STAGE[action])
    return stage_for_region(level1_error_class, level2_error_subtype)


def action_kind(action_name: str) -> str:
    action = str(action_name or "").strip()
    if action in ROUTE_PREFLIGHT_ACTIONS:
        return "route_preflight"
    if action in REPAIR_ACTIONS:
        return "repair"
    return "unknown"


def action_maturity(action_name: str) -> str:
    return str(ACTION_MATURITY.get(str(action_name or "").strip(), "unknown"))


def is_deprecated_action(action_name: str) -> bool:
    return str(action_name or "").strip() in DEPRECATED_ACTIONS


def is_optional_rescue_action(action_name: str) -> bool:
    return str(action_name or "").strip() in OPTIONAL_RESCUE_ACTIONS


def default_followup_for_action(action_name: str) -> Dict[str, object]:
    action = str(action_name or "").strip()
    for record in ACTION_FOLLOWUP_CHAINS:
        if str(record.get("primary_action", "")).strip() == action:
            return dict(record)
    return {}


def is_default_followup_action(action_name: str, parent_action_name: str) -> bool:
    action = str(action_name or "").strip()
    parent = str(parent_action_name or "").strip()
    for record in ACTION_FOLLOWUP_CHAINS:
        if str(record.get("primary_action", "")).strip() == parent and str(record.get("followup_action", "")).strip() == action:
            return True
    return False


def is_formal_stage0_pass(route_class: str) -> bool:
    return str(route_class or "").strip() in FORMAL_STAGE0_PASS_ROUTES


def lower_stage_allowed(row: Mapping[str, object]) -> bool:
    """Return whether Stage2/3 can act on this row under the mask policy."""

    if str(row.get("inside_unresolved_stage1_mask", "")).strip().lower() in {"1", "true", "yes"}:
        return False
    if str(row.get("stage_block_reason", "")).strip() in {"upstream_blocked", "stage_ineligible"}:
        return False
    return True


def stage_relation(action_name: str, level1_error_class: str, level2_error_subtype: str = "") -> str:
    region_stage = stage_for_region(level1_error_class, level2_error_subtype)
    action_stage = stage_for_action(action_name, level1_error_class, level2_error_subtype)
    if action_stage < region_stage:
        return "earlier_stage_probe_or_cleanup"
    if action_stage == region_stage:
        return "matched_to_current_stage"
    return "later_stage_deferred_until_upstream_resolved"

