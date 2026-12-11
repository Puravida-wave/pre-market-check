"""What the engine's checkers of a run wrote, as GET /evals, POST /tests/path and GET /morning send it: the path check's result
(runs/<day>/path.json, premarket/review/path.py) with the lines of the guard's log it rests on (runs/.activity.jsonl, written by
.claude/hooks/guard.py `activity_record`), the AI judge's result (runs/<day>/judge.json, premarket/judge/judge.py) and its marks on one
draft
(runs/<day>/drafts/<owner>.marks.json), and what people marked and how far the judge agrees with them (desk/sources/marks.py).
Each is the file as its writer writes it: a key the writer leaves out when it has no value is absent, and a field a reader takes with
`.get` is nullable."""
from __future__ import annotations

from typing import Annotated, Literal, NotRequired

from pydantic import Strict, StrictInt, with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, Number

Verdict = Literal["pass", "fail"]
CalibrationStatus = Literal["uncalibrated", "calibrated", "below_threshold"]
DraftGraded = Literal["graded", "error"]
LinePair = Annotated[tuple[StrictInt, StrictInt], Strict(False)]
"""Two line numbers, the first and the last: a list of two in the file (a tuple is not one under strict), each a whole number."""


# ---- the path check ----------------------------------------------------------------------------------------------------------------------
@with_config(STRICT)
class GuardLine(TypedDict):
    """A line of the guard's log with its line number in the file. `tool` is null for a call the hook could not name; `reason` says why the
    guard stopped it; `agent` is the specialist that made the call or the helper a hand-off went to. The rest are there only when the call
    has them: the helper's id and type, the call's id, the helper handed to and why, the file and the place a write lands, the pattern."""

    line: int
    ts: str
    session: str | None
    session_id: str | None
    tool: str | None
    summary: str
    blocked: bool
    reason: str | None
    agent: str | None
    agent_id: NotRequired[str]
    agent_type: NotRequired[str]
    call_id: NotRequired[str]
    subagent_type: NotRequired[str]
    description: NotRequired[str]
    path: NotRequired[str]
    resolved: NotRequired[str]
    pattern: NotRequired[str]


@with_config(STRICT)
class PathCheckLine(TypedDict):
    """A line of the path check. `passed` null is information only, neither a pass nor a fail."""

    id: str
    label: str
    passed: bool | None
    detail: str
    evidence: list[GuardLine]


@with_config(STRICT)
class PathSummary(TypedDict):
    """How many lines of the path check passed, failed, and are information only."""

    passed: int
    failed: int
    informational: int


@with_config(STRICT)
class RepeatedCall(TypedDict):
    """A call the run made more than once: the tool, the call in words, and how many times."""

    tool: str
    summary: str
    count: int


@with_config(STRICT)
class OwnWrite(TypedDict):
    """A file of its own the run wrote again, and how many times."""

    path: str
    count: int


@with_config(STRICT)
class PathBudget(TypedDict):
    """What the run used against what it may: its calls, its minutes, the calls it repeated and its own files it wrote again."""

    tool_calls: int
    max_tool_calls: int
    minutes: Number
    max_minutes: Number
    max_repeats: int
    repeats: list[RepeatedCall]
    own_writes: list[OwnWrite]


PathResult = with_config(STRICT)(TypedDict("PathResult", {
    "scenario": str,
    "session": str,
    "session_rule": str,
    "from": str | None,
    "to": str | None,
    "checked_at": str,
    "calls": int,
    "sessions_for_day": int,
    "log_lines": LinePair,
    "checks": list[PathCheckLine],
    "summary": PathSummary,
    "blocked_calls": list[GuardLine],
    "budget": PathBudget,
    "stop_holds": int,
}))
PathResult.__doc__ = """runs/<day>/path.json as the path check wrote it: the session it judged and why, the first and the last line of the
log it judged, its lines, the calls the guard stopped, the budget, and how often the stop check held the run."""


# ---- the AI judge ------------------------------------------------------------------------------------------------------------------------
Votes = with_config(STRICT)(TypedDict("Votes", {"pass": int, "fail": int}))
Votes.__doc__ = """How many of the judge's runs said pass and how many fail."""


@with_config(STRICT)
class JudgeGrade(TypedDict):
    """One question about one draft: the majority verdict (`split` when there is none), the votes, whether every run agreed, a reason and
    a quote the draft really holds ("" when none does)."""

    id: str
    verdict: Literal["pass", "fail", "split"]
    votes: Votes
    unanimous: bool
    reason: str
    quote: str


CallError = with_config(STRICT)(TypedDict("CallError", {"class": str, "message": str}))
CallError.__doc__ = """Why a call of the judge gave no grade: the kind of failure and one sentence."""


