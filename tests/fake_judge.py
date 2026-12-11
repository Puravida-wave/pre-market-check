"""A stand-in for the judge's model, so the tests never touch the network.

As a program it is the "command" backend of premarket/judge/judge.py:

    python3 tests/fake_judge.py --state <folder> [--lenient | --strict]

It reads the request as JSON on stdin and prints the reply as JSON on stdout. What it grades is driven by the draft.
With no marker it uses a few plain rules (a subject, a file:line, the section headings) so that a good draft passes
and a bad one fails; --lenient passes everything and --strict fails everything. Markers in the draft text change that:

    [[fail: a, b]]                these criteria fail
    [[votes: c=pass,fail,fail]]   criterion c gets the n-th word on the n-th call about this draft (the last one repeats)
    [[refuse]]  [[truncate]]  [[garbage]]  [[invalid]]  [[other-stop]]  [[crash]]
                                  every call fails that way: a refusal, a cut-off answer, text that is not JSON, JSON with
                                  a criterion missing, a stop reason nobody expects, a program that exits with an error
    [[call 2 refuse]]             only the second call about this draft fails that way
    [[bad-quote]]                 the quotes it gives are not in the draft

Calls are counted per draft in <state>/count/, and every request is kept in <state>/requests/, so a test can read
what the judge was sent.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

MODES = ("refuse", "truncate", "garbage", "invalid", "other-stop", "crash")


def draft_of(user):
    """The text between the <draft> tags of the user message."""
    text = user.rsplit("<draft>\n", 1)[1]
    return text[:-len("\n</draft>")] if text.endswith("\n</draft>") else text


def next_call(state, draft):
    """1 for the first call about this draft, 2 for the second, and so on. Safe when calls run side by side."""
    key = hashlib.sha1(draft.encode("utf-8")).hexdigest()[:12]
    folder = Path(state) / "count"
    folder.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        try:
            os.close(os.open(str(folder / ("%s.%d" % (key, number))), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return key, number
        except FileExistsError:
            number += 1


def failing_by_rules(draft):
    """The criteria a plain reader would fail: what the draft does not even have."""
    low = draft.lower()
    failing = set()
    if "subject" not in low:
        failing.add("subject_actionable")
    if not re.search(r"\w+\.\w+:\d+", draft):
        failing.add("facts_cited")
    if "what we think" not in low:
        failing.add("facts_apart_from_guesses")
    if "what we need from you" not in low:
        failing.add("clear_ask")
    if not re.search(r"when we recheck[^\n]*\n+\s*\S", low):
        failing.add("recheck_stated")
    return failing


def mode_for(draft, number):
    for found in re.finditer(r"\[\[(?:call (\d+) )?(%s)\]\]" % "|".join(MODES), draft):
        if found.group(1) is None or int(found.group(1)) == number:
            return found.group(2)
    return None


def verdicts_for(draft, number, ids, lenient, strict=False):
    failing = set(ids) if strict else set() if lenient else failing_by_rules(draft)
    for found in re.finditer(r"\[\[fail:([^\]]*)\]\]", draft):
        failing |= {word.strip() for word in found.group(1).split(",") if word.strip()}
    votes = {}
    for found in re.finditer(r"\[\[votes:\s*(\w+)=([^\]]*)\]\]", draft):
        votes[found.group(1)] = [word.strip() for word in found.group(2).split(",")]
    first_line = next((line.strip() for line in draft.splitlines() if line.strip()), "")
    answer = {}
    for key in ids:
        if key in votes:
            verdict = votes[key][min(number, len(votes[key])) - 1]
        else:
            verdict = "fail" if key in failing else "pass"
        quote = "this text is not in the draft" if "[[bad-quote]]" in draft else first_line[:40]
        answer[key] = {"verdict": verdict, "reason": "fake: %s %s" % (key, verdict), "quote": quote}
    return answer


def main():
    state = sys.argv[sys.argv.index("--state") + 1]
    lenient, strict = "--lenient" in sys.argv, "--strict" in sys.argv
    request = json.load(sys.stdin)
    draft = draft_of(request["user"])
    key, number = next_call(state, draft)
    folder = Path(state) / "requests"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("%s.%d.json" % (key, number))).write_text(json.dumps(request), encoding="utf-8")
    reply = {"stop_reason": "end_turn", "request_id": "fake-%s-%d" % (key, number), "model": "fake-judge-1",
             "usage": {"input_tokens": len(request["user"]) // 4, "output_tokens": 100}}
    mode = mode_for(draft, number)
    if mode == "crash":
        sys.stderr.write("the fake judge crashed on purpose\n")
        sys.exit(3)
    if mode == "refuse":
        reply["stop_reason"] = "refusal"
    elif mode == "truncate":
        reply.update(stop_reason="max_tokens", text='{"subject_actionable": {"verd')
    elif mode == "other-stop":
        reply["stop_reason"] = "pause_turn"
    elif mode == "garbage":
        reply["text"] = "I think this draft is fine."
    elif mode == "invalid":
        reply["text"] = json.dumps({"subject_actionable": {"verdict": "pass", "reason": "x", "quote": ""}})
    else:
        reply["text"] = json.dumps(verdicts_for(draft, number, list(request["schema"]["properties"]), lenient, strict))
    print(json.dumps(reply))


if __name__ == "__main__":
    main()
