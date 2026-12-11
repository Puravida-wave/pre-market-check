"""The development launcher of the desk App: `./pm dev` starts the App's server and the page's dev server together, in one terminal.

    ./pm dev [--real] [--day D]          which runs        python3 -m desk_dev [--real] [--day D]
    python3 -m desk_dev.build            the page's build: `cd app/frontend && npm run build` (`./pm start` runs it when the page is stale)

The server (`python3 -m desk --port 8810`) restarts when a Python file of the App or of the engine changes; the page's dev server (`npm run
dev`, Vite) forwards /api to it. Each one is started as a program of its own, in a session of its own, so that stopping one stops what it
started too (npm starts vite). This package is a developer's tool, not the server: the server is `desk/`, whose shape the gates of
tests/shape hold. Standard library only, and the engine's `port_is_free`: nothing here needs the App's own packages to run."""
from __future__ import annotations
