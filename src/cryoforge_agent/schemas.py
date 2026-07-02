from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class StageDecision:
    stage0_route_class: str
    pass_to_repair: bool
    current_stage: int
    confidence: float
    major_reasons: List[str] = field(default_factory=list)
    required_next_evidence: List[str] = field(default_factory=list)
    reference_scope_action_policy: str = ""
    rationale: str = ""


@dataclass(frozen=True)
class RegionDecision:
    sample_id: str
    init_mode: str
    region_id: str
    level1_error_class: str
    level2_error_subtype: str
    stage_id: int
    repairability_status: str
    repairability_reason: str
    allowed_actions: List[str] = field(default_factory=list)
    deferred_actions: List[str] = field(default_factory=list)
    unresolved_mask: Optional[str] = None


@dataclass(frozen=True)
class ActionOutcome:
    sample_id: str
    init_mode: str
    region_id: str
    action_name: str
    outcome_label: str
    training_label: str
    qc_version: str
    benchmark_uses_gold: bool = False
    fields: Dict[str, str] = field(default_factory=dict)


