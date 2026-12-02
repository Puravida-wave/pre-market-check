"""Pre-market checks engine: code computes, the agent investigates.

The engine reads the scenario CSVs, runs the checks in premarket/checks/ and
writes an evidence sheet. It never decides what a finding means. That is the
agent's job, and `python3 -m premarket cite` checks the agent's citations.
"""
from __future__ import annotations

__version__ = "0.2.0"
