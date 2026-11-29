"""M56 (PM ruling 2026-11-29, docs/tasks/M56-shared-core.md decision 3): M30's digest reads
sim-core's types in the form the fixture recorded. A USD line with at most a `division_id`
dimension digests as TST's old line; a (company, account, "USD") balance as (company, account);
anything else raises, and every change of a value still changes the digest."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import pytest
from hypothesis import given
from hypothesis import strategies as st
from simcore.kernel.ledger import LedgerLine

from tst.balance import m30
from tst.sim.founder.models import PersonalEntry
from tst.sim.ledger import USD, ledger_line


@dataclass(frozen=True, slots=True)
class _OldLine:
    """TST's LedgerLine before M56 (tst/sim/ledger.py at 14d9565), to digest the old way."""

    account: str
    amount: int
    division_id: int | None = None


def _old_digest(line: _OldLine) -> bytes:
    """What M30's digester gave TST's own line: its label and its three fields' digests."""
    d = m30.Digester()
    fields = (d.digest(line.account), d.digest(line.amount), d.digest(line.division_id))
    return hashlib.sha256(b"|".join((b"dc:tst.sim.ledger.LedgerLine", *fields))).digest()


accounts = st.sampled_from(("1000_cash", "9100_personal_cash", "9400_personal_income"))
amounts = st.integers(-(10**15), 10**15)
divisions = st.one_of(st.none(), st.integers(1, 10**6))


@given(accounts, amounts, divisions)
def test_a_usd_line_digests_as_the_recorded_tst_line(
    account: str, amount: int, division: int | None
) -> None:
    got = m30.Digester().digest(ledger_line(account, amount, division))
    assert got == _old_digest(_OldLine(account, amount, division))


@given(accounts, amounts, divisions, accounts, amounts, divisions)
def test_every_change_of_a_line_changes_its_digest(
    a1: str, n1: int, d1: int | None, a2: str, n2: int, d2: int | None
) -> None:
    same = (a1, n1, d1) == (a2, n2, d2)
    one = m30.Digester().digest(ledger_line(a1, n1, d1))
    two = m30.Digester().digest(ledger_line(a2, n2, d2))
    assert (one == two) is same


@pytest.mark.parametrize(
    "line",
    [
        LedgerLine("9100_personal_cash", 1, "EUR"),
        LedgerLine("9100_personal_cash", 1, "EUR", (("division_id", 3),)),
        LedgerLine("9100_personal_cash", 1, dims=(("division_id", 1), ("region", 2))),
        LedgerLine("9100_personal_cash", 1, dims=(("region", 2),)),
        LedgerLine("9100_personal_cash", 1, dims=(("division_id", "3"),)),
    ],
    ids=["eur", "eur-division", "extra-dimension", "other-dimension", "text-division"],
)
def test_a_line_with_no_recorded_form_raises(line: LedgerLine) -> None:
    with pytest.raises(m30.RecordedFormError):
        m30.Digester().digest(line)
    entry = PersonalEntry(0, 1, "x", "exit", (line, LedgerLine("9400_personal_income", -1)))
    with pytest.raises(m30.RecordedFormError):  # inside the state as well
        m30.Digester().digest(entry)


def test_balances_digest_as_recorded() -> None:
    three = {(1, "1000_cash", USD): 5, (2, "3000_common_equity", USD): -5}
    two = {(1, "1000_cash"): 5, (2, "3000_common_equity"): -5}
    assert m30.balances_form(three) == two
    assert m30.Digester().digest(m30.balances_form(three)) == m30.Digester().digest(two)


def test_a_balance_in_another_currency_raises() -> None:
    with pytest.raises(m30.RecordedFormError):
        m30.balances_form({(1, "1000_cash", USD): 5, (1, "1000_cash", "EUR"): -5})
