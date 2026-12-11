"""The enumerated words of a decision, and of where a draft or an explanation stands, that what a person sends and what the App answers
share: each is the engine's own word."""
from __future__ import annotations

from typing import Literal

HoldOrTradeWord = Literal["hold", "trade"]
DraftWord = Literal["approved", "rejected"]
ExplanationWord = Literal["confirmed", "refused"]
DraftState = Literal["waiting", "changed", "approved", "rejected"]
ExplanationState = Literal["waiting", "confirmed", "refused"]
Standing = Literal["current", "changed", "gone"]
"""How a decision on a draft stands against the draft now (premarket/skills/adoption.py `decision_standing`): it covers its text, the text
changed after it, or the draft is gone."""
