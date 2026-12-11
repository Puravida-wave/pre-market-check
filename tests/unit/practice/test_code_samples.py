"""The code samples as plain values: which files of the repo are samples, and what one of them says (premarket/practice/code_samples.py).

A sample is a real file of the repo that a test runs: the files of examples/ (less examples/loop, which the agent may not read) and the
`*.sample.tsx` files of the shared screens' parts. The listing is the only list there is: a path is a sample when the listing gave it,
and a link is never entered, named or read. The reader knows nothing of HTTP: a path that is not one raises its own error."""
from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from premarket.practice import code_samples
from premarket.practice.code_samples import SampleError, list_samples, read_sample

SHARED = "practice-web/src/shared"


def write(root, relative, text="# a sample\n"):
    """A file of a small repo made for one test, with its folders."""
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def paths_of(listing):
    """The paths a listing gives, in the order it gives them."""
    return [row["path"] for row in listing["samples"]]


class SmallRepo(unittest.TestCase):
    """A folder that holds what a repo holds of samples, and things that are not samples."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="premarket_samples_")).resolve()
        self.addCleanup(shutil.rmtree, str(self.root), True)
        self.outside = Path(tempfile.mkdtemp(prefix="premarket_outside_")).resolve()
        self.addCleanup(shutil.rmtree, str(self.outside), True)
        write(self.outside, "secret.md", "# OUTSIDE-CANARY\n")
        write(self.root, "examples/README.md", "# the samples\n")
        write(self.root, "examples/checks/check_a.py", "print('a')\n")
        write(self.root, "examples/config/limit.json", "{}\n")
        write(self.root, "examples/loop/memory/secret.md", "# LOOP-CANARY\n")
        write(self.root, SHARED + "/ui/Button.sample.tsx", "export const Sample = () => null\n")
        write(self.root, SHARED + "/ui/Button.tsx", "export const Button = () => null\n")
        write(self.root, SHARED + "/rules/size.test.ts", "// not a sample\n")
        write(self.root, "premarket/engine.py", "# not a sample\n")


class TheListing(SmallRepo):
    def test_it_names_the_files_of_examples_and_the_shared_samples_and_nothing_else(self):
        found = list_samples(self.root)
        self.assertEqual(paths_of(found), ["examples/README.md", "examples/checks/check_a.py", "examples/config/limit.json",
                                           SHARED + "/ui/Button.sample.tsx"])
        self.assertFalse(found["truncated"])

    def test_each_row_says_the_group_and_the_size_and_names_no_other_key(self):
        rows = {row["path"]: row for row in list_samples(self.root)["samples"]}
        check = rows["examples/checks/check_a.py"]
        self.assertEqual(check, {"path": "examples/checks/check_a.py", "group": "engine", "bytes": len("print('a')\n")})
        self.assertEqual(rows[SHARED + "/ui/Button.sample.tsx"]["group"], "shared")

    def test_the_examples_the_agent_may_not_read_are_not_samples_in_any_spelling_of_their_folder(self):
        for name in ("loop", "Loop", "LOOP"):
            shutil.rmtree(str(self.root / "examples" / "loop"), True)
            write(self.root, "examples/%s/secret.md" % name)
            self.assertEqual([path for path in paths_of(list_samples(self.root)) if "secret" in path.lower()], [], name)
            shutil.rmtree(str(self.root / "examples" / name), True)

    def test_what_a_machine_leaves_beside_the_samples_is_not_a_sample(self):
        (self.root / "examples" / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")
        write(self.root, "examples/checks/__pycache__/check_a.cpython-39.pyc", "compiled")
        write(self.root, "examples/.env", "TOKEN=1")
        write(self.root, "examples/.hidden/notes.md")
        self.assertEqual(paths_of(list_samples(self.root))[:3], ["examples/README.md", "examples/checks/check_a.py", "examples/config/limit.json"])
        self.assertEqual([path for path in paths_of(list_samples(self.root)) if "pycache" in path or "/." in path], [])

    def test_a_link_is_never_entered_or_named(self):
        examples = self.root / "examples"
        os.symlink(str(self.outside), str(examples / "zz_outside"))
        os.symlink(str(self.outside / "secret.md"), str(examples / "checks" / "zz_linked.md"))
        os.symlink(str(self.root / "examples" / "loop"), str(examples / "zz_loop"))
        os.symlink(str(self.root / "premarket"), str(examples / "zz_engine"))
        listing = list_samples(self.root)
        self.assertEqual([path for path in paths_of(listing) if "zz_" in path], [])
        self.assertNotIn("CANARY", str(listing))

    def test_a_folder_of_samples_that_is_itself_a_link_is_not_listed(self):
        shutil.move(str(self.root / "examples"), str(self.outside / "examples"))
        os.symlink(str(self.outside / "examples"), str(self.root / "examples"))
        self.assertEqual(paths_of(list_samples(self.root)), [SHARED + "/ui/Button.sample.tsx"])

    def test_a_repo_without_the_shared_parts_has_only_the_examples(self):
        shutil.rmtree(str(self.root / "practice-web"))
        self.assertEqual(paths_of(list_samples(self.root)), ["examples/README.md", "examples/checks/check_a.py", "examples/config/limit.json"])

    def test_a_repo_without_samples_has_an_empty_listing_and_says_it_is_whole(self):
        shutil.rmtree(str(self.root / "practice-web"))
        shutil.rmtree(str(self.root / "examples"))
        self.assertEqual(list_samples(self.root), {"samples": [], "truncated": False})

    def test_a_listing_that_is_cut_says_so(self):
        with mock.patch.object(code_samples, "MAX_SAMPLES", 2):
            found = list_samples(self.root)
        self.assertEqual(paths_of(found), ["examples/README.md", "examples/checks/check_a.py"])
        self.assertTrue(found["truncated"])

    def test_a_folder_that_cannot_be_read_is_an_error_that_says_which_and_never_an_empty_list(self):
        with mock.patch.object(code_samples.os, "scandir", side_effect=PermissionError("denied")):
            with self.assertRaises(SampleError) as caught:
                list_samples(self.root)
        self.assertEqual(caught.exception.reason, code_samples.UNREADABLE)
        self.assertIn("examples", str(caught.exception))
        self.assertNotIn(str(self.root), str(caught.exception))


class TheReader(SmallRepo):
    def test_a_listed_path_gives_its_text_exactly_as_the_file_has_it(self):
        text = "# check\r\nprint('é')\n\n"
        (self.root / "examples" / "checks" / "check_a.py").write_bytes(text.encode("utf-8"))
        answer = read_sample(self.root, "examples/checks/check_a.py")
        self.assertEqual(answer, {"path": "examples/checks/check_a.py", "group": "engine", "bytes": len(text.encode("utf-8")),
                                  "text": text, "too_big": False})

    def test_every_path_the_listing_gives_can_be_read(self):
        for path in paths_of(list_samples(self.root)):
            self.assertEqual(read_sample(self.root, path)["path"], path)

    def test_a_path_the_listing_did_not_give_is_refused_in_every_spelling(self):
        asked = ("../outside", "/etc/passwd", str(self.root / "examples" / "README.md"), "examples", "examples/", "", ".", "README.md",
                 "checks/check_a.py", "EXAMPLES/README.md", "examples//README.md", "examples/./README.md",
                 "examples/checks/../README.md", "examples/README.md\x00", "examples\\README.md", "examples/README.md ",
                 "examples/loop/memory/secret.md", "examples/Loop/memory/secret.md", "premarket/engine.py",
                 SHARED + "/ui/Button.tsx", SHARED + "/rules/size.test.ts", "x" * 5000, None, 7, ["examples/README.md"])
        for path in asked:
            with self.subTest(path=str(path)[:40]):
                with self.assertRaises(SampleError) as caught:
                    read_sample(self.root, path)
                self.assertEqual(caught.exception.reason, code_samples.NOT_LISTED)

    def test_a_listed_file_that_became_a_link_is_not_read(self):
        target = self.root / "examples" / "checks" / "check_a.py"
        target.unlink()
        os.symlink(str(self.outside / "secret.md"), str(target))
        with self.assertRaises(SampleError) as caught:
            read_sample(self.root, "examples/checks/check_a.py")
        self.assertNotIn("CANARY", str(caught.exception))

    def test_a_file_that_goes_between_the_listing_and_the_reading_is_an_error_that_says_so(self):
        real_open = os.open

        def gone(path, flags, *more):
            if str(path).endswith("check_a.py"):
                raise FileNotFoundError(path)
            return real_open(path, flags, *more)

        with mock.patch.object(code_samples.os, "open", side_effect=gone):
            with self.assertRaises(SampleError) as caught:
                read_sample(self.root, "examples/checks/check_a.py")
        self.assertEqual(caught.exception.reason, code_samples.UNREADABLE)
        self.assertNotIn(str(self.root), str(caught.exception))

    def test_a_huge_file_is_not_read_and_says_how_big_it_is(self):
        write(self.root, "examples/checks/zz_huge.py", "# filler\n" * 100)
        with mock.patch.object(code_samples, "MAX_BYTES", 50):
            answer = read_sample(self.root, "examples/checks/zz_huge.py")
        self.assertEqual((answer["text"], answer["too_big"], answer["bytes"]), (None, True, len("# filler\n") * 100))

    def test_a_file_that_is_not_text_is_an_error_and_not_garbage(self):
        (self.root / "examples" / "checks" / "zz_picture.py").write_bytes(b"\x89PNG\r\n\x1a\n\xff\xfe\x00")
        with self.assertRaises(SampleError) as caught:
            read_sample(self.root, "examples/checks/zz_picture.py")
        self.assertEqual(caught.exception.reason, code_samples.NOT_TEXT)

    def test_a_page_or_a_picture_that_is_text_comes_back_as_text(self):
        markup = '<script>alert("XSS-CANARY")</script>'
        write(self.root, "examples/zz_page.html", markup)
        self.assertEqual(read_sample(self.root, "examples/zz_page.html")["text"], markup)

    def test_listing_and_reading_write_nothing(self):
        before = {path: path.stat().st_mtime_ns for path in self.root.rglob("*") if path.is_file()}
        list_samples(self.root)
        read_sample(self.root, "examples/README.md")
        self.assertEqual({path: path.stat().st_mtime_ns for path in self.root.rglob("*") if path.is_file()}, before)
        self.assertEqual(sorted(path.name for path in self.root.iterdir()), ["examples", "practice-web", "premarket"])


class TheRealRepo(unittest.TestCase):
    def test_the_samples_of_this_repo_are_listed_and_each_one_reads(self):
        root = Path(__file__).resolve().parents[3]
        found = list_samples(root)
        self.assertIn("examples/checks/check_17_alpha_strength_range.py", paths_of(found))
        self.assertEqual([path for path in paths_of(found) if path.startswith("examples/loop")], [])
        for row in found["samples"]:
            answer = read_sample(root, row["path"])
            self.assertEqual((answer["bytes"], answer["text"] is None), (row["bytes"], row["bytes"] > code_samples.MAX_BYTES), row)


if __name__ == "__main__":
    unittest.main()
