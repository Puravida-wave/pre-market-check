"""The numbers behind the app's run flow: how big the day is and where the run stands, from what the run has already written.

build_data reads only what the run has written (the evidence sheet, the agent's findings, the drafts, the approvals), so it can never show
a state the engine did not set. The server puts the result in the run state under "canvas", and the app reads three things from it:
`totals` (the counts, `files` and `sent` among them), `cardHead` (the line over the flow's card) and `flow` (its one-line summary).
"""
from __future__ import annotations

from pathlib import Path

from premarket.skills.adoption import decision_standing, latest_by_draft
from premarket.core.atomic import read_json
from premarket.core.states import MUST_EXPLAIN_STATES
from premarket.core.textutil import plural


def decisions_by_draft(approvals, drafts_dir):
    """{draft name without .md: the latest decision on it}. approvals is the list in approvals.json.

    A decision counts only while its sha256 equals the sha256 of the draft file now: the same rule `usage` uses.
    A draft edited after it was decided is not in the result, so the run shows it as waiting again."""
    return {name: record.get("decision") for name, record in latest_by_draft(approvals).items()
            if decision_standing(drafts_dir, record["draft"], record.get("sha256")) == "current"}


def build_data(scenario, inputs_dir="inputs", out_dir="runs"):
    """{"cardHead", "flow", "totals"} for the run flow. None when the engine has not run yet."""
    out = Path(out_dir) / scenario
    evidence = read_json(out / "evidence.json")
    if not evidence:
        return None
    findings_doc = read_json(out / "findings.json")
    findings = findings_doc.get("findings", []) if isinstance(findings_doc, dict) else None
    drafts = sorted(p.stem for p in (out / "drafts").glob("*.md")) if (out / "drafts").is_dir() else []
    files = len(list((Path(inputs_dir) / scenario).glob("*.csv")))
    decided = decisions_by_draft(read_json(out / "approvals.json"), out / "drafts")
    approved = sum(1 for name in drafts if decided.get(name) == "approved")

    checks, markets = evidence["checks"], evidence["markets"]
    items = [item for check in checks for item in check["items"]]
    open_items = [item for item in items if item["state"] in MUST_EXPLAIN_STATES]
    flags = len(open_items) + sum(1 for item in items if item["state"] == "known_explanation")
    regions = []
    for market in markets:
        if market.get("region") and market["region"] not in regions:
            regions.append(market["region"])
    pre_open = sum(1 for market in markets if market.get("phase") == "pre_open")
    in_session = sum(1 for market in markets if market.get("phase") == "in_session")
    n_findings = len(findings) if findings is not None else 0
    return {
        "cardHead": "%s · %d pre-open · %d open" % (" / ".join(regions), pre_open, in_session),
        "flow": "%s → %s → %s → 0 sent" % (plural(files, "file"), plural(flags, "flag"),
                                          plural(n_findings, "finding") if findings is not None else "? findings"),
        "totals": {"files": files, "checks": len(checks), "items": len(items), "open": len(open_items), "flags": flags,
                   "findings": n_findings, "threads": len(evidence.get("threads") or []), "drafts": len(drafts), "approved": approved,
                   "sent": 0},
    }
