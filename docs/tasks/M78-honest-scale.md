# M78: Honest scale (v8 round 4, lane C)

**Goal:** capital-heavy industries tell the player the scale they need before the first dollar is spent, and offer smaller ways in. A business can't fail silently beside a profitable one.

**Evidence:** `docs/playtests/playtest-8-claude.md`, ranked item 3: at realistic cash, telecom won 70 customers for $553M, and a bank's parent failed beside a profitable bank.

**Builds on:** M53's telecom (formulas §62), M54's banks (§64, including partner banks), M38–M44's capital-heavy industries, M71's warnings and M76's stop rules.

**Depends on:** `m73-done` · **Lane:** C, alongside M76 and M77.

## Design (defaults; write formulas §72 from this as sub-task 1)

1. **Scale shown up front:** before a capital-heavy commitment (a spectrum bid, a network build, a charter, a fab, a plant, a launch vehicle, a constellation, a drug programme), the order screen shows:
   - **the scale needed to break even** (customers, utilisation or units, from the engine's own formulas at today's prices);
   - **the time to get there,** at the market's current growth and the player's share;
   - **the cash needed** to reach it, including operating losses;
   - **how this compares** with the player's cash and credit.

   A plain verdict follows ("you can afford this", "this needs a raise", "this would need 4× your cash"). The numbers come from public inputs only.
2. **Smaller ways in:**
   - **telecom:** a **virtual operator** (MVNO), which rents capacity from a network owner at a wholesale rate, with no spectrum or towers, thin margins, and an upgrade path; a **single-city build** for fibre and towers;
   - **banking:** the existing partner-bank model shown first, with a clear path to a charter once deposits reach a threshold;
   - **other industries:** the existing smallest options shown first where they exist (contract manufacturing before a fab, rideshare before robotaxis), each brief's data permitting.
3. **No silent failure beside a profitable unit:**
   - a parent whose cash runs out while a subsidiary or a bank is profitable gets warnings at 6, 3 and 1 month of runway (M71's rules), with options: an upward dividend within the regulator's limits, selling a stake, borrowing against the unit, or selling it;
   - a bank's capital rules still bind (M54), and the regulator's approval is shown where a dividend needs it.
4. **Telecom's coverage and customers:** if 70 customers for $553M is the engine's honest result at that scale, the scale screen must say so before the build; if not, fix the engine. Record which it was, with the reproduction.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m78-scale` from `main`.
- **Owns:**
  - the scale preview (a shared module used by each industry's order screen);
  - the MVNO and single-city telecom options (`tst/sim/telecom/`);
  - the partner-bank-first flow and the parent-runway warnings and options;
  - the order screens;
  - formulas §72, `tst/balance/m78.py`.
- **Must not edit:** M76's alerts and automation (M78 adds its warnings through M71's alert interface; coordinate on a merge), or M77's board and contracts.
- CLAUDE.md §9's rules apply; no re-runs to green.

## Sub-tasks (commit after each)

1. **Formulas §72,** keys, migration, data dictionary; MVNO wholesale rates by region and year (sourced).
2. **The scale preview** for telecom and banking first, then the other capital-heavy orders.
3. **The MVNO and single-city telecom** options.
4. **Partner bank first,** and the parent-runway warnings and options. **Test:** playtest 8's failing parent beside a profitable bank is warned at 6, 3 and 1 months and offered the options.
5. **Telecom's 70-customer case** reproduced and resolved (engine fix or honest preview).
6. **Targets** (formulas §72.6, printed):
   - **previews are honest:** for each capital-heavy order on seeds 1–10, the preview's break-even scale and cash are within 25% of what a sensible script actually needed;
   - **small ways in work:** an MVNO started in 2015 with $30M is cash-positive by 2020 on at least 6 of 10 seeds;
   - **no silent failure:** no parent fails while a unit it owns is profitable without three runway warnings;
   - every earlier guard holds.
7. **Close-out:**
   - **Playwright:** open a spectrum bid and read the scale preview; start an MVNO; get a runway warning with a profitable bank;
   - re-play playtest 8's telecom and bank cards at realistic cash;
   - CHANGELOG;
   - merge with `Milestone-Tag: m78-done` and confirm the tag.

## Acceptance criteria

- [ ] Every capital-heavy order shows its scale, time and cash before commitment.
- [ ] Playtest 8's telecom and bank failures reproduced, then fixed or previewed honestly.
- [ ] §72.6's targets printed and met.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m78-done`.

## Decisions made

## Follow-ups
