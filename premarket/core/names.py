"""The one rule for a person's name, kept by every place a name comes in: who decides a draft, who holds or trades a market, who leaves a
note, who sets a limit, who says who they are, and the actor of a line of the desk log. And the rule for the text a person writes beside
a decision: a note, a reason.

A name may hold any character a person can see: letters of any alphabet, digits, spaces, hyphens, apostrophes, full stops, brackets,
underscores, commas, an @. It is refused only for a character nobody can see: a control character, a line or paragraph separator, a zero
width character or a direction mark (`unseen_in_name`). Ordinary spaces, tabs and line breaks between words are collapsed to one
space. Two names that differ only in capitals or in spacing are one person (`folded`). What people type when they copy a command
without putting their own name in (`PLACEHOLDER_NAMES`) is never a person.

A note or a reason is held to a rule of its own (`note_problem`): joiners and soft hyphens come in with pasted text and emoji, and are
let through. It is refused for a control character other than a tab or a line break, a line or paragraph separator and a direction
control, which can turn what a reader sees round.

premarket/core/people.py and premarket/core/settings.py both need these rules and one imports the other, so they live here, below both."""
from __future__ import annotations

import unicodedata

NAME_LIMIT = 80
NOTE_LIMIT = 500
PLACEHOLDER_NAMES = frozenset({"name", "<name>", "your name", "your_name", "yourname"})
BETWEEN_WORDS = "\t\n\r\x0b\x0c"                       # collapsed to a space inside a name, never refused
HIDDEN_IN_A_NAME = ("Cc", "Cf", "Zl", "Zp")             # control, format (zero width, direction marks), line and paragraph separator
HIDDEN_IN_A_NOTE = ("Cc", "Zl", "Zp")
DIRECTION_CONTROLS = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200e\u200f\u061c")
IN_A_NOTE = "\t\n"                                      # the controls a note may hold


def folded(name):
    """A name with its spaces and letter case folded: 'ana   RUIZ' is 'Ana Ruiz'."""
    return " ".join(str(name or "").split()).lower()


def is_placeholder(name):
    """True for a name that is only what people type when they copy a command: spaces and letter case do not make it another."""
    return folded(name) in PLACEHOLDER_NAMES


def unseen_in_name(text):
    """The first character of a name that nobody can see, or None. A tab or a line break between words is not one: it is collapsed."""
    return next((char for char in str(text) if char not in BETWEEN_WORDS and unicodedata.category(char) in HIDDEN_IN_A_NAME), None)


def name_problem(name):
    """None when `name` is a name this rule allows, else the words that say what is wrong with it (without the closing sentence of the
    caller, such as "Nothing was recorded.")."""
    if not isinstance(name, str) or not name.split():
        return "Say your name"
    if unseen_in_name(name) is not None:
        return "The name has a character that cannot be seen (a control character, a zero width character or a direction mark)"
    if len(" ".join(name.split())) > NAME_LIMIT:
        return "The name is too long: %d characters at most" % NAME_LIMIT
    return None


def hidden_character(text):
    """The first character of a note or a reason that is refused: a control character other than a tab or a line break, a line or
    paragraph separator or a direction control. Joiners, soft hyphens and emoji are let through. None when there is none."""
    return next((char for char in str(text) if char not in IN_A_NOTE
                 and (unicodedata.category(char) in HIDDEN_IN_A_NOTE or char in DIRECTION_CONTROLS)), None)


def note_problem(value, what="note"):
    """None when `value` is a note (or a reason) a person may write, else the sentence that says which rule it broke: one for the length,
    another for the character."""
    if not isinstance(value, str) or len(value) > NOTE_LIMIT:
        return "The %s must be text of up to %d characters." % (what, NOTE_LIMIT)
    if hidden_character(value) is not None:
        return ("The %s has a character that cannot be seen or that turns the text round (a control character, a line separator or a "
                "direction mark), so it cannot be saved." % what)
    return None
