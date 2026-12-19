"""G: m68.met() passes when no strategy closed a single contract talk (T5 vacuous)."""
from tst.balance.m68 import Run, met, report
runs = [Run(s, seed, 3, 1.3, 1.0, ()) for s in ("steady_regions", "research_heavy") for seed in (1, 2)]
print(report(runs))
print("met with zero talks:", met(runs))
