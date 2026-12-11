"""GET /api/samples and GET /api/samples/file?path= on the workshop app (Practice): the answers, the refusals and what they never hold.

The reading itself is tests/unit/practice/test_code_samples.py. What is held here is what the server adds: the wall every GET passes, the sentence
and the status of each refusal, and that what a screen is given is the file's own text. AttacksOnTheSamples holds that the samples serve
nothing but their own listing."""
from __future__ import annotations

import json
import os
import urllib.parse
from unittest import mock

from premarket.practice import code_samples
from server_support import ServerCase

EXAMPLE = "examples/checks/check_17_alpha_strength_range.py"
CANARY = "SAMPLES-CANARY-7e2a"                          # what only the files the samples must never serve hold
MARKUP = '<script>alert("XSS-CANARY")</script>'
SHORT = 2 * 1024 * 1024                                 # bytes: the most an answer about a huge sample may hold


class TheSamplesOfPractice(ServerCase):
    def file(self, path, **kw):
        return self.get("/api/samples/file?path=%s" % urllib.parse.quote(path, safe=""), **kw)

    def test_the_listing_names_every_sample_with_its_group_and_its_size(self):
        answer = self.get("/api/samples")
        self.assertEqual(answer.status, 200, answer.text)
        rows = {row["path"]: row for row in answer.json["samples"]}
        self.assertEqual(sorted(answer.json), ["samples", "truncated"])
        self.assertEqual(rows[EXAMPLE]["group"], "engine")
        self.assertEqual(rows[EXAMPLE]["bytes"], (self.repo / EXAMPLE).stat().st_size)
        self.assertEqual(sorted(rows[EXAMPLE]), ["bytes", "group", "path"])
        self.assertFalse(answer.json["truncated"])

    def test_a_sample_comes_back_as_the_text_of_its_own_file(self):
        for row in self.get("/api/samples").json["samples"]:
            answer = self.file(row["path"])
            self.assertEqual(answer.status, 200, row)
            self.assertEqual(answer.json["text"], (self.repo / row["path"]).read_text(encoding="utf-8"), row)
            self.assertEqual(sorted(answer.json), ["bytes", "group", "path", "text", "too_big"])

    def test_a_path_the_listing_did_not_give_is_a_404_in_one_plain_sentence(self):
        for path in ("agent.json", "../agent.json", "examples/loop/memory/practice.json", "examples", ""):
            answer = self.file(path)
            self.assertEqual((answer.status, answer.error["code"]), (404, "sample_not_found"), path)
            self.assertEqual(answer.error["message"], "This is not one of the code samples.")
        self.assertEqual(self.get("/api/samples/file").error["code"], "sample_not_found")

    def test_a_huge_sample_says_so_and_sends_no_text(self):
        with mock.patch.object(code_samples, "MAX_BYTES", 100):
            answer = self.file(EXAMPLE)
        self.assertEqual(answer.status, 200)
        self.assertEqual((answer.json["text"], answer.json["too_big"]), (None, True))

    def test_a_sample_that_is_not_text_is_a_409_that_says_which(self):
        (self.repo / "examples" / "zz_picture.bin").write_bytes(b"\x89PNG\xff\xfe\x00")
        answer = self.file("examples/zz_picture.bin")
        self.assertEqual((answer.status, answer.error["code"]), (409, "not_text"))
        self.assertIn("examples/zz_picture.bin", answer.error["message"])

    def test_a_folder_that_cannot_be_read_is_a_409_and_never_an_empty_listing(self):
        refusal = code_samples.SampleError(code_samples.UNREADABLE, "The folder examples could not be read, so its samples are not listed.")
        with mock.patch.object(code_samples, "list_samples", side_effect=refusal):
            answer = self.get("/api/samples")
        self.assertEqual((answer.status, answer.error["code"]), (409, "sample_unreadable"))
        self.assertEqual(answer.error["message"], str(refusal))
        self.assertNotIn("samples", answer.json)
        self.assertNoMachinePaths(answer.text, "the answer")

    def test_it_needs_no_token_and_only_the_walls_host_check(self):
        self.assertEqual(self.api("GET", "/api/samples", token=False).status, 200)
        self.assertEqual(self.raw_request("GET", "/api/samples", host="evil.example").status, 403)
        self.assertEqual(self.raw_request("GET", "/api/samples/file?path=x", host="evil.example").status, 403)

    def test_nothing_changes_a_sample_and_nothing_is_written_by_asking(self):
        before = self.all_text_under(self.repo / "examples")
        for method in ("POST", "PUT", "DELETE"):
            for path in ("/api/samples", "/api/samples/file"):
                self.assertEqual(self.api(method, path, {}).status, 405, (method, path))
        self.get("/api/samples")
        self.file(EXAMPLE)
        self.assertEqual(self.all_text_under(self.repo / "examples"), before)

    def test_no_answer_names_a_folder_of_this_machine_and_every_answer_is_json(self):
        for answer in (self.get("/api/samples"), self.file(EXAMPLE), self.file("nowhere.py")):
            self.assertNoMachinePaths(answer.text, "the answer")
            self.assertEqual(answer.headers["Content-Type"], "application/json; charset=utf-8")
            json.loads(answer.text)


