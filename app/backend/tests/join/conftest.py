"""What the join's tests share: one capture of every morning through the App, made the first time a test asks for it and kept for the
rest of the run, in pytest's own temp folder (removed when the run ends). When it cannot be made, every test that needs it fails with the
same error, and it is not tried again.

The join holds, in this order:
1. the key table is the contract's: every key it has is named in docs/dashboard/contract.md (or in the row the contract points to), and
   every key the contract names is in it (test_table.py);
2. the App answers exactly those keys at every moment the capture records (test_answers.py), and the moments hold what the workshop's
   lessons rest on (test_moments.py);
3. the recorded answers under app/contract/real/ are the ones the App gives today, byte for byte, with nothing of this machine in them,
   and scrub() replaces exactly what differs from one launch to the next (test_golden.py);
4. the OpenAPI document and the page's types are the ones the App's models make (test_openapi.py);
5. every response model is its row of the key table and fits every recorded answer and body (test_schemas.py,
   test_schemas_endpoints.py), and each area's models hold where the recordings do not reach (test_schemas_<area>.py). These need no
   capture: they read the recorded answers only."""
from __future__ import annotations

from typing import Any

import pytest
from contract_support import records_of
from golden_support import Replayed, replay


@pytest.fixture(scope="session")
def replayed(tmp_path_factory: pytest.TempPathFactory) -> Replayed:
    """The App's answers at every moment of the capture, captured once for the whole run."""
    return replay(tmp_path_factory.mktemp("capture"))


@pytest.fixture(scope="session")
def records(replayed: Replayed) -> dict[str, dict[str, Any]]:
    """{name: the record} of every answer the capture kept this run."""
    return records_of(replayed.folder)
