"""M66 (review 11 #33): the Career panel's contract choices come from the API, which reads them
from `balance.careers.contract`, so a retune reaches the form and no other term is offered."""

from __future__ import annotations

from pathlib import Path

from tests.integration.test_api_hiring import hiring_client
from tests.integration.test_m63_api import BASE, _staffed
from tst.loader import LoadedData


def test_the_career_sends_the_contract_options_from_balance(
    tmp_path: Path, loaded: LoadedData
) -> None:
    contract = loaded.balance.careers.contract
    with hiring_client(tmp_path) as api:
        pid = _staffed(api)[0]
        career = api.get(f"{BASE}/people/{pid}/career")
    assert career["equity_options_bp"] == list(contract.equity_bp)
    assert career["term_options"] == list(contract.terms)
    assert career["default_term"] == contract.default_term
    assert career["default_term"] in career["term_options"]
