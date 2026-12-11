"""The wall both servers stand behind (premarket/practice/wall.py): who may ask, and the one sentence of each refusal at the wall.

Practice's server (premarket/practice/handler.py) and the desk App (app/backend/desk/core) both take these rules and these words from it.
Where the App differs it says so by a parameter: it refuses a page of the same site too, and it reads a Content-Length as its parser
(h11) does, digits and nothing else. Practice's own reading is held here as it was: int() reads "+5", " 5" and "5_0", and "-5" is too
big. The servers' tests (test_server_security.py) hold the same rules end to end."""
from __future__ import annotations

import ast
import unittest

import support
from premarket.practice import wall
from premarket.practice.common import ApiError

PORT = 8123
HOSTS = ("127.0.0.1:%d" % PORT, "localhost:%d" % PORT)
ORIGINS = ("http://127.0.0.1:%d" % PORT, "http://localhost:%d" % PORT)
TOKEN = "t" * 43
HANDLER = support.REPO_ROOT / "premarket" / "practice" / "handler.py"


class Refused(unittest.TestCase):
    def refused(self, check, *args, **keywords):
        """(status, code, message) of the refusal a check gives."""
        with self.assertRaises(ApiError) as caught:
            check(*args, **keywords)
        return caught.exception.status, caught.exception.code, caught.exception.message


class Host(Refused):
    def test_only_this_servers_own_address_passes_in_any_case_and_with_spaces(self):
        for host in ("127.0.0.1:%d" % PORT, " LOCALHOST:%d " % PORT):
            wall.check_host(host, HOSTS, PORT)
        for host in ("evil.example", "127.0.0.1", "127.0.0.1:1", "", None):
            self.assertEqual(self.refused(wall.check_host, host, HOSTS, PORT),
                             (403, "bad_host", "This address is not allowed. Open http://127.0.0.1:%d instead." % PORT), host)


class Origin(Refused):
    ANOTHER_SITE = (403, "bad_origin", "This request came from another site, so it was refused.")

    def test_no_origin_or_this_servers_own_passes_and_any_other_is_refused(self):
        for origin in (None, ORIGINS[0], " HTTP://LOCALHOST:%d " % PORT):
            wall.check_origin(origin, None, ORIGINS)
        for origin in ("https://evil.example", "null", "", "http://127.0.0.1", "file://"):
            self.assertEqual(self.refused(wall.check_origin, origin, None, ORIGINS), self.ANOTHER_SITE, origin)

    def test_a_page_a_browser_says_is_of_another_site_is_refused_and_one_of_the_same_site_only_when_named(self):
        for site in ("cross-site", " Cross-Site "):
            self.assertEqual(self.refused(wall.check_origin, None, site, ORIGINS), self.ANOTHER_SITE, site)
        for site in (None, "", "same-origin", "none", "same-site"):
            wall.check_origin(None, site, ORIGINS)          # Practice's rule: only another site is refused
        self.assertEqual(self.refused(wall.check_origin, None, "same-site", ORIGINS, refused_sites=("cross-site", "same-site")),
                         self.ANOTHER_SITE)


class TokenAndType(Refused):
    def test_only_this_launchs_token_passes(self):
        wall.check_token(TOKEN, TOKEN)
        for supplied in (None, "", "wrong", TOKEN[:-1], TOKEN + "x"):
            self.assertEqual(self.refused(wall.check_token, supplied, TOKEN),
                             (403, "bad_token", "This request has no valid session token. Reload the page and try again."), supplied)

    def test_only_a_json_body_passes_with_or_without_a_charset(self):
        for media in ("application/json", "Application/JSON; charset=utf-8"):
            wall.check_content_type(media)
        for media in (None, "", "text/plain", "application/jsonp", "text/json", "multipart/form-data"):
            self.assertEqual(self.refused(wall.check_content_type, media),
                             (400, "bad_content_type", "Send the request as application/json."), media)


class Length(Refused):
    CHUNKED = (400, "bad_body", "Send the request body with a Content-Length.")
    NOT_A_NUMBER = (400, "bad_body", "The Content-Length is not a number.")
    TOO_BIG = (400, "body_too_big", "The request is too big.")

    def test_no_length_is_no_body_and_a_length_up_to_the_most_is_read(self):
        for digits_only in (False, True):
            for declared, length in ((None, 0), ("", 0), ("0", 0), ("12", 12), (str(wall.MAX_BODY), wall.MAX_BODY), ("0012", 12)):
                self.assertEqual(wall.body_length(None, declared, digits_only=digits_only), length, (declared, digits_only))
            self.assertEqual(self.refused(wall.body_length, None, str(wall.MAX_BODY + 1), digits_only=digits_only), self.TOO_BIG)
            self.assertEqual(self.refused(wall.body_length, "chunked", "12", digits_only=digits_only), self.CHUNKED)

    def test_practice_reads_a_length_as_int_reads_it(self):
        for declared, length in (("+5", 5), (" 5", 5), ("5_0", 50)):
            self.assertEqual(wall.body_length(None, declared), length, declared)
        self.assertEqual(self.refused(wall.body_length, None, "-5"), self.TOO_BIG)
        for declared in ("x", "5x", "1.5", "five"):
            self.assertEqual(self.refused(wall.body_length, None, declared), self.NOT_A_NUMBER, declared)

    def test_digits_only_reads_a_length_as_h11_holds_it(self):
        for declared in ("+5", " 5", "5_0", "-5", "x", "1.5", "٥"):
            self.assertEqual(self.refused(wall.body_length, None, declared, digits_only=True), self.NOT_A_NUMBER, declared)
        self.assertEqual(self.refused(wall.body_length, None, "9" * 5000, digits_only=True), self.TOO_BIG)
        self.assertEqual(wall.body_length(None, "0" * 5000 + "7", digits_only=True), 7)


class Json(Refused):
    NOT_JSON = (400, "bad_json", "The request body is not valid JSON.")

    def test_a_body_is_json_or_refused(self):
        self.assertEqual(wall.json_body(b'{"a": [1, "\xc3\xa9"]}'), {"a": [1, "é"]})
        for raw in (b"{not json", b"\xff\xfe", b"[" * 100000 + b"]" * 100000):
            self.assertEqual(self.refused(wall.json_body, raw), self.NOT_JSON, raw[:10])


class Words(unittest.TestCase):
    def test_every_refusal_at_the_wall_is_one_plain_sentence_with_its_code(self):
        expected = {wall.bad_request(): (400, "bad_request", "The request address is not one this server understands."),
                    wall.not_found(): (404, "not_found", "There is nothing at this address."),
                    wall.method_not_allowed("PUT"): (405, "method_not_allowed", "This address does not answer to PUT."),
                    wall.internal(): (500, "internal",
                                      "The app hit a problem it did not expect. The terminal where it runs has the details.")}
        for refusal, said in expected.items():
            self.assertEqual((refusal.status, refusal.code, refusal.message), said)

    def test_every_answer_goes_out_unkept_unsniffed_without_a_referrer_and_unframed(self):
        self.assertEqual(wall.ANSWER_RULES, (("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                                             ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY")))

    def test_practices_handler_refuses_only_in_the_walls_words(self):
        """Every refusal the handler gives is the wall's: it makes none of its own (no `ApiError(...)` in it)."""
        tree = ast.parse(HANDLER.read_text(encoding="utf-8"))
        made = [node.lineno for node in ast.walk(tree)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "ApiError"]
        self.assertEqual(made, [])


if __name__ == "__main__":
    unittest.main()
