"""The history: a database that only ever takes new rows (history.py), its rows (rows.py), what it reads (sources.py) and its schema (schema.sql).

The folder is called ledger, not history: the guard walls every path with a part named history, which is the record kept for good
(history/ at the repo root).

What this package may import is held by tests/unit/test_layers.py.
"""
from __future__ import annotations
