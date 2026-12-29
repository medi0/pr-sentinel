"""Run: python -m eval.run  (add --ai with LLM_API_KEY set; this costs money)."""
import os
import sys
import time

from app.analyzers import analyze
from app.llm import ai_review
from eval.cases import CASES


def main(use_ai: bool) -> None:
    hits = flagged = expected_total = clean_flagged = 0
    start = time.perf_counter()
    for name, code, expected in CASES:
        path = f"{name}.py"
        found = analyze({path: code})
        if use_ai:
            added = {path: dict(enumerate(code.splitlines(), 1))}
            model = os.getenv("LLM_MODEL", "claude-sonnet-5-6")
            found += ai_review(os.environ["LLM_API_KEY"], model, added, found)
        lines = {f.line for f in found}
        hits += len(lines & expected)
        flagged += len(lines)
        expected_total += len(expected)
        clean_flagged += bool(lines and not expected)
        print(f"{name:18} expected={sorted(expected)} flagged={sorted(lines)}")
    clean = sum(not e for _, _, e in CASES)
    print(f"\nLine-level precision: {hits}/{flagged} = {hits / max(flagged, 1):.0%}")
    print(f"Line-level recall: {hits}/{expected_total} = {hits / expected_total:.0%}")
    print(f"Clean cases flagged: {clean_flagged}/{clean}")
    print(f"Seconds per case: {(time.perf_counter() - start) / len(CASES):.2f}")


if __name__ == "__main__":
    main("--ai" in sys.argv)
