"""Gap Surgery v4 policy core.

The v4 gap workflow treats gap repair as a staged local surgery problem:
audit context, clean wrong local fragments, lock anchors, generate multiple
candidates, locally relax, then select/commit or rollback.
"""

from .classifier import classify_gap
from .planner import build_candidate_plan
from .qc_contract import qc_contract_for_plan

__all__ = ["classify_gap", "build_candidate_plan", "qc_contract_for_plan"]

