import random, sys
sys.path.insert(0, ".")
from tst.sim.hiring.formulas import month_pay_cents
from tst.sim.rivals.strategy.phase import stepped_price_cents
from fractions import Fraction
import math
rnd = random.Random(1)
bad = 0
for _ in range(20000):
    s = rnd.randrange(0, 10**12)
    start = rnd.randrange(-200, 400)
    tot = sum(month_pay_cents(s, t) for t in range(start, start + 12))
    if tot != s or any(month_pay_cents(s, t) < 0 for t in range(start, start + 12)):
        bad += 1
print("12-month windows not summing to salary:", bad)
# change of salary mid-window: error vs day-count pro-rata < 1 cent
worst = Fraction(0)
for _ in range(20000):
    a, b = rnd.randrange(0, 10**10), rnd.randrange(0, 10**10)
    m = rnd.randrange(1, 12)
    start = rnd.randrange(-180, 0) // 12 * 12
    tot = sum(month_pay_cents(a, t) for t in range(start, start + m)) + sum(
        month_pay_cents(b, t) for t in range(start + m, start + 12))
    pro = Fraction(a * m, 12) + Fraction(b * (12 - m), 12)
    worst = max(worst, abs(tot - pro))
print("worst error vs pro rata (cents):", float(worst))
# turn -180 is January
print("k at -180:", -180 % 12, "k at -1:", -1 % 12)
# stepped price vs exact sqrt for step 1/2
bad = 0
for _ in range(20000):
    old = rnd.randrange(1, 10**7)
    tgt = Fraction(rnd.randrange(1, 10**7), rnd.choice([1, 2, 4, 10, 100]))
    n = stepped_price_cents(old, tgt, Fraction(1, 2))
    x2 = old * tgt
    # nearest integer to sqrt(x2), ties even
    lo = math.isqrt(math.floor(x2))
    cands = [c for c in (lo - 1, lo, lo + 1, lo + 2) if c >= 0]
    def dist(c):
        # compare |c - sqrt(x2)| via squares: c vs sqrt
        return abs(Fraction(c) - Fraction(math.sqrt(float(x2))))
    best = min(cands, key=lambda c: (abs((Fraction(2*c-1,2))**2 <= x2) , 0))
    # exact check: n must satisfy (n-1/2)^2 <= x2 <= (n+1/2)^2
    if not (Fraction(2*n-1,2)**2 <= x2 <= Fraction(2*n+1,2)**2):
        bad += 1
print("stepped price outside nearest-cent interval:", bad)
print("27c toward 0.75 step .5:", stepped_price_cents(27, Fraction(3,4), Fraction(1,2)))
