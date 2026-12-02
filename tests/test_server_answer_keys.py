"""The answer keys: a key that ships with the repo is read-only in the app, and a person writes their own."""
from __future__ import annotations

import unittest

from server_support import ServerCase


class AnswerKeys(ServerCase):
    SHIPPED = ("best_case", "held_out", "worst_case")
    MESSAGE = "This answer key ships with the repo. Write your own key for the practice morning."

    def key_file(self, day):
        return self.repo / "evals/golden" / ("%s.agent.json" % day)

    def test_the_keys_that_ship_with_the_repo_cannot_be_changed_in_the_app(self):
        for day in self.SHIPPED:
            before = self.key_file(day).read_bytes()
            for body in ({"expected_findings": [], "expected_reviews": []}, {}, [1], {"expected_findings": "nonsense"}):
                answer = self.put("/api/answer-key/" + day, body)
                self.assertEqual((answer.status, answer.error["code"], answer.error["message"]), (403, "key_is_shipped", self.MESSAGE), (day, body))
            self.assertEqual(self.key_file(day).read_bytes(), before, day)
        self.assertEqual(self.put("/api/answer-key/best_case", {"by": "Ana Silva"}, token=False).status, 403)   # the token is checked first, as for every change

    def test_a_key_reads_as_its_findings_and_its_reviews(self):
        self.put("/api/answer-key/lab_day", {"by": "Ana Silva", "expected_findings": [], "expected_reviews": []})
        self.assertEqual(sorted(self.get("/api/answer-key/lab_day").json), ["expected_findings", "expected_reviews", "written"])
        self.assertEqual(sorted(self.get("/api/answer-key/worst_case").json), ["expected_findings", "expected_reviews"])

    def test_the_pairs_own_key_and_a_days_without_one_stay_editable(self):
        for day in ("lab_day", "sample_day", "worst_case_t2"):
            answer = self.put("/api/answer-key/" + day, {"by": "Ana Silva", "expected_findings": [{"item_ids_any": ["3:UBS"]}], "expected_reviews": []})
            self.assertEqual(answer.status, 200, day)
            self.assertTrue(self.key_file(day).is_file())

    def test_the_refusal_for_a_shipped_key_comes_after_the_day_check(self):
        self.assertEqual(self.put("/api/answer-key/nope", {"by": "Ana Silva"}).status, 404)
        self.assertEqual(self.put("/api/answer-key/best_case%20", {"by": "Ana Silva"}).status, 400)


if __name__ == "__main__":
    unittest.main()
