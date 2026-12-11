"""The join, part 2 too: the moments the capture (tests/capture/) records hold what the workshop's lessons rest on, each on the App's real
answers. tests/join/conftest.py says what the other modules of the join hold."""
from __future__ import annotations

import json
import re
from typing import Any

from capture.agents import COST_USD, DRAFT_WITH_MARKS, EXPLAINED_WITH_MARKS
from capture.damaged import LOCKED
from capture.morning import LATER, SANDBOX_TOOLS
from capture.recording import FEEDBACK_FILES, FILE
from capture.scrub import FIXED_VERSION
from premarket.agent.run import dollars
from premarket.core.states import ALL_STATES

Records = dict[str, dict[str, Any]]

A_DIGEST = re.compile(r"[0-9a-f]{64}")
MONEY = re.compile(r"^\$\d+\.\d\d$")
NOT_DUE_YET = "not_due_yet"              # the board's word for a market whose connections are not due yet (premarket/review/board.py)
READ_ONLY_TOOLS = "Read, Grep, Glob"     # what a helper gets, and nothing else (.claude/rules/coding.md)
NO_TOOLS = "none"                        # what the App says of a brief that names no tool
HELPERS = 4                              # "one of four helpers that can only read" (docs/learning-map.md)
CONNECTORS = "connectors"                # the wall "no connector (MCP) is allowed", by its key in `harness`
# The refusals of every morning but the first, under the moment whose desk log was read after them. Every other one is the first morning's.
REFUSED_LATER = {
    "confirmed": ("refused.approval-blocked", "refused.explanation-changed"),
    "still-unreadable": ("refused.approvals-unreadable",),
    "after-refusals": ("refused.board-changed", "refused.person-not-saved", "refused.bad-digest", "refused.bad-sha256"),
}


def answer(records: Records, name: str) -> Any:  # noqa: ANN401 - an answer is any JSON
    """The answer the capture kept under a name. A name the capture did not keep fails the test that asked for it, with that sentence."""
    assert name in records, f"The capture kept no answer called {name}: the App gave none."
    return records[name]["answer"]


def first_sentence(message: str) -> str:
    """The first sentence of a refusal, without its full stop: the reason, before what the App adds ("Nothing was changed.")."""
    return message.split(". ", 1)[0].rstrip(".")


# ---- what the lessons rest on ----------------------------------------------------------------------------------------------------------
def test_a_blank_cell_is_recorded_as_empty_and_its_item_as_missing_evidence_never_as_zero(records: Records) -> None:
    cells = [cell for row in answer(records, "nothing-ran.file")["rows"] for cell in row["cells"]]
    assert "" in cells, f"{FILE} has no empty cell in the recorded answer."
    assert 0 not in cells
    states = {item["state"] for item in answer(records, "checks-ran.morning")["morning"]["items"] if FILE in str(item["sources"])}
    assert "missing_evidence" in states


def test_before_the_checks_ran_there_is_no_board_and_no_item_never_an_empty_all_clear(records: Records) -> None:
    refused = records["nothing-ran.board"]
    assert (refused["status"], refused["answer"]["error"]["code"]) == (409, "no_run")
    morning = answer(records, "nothing-ran.morning")
    assert morning["morning"]["has_run"] is False
    assert morning["run"] is None


def test_a_part_that_cannot_be_read_is_null_and_says_why_never_an_empty_list(records: Records) -> None:
    meta, controls = answer(records, "unreadable.meta"), answer(records, "unreadable.controls")
    for part in ("roles", "people", "limits"):
        assert meta[part] is None, f"meta.{part}"
        assert controls[part] is None, f"controls.{part}"
    for told in (meta, controls):
        said = {problem["part"]: problem["sentence"] for problem in told["problems"]}
        assert {"roles", "people", "limits"} <= set(said)
        assert all(sentence.strip().endswith(".") for sentence in said.values()), said
    assert answer(records, "nothing-ran.meta")["problems"] == []


