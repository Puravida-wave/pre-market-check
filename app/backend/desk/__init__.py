"""The desk App's backend: the pre-market desk's own screens and API, served on 127.0.0.1 by FastAPI.

desk.main makes the App (create_app) and runs it (serve); desk.settings is one launch. The layers, each importing only those below it:
desk.api holds one router a screen area (HTTP only) and desk.core the wall every request passes and what every endpoint shares;
desk.services is what a person changes, desk.views builds each answer, and desk.sources, the seam, is the one place that touches a file.
desk.schemas holds the response models, one module an area. The engine's logic stays in premarket/ and is imported, never copied; the
engine never imports the App."""
from __future__ import annotations
