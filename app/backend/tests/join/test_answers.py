"""The join, part 2: the App answers exactly the keys of the table at every moment the capture (tests/capture/) records, and does
everything the capture asks of it in the contract's name. tests/join/conftest.py says what the other modules of the join hold."""
from __future__ import annotations

from typing import Any

from capture.recording import BY_DAY
from contract_support import REFUSAL, TABLE, differences, endpoint_of, shape_for
from golden_support import Replayed

Records = dict[str, dict[str, Any]]

# An endpoint the capture never gets a yes from, with the reason. Every other row of the table is recorded at least once.
NEVER_RECORDED = {"POST /api/sandbox/saved-run": "the capture may not load the saved run: docs/example-runs/ is not its to read"}
# The refusals a screen shows a sentence for. Each is recorded at least once.
SHOWN_REFUSALS = ("no_run", "day_not_found", "role_not_allowed", "nothing_to_decide", "draft_changed", "approval_blocked",
                  "explanation_changed", "name_needed", "bad_note", "bad_setting", "bad_desk", "only_your_own_role", "bad_at",
                  "no_saved_run", "sandbox_only", "board_changed", "bad_sha256", "bad_digest", "person_not_saved", "file_not_found")
# The moments that hold every GET of a day, so a screen can be opened on each.
WHOLE_MOMENTS = ("nothing-ran", "checks-ran", "to-decide", "decided", "limit-set", "later", "started-again", "to-confirm",
                 "confirmed", "real", "wall-down", "unreadable", "record-unreadable")


def test_every_recorded_answer_has_exactly_the_keys_of_its_row(records: Records) -> None:
    wrong = [line for name, record in sorted(records.items()) for line in differences(shape_for(record), record["answer"], name)]
    assert wrong == [], "The App's answer and docs/dashboard/contract.md disagree:\n" + "\n".join(wrong)


def test_every_row_of_the_table_got_a_yes_at_least_once(records: Records, replayed: Replayed) -> None:
    asked = {endpoint_of(record["method"], record["path"]) for record in records.values() if record["status"] < 400}
    never = sorted(set(TABLE) - {REFUSAL} - asked)
    assert never == sorted(NEVER_RECORDED), ("The capture has no answer for an endpoint of the contract. The App said there is no such "
                                             f"address for: {', '.join(replayed.not_served) or 'none of them'}.")


def test_the_app_did_everything_the_capture_asked_of_it_in_the_contracts_name(replayed: Replayed) -> None:
    assert replayed.not_served == (), "The App does not yet do what docs/dashboard/contract.md names:\n" + "\n".join(replayed.not_served)


def test_every_refusal_a_screen_has_a_sentence_for_is_recorded(records: Records) -> None:
    codes = {record["answer"]["error"]["code"] for record in records.values() if record["status"] >= 400}
    assert [code for code in SHOWN_REFUSALS if code not in codes] == []


def test_a_refusal_is_one_plain_sentence(records: Records) -> None:
    refusals = {name: record["answer"]["error"]["message"] for name, record in records.items() if record["status"] >= 400}
    assert refusals
    for name, message in refusals.items():
        assert message.strip(), name
        assert message.strip()[-1] in ".?!", f"{name}: {message!r}"
        assert "Traceback" not in message, name


def test_every_whole_moment_holds_every_get_of_a_day(replayed: Replayed) -> None:
    names = set(replayed.names)
    missing = [f"{moment}.{what}" for moment in WHOLE_MOMENTS for what in ("meta", *BY_DAY, "file") if f"{moment}.{what}" not in names]
    assert missing == []
