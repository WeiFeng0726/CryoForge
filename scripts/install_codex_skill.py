from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def default_codex_skill_dir() -> Path:
    return Path.home() / ".agents" / "skills"


def main() -> int:
    parser = argparse.ArgumentParser(description="Install the CryoForge Codex skill.")
    parser.add_argument(
        "--skill-name",
        default="cryoforge-repair-agent",
        help="Skill directory name under the Codex skills directory.",
    )
    parser.add_argument(
        "--codex-skills-dir",
        type=Path,
        default=default_codex_skill_dir(),
        help="Codex skills directory. Defaults to ~/.agents/skills.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing installed skill with the same name.",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    source = repo_root / ".agents" / "skills" / "cryoforge-repair-agent"
    if not args.skill_name or Path(args.skill_name).name != args.skill_name or args.skill_name in {".", ".."}:
        parser.error("--skill-name must be a single directory name")
    target = args.codex_skills_dir / args.skill_name

    if not source.exists():
        raise SystemExit(f"Missing source skill directory: {source}")
    if target.is_symlink() or target.resolve() == source.resolve():
        parser.error("Choose a separate, non-symlink installation directory")
    if target.exists():
        if not args.force:
            raise SystemExit(
                f"Target already exists: {target}\n"
                "Re-run with --force to overwrite."
            )
        manifest = target / "SKILL.md"
        if not manifest.is_file() or "name: cryoforge-repair-agent" not in manifest.read_text(encoding="utf-8").splitlines():
            parser.error("Refusing to replace a directory that is not the CryoForge skill")
        shutil.rmtree(target)

    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    print(f"Installed CryoForge Codex skill to: {target}")
    print("Restart Codex or reload skills before using: $cryoforge-repair-agent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