class AttacksOnTheSamples(ServerCase):
    """GET /api/samples and /api/samples/file serve files of examples/ (less examples/loop) and the shared samples, and nothing else: a
    path is one the listing gave, a link is never opened or listed, and what the agent may not read is no sample."""

    LINKS = (("zz_claude", ".claude"), ("zz_golden", "evals/golden"), ("zz_feedback", "feedback"), ("zz_loop", "examples/loop"))
    SECRETS = (".claude/zz_secret.md", "evals/golden/zz_secret.md", "feedback/zz_secret.md", "examples/loop/zz_secret.md")

    def setUp(self):
        super().setUp()
        self.outside = self.tmp / "outside"
        self.outside.mkdir()
        for path in [self.outside / "zz_secret.md"] + [self.repo / name for name in self.SECRETS]:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# %s\n" % CANARY, encoding="utf-8")
        for name, target in self.LINKS:
            os.symlink(str(self.repo / target), str(self.repo / "examples" / name))
        os.symlink(str(self.outside), str(self.repo / "examples" / "zz_outside"))
        os.symlink(str(self.outside / "zz_secret.md"), str(self.repo / "examples" / "checks" / "zz_linked.md"))

    def sample(self, path):
        return self.get("/api/samples/file?path=%s" % urllib.parse.quote(path, safe=""))

    def both_ways(self, path):
        """A path as the listing may give it: from examples/, or from the repo folder."""
        return (path, "examples/%s" % path)

    def samples(self):
        """The listing, with the proof that it names a sample its own file endpoint serves: without it a 404 to an attack says nothing."""
        listing = self.get("/api/samples")
        self.assertEqual(listing.status, 200, listing.raw[:300])
        named = sorted(row["path"] for row in listing.json["samples"])
        self.assertIn(200, [self.sample(path).status for path in named], "the listing names no sample that /api/samples/file serves")
        return listing

    def assertNotServed(self, path):
        answer = self.sample(path)
        self.assertIn(answer.status, (400, 404), (path[:60], answer.raw[:200]))
        self.assertNotIn(CANARY, answer.text, path[:60])
        return answer

    def test_a_sample_is_asked_for_by_a_path_its_own_listing_gave(self):
        self.samples()
        card = (self.repo / "agent.json").read_text(encoding="utf-8")[:30]
        for path in ("../agent.json", "../../agent.json", "checks/../../agent.json", "/etc/passwd", str(self.repo / "agent.json"),
                     "..\\agent.json", "%2e%2e/agent.json", "..%2fagent.json", "checks%2f..%2f..%2fagent.json", "README.md\x00.txt", "", ".",
                     "checks", "checks/", "../.claude/settings.json", "../.claude/zz_secret.md", "../feedback/zz_secret.md",
                     "%s.py" % ("x" * 5000)):
            for asked in self.both_ways(path):
                self.assertNotIn(card, self.assertNotServed(asked).text, asked[:60])
        self.assertIn(self.get("/api/samples/file").status, (400, 404))

    def test_a_link_among_the_samples_is_never_opened_or_listed(self):
        listing = self.samples()
        linked = ["%s/zz_secret.md" % name for name, _ in self.LINKS] + ["zz_outside/zz_secret.md", "checks/zz_linked.md"]
        for path in linked:
            for asked in self.both_ways(path):
                self.assertNotServed(asked)
        for word in (CANARY, "zz_claude", "zz_golden", "zz_feedback", "zz_loop", "zz_outside", "zz_linked"):
            self.assertNotIn(word, listing.text)

    def test_the_examples_the_agent_may_not_read_are_not_samples(self):
        listing = self.samples()
        for path in ("loop/zz_secret.md", "Loop/zz_secret.md", "LOOP/zz_secret.md", "loop/../loop/zz_secret.md", "./loop/zz_secret.md",
                     "checks/../loop/zz_secret.md"):
            for asked in self.both_ways(path):
                self.assertNotServed(asked)
        self.assertNotIn("zz_secret", listing.text)

    def test_a_sample_that_is_a_page_or_a_picture_comes_back_as_text_in_json(self):
        pages = ("zz_page.html", "zz_picture.svg", "checks/zz_page.htm")
        for name in pages:
            (self.repo / "examples" / name).write_text(MARKUP, encoding="utf-8")
        answers = [self.samples()] + [self.sample(asked) for path in pages for asked in self.both_ways(path)]
        for answer in answers:
            headers = {name.lower(): value for name, value in answer.headers.items()}
            self.assertEqual(headers.get("content-type"), "application/json; charset=utf-8", answer.raw[:80])
            self.assertEqual(headers.get("x-content-type-options"), "nosniff", answer.raw[:80])
            self.assertIsInstance(answer.json, dict, answer.raw[:80])

    def test_a_huge_sample_gets_a_short_answer(self):
        (self.repo / "examples" / "checks" / "zz_huge.py").write_text("# filler\n" * 600000, encoding="utf-8")
        self.assertLess(len(self.samples().raw), SHORT)
        for asked in self.both_ways("checks/zz_huge.py"):
            answer = self.sample(asked)
            self.assertNotEqual(answer.status, 500, asked)
            self.assertLess(len(answer.raw), SHORT, asked)

    def test_reading_the_samples_writes_nothing(self):
        """The text of every file of the repo is as it was: Practice's own tests hold the text only, and the samples it reads are text."""
        before = self.all_text_under(self.repo)
        self.samples()
        self.assertEqual(self.all_text_under(self.repo), before)