def test_a_record_file_that_cannot_be_read_is_null_with_its_sentence_and_the_other_parts_are_still_there(records: Records) -> None:
    feedback = answer(records, "record-unreadable.feedback")
    assert feedback["drafts"] is None
    assert [problem["part"] for problem in feedback["problems"]] == ["drafts", "hold_or_trade"]
    assert all(problem["sentence"].strip().endswith(".") for problem in feedback["problems"]), feedback["problems"]
    for part in ("explanations", "notes"):
        assert isinstance(feedback[part], list), part
    assert answer(records, "to-decide.feedback")["drafts"] == []     # nothing decided yet is a list, and it is empty


def test_the_holds_and_trades_that_cannot_be_read_are_null_on_the_board_and_in_the_feedback_never_an_empty_list(records: Records) -> None:
    board, feedback = answer(records, "record-unreadable.board"), answer(records, "record-unreadable.feedback")
    for told, part in ((board, "decisions"), (feedback, "hold_or_trade")):
        assert told[part] is None, f"`{part}` is not null though the file of the holds and trades cannot be read."
        said = [problem["sentence"] for problem in told["problems"] if problem["part"] == part]
        assert [sentence.strip().endswith(".") for sentence in said] == [True], said
    assert board["markets"], "The markets are no longer on the board."
    assert answer(records, "to-decide.board")["decisions"] == []     # nobody decided yet is a list, and it is empty


def test_a_file_of_the_folder_that_cannot_be_read_keeps_its_row_with_no_time_and_one_sentence(records: Records) -> None:
    rows = answer(records, "folder-unreadable.feedback")["folder"]["files"]
    unread = [row for row in rows if row["problem"]]
    assert [row["path"].split("/")[0] for row in unread] == [LOCKED]
    assert unread[0]["modified_at"] is None
    assert all(row["modified_at"] for row in rows if not row["problem"])


def test_a_path_check_and_a_graders_file_that_cannot_be_read_are_null_with_a_sentence_each(records: Records) -> None:
    evals = answer(records, "record-unreadable.evals")
    assert (evals["path"], evals["judge"]) == (None, None)
    said = {problem["part"]: problem["sentence"] for problem in evals["problems"]}
    assert sorted(said) == ["judge", "path"]
    assert answer(records, "nothing-ran.evals")["problems"] == []    # a check nobody ran is null with nothing to say


def test_a_morning_whose_decisions_cannot_be_read_says_so_and_still_lists_what_waits(records: Records) -> None:
    morning = answer(records, "record-unreadable.morning")
    assert morning["decide"] is None, "`decide` is not null though the decisions on drafts cannot be read."
    assert "decide" in [problem["part"] for problem in morning.get("problems", [])]
    assert morning["morning"]["waiting"]["drafts"]


def test_a_folder_that_cannot_be_read_does_not_stop_the_morning_from_being_read(records: Records) -> None:
    before, locked = answer(records, "record-unreadable.morning"), answer(records, "folder-unreadable.morning")
    assert locked["morning"] == before["morning"], "With a folder of feedback/ locked, the morning that is read is another one."
    assert answer(records, "folder-unreadable.version")["version"] == FIXED_VERSION


def test_a_decision_is_refused_while_the_decisions_on_file_cannot_be_read_and_what_is_on_file_stays(records: Records) -> None:
    error = answer(records, "refused.approvals-unreadable")["error"]
    assert re.search("_unreadable$", error["code"]), error
    assert error["message"].strip().endswith("."), error
    after = answer(records, "still-unreadable.feedback")
    assert after["drafts"] is None, "The damaged record was read as empty and written over."
    assert "drafts" in [problem["part"] for problem in after["problems"]]


def test_each_market_says_whether_it_can_be_decided_and_a_decision_carries_the_digest_that_was_read(records: Records) -> None:
    markets = {market["mic"]: market for market in answer(records, "to-decide.board")["markets"]}
    for mic, market in markets.items():
        assert isinstance(market.get("decidable"), bool), mic
        assert A_DIGEST.search(str(market.get("digest"))), mic
    sent = records["held.board-decision"]["sent"]
    assert sent.get("digest") == markets[sent["market"]]["digest"]
    assert markets[sent["market"]]["decidable"]


