"""premarket/core/schema.py: the small JSON Schema validator that holds a skill's answer to its schema.json. Standard library only."""
from __future__ import annotations

import json
import unittest

import support
from premarket.core import schema


class Types(unittest.TestCase):
    def test_each_type_means_what_json_means_and_a_bool_is_not_a_number(self):
        for value, name in (({}, "object"), ([], "array"), ("x", "string"), (1, "integer"), (1.5, "number"), (True, "boolean"), (None, "null")):
            self.assertEqual(schema.validate(value, {"type": name}), [], (value, name))
        for value, name in ((True, "integer"), (True, "number"), (1.5, "integer"), ("1", "integer"), (None, "string"), ([], "object")):
            self.assertEqual(len(schema.validate(value, {"type": name})), 1, (value, name))
        self.assertEqual(schema.validate(1, {"type": "number"}), [])                    # a whole number is a number
        self.assertEqual(schema.validate(None, {"type": ["string", "null"]}), [])
        self.assertEqual(schema.validate(5, {"type": ["string", "null"]}), ["the answer must be string or null, and it is integer."])

    def test_a_problem_names_the_place_in_plain_words(self):
        document = {"findings": [{"state": "ok"}, {"state": "discrepancy"}]}
        shape = {"type": "object", "properties": {"findings": {"type": "array", "items": {
            "type": "object", "required": ["state", "owner"], "properties": {"state": {"enum": ["discrepancy"]}}}}}}
        self.assertEqual(schema.validate(document, shape), [
            "findings[0] has no owner.", "findings[0].state is 'ok', and it must be one of: discrepancy.", "findings[1] has no owner."])


class Keywords(unittest.TestCase):
    def test_strings(self):
        shape = {"type": "string", "minLength": 3, "maxLength": 5, "pattern": "^a"}
        self.assertEqual(schema.validate("abcd", shape), [])
        self.assertIn("is 2 characters, and it needs at least 3", schema.validate("ab", shape)[0])
        self.assertIn("is empty, and it needs at least 3 characters", schema.validate("", {"minLength": 3})[0])
        self.assertIn("may have at most 5", schema.validate("abcdefg", shape)[0])
        self.assertIn("not in the form it must have", schema.validate("bcd", shape)[0])

    def test_numbers_have_a_floor_and_a_ceiling_and_a_bool_is_not_one(self):
        shape = {"type": "integer", "minimum": 2, "maximum": 4}
        self.assertEqual([schema.validate(n, shape) for n in (2, 3, 4)], [[], [], []])
        self.assertIn("is 1, and it must be 2 or more", schema.validate(1, shape)[0])
        self.assertIn("is 5, and it must be 4 or less", schema.validate(5, shape)[0])
        self.assertEqual(len(schema.validate(True, shape)), 1)

    def test_lists(self):
        shape = {"type": "array", "minItems": 1, "maxItems": 2, "uniqueItems": True, "items": {"type": "integer"}}
        self.assertEqual(schema.validate([1, 2], shape), [])
        self.assertIn("has 0 items, and it needs at least 1", schema.validate([], shape)[0])
        self.assertIn("has 3 items, and it may have at most 2", schema.validate([1, 2, 3], shape)[0])
        self.assertIn("repeats an item", schema.validate([1, 1], shape)[0])
        self.assertEqual(schema.validate([1, "x"], shape), ["the answer[1] must be integer, and it is string."])

    def test_objects_may_not_carry_what_is_not_part_of_the_format_when_the_schema_says_so(self):
        shape = {"type": "object", "additionalProperties": False, "required": ["a"], "properties": {"a": {"type": "string"}}}
        self.assertEqual(schema.validate({"a": "x"}, shape), [])
        self.assertEqual(schema.validate({"a": "x", "suggested_owner": "ATI"}, shape), ["the answer has suggested_owner, which is not part of the format."])
        self.assertEqual(schema.validate({"a": "x", "b": 1}, {"properties": {"a": {}}}), [])      # allowed unless said otherwise
        self.assertEqual(schema.validate({"b": 1}, {"additionalProperties": {"type": "string"}}), ["b must be string, and it is integer."])

    def test_const_enum_any_of_and_one_of(self):
        self.assertEqual(schema.validate("a", {"const": "a"}), [])
        self.assertIn("is 'b', and it must be 'a'", schema.validate("b", {"const": "a"})[0])
        shape = {"oneOf": [{"type": "string"}, {"type": "integer", "minimum": 5}]}
        self.assertEqual((schema.validate("x", shape), schema.validate(7, shape)), ([], []))
        self.assertIn("fits none of the shapes it may have. Closest: ", schema.validate(1, shape)[0])
        both = {"oneOf": [{"type": "integer"}, {"type": "number"}]}
        self.assertIn("fits more than one", schema.validate(1, both)[0])
        self.assertEqual(schema.validate(1, {"anyOf": [{"type": "integer"}, {"type": "number"}]}), [])
        self.assertEqual(len(schema.validate("x", {"anyOf": [{"type": "integer"}, {"type": "null"}]})), 1)

    def test_a_reference_to_a_definition(self):
        shape = {"$defs": {"n": {"type": "integer"}}, "type": "array", "items": {"$ref": "#/$defs/n"}}
        self.assertEqual(schema.validate([1, 2], shape), [])
        self.assertEqual(len(schema.validate([1, "x"], shape)), 1)


class TheSchemaItself(unittest.TestCase):
    def test_a_keyword_outside_the_subset_is_an_error_so_a_schema_never_says_more_than_it_holds(self):
        for keyword in ({"format": "date"}, {"not": {}}, {"if": {}}, {"patternProperties": {}}, {"contains": {}}, {"dependentRequired": {}},
                        {"properties": {"a": {"multipleOf": 2}}}, {"items": {"allOf": []}}):
            problems = schema.check_schema(keyword)
            self.assertEqual(len(problems), 1, keyword)
            self.assertIn("not a keyword this validator holds a value to", problems[0])

    def test_a_wrong_type_name_a_bad_pattern_and_a_reference_to_nothing_are_errors(self):
        self.assertIn("'text' is not a type", schema.check_schema({"type": "text"})[0])
        self.assertIn("is not a regular expression", schema.check_schema({"pattern": "("})[0])
        self.assertIn("points at '#/$defs/missing', which is not in $defs", schema.check_schema({"$ref": "#/$defs/missing"})[0])
        self.assertIn("must be a whole number, 0 or more", schema.check_schema({"minLength": -1})[0])
        self.assertIn("must be a list of schemas", schema.check_schema({"oneOf": []})[0])

    def test_notes_change_nothing(self):
        shape = {"title": "t", "description": "d", "$schema": "x", "default": 1, "x-required-reads": ["a"], "x-checks": ["3"], "type": "string"}
        self.assertEqual(schema.check_schema(shape), [])
        self.assertEqual(schema.validate("x", shape), [])

    def test_the_sample_skill_in_examples_is_in_the_subset_and_its_example_fits(self):
        folder = support.REPO_ROOT / "examples" / "skills" / "explain-finding"
        shape = json.loads((folder / "schema.json").read_text(encoding="utf-8"))
        self.assertEqual(schema.check_schema(shape), [])
        for path in sorted((folder / "examples").glob("*.json")):
            self.assertEqual(schema.validate(json.loads(path.read_text(encoding="utf-8")), shape), [], path.name)


if __name__ == "__main__":
    unittest.main()
