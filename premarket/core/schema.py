"""A small JSON Schema validator, standard library only, for the output of the agent's skills.

Every skill (`.claude/skills/<name>/schema.json`) says what its answer must look like, and the cite check (premarket/review/verify.py)
holds each finding to its skill's schema. A finding that does not fit is a technical failure, never a pass.

The schemas keep to a subset, so this stays short and every keyword in it means one thing:

  type            object, array, string, integer, number, boolean, null (one name, or a list of names)
  properties, required, additionalProperties (true, false or a schema)
  items, minItems, maxItems, uniqueItems
  minLength, maxLength, pattern (a regular expression, searched anywhere in the text)
  minimum, maximum
  enum, const
  anyOf, oneOf, $ref (to "#/$defs/<name>" in the same schema)

  title, description, $schema, $defs, default and any key that starts with "x-" are notes: they change nothing. "x-required-reads"
  is the one the engine reads: the files a skill must open before it answers (premarket/skills/skills.py).

A keyword outside the subset is an error in the schema itself (check_schema), so a schema cannot say something this code would
silently not hold anyone to. Problems are plain sentences with the place in the value, like `findings[2].state`.
"""
from __future__ import annotations

import re

KEYWORDS = {"type", "properties", "required", "additionalProperties", "items", "minItems", "maxItems", "uniqueItems", "minLength",
            "maxLength", "pattern", "minimum", "maximum", "enum", "const", "anyOf", "oneOf", "$ref", "$defs", "title", "description",
            "$schema", "default"}
TYPES = ("object", "array", "string", "integer", "number", "boolean", "null")
REF = re.compile(r"#/\$defs/([A-Za-z0-9_-]+)")