def test_a_file_of_the_feedback_folder_is_read_by_the_path_the_listing_gave(records: Records) -> None:
    listed = {row["path"]: row for row in answer(records, "to-decide.feedback")["folder"]["files"]}
    for name, (path, text) in (("to-decide.feedback-file", FEEDBACK_FILES[0]), ("to-decide.feedback-file-text", FEEDBACK_FILES[1])):
        one = answer(records, name)
        assert (one["path"], one["kind"], one["format"]) == (path, listed[path]["kind"], listed[path]["format"])
        assert (one["document"] if one["format"] == "json" else one["text"]) == (json.loads(text) if one["format"] == "json" else text)
        assert "text" not in listed[path]


def test_the_morning_to_decide_has_items_that_code_joined_into_one_thread(records: Records) -> None:
    threads = answer(records, "to-decide.morning").get("threads")
    assert isinstance(threads, list), "GET /api/morning has no `threads`, which docs/dashboard/contract.md names."
    assert any(len(thread["item_ids"]) > 1 for thread in threads), "No thread joins two items on the practice morning."
    items = {item["item_id"] for item in answer(records, "to-decide.morning")["morning"]["items"]}
    assert {item for thread in threads for item in thread["item_ids"]} <= items


def test_the_days_memory_has_an_open_issue_a_named_person_approved(records: Records) -> None:
    memory = answer(records, "to-decide.feedback")["memory"]
    assert memory["issues"], "memory/practice.json has no open issue in the recorded answer."
    assert all(issue["approved_by"] and issue["source"]["file"] for issue in memory["issues"])


def test_one_run_has_a_cost_on_record_and_one_has_none_and_none_is_null_never_zero(records: Records) -> None:
    costs = [run["cost_usd"] for run in answer(records, "to-decide.logs")["agent_runs"]]
    total = answer(records, "to-decide.controls")["spend"]["total_usd"]
    written = dollars(COST_USD)     # an amount is a text, written by the one function for money: never the number as it was recorded
    assert None in costs
    assert [cost for cost in costs if cost is not None] == [written], "The one cost on record is not the text dollars() writes for it."
    assert total == written, "The one cost on record is not the total of what is on record."
    assert dollars(0) not in [*costs, total], "A cost nobody recorded was written as an amount of 0."
    assert answer(records, "nothing-ran.controls")["spend"]["last"] is None


def test_a_wall_of_the_harness_that_is_down_is_shown_as_down_with_a_sentence(records: Records) -> None:
    stood = {wall["part"]: wall["ok"] for wall in answer(records, "nothing-ran.controls")["harness"]}
    down = [wall for wall in answer(records, "wall-down.controls")["harness"] if not wall["ok"] and stood.get(wall["part"])]
    assert down, "No wall of the harness changed to down when the settings lost their hooks."
    assert all(wall["sentence"].strip() for wall in down)


def test_a_call_the_guard_blocked_is_on_record_with_the_guards_reason(records: Records) -> None:
    blocked = [call for call in answer(records, "to-decide.logs")["calls"]["events"] if call["blocked"]]
    assert len(blocked) == 1
    assert blocked[0]["detail"].strip()
    assert answer(records, "to-decide.logs")["calls"]["blocked"] == 1


def test_every_refused_change_is_one_blocked_line_in_the_desks_log_and_the_line_says_why(records: Records) -> None:
    refused = {name: first_sentence(record["answer"]["error"]["message"]) for name, record in records.items()
               if record["status"] >= 400 and record["method"] != "GET" and not name.startswith("refused.sandbox-only")}
    later = {name for names in REFUSED_LATER.values() for name in names}
    for moment, names in sorted({**REFUSED_LATER, "limit-set": sorted(set(refused) - later)}.items()):
        asked = [name for name in names if name in refused]
        lines = [event["text"] for event in answer(records, f"{moment}.logs")["desk"]["events"] if event["blocked"]]
        assert len(lines) == len(asked), f"{moment}: {lines}"
        for name in asked:
            assert len([line for line in lines if refused[name] in line]) == 1, f"{name}, in the log at {moment}"


