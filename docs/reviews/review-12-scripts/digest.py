import os
import sys, hashlib
from pathlib import Path
from tst.db.repository import open_session, ledger_balances, save_path
from tst.db.state_io import load_state
from tst.balance.m30 import Digester, balances_form
p = save_path(Path(sys.argv[1]), sys.argv[2])
with open_session(p) as s:
    st = load_state(s); bal = ledger_balances(s, st.turn)
d = Digester()
print(st.turn, hashlib.sha256(d.digest(st) + d.digest(balances_form(bal))).hexdigest()[:16])
