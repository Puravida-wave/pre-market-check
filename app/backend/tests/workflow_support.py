"""A GitHub Actions workflow read as jobs and steps, and what must be true of it for CI to run what the gates run (tests/gates/test_ci.py).

The reader is a small one for the YAML this repo's workflow is written in (mappings, lists, inline lists, text blocks), standard library
only. It reads structure, not words: a step that is commented out is not a step, `if: false` switches a job off, and a pipe hides the exit
code of the command before it unless the step's shell stops at the first failure. `problems` says each way a workflow stops holding the
gates, as a sentence that names the job. It moved here from the repo's tests/ with the tests of scripts/check_dashboard.py."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import NamedTuple

Value = str | list["Value"] | dict[str, "Value"]
Job = dict[str, Value]

BLOCK_END = re.compile(r"(?:^|:\s)[|>][+-]?$")
KEY = re.compile(r"^[\w.-]+:(?:\s|$)")
OFF = re.compile(r"^(?:false|\$\{\{\s*false\s*\}\})$")
HIDES_A_FAILURE = re.compile(r"\|\|\s*(?:true|:|exit\s+0)\b|\bset\s+\+e\b")
A_PIPE = re.compile(r"(?<!\|)\|(?!\|)")
STOPS_AT_THE_FIRST_FAILURE = ("bash",)


class Entry(NamedTuple):
    """One line that says something: how far it is indented, its text, and the lines of the block of text it opens (None when it opens
    none)."""

    indent: int
    text: str
    body: list[str] | None


def mapping(value: Value | None) -> Job:
    """The value when it is a mapping, else an empty one."""
    return value if isinstance(value, dict) else {}


def without_comment(text: str) -> str:
    """The text up to a comment: a `#` after a space, outside quotes."""
    quote = ""
    for at, char in enumerate(text):
        if quote:
            quote = "" if char == quote else quote
        elif char in "\"'":
            quote = char
        elif char == "#" and (at == 0 or text[at - 1] == " "):
            return text[:at].rstrip()
    return text


def block_after(lines: list[str], at: int, indent: int) -> tuple[list[str], int]:
    """The lines of a block of text that follow line `at`, less their common indent and less the comment lines; and where the block ends."""
    end = at + 1
    while end < len(lines) and (not lines[end].strip() or len(lines[end]) - len(lines[end].lstrip()) > indent):
        end += 1
    body = [line for line in lines[at + 1:end] if line.strip()]
    if not body:
        return [], end
    cut = min(len(line) - len(line.lstrip()) for line in body)
    return [line[cut:] for line in body if not line.strip().startswith("#")], end


def entries_of(text: str) -> list[Entry]:
    """Every line that says something, in order: comment lines and blank lines are not entries, and a block of text is folded into the line
    that opens it."""
    lines, found, at = text.splitlines(), [], 0
    while at < len(lines):
        raw = lines[at].rstrip()
        stripped, indent = raw.lstrip(), len(raw) - len(raw.lstrip())
        if not stripped or stripped.startswith("#"):
            at += 1
        elif BLOCK_END.search(without_comment(stripped)):
            body, at = block_after(lines, at, indent)
            found.append(Entry(indent, without_comment(stripped)[:-1].rstrip(), body))
        else:
            found.append(Entry(indent, without_comment(stripped), None))
            at += 1
    return found


def scalar(text: str) -> Value:
    """A value written on one line: an inline list, a quoted text or a plain word."""
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        return [part.strip().strip("\"'") for part in text[1:-1].split(",") if part.strip()]
    return text[1:-1] if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'" else text


def is_item(text: str) -> bool:
    """True for a line that starts a list item."""
    return text == "-" or text.startswith("- ")


def read_nested(entries: list[Entry], at: int, indent: int) -> tuple[Value, int]:
    """What follows a key that has no value on its line: a list or a mapping that is indented further (or a list at the same indent), else
    nothing."""
    if at >= len(entries) or entries[at].indent < indent or (entries[at].indent == indent and not is_item(entries[at].text)):
        return "", at
    return (read_list if is_item(entries[at].text) else read_mapping)(entries, at, entries[at].indent)


def read_mapping(entries: list[Entry], at: int, indent: int) -> tuple[Job, int]:
    """The `key: value` lines at this indent, from entry `at`, as a dict; and where the mapping ends."""
    found: Job = {}
    while at < len(entries) and entries[at].indent == indent and not is_item(entries[at].text):
        entry = entries[at]
        key, _, rest = entry.text.partition(":")
        at += 1
        if entry.body is not None:
            found[key] = "\n".join(entry.body)
        elif rest.strip():
            found[key] = scalar(rest)
        else:
            found[key], at = read_nested(entries, at, indent + 1)
    return found, at


def read_list(entries: list[Entry], at: int, indent: int) -> tuple[list[Value], int]:
    """The list items at this indent, from entry `at`; each is a mapping (`- key: value`) or a plain value; and where the list ends."""
    found: list[Value] = []
    while at < len(entries) and entries[at].indent == indent and is_item(entries[at].text):
        head = entries[at]
        end = at + 1
        while end < len(entries) and entries[end].indent > indent:
            end += 1
        rest = head.text[1:].strip()
        inner = [Entry(indent + 2, rest, head.body), *entries[at + 1:end]] if rest else entries[at + 1:end]
        found.append(read_mapping(inner, 0, indent + 2)[0] if KEY.match(rest or "x:") else scalar(rest))
        at = end
    return found, at


def load(text: str) -> Job:
    """The workflow as nested dicts and lists."""
    entries = entries_of(text)
    return read_mapping(entries, 0, entries[0].indent)[0] if entries else {}


def run_text(step: Job) -> str:
    """What a step's `run` says, whole: empty for a step that uses an action."""
    return str(step.get("run", ""))