def test_a_notes_id_is_a_number_counted_from_one_for_the_day(records: Records) -> None:
    ids = sorted(note["id"] for note in answer(records, "noted.feedback")["notes"])
    assert ids == [1, 2]


def test_a_limit_carries_the_name_of_the_person_who_set_it_and_the_reason(records: Records) -> None:
    limit, sent = answer(records, "limit-set.setting"), records["limit-set.setting"]["sent"]
    assert (limit["key"], limit["set_by"], limit["why"]) == (sent["key"], sent["by"], sent["why"])
    shown = {row["key"]: row for row in answer(records, "limit-set.controls")["limits"]}[sent["key"]]
    assert (shown["value"], shown["set_by"]) == (limit["value"], sent["by"])


def test_a_limit_is_set_with_the_text_the_person_typed_and_the_app_reads_the_number_from_it(records: Records) -> None:
    change = records["limit-set.setting"]
    typed = change["sent"]["value"]
    assert isinstance(typed, str), (f"The page sends the value as it was typed (PUT /settings in docs/dashboard/contract.md): {typed!r} "
                                    "was sent.")
    assert change["answer"]["value"] == float(typed)


def test_the_checks_at_another_time_leave_the_first_run_as_an_earlier_one(records: Records) -> None:
    assert answer(records, "later.pipeline")["history"]
    assert answer(records, "later.morning")["run"]["at"] == LATER


def test_what_the_agents_wrote_is_recorded_letter_for_letter_marks_and_all(records: Records) -> None:
    decide = answer(records, "to-confirm.morning")["decide"]
    assert decide["drafts"][0]["text"] == DRAFT_WITH_MARKS
    assert decide["explanations"][0]["explanation"] == EXPLAINED_WITH_MARKS


def test_the_app_alone_is_the_one_place_and_says_its_mode(records: Records) -> None:
    for name, mode in (("nothing-ran.start", "sandbox"), ("real.start", "real")):
        places = answer(records, name)["places"]
        assert [(place["id"], place.get("mode")) for place in places] == [("app", mode)], name
        assert all(places[0][key].strip() for key in ("title", "sentence", "url")), places[0]


def test_real_mode_has_no_sandbox_and_refuses_each_of_its_tools(records: Records) -> None:
    assert answer(records, "real.meta")["mode"] == "real"
    assert answer(records, "real.meta")["sandbox"] is None
    refused = [record for name, record in records.items() if name.startswith("refused.sandbox-only.")]
    assert len(refused) == len(SANDBOX_TOOLS)
    assert {(record["status"], record["answer"]["error"]["code"]) for record in refused} == {(403, "sandbox_only")}


# ---- who does what ----------------------------------------------------------------------------------------------------------------------
def test_the_run_lists_every_file_it_read_with_its_rows_and_every_item_names_the_rows_it_rests_on(records: Records) -> None:
    files = answer(records, "checks-ran.pipeline").get("files")
    assert isinstance(files, list), "GET /api/pipeline has no `files`, which docs/dashboard/contract.md names."
    assert files, files
    assert all(row["file"] and isinstance(row["rows"], int) for row in files), files
    assert all(item["sources"] for item in answer(records, "checks-ran.morning")["morning"]["items"])


def test_a_market_that_is_not_due_yet_says_so_and_is_judged_when_its_time_has_come(records: Records) -> None:
    early, late = answer(records, "to-decide.board"), answer(records, "later.board")
    waited = [market["mic"] for market in early["markets"] if market["status"] == NOT_DUE_YET]
    assert waited, f"No market of the recorded board is not due yet at {early['at']}."
    assert early["at"] != late["at"]
    assert [market["mic"] for market in late["markets"] if market["status"] == NOT_DUE_YET and market["mic"] in waited] == []


