import json
import subprocess
import sys
import tempfile
from pathlib import Path

from app.models import Finding


def _run(args: list[str], cwd: str) -> str:
    done = subprocess.run(
        [sys.executable, "-m", *args], cwd=cwd, capture_output=True, text=True, timeout=60, check=False
    )
    if done.returncode not in (0, 1):
        raise RuntimeError(f"{args[0]} failed with exit code {done.returncode}")
    return done.stdout


def analyze(files: dict[str, str]) -> list[Finding]:
    """Run static analyzers on copies of the files. PR code is never executed."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for name, text in files.items():
            target = (root / name).resolve()
            if not target.is_relative_to(root) or target.suffix != ".py":
                raise ValueError("unsafe file path")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        ruff = json.loads(_run(["ruff", "check", ".", "--isolated", "--ignore-noqa",
                                "--no-cache", "--select=E9,F,B", "--output-format=json"], tmp))
        bandit = json.loads(_run(["bandit", "-r", ".", "-f", "json", "-q", "--ignore-nosec"], tmp))
        found = [
            Finding(path=Path(r["filename"]).resolve().relative_to(root).as_posix(),
                    line=r["location"]["row"], rule=r["code"] or "syntax", severity="medium",
                    title=r["message"], explanation="Reported by Ruff.",
                    confidence="high", source="ruff")
            for r in ruff
        ]
        found += [
            Finding(path=(root / r["filename"]).resolve().relative_to(root).as_posix(),
                    line=r["line_number"], rule=r["test_id"],
                    severity=r["issue_severity"].lower(), title=r["test_name"],
                    explanation=r["issue_text"], confidence=r["issue_confidence"].lower(),
                    source="bandit")
            for r in bandit["results"]
        ]
        return found
