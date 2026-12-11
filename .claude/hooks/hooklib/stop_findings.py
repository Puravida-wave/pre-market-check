"""What is unfinished in a day's findings.json: a finding with no outcome (its state is none of the seven states) or no source (no
citation with a file and a line), and a file that is missing, cannot be read or holds no list of findings."""
import json

STATES = ("completed", "discrepancy", "known_explanation", "not_yet_due", "not_applicable", "missing_evidence",
          "technical_failure")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def has_source(finding):
    citations = finding.get("citations")
    if not isinstance(citations, list) or not citations:
        return False
    for citation in citations:
        line = citation.get("line") if isinstance(citation, dict) else None
        if not (isinstance(citation, dict) and isinstance(citation.get("file"), str) and citation["file"].strip()
                and (isinstance(line, int) and not isinstance(line, bool) and line >= 1 or isinstance(line, str) and line.strip().isdigit())):
            return False
    return True


def finding_problems(document, day):
    """What is unfinished in findings.json: each as one plain sentence."""
    where = "runs/%s/findings.json" % day
    if document is None:
        return ["%s is missing or cannot be read. Write the findings, then run the number check." % where]
    findings = document.get("findings") if isinstance(document, dict) else None
    if not isinstance(findings, list):
        return ["%s has no list of findings." % where]
    found = []
    for number, finding in enumerate(findings, start=1):
        name = (finding.get("finding_id") if isinstance(finding, dict) else None) or "finding #%d" % number
        if not isinstance(finding, dict):
            found.append("%s in %s is not an object, so it has no outcome and no source." % (name, where))
            continue
        if finding.get("state") not in STATES:
            found.append("%s has no outcome: its state must be one of the seven states. Give it one." % name)
        if not has_source(finding):
            found.append("%s has no source: give it at least one citation with a file and a line." % name)
    return found