def test_the_number_check_says_none_before_the_agents_wrote_and_pass_once_code_reopened_every_number(records: Records) -> None:
    assert answer(records, "checks-ran.morning")["number_check"]["status"] == "none"
    checked = answer(records, "to-decide.morning")["number_check"]
    assert (checked["status"], checked["failures"]) == ("pass", [])
    assert checked == answer(records, "to-decide.evals")["number_check"]


def test_every_item_ends_in_one_of_the_seven_outcomes_the_engine_names(records: Records) -> None:
    states = answer(records, "to-decide.meta")["states"]
    assert states == list(ALL_STATES)
    found = {item["state"] for item in answer(records, "to-decide.morning")["morning"]["items"]}
    assert found <= set(states)
    assert len(found) > 2, f"The recorded morning ends in {sorted(found)} only: no more than pass or fail."


def test_the_lead_and_the_four_helpers_are_listed_with_their_tools_and_a_helper_can_only_read(records: Records) -> None:
    lead, others = answer(records, "to-decide.controls")["agents"][0], answer(records, "to-decide.controls")["agents"][1:]
    assert len([agent for agent in others if agent["tools"] == READ_ONLY_TOOLS]) == HELPERS
    assert [agent["name"] for agent in others if agent["tools"] not in (READ_ONLY_TOOLS, NO_TOOLS)] == []
    assert lead["tools"] not in (READ_ONLY_TOOLS, NO_TOOLS)


def test_every_draft_and_every_item_names_an_owner_of_the_owners_table(records: Records) -> None:
    owners = set(answer(records, "to-decide.meta")["owners"])
    assert owners == {row["owner"] for row in answer(records, "to-decide.controls")["owners"]}
    morning = answer(records, "to-decide.morning")
    assert {draft["owner"] for draft in morning["decide"]["drafts"]} <= owners
    assert {item["owner"] for item in morning["morning"]["items"]} <= owners


def test_an_approval_is_refused_with_the_gates_reason_the_page_was_given_before_anyone_pressed(records: Records) -> None:
    refused = records["refused.approval-blocked"]
    assert (refused["status"], refused["answer"]["error"]["code"]) == (409, "approval_blocked")
    draft = {draft["name"]: draft for draft in answer(records, "to-confirm.morning")["decide"]["drafts"]}[refused["sent"]["draft"]]
    assert draft["blocked"]
    assert all(reason in refused["answer"]["error"]["message"] for reason in draft["blocked"]), draft["blocked"]
    assert draft["decision"] is None


def test_an_approval_is_recorded_under_the_persons_name_and_role_for_the_text_they_read(records: Records) -> None:
    sent, record = records["decided.draft-approved"]["sent"], answer(records, "decided.draft-approved")["record"]
    for key in ("draft", "sha256", "decision", "by", "note"):
        assert record[key] == sent[key], key
    assert record["role"]
    changed = records["refused.draft-changed"]
    assert (changed["status"], changed["answer"]["error"]["code"]) == (409, "draft_changed")


# ---- how the system is run -----------------------------------------------------------------------------------------------------------
def test_the_score_is_kept_line_by_line_and_never_as_one_blended_number(records: Records) -> None:
    assert answer(records, "to-decide.evals")["score"] is None
    score = answer(records, "scored.evals")["score"]
    assert sorted(score) == ["at", "current", "lines", "run_id", "sentence", "text"]
    assert len(score["lines"]) > 1
    assert all(line["label"] and isinstance(line["got"], int) and isinstance(line["of"], int) for line in score["lines"])


