"""config/dictionary.json: every column of the client's 22 files, with its type, unit, allowed values and the IDs that link it."""
from __future__ import annotations

import csv
import json
import unittest

import support
from premarket.core.timeutil import parse_date, parse_utc

DICTIONARY = json.loads((support.REPO_ROOT / "config" / "dictionary.json").read_text(encoding="utf-8"))
TYPES = {"text", "id", "number", "integer", "flag", "date", "datetime", "ticks"}
KEYS = {"type", "unit", "allowed", "allowed_from", "meaning", "ids"}
THE_CLIENTS_DAYS = ("practice", "sample_day")   # the 22 files as they were sent: the values are the client's, not generated


def header_of(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return [cell.strip() for cell in next(csv.reader(handle))]


class EveryColumnIsThere(unittest.TestCase):
    def test_the_dictionary_lists_the_22_files_and_nothing_else(self):
        names = sorted(path.name for path in (support.INPUTS / "practice").glob("*.csv"))
        self.assertEqual(len(names), 22)
        self.assertEqual(sorted(DICTIONARY["files"]), names)

    def test_it_lists_every_column_of_every_file_in_the_files_own_order_and_invents_none(self):
        for day in sorted(path.name for path in support.INPUTS.iterdir() if path.is_dir()):
            for path in sorted((support.INPUTS / day).glob("*.csv")):
                with self.subTest(day=day, file=path.name):
                    self.assertEqual(list(DICTIONARY["files"][path.name]["columns"]), header_of(path))

    def test_every_column_says_its_type_unit_allowed_values_and_links(self):
        for name, body in DICTIONARY["files"].items():
            for column, spec in body["columns"].items():
                with self.subTest(file=name, column=column):
                    self.assertEqual(set(spec), KEYS)
                    self.assertIn(spec["type"], TYPES)
                    self.assertIsInstance(spec["ids"], list)
                    if spec["allowed"] is not None:
                        self.assertTrue(spec["allowed_from"], "a list of allowed values says where it comes from")
                    for link in spec["ids"]:
                        self.assertIn(link["kind"], DICTIONARY["ids"])
                        self.assertIn(link["key"], DICTIONARY["ids"][link["kind"]]["keys"])

    def test_the_values_in_the_clients_files_are_what_the_dictionary_says(self):
        for day in THE_CLIENTS_DAYS:
            for path in sorted((support.INPUTS / day).glob("*.csv")):
                columns = DICTIONARY["files"][path.name]["columns"]
                with path.open(newline="", encoding="utf-8-sig") as handle:
                    for number, row in enumerate(csv.DictReader(handle), start=2):
                        for column, cell in row.items():
                            cell, spec = cell.strip(), columns[column.strip()]
                            if not cell:
                                continue
                            where = "%s %s line %d column %s %r" % (day, path.name, number, column, cell)
                            kind = spec["type"]
                            if kind == "number":
                                float(cell)
                            elif kind in ("integer", "ticks"):
                                int(cell)
                            elif kind == "date":
                                parse_date(cell)
                            elif kind == "datetime":
                                parse_utc(cell)
                            elif kind == "flag":
                                self.assertIn(cell, ("True", "False"), where)
                            if spec["allowed"] is not None:
                                self.assertIn(cell, spec["allowed"], where)

    def test_an_id_keeps_its_leading_zeros_because_it_is_never_a_number(self):
        for name, column in (("position_epsilon.csv", "dpfmId"), ("manual_trades_check.csv", "dpfmId"),
                             ("risk_instruction_changes.csv", "objectId")):
            self.assertEqual(DICTIONARY["files"][name]["columns"][column]["type"], "id")


class TheLinks(unittest.TestCase):
    def columns_of(self, kind, key):
        return sorted("%s:%s" % (name, column) for name, body in DICTIONARY["files"].items()
                      for column, spec in body["columns"].items() if any(link["kind"] == kind and link["key"] == key for link in spec["ids"]))

    def test_a_stock_is_its_ric_or_its_account_number(self):
        self.assertEqual(self.columns_of("stock", "account"), ["manual_trades_check.csv:dpfmId", "position_epsilon.csv:dpfmId",
                                                               "position_extractor.csv:dpfmId", "risk_instruction_changes.csv:objectId",
                                                               "risk_settings_check.csv:objectId"])
        self.assertIn("close_price_check.csv:id", self.columns_of("stock", "ric"))

    def test_a_market_is_a_venue_a_list_of_exchanges_or_the_start_of_an_alert_name(self):
        markets = self.columns_of("market", "mic")
        for needed in ("feed_health_check.csv:venue", "iota_engines.csv:exchange_ids", "alerts_check.csv:alertObjectName"):
            self.assertIn(needed, markets)
        link = next(link for link in DICTIONARY["files"]["alerts_check.csv"]["columns"]["alertObjectName"]["ids"] if link["kind"] == "market")
        self.assertEqual((link["read"], link["only_if_known"]), ({"before": "_"}, True))

    def test_an_engine_an_instruction_and_a_broker_have_their_ids(self):
        self.assertEqual(self.columns_of("engine", "engine_id"), ["alerts_check.csv:alertObjectName", "iota_engines.csv:engine_id",
                                                                  "iota_services.csv:engine_id"])
        self.assertEqual(self.columns_of("instruction", "jira_ticket"), ["risk_instruction_changes.csv:jiraTicket",
                                                                         "risk_instructions.csv:url", "risk_settings_check.csv:jiraTicket"])
        self.assertIn("manual_trades_check.csv:clr", self.columns_of("broker", "clearing_code"))
        self.assertIn("borrow_check.csv:PrimeBrokerBankName", self.columns_of("broker", "bank"))

    def test_the_broker_crosswalk_ties_each_bank_to_its_clearing_code_and_flags_barclays(self):
        crosswalk = {row["bank"]: row for row in DICTIONARY["crosswalks"]["broker"]}
        self.assertEqual({bank: row["clearing_code"] for bank, row in crosswalk.items()},
                         {"UBS": "UBSS", "J.P. Morgan": "JPMS", "Goldman Sachs": "GSCO", "Morgan Stanley": "MSCO", "Barclays": None})
        self.assertIn("no clearing code", crosswalk["Barclays"]["flag"])
        with (support.INPUTS / "practice" / "manual_trades_check.csv").open(newline="", encoding="utf-8-sig") as handle:
            codes = {row["clr"] for row in csv.DictReader(handle)}
        self.assertLessEqual(codes, {row["clearing_code"] for row in crosswalk.values()})


if __name__ == "__main__":
    unittest.main()
