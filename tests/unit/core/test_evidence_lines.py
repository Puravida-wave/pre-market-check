"""Evidence line numbers are the lines a text editor shows, and ids keep their leading zeros."""
from __future__ import annotations

import csv
import json
import unittest

import support
from premarket.core.csvio import read_table


def cells_on_line(path, line_number):
    """Read one physical line of a CSV on its own, without using the engine's reader."""
    text = path.read_text(encoding="utf-8").split("\n")
    return next(csv.reader([text[line_number - 1]]))


class EvidencePointsAtTheRightCells(unittest.TestCase):
    def test_every_reference_in_every_scenario(self):
        for scenario in support.SCENARIOS:
            evidence = support.evidence_for(scenario)
            for item in support.items_of(evidence).values():
                for ref in item["evidence"]:
                    with self.subTest(scenario=scenario, item=item["item_id"], ref="%s:%s" % (ref["file"], ref["line"])):
                        path = support.INPUTS / scenario / ref["file"]
                        self.assertTrue(path.is_file())
                        self.assertGreaterEqual(ref["line"], 2, "line 1 is the header")
                        header = cells_on_line(path, 1)
                        row = cells_on_line(path, ref["line"])
                        self.assertTrue(ref["fields"])
                        for column, cell in ref["fields"].items():
                            self.assertEqual(cell, row[header.index(column)])

    def test_known_lines(self):
        items = support.items_of(support.evidence_for("worst_case"))

        def ref(item_id, filename):
            return next(r for r in items[item_id]["evidence"] if r["file"] == filename)

        self.assertEqual(ref("1:HSBA.L", "close_price_check.csv")["line"], 7)
        self.assertEqual(ref("1:HSBA.L", "close_price_check.csv")["fields"]["qtg"], "702.30")
        self.assertEqual(ref("1:MSFT.OQ", "close_price_check.csv")["fields"]["qtg"], "-1")
        self.assertEqual(ref("1:7203.T", "trading_hours.csv")["line"], 5)  # the Tokyo holiday row
        self.assertEqual(ref("0:XNYS", "iota_engines.csv")["line"], 4)
        self.assertEqual(ref("2:AAPL.OQ", "manual_trades_check.csv")["line"], 4)
        self.assertEqual(ref("6:CHG-20261104-0005", "risk_settings_check.csv")["line"], 7)
        self.assertEqual(ref("7:XTKS", "tyburn_check.csv")["line"], 5)
        self.assertEqual(ref("9:ALPHA_VOL_03:EU", "alpha_strength_previous.csv")["line"], 7)
        self.assertEqual(ref("12:APAC", "forecast_desire_check.csv")["line"], 4)
        self.assertEqual(ref("14:XNAS", "premarket_sample_sources.csv")["line"], 4)

    def test_leading_zeros_survive(self):
        items = support.items_of(support.evidence_for("worst_case"))
        extractor = next(r for r in items["2:SAP.DE"]["evidence"] if r["file"] == "position_extractor.csv")
        self.assertEqual(extractor["fields"]["dpfmId"], "00023401")
        trade = next(r for r in items["2:SAP.DE"]["evidence"] if r["file"] == "manual_trades_check.csv")
        self.assertEqual(trade["fields"]["ca"], "0071")
        self.assertEqual(trade["fields"]["dpfmId"], "00023401")
        instruction = next(r for r in items["6b:RI-000781"]["evidence"] if r["file"] == "risk_instructions.csv")
        self.assertEqual(instruction["fields"]["ref"], "00451")
        text = json.dumps(support.evidence_for("worst_case"))
        self.assertIn('"00023401"', text)
        self.assertNotIn('"23401"', text)
        self.assertIn("CA 0071", items["2:SAP.DE"]["observed"])
        self.assertIn("CA reference 0071", items["2b:MT-0004513"]["observed"])
        self.assertIn("dpfmId 00056789", items["2:BNP.PA"]["observed"])


class ReaderRules(support.TempCase):
    def write(self, name, text):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_empty_cell_is_missing_not_zero(self):
        table = read_table(self.write("t.csv", "id,qty,flag\n00012,,True\n"))
        row = table.rows[0]
        self.assertEqual(row.get("id"), "00012")
        self.assertIsNone(row.get("qty"))
        self.assertIsNone(row.number("qty"))
        self.assertIs(row.flag("flag"), True)

    def test_line_numbers_follow_the_editor_with_quoted_line_breaks_and_blank_lines(self):
        text = 'id,note\nA,"first\nsecond"\n\nB,plain\n'
        table = read_table(self.write("t.csv", text))
        self.assertEqual([(r.get("id"), r.line) for r in table], [("A", 2), ("B", 5)])

    def test_bad_number_names_file_line_and_column(self):
        row = read_table(self.write("t.csv", "id,ticks\nA,N/A\n")).rows[0]
        with self.assertRaises(ValueError) as caught:
            row.integer("ticks")
        self.assertIn("t.csv line 2, column ticks", str(caught.exception))

    def test_header_with_a_byte_order_mark_is_read(self):
        path = self.tmp / "t.csv"
        path.write_bytes(b"\xef\xbb\xbfid,qty\nA,1\n")
        self.assertEqual(read_table(path).header, ["id", "qty"])


if __name__ == "__main__":
    unittest.main()
