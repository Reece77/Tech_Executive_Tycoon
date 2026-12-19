import sqlite3, sys
for path in sys.argv[1:]:
    c = sqlite3.connect(path)
    n = c.execute("select count(*) from ledger_entry").fetchone()[0]
    bad = c.execute("select e.id, e.turn, e.memo, sum(l.amount_cents) s from ledger_entry e join ledger_line l on l.entry_id=e.id group by e.id having s != 0").fetchall()
    nolines = c.execute("select count(*) from ledger_entry e where not exists (select 1 from ledger_line l where l.entry_id=e.id)").fetchone()[0]
    tb = c.execute("select sum(amount_cents) from ledger_line").fetchone()[0]
    turns = c.execute("select min(turn), max(turn) from ledger_entry").fetchone()
    types = c.execute("select typeof(amount_cents), count(*) from ledger_line group by 1").fetchall()
    cols = [r[1] for r in c.execute("pragma table_info(personal_entry)")]
    print(path, "entries", n, "unbalanced", len(bad), bad[:3], "no lines", nolines, "trial balance", tb, "turns", turns, "types", types)
    print(" personal_entry cols", cols)
    try:
        pb = c.execute("select count(*) from personal_entry").fetchone()[0]
        print(" personal entries", pb)
    except Exception as e:
        print(e)
