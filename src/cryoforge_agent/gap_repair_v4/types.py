from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping


@dataclass(frozen=True)
class GapClassification:
    sample_id: str
    init_mode: str
    region_id: str
    chain_id: str
    start_residue: str
    end_residue: str
    gap_class: str
    repairability_status: str
    confidence_label: str
    primary_strategy: str
    reasons: tuple[str, ...] = field(default_factory=tuple)
    evidence: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class CandidateStep:
    step_order: int
    step_name: str
    step_kind: str
    action_name: str
    expected_output: str
    rationale: str
    max_candidates: int = 1


@dataclass(frozen=True)
class GapCandidatePlan:
    sample_id: str
    init_mode: str
    region_id: str
    gap_class: str
    repairability_status: str
    confidence_label: str
    primary_strategy: str
    plan_status: str
    steps: tuple[CandidateStep, ...]
    deferred_reason: str = ""


@dataclass(frozen=True)
class GapQCContract:
    contract_name: str
    hard_gates: tuple[str, ...]
    primary_success_metrics: tuple[str, ...]
    supporting_metrics: tuple[str, ...]
    acceptance_labels: tuple[str, ...]
    rollback_labels: tuple[str, ...]

