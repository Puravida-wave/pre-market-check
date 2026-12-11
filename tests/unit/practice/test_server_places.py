"""GET /api/start on the workshop app (Practice), and the places both servers answer it with (premarket/practice/places.py, shared).

Alone, Practice lists itself and nothing is left to choose; the answer is a read that needs no token, and the wall asks its Host all the
same. A place that is not bound, or that is not a place, is refused, and the places are always listed Practice first. The App's side,
alone and beside Practice, is held by app/backend/tests/test_start.py."""
from __future__ import annotations

import unittest

from premarket.practice.places import APP, PRACTICE, Places
from server_support import ServerCase

KEYS = ["id", "sentence", "title", "url"]


class AnApp:
    """What the places read of an app: the port it is bound to (None before it is), its mode, and the places it was told about."""

    def __init__(self, port, mode="sandbox"):
        self.port, self.mode, self.places = port, mode, None


class ThePracticeAlone(ServerCase):
    def test_it_lists_itself_with_the_address_it_is_bound_to_and_no_mode(self):
        found = self.get("/api/start").json["places"]
        self.assertEqual(len(found), 1)
        self.assertEqual(sorted(found[0]), KEYS)
        self.assertEqual((found[0]["id"], found[0]["title"], found[0]["url"]), (PRACTICE, "Practice", self.base))

    def test_its_sentence_is_one_sentence_in_plain_words(self):
        self.assertRegex(self.get("/api/start").json["places"][0]["sentence"], r"^[A-Z][^.\n]+\.$")

    def test_it_is_a_read_that_needs_no_token_and_the_wall_asks_the_host_all_the_same(self):
        self.assertEqual(self.api("GET", "/api/start", token=False).status, 200)
        self.assertEqual(self.raw_request("GET", "/api/start", host="evil.example").status, 403)
        self.assertEqual(self.api("POST", "/api/start", {}).status, 405)


class PlacesAreChecked(ServerCase):
    def test_a_place_that_is_not_bound_is_refused_and_so_is_a_place_nobody_knows(self):
        with self.assertRaises(ValueError):
            Places({APP: AnApp(None)})
        with self.assertRaises(ValueError):
            Places({"somewhere": self.app})

    def test_the_order_is_practice_then_app_whatever_order_they_were_given_in(self):
        places = Places({APP: AnApp(8801), PRACTICE: self.app})
        self.assertEqual([row["id"] for row in places.answer()["places"]], [PRACTICE, APP])


if __name__ == "__main__":
    unittest.main()
