"""The services: what a person changes in the App. Each one calls the engine's own code for the change, so the App and the workshop app
never answer differently, and none of them reads or writes a file of its own except through that code and `premarket.core.atomic`.

desk/core/changes.py is the one place every change passes: it puts the change on the desk log, or takes it back."""
from __future__ import annotations