@with_config(STRICT)
class JudgeError(CallError):
    """A run of the judge that gave a draft no grade, and why."""

    run: int


@with_config(STRICT)
class JudgeDraft(TypedDict):
    """The judge's grades of one draft. `sha256` is the text that was graded: the draft's own only while it is unchanged."""

    name: str
    sha256: str
    status: DraftGraded
    results: list[JudgeGrade]
    passed_all: bool
    runs_ok: int
    errors: list[JudgeError]


@with_config(STRICT)
class JudgeCalibration(TypedDict):
    """Whether the judge agrees with people well enough to read its grades as more than advice, by the calibration in force now."""

    status: CalibrationStatus
    overall_agreement: Number | None
    labelled_drafts: int
    checked_at: str | None
    reason: str


@with_config(STRICT)
class JudgeCriterion(TypedDict):
    """A question of the rubric: its id and the question the judge answers of each draft."""

    id: str
    question: str


@with_config(STRICT)
class JudgeSummary(TypedDict):
    """What the judge made of the day's drafts: how many it graded, how many passed every question, failed one or split, and how many
    it could not grade."""

    drafts: int
    graded: int
    passed_all: int
    failed: int
    errors: int
    split: int


@with_config(STRICT)
class JudgeUsage(TypedDict):
    """What the judge's calls to the model cost in requests and tokens."""

    requests: int
    input_tokens: int
    output_tokens: int


@with_config(STRICT)
class Tokens(TypedDict):
    """The tokens one call of the judge to the model used."""

    input_tokens: int
    output_tokens: int


@with_config(STRICT)
class RawVerdict(TypedDict):
    """What the model said of one question, as it said it."""

    verdict: Verdict
    reason: str
    quote: str


@with_config(STRICT)
class JudgeCall(TypedDict):
    """One call of the judge to the model, as a record. `raw` is the verdicts by question when the call was `ok`; for a failed one, the
    model's text when it gave one that could not be used, else null, and `error` says what failed."""

    draft: str
    run: int
    input_sha256: str
    request_id: str | None
    model: str | None
    stop_reason: str | None
    status: Literal["ok", "error"]
    usage: Tokens
    raw: dict[str, RawVerdict] | str | None
    error: NotRequired[CallError]


@with_config(STRICT)
class JudgeFile(TypedDict):
    """runs/<day>/judge.json as the judge wrote it: advice, never a result. `definition` is the judge's brief, where its model is pinned."""

    scenario: str
    judged_at: str
    advisory: Literal[True]
    backend: Literal["claude-code", "command"]
    model: str
    definition: str
    runs: int
    rubric_version: str
    rubric_sha256: str
    prompt_sha256: str
    calibration: JudgeCalibration
    criteria: list[JudgeCriterion]
    drafts: list[JudgeDraft]
    summary: JudgeSummary
    usage: JudgeUsage
    calls: list[JudgeCall]


@with_config(STRICT)
class DraftMarks(TypedDict):
    """The judge's marks on one draft, beside it: runs/<day>/drafts/<owner>.marks.json. Advice only: a person decides."""

    draft: str
    sha256: str
    judged_at: str
    model: str
    advisory: Literal[True]
    status: DraftGraded
    passed_all: bool
    results: list[JudgeGrade]
    errors: list[JudgeError]
    note: str


# ---- what people marked ------------------------------------------------------------------------------------------------------------------
@with_config(STRICT)
class Mark(TypedDict):
    """The latest mark a person gave one draft on one question, with the draft's name and day. The draft's text is never sent."""

    draft: str | None
    day: str | None
    criterion: str
    label: Verdict
    by: str | None
    at: str | None
    note: str | None


@with_config(STRICT)
class CriterionAgreement(TypedDict):
    """How far the judge agreed with people on one question, as the last calibration measured it."""

    id: str | None
    catch_rate: Number | None
    pass_rate: Number | None
    kappa: Number | None
    agreement: Number | None
    fail_labels: int | None
    pass_labels: int | None


@with_config(STRICT)
class Agreement(TypedDict):
    """What the last calibration measured (runs/judge_calibration.json)."""

    status: CalibrationStatus | None
    reason: str | None
    labelled_drafts: int | None
    overall_agreement: Number | None
    criteria: list[CriterionAgreement]


@with_config(STRICT)
class JudgeLabels(TypedDict):
    """The marks people gave, and the judge's agreement with them: null before the first calibration."""

    marks: list[Mark]
    agreement: Agreement | None


@with_config(STRICT)
class EvalsJudge(JudgeFile):
    """The judge's result as GET /evals sends it, with what people marked: null when nobody has, or when the labels cannot be read (and
    `problems` says why)."""

    labels: JudgeLabels | None
