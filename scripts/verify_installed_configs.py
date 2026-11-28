"""Check a non-editable installation against the checkout used to build it."""
from pathlib import Path

from cryoforge_agent.stage_policy import CONFIG_DIR
from cryoforge_agent.qc_gate import QC_GATE_POLICY
from cryoforge_agent.qc_policy import REPORTING_POLICY


def main():
    source = Path(__file__).resolve().parents[1] / "configs"
    if CONFIG_DIR.resolve() == source:
        raise SystemExit("Run this check against a wheel installation, not an editable checkout.")
    expected = sorted(source.glob("*.json"))
    if not expected or not QC_GATE_POLICY or not REPORTING_POLICY:
        raise SystemExit("Missing policy data")
    for item in expected:
        if (CONFIG_DIR / item.name).read_bytes() != item.read_bytes():
            raise SystemExit(f"Installed policy differs: {item.name}")
    print(f"Verified {len(expected)} installed policy files against the checkout.")


if __name__ == "__main__":
    main()