def kind_of(value):
    """The JSON type of a Python value: a bool is not a number, and a whole float is a number but not an integer."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def is_type(value, name):
    kind = kind_of(value)
    return kind == name or (name == "number" and kind == "integer")


def where(path):
    """A path as a person reads it: findings[2].state. The top is 'the answer'."""
    text = "the answer" if path and isinstance(path[0], int) else ""
    for step in path:
        text += "[%d]" % step if isinstance(step, int) else ("." if text else "") + str(step)
    return text or "the answer"


def check_schema(schema, path=("schema",), top=None):
    """The problems with the schema itself, as sentences: a keyword outside the subset, a wrong type name, a bad pattern or a
    $ref that points nowhere. [] when every keyword is one this module holds a value to."""
    top = schema if top is None else top
    if isinstance(schema, bool):
        return []
    if not isinstance(schema, dict):
        return ["%s must be an object or true or false." % where(path)]
    problems = []
    for key, value in schema.items():
        here = path + (key,)
        if key.startswith("x-") or key in ("title", "description", "$schema", "default"):
            continue
        if key not in KEYWORDS:
            problems.append("%s is not a keyword this validator holds a value to, so the schema would not mean what it says." % where(here))
        elif key == "type":
            names = value if isinstance(value, list) else [value]
            problems += ["%s: %r is not a type (use %s)." % (where(here), name, ", ".join(TYPES)) for name in names if name not in TYPES]
        elif key in ("properties", "$defs"):
            if not isinstance(value, dict):
                problems.append("%s must be an object." % where(here))
            else:
                for name, sub in value.items():
                    problems += check_schema(sub, here + (name,), top)
        elif key in ("items", "additionalProperties"):
            problems += check_schema(value, here, top)
        elif key in ("anyOf", "oneOf"):
            if not isinstance(value, list) or not value:
                problems.append("%s must be a list of schemas." % where(here))
            else:
                for number, sub in enumerate(value):
                    problems += check_schema(sub, here + (number,), top)
        elif key == "required":
            if not isinstance(value, list) or not all(isinstance(name, str) for name in value):
                problems.append("%s must be a list of names." % where(here))
        elif key == "enum":
            if not isinstance(value, list) or not value:
                problems.append("%s must be a list of values." % where(here))
        elif key == "pattern":
            try:
                re.compile(value)
            except (re.error, TypeError):
                problems.append("%s is not a regular expression." % where(here))
        elif key == "$ref":
            found = REF.fullmatch(value) if isinstance(value, str) else None
            if not found or found.group(1) not in (top.get("$defs") or {}):
                problems.append("%s points at %r, which is not in $defs." % (where(here), value))
        elif key in ("minLength", "maxLength", "minItems", "maxItems"):
            if not (isinstance(value, int) and not isinstance(value, bool) and value >= 0):
                problems.append("%s must be a whole number, 0 or more." % where(here))
        elif key in ("minimum", "maximum"):
            if kind_of(value) not in ("integer", "number"):
                problems.append("%s must be a number." % where(here))
        elif key == "uniqueItems" and not isinstance(value, bool):
            problems.append("%s must be true or false." % where(here))
    return problems


def validate(value, schema, path=(), top=None):
    """The problems with `value` against `schema`, as plain sentences. [] when it fits. The schema is assumed to pass check_schema."""
    top = schema if top is None else top
    if schema is True:
        return []
    if schema is False:
        return ["%s is not allowed here." % where(path)]
    if "$ref" in schema:
        return validate(value, top["$defs"][REF.fullmatch(schema["$ref"]).group(1)], path, top)
    here = where(path)
    problems = []
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(is_type(value, name) for name in names):
            return ["%s must be %s, and it is %s." % (here, " or ".join(names), kind_of(value))]
    if "enum" in schema and value not in schema["enum"]:
        problems.append("%s is %r, and it must be one of: %s." % (here, value, ", ".join(str(item) for item in schema["enum"])))
    if "const" in schema and value != schema["const"]:
        problems.append("%s is %r, and it must be %r." % (here, value, schema["const"]))
    if "anyOf" in schema and not any(not validate(value, sub, path, top) for sub in schema["anyOf"]):
        problems.append("%s fits none of the shapes it may have. %s" % (here, closest(value, schema["anyOf"], path, top)))
    if "oneOf" in schema:
        fits = sum(1 for sub in schema["oneOf"] if not validate(value, sub, path, top))
        if fits == 0:
            problems.append("%s fits none of the shapes it may have. %s" % (here, closest(value, schema["oneOf"], path, top)))
        elif fits > 1:
            problems.append("%s fits more than one of the shapes it may have, and it must fit exactly one." % here)
    if isinstance(value, str):
        problems += text_problems(value, schema, here)
    elif kind_of(value) in ("integer", "number"):
        if "minimum" in schema and value < schema["minimum"]:
            problems.append("%s is %s, and it must be %s or more." % (here, value, schema["minimum"]))
        if "maximum" in schema and value > schema["maximum"]:
            problems.append("%s is %s, and it must be %s or less." % (here, value, schema["maximum"]))
    elif isinstance(value, list):
        problems += list_problems(value, schema, path, top)
    elif isinstance(value, dict):
        problems += object_problems(value, schema, path, top)
    return problems


def closest(value, options, path, top):
    """For a value that fits none of its shapes: what is wrong with the shape that came closest, so the sentence is of use."""
    tries = [validate(value, option, path, top) for option in options]
    return "Closest: " + min(tries, key=len)[0] if tries and all(tries) else ""


def text_problems(value, schema, here):
    found = []
    if "minLength" in schema and len(value) < schema["minLength"]:
        found.append("%s is %d characters, and it needs at least %d." % (here, len(value), schema["minLength"]) if value else
                     "%s is empty, and it needs at least %d characters." % (here, schema["minLength"]))
    if "maxLength" in schema and len(value) > schema["maxLength"]:
        found.append("%s is %d characters, and it may have at most %d." % (here, len(value), schema["maxLength"]))
    if "pattern" in schema and re.search(schema["pattern"], value) is None:
        found.append("%s is %r, which is not in the form it must have (%s)." % (here, value, schema["pattern"]))
    return found


def list_problems(value, schema, path, top):
    found = []
    if "minItems" in schema and len(value) < schema["minItems"]:
        found.append("%s has %d item%s, and it needs at least %d." % (where(path), len(value), "" if len(value) == 1 else "s", schema["minItems"]))
    if "maxItems" in schema and len(value) > schema["maxItems"]:
        found.append("%s has %d items, and it may have at most %d." % (where(path), len(value), schema["maxItems"]))
    if schema.get("uniqueItems") and len({repr(item) for item in value}) != len(value):
        found.append("%s repeats an item, and every item must differ." % where(path))
    if "items" in schema:
        for number, item in enumerate(value):
            found += validate(item, schema["items"], path + (number,), top)
    return found


def object_problems(value, schema, path, top):
    found = []
    properties = schema.get("properties") or {}
    for name in schema.get("required") or []:
        if name not in value:
            found.append("%s has no %s." % (where(path), name))
    for name, item in value.items():
        if name in properties:
            found += validate(item, properties[name], path + (name,), top)
        elif schema.get("additionalProperties") is False:
            found.append("%s has %s, which is not part of the format." % (where(path), name))
        elif isinstance(schema.get("additionalProperties"), dict):
            found += validate(item, schema["additionalProperties"], path + (name,), top)
    return found