def run_lines(step: Job) -> list[str]:
    """The commands of a step, one to a line, as the shell reads them: no blank line and no comment."""
    return [line.strip() for line in run_text(step).splitlines() if line.strip() and not line.strip().startswith("#")]


def shell_of(workflow: Job, job: Job, step: Job) -> str:
    """The shell that runs a step: the step's own, else its job's default, else the workflow's, else none is named."""
    for holder in (step, mapping(mapping(job.get("defaults")).get("run")), mapping(mapping(workflow.get("defaults")).get("run"))):
        if holder.get("shell"):
            return str(holder["shell"])
    return ""


def jobs_of(workflow: Job) -> dict[str, Job]:
    """The jobs by name, in the order of the file."""
    return {name: job for name, job in mapping(workflow.get("jobs")).items() if isinstance(job, dict)}


def steps_of(job: Job) -> list[Job]:
    """The steps of a job that are steps: a mapping each."""
    steps = job.get("steps")
    return [step for step in steps if isinstance(step, dict)] if isinstance(steps, list) else []


def commands_of(job: Job) -> list[str]:
    """Every command of every step of a job, in order."""
    return [line for step in steps_of(job) for line in run_lines(step)]


def in_order(wanted: Sequence[str], found: Sequence[str]) -> list[str]:
    """What of `wanted` is not among `found` as whole lines, in that order."""
    missing, at = [], 0
    for line in wanted:
        where = next((n for n in range(at, len(found)) if found[n] == line), None)
        if where is None:
            missing.append(line)
        else:
            at = where + 1
    return missing


def switched_off(name: str, job: Job) -> list[str]:
    """The ways a job or one of its steps is made to never run, or to never fail the run."""
    found = []
    for where, holder in [("job " + name, job)] + [("a step of job " + name, step) for step in steps_of(job)]:
        if OFF.match(str(holder.get("if", "")).strip()):
            found.append(f"{where} is switched off with `if: false`")
        if str(holder.get("continue-on-error", "false")).strip().lower() not in ("false", ""):
            found.append(f"{where} cannot fail the run: `continue-on-error`")
    return found


def hides_a_failure(workflow: Job, name: str, job: Job) -> list[str]:
    """Commands of a job that cannot fail it: `|| true`, `set +e`, or a pipe in a shell that does not stop at the first failure."""
    found = []
    for step in steps_of(job):
        stops = shell_of(workflow, job, step) in STOPS_AT_THE_FIRST_FAILURE or "pipefail" in run_text(step)
        for line in run_lines(step):
            if HIDES_A_FAILURE.search(line):
                found.append(f"job {name}: `{line[:70]}` hides a failure")
            elif A_PIPE.search(line) and not stops:
                found.append(f"job {name}: `{line[:70]}` pipes into another command in a shell that answers the last command's exit code")
    return found


def uses_of(job: Job) -> list[str]:
    """The actions a job uses, by name without the version."""
    return [str(step.get("uses", "")).split("@")[0] for step in steps_of(job)]


def commands_missing(name: str, job: Job, wanted: Sequence[str], exactly: bool) -> list[str]:
    """The commands a job must run and does not, and (for a job that must run these and no others) the ones it runs besides."""
    found = [f"job {name} does not run `{line}`" for line in in_order(wanted, commands_of(job))]
    extra = [line for line in commands_of(job) if line not in wanted]
    return found + ([f"job {name} runs `{line}`, which is not one of its commands" for line in extra] if exactly else [])


def waits_for_all(jobs: Mapping[str, Job]) -> list[str]:
    """The jobs that the last job does not wait for: it is the one result to require, so it must wait for every other."""
    last = list(jobs)[-1] if jobs else ""
    waits = mapping(jobs.get(last)).get("needs", [])
    waited = waits if isinstance(waits, list) else [waits]
    return [f"the last job ({last}) does not wait for {name}" for name in jobs if name not in (last, *waited)]


def problems(text: str, expected: Mapping[str, Sequence[str]], exactly: Sequence[str],
             toolchains: Mapping[str, Sequence[str]]) -> list[str]:
    """Each way the workflow stops running what it must: a job or a command gone, a job switched off, a failure hidden, a result job that
    does not wait.

    expected: {job: the commands its steps must run, whole lines, in this order}. exactly: the jobs that run those commands and no others.
    toolchains: {job: the actions it must use, by name, so that the job has Python and Node}."""
    workflow = load(text)
    jobs = jobs_of(workflow)
    found = [f"job {name} is not in the workflow" for name in expected if name not in jobs]
    for name, job in jobs.items():
        found += commands_missing(name, job, expected.get(name, ()), name in exactly)
        found += [f"job {name} does not use {action}" for action in toolchains.get(name, ()) if action not in uses_of(job)]
        found += switched_off(name, job) + hides_a_failure(workflow, name, job)
    return found + waits_for_all(jobs)