def test_the_path_check_keeps_every_step_it_looked_for_and_a_missed_step_is_a_missed_step(records: Records) -> None:
    assert answer(records, "to-decide.evals")["path"] is None
    path = answer(records, "scored.evals")["path"]
    assert all(check["label"] and check["detail"] and check["passed"] in (True, False, None) for check in path["checks"])
    missed = [check["id"] for check in path["checks"] if check["passed"] is False]
    assert missed, "Every step of the recorded path was taken: the capture shows no missed step."
    assert path["summary"]["failed"] == len(missed)


def test_the_schedule_says_its_jobs_and_its_next_runs_and_both_answers_say_the_same(records: Records) -> None:
    schedule = answer(records, "to-decide.controls")["schedule"]
    assert schedule["jobs"], schedule
    assert schedule["next"], schedule
    assert schedule == answer(records, "to-decide.logs")["schedule"]


def test_the_job_card_has_an_owner_a_deputy_and_a_deadline_and_both_answers_say_the_same(records: Records) -> None:
    card, shown = answer(records, "to-decide.meta")["card"], answer(records, "to-decide.controls")["job_card"]
    assert sorted(shown) == ["deputy", "if_late", "owner", "ready_by"]
    assert {key: card[key] for key in shown} == shown


def test_the_handover_says_whether_it_is_written_and_every_step_says_what_it_needs_to_run_for_real(records: Records) -> None:
    handover = answer(records, "to-decide.controls")["handover"]
    assert (handover["written"], handover["at"]) == (False, None)
    assert handover["path"]
    steps = answer(records, "to-decide.pipeline")["steps"]
    assert [step["n"] for step in steps if not step.get("production")] == [], (
        "These steps of GET /api/pipeline have no `production`, which docs/dashboard/contract.md names.")


def test_what_the_decisions_became_is_the_count_of_the_cases_on_file_and_the_proposals_that_wait(records: Records) -> None:
    feedback = answer(records, "to-decide.feedback")
    cases = [row["path"] for row in feedback["folder"]["files"] if row["kind"] == "case"]
    assert cases
    assert feedback["learning"]["cases"] == len(cases)
    assert isinstance(feedback["learning"]["proposals"], list)


def test_every_run_of_the_agents_says_what_it_was_allowed_and_that_is_what_the_job_card_allows(records: Records) -> None:
    controls, runs = answer(records, "to-decide.controls"), answer(records, "to-decide.logs")["agent_runs"]
    allowed = controls["run_limits"]               # the job card's limits, its budget as the text the one function for money writes
    budget = allowed["max_budget_usd"]
    assert MONEY.search(budget), budget
    assert controls["spend"]["budget_per_run_usd"] == budget, "The budget is not the text dollars() writes for the job card's number."
    assert runs
    for run in runs:
        assert run["limits"] == {key: allowed[key] for key in ("max_turns", "max_minutes", "max_budget_usd")}, run["started_at"]


def test_one_wall_of_the_harness_is_that_no_connector_is_allowed_and_it_stands(records: Records) -> None:
    walls = {wall["part"]: wall for wall in answer(records, "to-decide.controls")["harness"]}
    assert CONNECTORS in walls
    assert walls[CONNECTORS]["ok"] is True
    assert walls[CONNECTORS]["sentence"].strip()


def test_every_call_of_the_agents_is_on_record_in_the_order_it_was_made_with_who_made_it(records: Records) -> None:
    calls = answer(records, "to-decide.logs")["calls"]
    assert len(calls["events"]) == calls["read"]
    assert [call["n"] for call in calls["events"]] == sorted({call["n"] for call in calls["events"]})
    assert all(call["actor"] and call["text"] for call in calls["events"])
    assert len({call["actor"] for call in calls["events"]}) > 1, "Only one of the agents made a call on record."


def test_the_lead_runs_on_the_model_the_job_card_pins_and_a_run_with_no_cost_is_left_out_of_the_total_in_words(records: Records) -> None:
    controls = answer(records, "to-decide.controls")
    assert controls["agents"][0]["model"] == controls["run_limits"]["model"]
    assert controls["spend"]["last"] is not None
    assert "no cost on record" in controls["spend"]["usage"]["sentence"]
