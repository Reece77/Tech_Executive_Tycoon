# M50c: The 1995 start (lane B)

**Goal:** the player can found the company in **January 1995**: before Google, before broadband, in the year of Windows 95 and Netscape's IPO. They play through the dot-com boom into the bust that the 2000 start begins at the top of. A 2000, 2008 or 2010 game is unchanged.

**Formulas:** §60 (extend it as §60.8–§60.11 for 1995) · **ADRs:** 0024 (start years; offered only when every system's data covers them) · **Precedents:** M50 (2008) and M50b (2000: `docs/tasks/M50b-the-2000-start.md`, `docs/v6-research/start-2000-dossier.md`) · **Depends on:** `m67-done` · **Lane:** B, alongside M68 (lane A) and review 12.

## Defaults for 1995 (product manager, 2026-12-12)

1. **History, not hindsight:**
   - the web is new (Netscape's IPO, August 1995; Amazon launches July 1995; eBay September 1995; Yahoo incorporated March 1995; Google founded September 1998);
   - mobile phones are voice (no smartphones until BlackBerry's email devices from 1999);
   - dial-up, not broadband;
   - PCs and enterprise software are the big markets;
   - there is no cloud, social network or e-book category until its era opens.

   Categories open at their dates as eras, as M50b did.
2. **The boom:** venture funding and IPO windows rise from 1995 to the March 2000 peak (§11.8, §16), then M50b's bust takes over. A 1995 start's capital is cheap and getting cheaper; the danger is staying public on a business that can't survive 2001.
3. **Rivals at their 1995 values, among others:**
   - Microsoft (Windows 95, August 1995; *US v. Microsoft* filed May 1998), Intel, IBM, Oracle, Sun, Novell, Netscape (bought by AOL, March 1999), AOL, Compaq, Dell, Gateway, HP, Apple (near its low: Jobs returns in 1997, the iMac in 1998), Motorola, Nokia, Ericsson, Lucent (spun off 1996), Nortel and Cisco;
   - entrants at their founding dates: Yahoo, Amazon, eBay, Google (1998), PayPal (1998), Salesforce (1999);
   - exits at their real dates (Netscape into AOL, Compaq into HP in 2002, and M50b's later exits).
4. **Telecom:** the US Telecommunications Act (February 1996); 2G GSM spreading; the first spectrum auctions (the US PCS auctions from December 1994).
5. **Chips:** process nodes 350 nm (1995), 250 nm (1997), 180 nm (1999); commodity and power prices extended back from M50b's sources.
6. **Currencies (ADR-0025):** before the euro (January 1999), Europe's basket uses the Deutsche Mark, French franc and pound by the euro's conversion weights; then M50b's series continue.
7. **Founder:** fifteen years younger at the 2010 mark than a 2010 founder of the same age; family and succession (§45) begin earlier. A 1995 dynasty game still ends in December 2069, or continues in sandbox.

## Lane

- Its own session, in its **own clone or worktree**, on branch `m50c-start-1995` from `main`.
- **Owns:**
  - every data series' 1995–1999 years;
  - `START_YEARS` and `HISTORY_START_YEAR`;
  - the 1995 eras and entrants, and the start-year code;
  - `docs/v6-research/start-1995-dossier.md` (new), formulas §60.8–§60.11;
  - `tst/balance/m50c.py` (new), its practice save and its scenario.
- **Shared files** with M68 (`balance.yaml`, `incumbents.yaml`, `eras.yaml`): keep both sides on a merge.
- **Guard:** 2000, 2008 and 2010 games identical to `main` (state cache, golden snapshots, M50's and M50b's fixtures).
- CLAUDE.md §9's decision rules apply.

## Sub-tasks (commit after each)

1. **Research dossier:** every series' 1995–1999 values with sources, tagged S/D/R/A as M50b's was (en.wikipedia.org and FRED's public series where reachable; record what couldn't be checked). It covers:
   - rivals' 1995 revenue, employees and cash;
   - market sizes for every category open in 1995;
   - the NASDAQ path and venture funding by year;
   - macro, commodities, power, process nodes, currencies (pre-euro) and regulation.
2. **Data and the loader:** every series back to January 1995 (the loader rejects gaps); categories with open dates; `START_YEARS` gains 1995.
3. **The boom in capital markets,** joining M50b's bust without a seam at January 2000. **Test:** a 1995 game's January 2000 state is continuous with its December 1999 (no jump in any series).
4. **Rivals, exits and entrants,** with M28's history fingerprint recorded for 1995–2009 on seeds 1–10.
5. **The start and its scenario:**
   - "The web arrives, 1995" on the new-game screen;
   - the guided first year (M65's cards) with 1995's categories;
   - an M51 scenario, "Cash out before the crash": take the company public before March 2000 and still be solvent in December 2002, tuned with M51's method.
6. **Targets** (§60.8–§60.11, printed):
   - history holds (1995–2009 rivals and markets within their bands);
   - the boom lifts (a sensible script raises at rising valuations to 2000 on at least 7 of 10 seeds);
   - the bust bites (a script that lists in 1999 on a loss-making plan fails by 2003 on at least 6 of 10 seeds);
   - a 1995 campaign runs to December 2024 on seeds 1–3 with no error and every month under 1,000 ms;
   - 2000, 2008 and 2010 games unchanged.
7. **Close-out:**
   - **Playwright:** start a 1995 game and advance into 1996;
   - a practice save `pt-1995` with `tools/e2e_m50c_save.py`;
   - CHANGELOG, data dictionary, README index row;
   - merge with `Milestone-Tag: m50c-done` and confirm the tag.

## Acceptance criteria

- [ ] Every series covers 1995–2009 with a cited source; the loader rejects gaps.
- [ ] 2000, 2008 and 2010 games identical to `main`.
- [ ] §60's 1995 targets printed and met, or carried with a recorded decision.
- [ ] `make check`, `make check-timing`, `determinism` and CI `e2e` green on the first attempt; merged with `Milestone-Tag: m50c-done`.

## Decisions made

(filled in by the session)

## Follow-ups

(filled in by the session)
