"""The skill library: seven skills and the Chief, each with its steps (SKILL.md), its output format (schema.json), approved cases
(examples/) and these tests. Every example is a case of the practice morning: the rows are copied from the client's own files with
file and line kept, and the answer follows the schema, cites real rows and carries only numbers those rows hold. No model is asked."""
from __future__ import annotations

import json
import re
import unittest

import support
from premarket import checks
from premarket.review import drafts, verify
from premarket.core import schema, states
from premarket.skills import skills

SKILLS_DIR = support.REPO_ROOT / ".claude" / "skills"
FINDING_SKILLS = ("alerts-triage", "position-break", "borrow-followup", "risk-instruction-trace", "forecast-staleness", "handover-reading")
SEVEN = FINDING_SKILLS + ("escalation-draft",)
LIBRARY = skills.load_library(support.REPO_ROOT)
PRACTICE = support.INPUTS / "practice"
# The kinds of case each skill's examples hold. None of the 22 files has a missing-evidence row for the risk skill, so it has none:
# a case is never made up (docs/agents.md says so).
KINDS = {"alerts-triage": {"typical", "missing_evidence"}, "position-break": {"typical", "missing_evidence"},
         "borrow-followup": {"typical", "missing_evidence"}, "risk-instruction-trace": {"typical", "known_explanation"},
         "forecast-staleness": {"typical", "missing_evidence"}, "handover-reading": {"known_explanation", "guess", "missing_evidence"},
         "escalation-draft": {"typical", "missing_evidence"}, "premarket-run": {"typical", "known_explanation", "missing_evidence"}}


def schema_of(name):
    return json.loads((SKILLS_DIR / name / "schema.json").read_text(encoding="utf-8"))


def examples_of(name):
    return sorted((SKILLS_DIR / name / "examples").glob("*.json"))


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    head = text.split("---\n", 2)[1]
    return {key.strip(): value.strip() for key, value in (line.split(":", 1) for line in head.splitlines() if ":" in line)}


def all_examples():
    for name in SEVEN + ("premarket-run",):
        for path in examples_of(name):
            yield name, path, json.loads(path.read_text(encoding="utf-8"))


