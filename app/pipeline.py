import logging
from collections import Counter

import httpx

from app.analyzers import analyze
from app.diff import added_lines
from app.llm import ai_review
from app.models import Finding

log = logging.getLogger(__name__)
ORDER = ["critical", "high", "medium", "low", "informational"]


def rank(findings: list[Finding], added: dict[str, dict[int, str]]) -> list[Finding]:
    unique: dict[tuple, Finding] = {}
    for f in findings:
        if f.line in added.get(f.path, {}):
            unique.setdefault((f.path, f.line, f.rule, f.title), f)
    return sorted(unique.values(), key=lambda f: (ORDER.index(f.severity), f.path, f.line))


def quiet(text: str) -> str:
    """Stop model or analyzer text from mentioning (and notifying) GitHub users."""
    return text.replace("@", "@\u200b")


def publish(gh, repo: str, pr: int, sha: str, body: str, comments: list[dict]) -> None:
    marker = f"<!-- pr-sentinel:{sha} -->"
    if gh.reviewed(repo, pr, marker):
        return
    body = f"{body}\n{marker}"
    try:
        gh.review(repo, pr, sha, body, comments)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code != 422 or not comments:
            raise
        listed = "\n\n".join(f"`{c['path']}:{c['line']}` {c['body']}" for c in comments)
        gh.review(repo, pr, sha, f"{body}\n\n{listed}"[:60_000], [])


def run_review(gh, settings, repo: str, pr: int, sha: str) -> list[Finding]:
    added, contents, skipped = {}, {}, 0
    for item in gh.files(repo, pr):
        name = item["filename"]
        usable = name.endswith(".py") and item.get("patch") and item["status"] != "removed"
        if not usable or len(contents) >= 30:
            skipped += 1
            continue
        text = gh.content(repo, name, sha)
        if len(text) > 200_000:
            skipped += 1
            continue
        added[name], contents[name] = added_lines(item["patch"]), text
    findings = analyze(contents) if contents else []
    note = "AI review disabled."
    if settings.llm_api_key and contents:
        try:
            findings += ai_review(settings.llm_api_key.get_secret_value(),
                                  settings.llm_model, added, findings)
            note = "AI findings are hypotheses; please verify them."
        except Exception as exc:  # noqa: BLE001 - AI is optional
            log.warning("AI review failed: %s", type(exc).__name__)
            note = "AI review failed; static results only."
    findings = rank(findings, added)
    counts = Counter(f.severity for f in findings)
    summary = ", ".join(f"{s}: {counts[s]}" for s in ORDER if counts[s]) or "none"
    body = (f"## PR Sentinel\n{len(findings)} finding(s) ({summary}).\n\n{note}\n"
            f"Only added Python lines were checked; {skipped} file(s) skipped.")
    if len(findings) > 30:
        body += f"\nShowing 30 of {len(findings)} inline."
    comments = [{"path": f.path, "line": f.line, "side": "RIGHT",
                 "body": quiet(f"**[{f.severity}] {f.title}** ({f.source}, {f.confidence} confidence)"
                         f"\n\n{f.explanation}\n\n{f.suggestion}")}
                for f in findings[:30]]
    publish(gh, repo, pr, sha, body, comments)
    return findings
