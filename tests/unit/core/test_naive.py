"""naive: the one-script alert check of the desk's notebook. It says London is ready, or shows the rows it matched, and
nothing about what it read."""
from __future__ import annotations

import support

ALL_CLEAR = "No unacknowledged errors. London is ready.\n"


class Naive(support.TempCase):
    def real(self, *argv):
        """naive only reads one file: it takes the folder of the days and nothing else."""
        return support.run_cli(*argv, "--inputs-dir", str(support.INPUTS))

    def cli(self, *argv):
        return support.run_cli(*argv, "--inputs-dir", str(self.inputs))

    def test_the_practice_morning_gets_the_all_clear_although_three_alerts_are_open(self):
        code, text = self.real("naive", "practice")
        self.assertEqual((code, text), (0, ALL_CLEAR))   # it says nothing else: not what it read, not what it skipped

    def test_it_filters_on_the_label_error_exactly_as_the_notebook_does(self):
        self.copy_scenario("practice")
        support.append_line(self.inputs / "practice", "alerts_check.csv", "Feed,error,False,XLON_MD_Primary,2026-11-04T07:50:00Z")
        support.append_line(self.inputs / "practice", "alerts_check.csv", "Feed,Error,True,XETR_MD_Primary,2026-11-04T07:51:00Z")
        self.assertEqual(self.cli("naive", "practice"), (0, ALL_CLEAR))   # lower case, and acknowledged: neither is a match

    def test_it_shows_the_rows_it_matched_with_the_header(self):
        code, text = self.real("naive", "worst_case")
        self.assertEqual(code, 1)
        self.assertEqual(text.splitlines(), ["category,level,acknowledged,alertObjectName,timestamp",
                                             "Borrow,Error,False,BorrowGenerator_Nomura,2026-11-04T06:50:12Z"])

    def test_it_shows_every_match(self):
        self.copy_scenario("practice")
        support.append_line(self.inputs / "practice", "alerts_check.csv", "Feed,Error,False,XETR_MD_Primary,2026-11-04T07:51:00Z")
        support.append_line(self.inputs / "practice", "alerts_check.csv", 'Feed,Error,False,"Odd, name",2026-11-04T07:52:00Z')
        code, text = self.cli("naive", "practice")
        self.assertEqual(code, 1)
        self.assertEqual(text.splitlines()[1:], ["Feed,Error,False,XETR_MD_Primary,2026-11-04T07:51:00Z",
                                                 'Feed,Error,False,"Odd, name",2026-11-04T07:52:00Z'])

    def test_a_missing_day_or_file_is_said_in_a_sentence_and_stops_with_exit_2(self):
        code, text = self.real("naive", "nowhere")
        self.assertEqual((code, text), (2, "Scenario folder not found: %s\n" % (support.INPUTS / "nowhere")))
        self.copy_scenario("practice")
        (self.inputs / "practice" / "alerts_check.csv").unlink()
        code, text = self.cli("naive", "practice")
        self.assertEqual(code, 2)
        self.assertIn("The alert check could not read alerts_check.csv: input file not found: alerts_check.csv", text)