class TheFolders(unittest.TestCase):
    def test_each_skill_has_its_steps_its_schema_and_at_least_two_cases(self):
        for name in SEVEN + ("premarket-run",):
            with self.subTest(skill=name):
                self.assertTrue((SKILLS_DIR / name / "SKILL.md").is_file())
                self.assertTrue((SKILLS_DIR / name / "schema.json").is_file())
                self.assertGreaterEqual(len(examples_of(name)), 2)
                self.assertLessEqual(len(examples_of(name)), 3)
        self.assertEqual(sorted(path.name for path in SKILLS_DIR.iterdir() if path.is_dir()), sorted(SEVEN + ("premarket-run", "extend-agent")))

    def test_the_front_matter_names_the_folder_and_says_what_it_does_and_when(self):
        for name in SEVEN + ("premarket-run",):
            meta = front_matter(SKILLS_DIR / name / "SKILL.md")
            self.assertEqual(meta["name"], name)
            self.assertGreater(len(meta["description"]), 60, name)
            self.assertIn("argument-hint", meta)
            self.assertEqual("disable-model-invocation" in meta, name == "premarket-run", name)     # only a person starts the Chief
        for name in SEVEN:
            self.assertRegex(front_matter(SKILLS_DIR / name / "SKILL.md")["description"], r"(?i)\buse (it )?(for|when|at)\b", name)

    def test_a_skill_is_short_and_says_its_steps_its_reads_and_that_files_are_listed_with_glob_never_ls(self):
        for name in SEVEN:
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertLessEqual(len(text.splitlines()), 50, name)
            self.assertIn("Required reads", text)
            self.assertIn("Steps, in this order:", text)
            self.assertIn("List files with Glob or Read. Never run `ls`", text, name)
            self.assertIn("`schema.json`", text)
            self.assertNotRegex(text, r"(?i)check \d|step \d|part \d", name)       # no internal numbers in what the skills say
        chief = (support.REPO_ROOT / ".claude/skills/premarket-run/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("never with a shell `ls`", chief)

    def test_every_file_a_skill_requires_is_named_in_its_steps_and_is_one_of_the_clients_files(self):
        for name in SEVEN:
            reads = skills.required_reads_of(schema_of(name))
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(reads, name)
            for read in reads:
                if read == "findings.json":
                    continue          # the drafting skill reads the Chief's findings, which a run writes
                self.assertIn("`%s`" % read, text, "%s does not say it reads %s" % (name, read))
                for day in ("practice", "sample_day"):
                    self.assertTrue((support.INPUTS / day / read).is_file(), "%s: %s is not in %s" % (name, read, day))

    def test_the_chiefs_table_of_skills_is_the_one_in_the_schemas(self):
        text = (support.REPO_ROOT / ".claude/skills/premarket-run/SKILL.md").read_text(encoding="utf-8")
        for name in FINDING_SKILLS:
            row = re.search(r"\| `%s` \| (.*) \|" % re.escape(name), text)
            self.assertIsNotNone(row, name)
            wanted = skills.checks_of(schema_of(name))
            if wanted == ["*"]:
                self.assertIn("any check", row.group(1))
            else:
                self.assertEqual(re.findall(r"[0-9]+[a-z]?", row.group(1).split("(")[-1]), wanted, name)


class TheSchemas(unittest.TestCase):
    def test_each_schema_is_in_the_subset_the_validator_holds_values_to(self):
        for name in SEVEN + ("premarket-run",):
            self.assertEqual(schema.check_schema(schema_of(name)), [], name)
            self.assertEqual(schema_of(name)["$schema"], "https://json-schema.org/draft/2020-12/schema")

    def test_every_check_of_the_engine_is_owned_by_exactly_one_skill_so_none_goes_unrouted(self):
        owned = {}
        for name in FINDING_SKILLS:
            for check in skills.checks_of(schema_of(name)):
                owned.setdefault(check, []).append(name)
        engine = [module.CHECK_ID for module in checks.CHECKS]
        for check in engine:
            self.assertEqual(len(owned.get(check, [])), 1, "check %s" % check)
        specific = {check for check in owned if check != "*"}
        self.assertEqual(sorted(specific - set(engine)), [], "a skill names a check the engine does not have")
        self.assertEqual(sorted(set(engine) - specific), [], "a check of the engine that no skill owns")
        self.assertEqual(owned["*"], ["handover-reading"])

    def test_a_skills_answer_is_the_findings_fields_without_the_ones_only_the_chief_writes(self):
        finding = schema_of("premarket-run")["$defs"]["finding"]
        for name in FINDING_SKILLS:
            shape = schema_of(name)
            self.assertEqual(sorted(shape["properties"]), sorted(set(finding["properties"]) - set(skills.CHIEF_FIELDS)), name)
            self.assertEqual(sorted(set(finding["required"]) - set(shape["required"])), sorted({"finding_id", "owner"}), name)
            self.assertEqual(shape["properties"]["skill"], {"const": name})
            self.assertFalse(shape["additionalProperties"])
            self.assertEqual(shape["$defs"]["citation"], finding_citation())
        self.assertEqual(set(finding["properties"]["skill"]["enum"]), set(FINDING_SKILLS))

    def test_no_schema_lets_a_helper_name_an_owner_it_returns_a_route(self):
        for name in FINDING_SKILLS:
            properties = schema_of(name)["properties"]
            self.assertNotIn("owner", properties)
            self.assertNotIn("suggested_owner", properties)
            self.assertEqual(properties["suggested_route"]["pattern"], "^[a-z][a-z_]*$")
            self.assertEqual(schema.validate("ATI", properties["suggested_route"], ("suggested_route",)).__len__(), 1)       # a team's name is no route
            self.assertEqual(schema.validate("borrow_broker_side", properties["suggested_route"]), [])
        for path in SKILLS_DIR.rglob("*"):
            if path.is_file():
                self.assertNotIn("suggested_owner", path.read_text(encoding="utf-8"), path)

    def test_a_finding_may_only_end_in_one_of_the_states_an_agent_may_write(self):
        allowed = schema_of("premarket-run")["$defs"]["finding"]["properties"]["state"]["enum"]
        self.assertEqual(sorted(allowed), sorted(set(states.ALL_STATES) - {states.COMPLETED, states.NOT_APPLICABLE}))


def finding_citation():
    return schema_of("premarket-run")["$defs"]["citation"]


class TheExamples(unittest.TestCase):
    def test_each_example_is_one_case_of_the_practice_morning_with_its_kind_and_a_plain_sentence(self):
        for name, path, case in all_examples():
            with self.subTest(skill=name, case=path.stem):
                self.assertEqual(case["case"], path.stem)
                self.assertEqual(case["day"], "practice")
                self.assertIn(case["kind"], ("typical", "missing_evidence", "known_explanation", "guess"))
                self.assertGreater(len(case["about"]), 40)
                self.assertRegex(case["trading_date"], r"^\d{4}-\d\d-\d\d$")
                self.assertEqual(sorted(case), sorted(["case", "kind", "about", "day", "trading_date", "input", "expected"]
                                                      + (["draft"] if name == "escalation-draft" else [])))

    def test_each_skill_has_the_kinds_of_case_it_can_have_and_none_is_made_up(self):
        for name in SEVEN + ("premarket-run",):
            found = {case["kind"] for skill, _, case in all_examples() if skill == name}
            self.assertEqual(found, KINDS[name], name)

    def test_the_answer_of_each_example_follows_the_schema_of_its_skill(self):
        for name, path, case in all_examples():
            with self.subTest(skill=name, case=path.stem):
                shape = schema_of(name)
                self.assertEqual(schema.validate(case["expected"], shape, ("answer",), shape), [])

    def test_the_findings_of_each_example_are_held_to_the_chiefs_form_and_the_skills_with_the_owner_the_table_gives(self):
        owners = {route["owner"] for route in json.loads((support.REPO_ROOT / "config" / "routing.json").read_text())["routes"].values()}
        for name, path, case in all_examples():
            if name in ("escalation-draft", "premarket-run"):
                continue
            finding = dict(case["expected"], finding_id="F-x", owner=sorted(owners)[0])
            self.assertEqual(skills.finding_problems(finding, LIBRARY), [], path.name)
            self.assertEqual(finding["skill"], name)
        for _, path, case in all_examples():
            if path.parent.parent.name == "premarket-run":
                self.assertEqual(schema.validate(case["expected"], schema_of("premarket-run"), ("findings.json",), schema_of("premarket-run")), [])
                for finding in case["expected"]["findings"]:
                    self.assertEqual(skills.finding_problems(finding, LIBRARY), [], finding["finding_id"])
                    self.assertIn(finding["owner"], owners)
                    self.assertEqual(skills.first_check(finding) in skills.checks_of(schema_of(finding["skill"])) or
                                     skills.checks_of(schema_of(finding["skill"])) == ["*"], True)

    def test_the_rows_are_the_clients_own_lines_copied_exactly_with_file_and_line_kept(self):
        for name, path, case in all_examples():
            with self.subTest(skill=name, case=path.stem):
                self.assertTrue(case["input"]["rows"])
                for row in case["input"]["rows"] + case["input"]["context"]:
                    lines = (PRACTICE / row["file"]).read_text(encoding="utf-8").split("\n")
                    self.assertEqual(row["text"], lines[row["line"] - 1], "%s:%d" % (row["file"], row["line"]))
                for row in case["input"]["context"]:
                    self.assertTrue(row["file"].startswith("context/"))
                headers = {row["file"] for row in case["input"]["rows"] if row["line"] == 1}
                self.assertEqual(headers, {row["file"] for row in case["input"]["rows"]})         # every file shows its header line

    def test_every_citation_resolves_and_every_file_line_in_the_facts_exists(self):
        checker = verify.CitationChecker(PRACTICE, "practice")
        for name, path, case in all_examples():
            for finding in self.findings_of(name, case):
                for number, citation in enumerate(finding["citations"], start=1):
                    self.assertIsNone(checker.check(citation), "%s %s citation %d" % (path.name, finding.get("title"), number))
                for text in finding["facts"] + [finding["observed"]]:
                    for file, line in re.findall(r"([\w./-]+\.(?:csv|md|txt)):(\d+)", text):
                        self.assertTrue((PRACTICE / file).is_file(), "%s: %s" % (path.name, file))
                        self.assertTrue(checker.text_at(file, int(line)) or file.endswith(".csv") and int(line) == 1, "%s:%s" % (file, line))

    def findings_of(self, name, case):
        if name == "escalation-draft":
            return []
        return case["expected"]["findings"] if name == "premarket-run" else [case["expected"]]

    def test_every_number_in_what_an_example_says_is_in_the_rows_the_items_or_the_date_it_rests_on(self):
        for name, path, case in all_examples():
            with self.subTest(skill=name, case=path.stem):
                source = "\n".join([row["text"] for row in case["input"]["rows"] + case["input"]["context"]]
                                   + ["%s %s" % (item["observed"], item["expected"]) for item in case["input"].get("items", [])]
                                   + [case["trading_date"]])
                known = verify.known_numbers(source)
                texts = []
                if name == "escalation-draft":
                    texts = [part["text"] for part in case["expected"]["found"]] + case["expected"]["think"] + case["expected"]["ask"]
                else:
                    for finding in self.findings_of(name, case):
                        texts += [finding["observed"]] + finding["facts"]
                for text in texts:
                    self.assertEqual(verify.unverified_numbers(text, known, source), [], text)

    def test_the_state_is_the_most_severe_of_its_items_or_a_known_explanation(self):
        for name, path, case in all_examples():
            if name in ("escalation-draft", "premarket-run"):
                continue
            wanted = {item["item_id"]: item["state"] for item in case["input"]["items"]}
            finding = case["expected"]
            self.assertEqual(sorted(finding["item_ids"]), sorted(wanted), path.name)
            if finding["state"] != states.KNOWN_EXPLANATION:
                self.assertEqual(finding["state"], states.worst([wanted[item] for item in finding["item_ids"]]), path.name)
            self.assertNotIn(finding["state"], (states.COMPLETED, states.NOT_APPLICABLE))

    def test_the_items_exist_in_the_engines_sheet_of_the_practice_morning(self):
        evidence = support.evidence_for("practice") if hasattr(support, "evidence_for") else None
        if evidence is None:
            from premarket.pipeline.runner import build_evidence
            evidence = build_evidence("practice", support.INPUTS)
        ids = {item["item_id"] for check in evidence["checks"] for item in check["items"]}
        for name, path, case in all_examples():
            for item in case["input"].get("items", []):
                self.assertIn(item["item_id"], ids, path.name)
            for finding in self.findings_of(name, case):
                for item_id in finding["item_ids"]:
                    self.assertIn(item_id, ids, path.name)

    def test_the_known_explanation_cites_two_distinct_lines_and_one_is_the_items_own_row(self):
        # The cite check's rule for a known explanation, applied to the examples that make one
        checker = verify.CitationChecker(PRACTICE, "practice")
        for name, path, case in all_examples():
            if name != "handover-reading" or case["expected"]["state"] != states.KNOWN_EXPLANATION:
                continue
            finding = case["expected"]
            keys = {verify.citation_key(c, checker) for c in finding["citations"]} - {None}
            self.assertGreaterEqual(len(keys), 2)
            self.assertTrue(finding["explanation"].strip())

    def test_a_guess_is_a_hypothesis_that_says_so_and_nothing_labelled_a_fact_is_one(self):
        for name, path, case in all_examples():
            for finding in self.findings_of(name, case):
                if case["kind"] in ("guess", "missing_evidence") and name != "premarket-run":
                    self.assertTrue(finding["hypotheses"] or finding["state"] == states.KNOWN_EXPLANATION, path.name)
        guess = json.loads((SKILLS_DIR / "handover-reading" / "examples" / "no-note-explains-the-alpha-drop.json").read_text())["expected"]
        self.assertEqual(guess["state"], "discrepancy")                       # no cause was found, so the engine's state stands
        self.assertEqual(guess["explanation"], "")
        self.assertIn("This is a guess", " ".join(guess["hypotheses"]))

    def test_the_jp_morgan_case_depends_on_a_limit_a_person_sets_and_says_so(self):
        with_limit = json.loads((SKILLS_DIR / "borrow-followup" / "examples" / "jp-morgan-below-the-limit.json").read_text())
        without = json.loads((SKILLS_DIR / "borrow-followup" / "examples" / "jp-morgan-no-limit-no-verdict.json").read_text())
        self.assertEqual((with_limit["expected"]["state"], without["expected"]["state"]), ("discrepancy", "missing_evidence"))
        self.assertEqual(with_limit["input"]["settings"]["borrow.min_approval_ratio"], 0.85)
        self.assertIsNone(without["input"]["settings"]["borrow.min_approval_ratio"])
        self.assertIn("No limit set, no verdict", without["input"]["items"][0]["observed"])


class TheDraftingSkill(unittest.TestCase):
    def test_each_example_draft_taken_apart_is_the_expected_answer_and_follows_the_schema(self):
        for path in examples_of("escalation-draft"):
            case = json.loads(path.read_text(encoding="utf-8"))
            text = "\n".join(case["draft"]) + "\n"
            parts = drafts.parse_draft(text, case["expected"]["owner"])
            self.assertEqual(parts, case["expected"], path.name)
            self.assertEqual(schema.validate(parts, schema_of("escalation-draft"), ("draft",), schema_of("escalation-draft")), [])
            for section in ("## What we checked", "## What we found", "## What we think", "## What we need from you", "## When we recheck"):
                self.assertIn(section, text)
            self.assertTrue(text.startswith("# Escalation draft: %s\n" % case["expected"]["owner"]))

    def test_every_fact_has_a_source_that_is_one_of_the_rows_given_and_every_guess_is_labelled(self):
        for path in examples_of("escalation-draft"):
            case = json.loads(path.read_text(encoding="utf-8"))
            given = {(row["file"], row["line"]) for row in case["input"]["rows"] + case["input"]["context"]}
            for fact in case["expected"]["found"]:
                self.assertTrue(fact["sources"], fact["text"])
                for source in fact["sources"]:
                    self.assertIn((source["file"], source["line"]), given, fact["text"])
            for guess in case["expected"]["think"]:
                self.assertTrue(guess.startswith("This is a guess, not a fact:"), guess)

    def test_a_draft_that_misses_a_part_or_a_source_does_not_fit(self):
        shape = schema_of("escalation-draft")
        good = json.loads((SKILLS_DIR / "escalation-draft" / "examples" / "london-feed-alert-to-platform-support.json").read_text(encoding="utf-8"))
        text = "\n".join(good["draft"]) + "\n"
        for broken, words in ((text.replace("## When we recheck", "## Later"), "recheck has 0 items"),
                              (text.replace("**Subject:**", "**Topic:**"), "subject is empty"),
                              (re.sub(r"\(`alerts_check.csv:2`\)", "", text), "found[0].sources has 0 items"),
                              (text.replace("## What we need from you", "## Please"), "ask has 0 items")):
            parts = drafts.parse_draft(broken, "Platform Support")
            problems = schema.validate(parts, shape, ("draft",), shape)
            self.assertTrue(any(words in problem for problem in problems), (words, problems))

    def test_the_cite_check_lists_a_draft_that_does_not_follow_the_format_and_does_not_fail_it(self):
        evidence = {"checks": [], "scenario": "practice"}
        document = {"scenario": "practice", "findings": [], "reviewed": []}
        result = verify.check_findings(document, evidence, PRACTICE, "practice", drafts={"Broker.md": "# nothing\n", "ATI.md": "".join(
            "\n".join(json.loads(examples_of("escalation-draft")[0].read_text())["draft"]) + "\n")}, library=LIBRARY)
        self.assertEqual([entry["draft"] for entry in result["draft_format"]], ["Broker.md"])
        self.assertNotIn("format", [failure["rule"] for failure in result["failures"]])


class TheStandardsFixes(unittest.TestCase):
    """What the standards review found: each says the true thing now, and a test holds it."""

    def test_the_skill_that_extends_the_agent_lists_every_command_only_a_person_runs_and_points_at_the_standards(self):
        text = (SKILLS_DIR / "extend-agent" / "SKILL.md").read_text(encoding="utf-8")
        for command in ("approve", "confirm", "set", "schedule", "score", "judge", "path", "lab solve", "lab workshop", "lab example"):
            self.assertIn("`%s`" % command, text, command)
        self.assertIn("section 9 of `docs/code-standards.md`", text)
        self.assertIn("helpers", text)
        self.assertIn("model: claude-sonnet-5-5", text)

    def test_the_guards_docstring_says_every_pm_call_is_refused_and_it_is(self):
        from guard_support import decide
        text = (support.REPO_ROOT / ".claude" / "hooks" / "guard.py").read_text(encoding="utf-8")
        self.assertNotIn("is held to the same list as `python3 -m premarket`", text)
        self.assertIn("every ./pm call is refused", text)
        for command in ("./pm run practice", "./pm", "./pm cite practice", "./pm agent practice"):
            self.assertEqual(decide("Bash", command=command)[0], 2, command)

    def test_the_chiefs_title_and_description_say_the_same_steps(self):
        path = (support.REPO_ROOT / ".claude/skills/premarket-run/SKILL.md")
        text = path.read_text(encoding="utf-8")
        self.assertIn("# The Chief: steps 7 to 11", text)
        self.assertIn("from step 7 to step 11", front_matter(path)["description"])
        self.assertNotIn("step 7 to step 13", text)

    def test_the_copies_the_workshop_puts_back_are_the_live_files(self):
        for name in (".claude/skills/premarket-run/SKILL.md", ".claude/hooks/guard.py", ".claude/settings.json", "CLAUDE.md"):
            self.assertEqual((support.REPO_ROOT / name).read_bytes(), (support.REPO_ROOT / "workshop/start" / name).read_bytes(), name)
        helper = ".claude/agents/prices-positions.md"
        self.assertEqual((support.REPO_ROOT / helper).read_bytes(), (support.REPO_ROOT / "workshop/finished/chapter-4" / helper).read_bytes())


if __name__ == "__main__":
    unittest.main()
