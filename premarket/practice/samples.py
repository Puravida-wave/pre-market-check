"""The code samples of Practice: GET /api/samples lists them and GET /api/samples/file?path= gives one.

The files and the rules about them are the engine's (premarket/practice/code_samples.py): a sample is a real file of the repo that a test runs, a
path is one only when the listing gave it, and a link is never followed. This module only asks, and turns the engine's own error into the
answer a person reads. Like every GET it needs no token, only the wall's Host check, and it changes nothing."""
from __future__ import annotations

from types import MappingProxyType
from typing import Any, Callable, Dict

from premarket.practice import code_samples
from premarket.practice.code_samples import NOT_LISTED, NOT_TEXT, UNREADABLE, SampleError
from premarket.practice.common import ApiError

REFUSALS = MappingProxyType({NOT_LISTED: (404, "sample_not_found"), NOT_TEXT: (409, "not_text"), UNREADABLE: (409, "sample_unreadable")})


def answered(ask: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    """What `ask` answers, or the refusal for the sample error it raised: the status and the word of its reason, and its own sentence."""
    try:
        return ask()
    except SampleError as problem:
        status, code = REFUSALS[problem.reason]
        raise ApiError(status, code, str(problem)) from problem


def list_samples(app: Any) -> Dict[str, Any]:
    """GET /samples: `{"samples": [{"path", "group", "bytes"}], "truncated"}`, the samples of the repo folder the app serves."""
    return answered(lambda: code_samples.list_samples(app.root))


def read_sample(app: Any, path: Any) -> Dict[str, Any]:
    """GET /samples/file?path=: `{"path", "group", "bytes", "text", "too_big"}`, one sample, by a path the listing gave. 404
    `sample_not_found` for any other path, 409 `not_text` and `sample_unreadable` for a sample that cannot be shown."""
    return answered(lambda: code_samples.read_sample(app.root, path))
