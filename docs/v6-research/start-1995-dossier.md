# v6 research dossier: the 1995 start (M50c)

**Status:** written by the M50c session (2026-12-12). Every data series in `backend/data/` that the loader's coverage check (`tst/history_coverage.py`) reads as history gained 1995 entries: 664 series in 26 files. Each value is tagged as its file's convention has it: **S** sourced and read this session (the source named), **V** a value read from a public series (FRED), **D** derived from sourced values (the method in the comment), **R** recalled from a named report or filing and not re-read, **A** an assumption with its basis. The sources and the values that could not be checked are in each section's file:

| Section | Data files | What it covers |
| --- | --- | --- |
| [Macro, currencies and the boom](start-1995/macro-fx.md) | macro_history, fx_history, every file's `cpi`, power `fx` | Fed funds and Michigan sentiment monthly (FRED), the venture climate from the NASDAQ path, GDP by region for 1995, 11 currencies and 12 policy rates monthly, Europe's pre-euro basket (DM, franc, pound) |
| [Markets, rivals, eras and entrants](start-1995/markets-rivals.md) | categories, eras, incumbents, entrants | every category's `early_growth` for 1995-1999, the Hosted software era, the 1995 world's companies (Netscape, and the launches of Yahoo, eBay, Google, PayPal and Salesforce at their real months), rivals' 1995 revenue, staff and cash, entrants founded 1995-1999 |
| [Telecom, media, supply and the rest](start-1995/supply-telecom-media.md) | telecom, media, robotics, vehicles, space, government, commodities_history, chain_companies, components_history, nodes, equipment, power, power_history, pharma, medical, finance_services, regulation, platforms, tech_frontier, countries, balance.yaml `vehicles.bom` | mobile and broadband subscriptions (ITU), internet users, advertising, games and box office, robot installations, car sales, orbital launches, defence budgets (SIPRI), foundry capacity, copper, nickel and tin (FRED); the series held at their 2000 value |

## The boom (formulas §60.9)

- **NASDAQ Composite** (V: FRED NASDAQCOM, daily, averaged by month): 758 in January 1995 (the month's mean), 1,052 at the end of 1995, 1,291 (1996), 1,570 (1997), a dip to 1,419 on 8 October 1998 (the LTCM and Russian crisis), 2,193 at the end of 1998 and 4,069 at the end of 1999; the peak on 10 March 2000 (5,048.62, S: M50b's dossier) is in the 2000 world.
- **IPOs** (R: Jay Ritter, IPO statistics, University of Florida): about 462 US IPOs in 1995, 677 in 1996, 474 in 1997, 283 in 1998 and 476 in 1999; Netscape's IPO on 9 August 1995 (S: en.wikipedia.org "Netscape", read 2026-12-12) more than doubled on its first day. No IPO window is shut before July 2000 (macro_history's `ipo_closed` is M50b's alone).
- **Venture funding by year** (R: PwC/NVCA MoneyTree): about $7.6B (1995), $11.5B (1996), $17B (1997), $21B (1998), $54B (1999), then 2000's $105B. In the game these dollars are not the climate: the climate is a heat index (a multiplier on ARR multiples and on investors answering, formulas §14.3-§14.5), and 1995's $7.6B was a rising market, not a trough like 2002's $21B. M50c derives 1995-1999's climate from the NASDAQ path instead (macro-fx.md): 1.00 in January 1995, rising to 1.75 by December 1999 and joining 2000's 1.80 (the cap) without a seam.

## The eras (formulas §60.9)

- **History, not hindsight** (the brief's default 1): the web is new: Netscape's IPO (9 August 1995), Amazon.com opens in July 1995 (Amazon founded 5 July 1994, S), eBay on 3 September 1995 (S), Yahoo incorporated in March 1995 (the brief; the directory dates from January 1994, S), Google founded on 4 September 1998 (S), Salesforce on 8 March 1999 (S), PayPal's payments launched in 1999 (S, en.wikipedia.org "PayPal"). Mobile phones are voice (the devices category opens with M50b's smartphones era, June 2007), broadband begins in 1996-1997 (telecom), PCs and enterprise software are the big markets.
- **A new history era**, Hosted software (arrival March 1999, Salesforce's founding), opens B2B SaaS: there was no SaaS category before the application service providers of 1998-1999. Cloud (2006), social networks (2004), video streaming (2007), smartphones (2007), music streaming and electric cars (2008) keep M50b's eras. There is no e-book category in the game.
- **Regulation:** *United States v. Microsoft* filed on 18 May 1998 (S); the Telecommunications Act signed on 8 February 1996 (S); Windows 95 released to retail on 24 August 1995 (S); the US PCS spectrum auctions from December 1994 (R: FCC auctions 4 and 5). Regulators' strictness is held at 2000's in 1995-1999 (A): the game's strictness series move from the 2000s' decisions.

## Process nodes (the brief's default 5)

350 nm (1995), 250 nm (1997) and 180 nm (1999) are not added: `nodes.yaml` starts at 65 nm as generation 0, and older nodes would renumber every generation, which needs code (M50b's follow-up, for 180-90 nm, has the same cause). Foundry capacity and equipment go back to 1995 (supply-telecom-media.md).

## Could not check (summary)

MoneyTree's quarterly figures for 1995-1999 (annual totals only), IMF WEO GDP for 1995 (recalled by country), ITU's 1995-1999 regional tables (recalled shapes, scaled to M50b's 2000 values), SIPRI's 1995-1999 columns (shapes recalled as ratios to 2000), IFR's regional installations (the world totals' shape), OICA's regional car sales, the rivals' 1995 filings (revenue, staff and cash recalled, about +/-15%), USGS prices for every good but copper, nickel and tin (held at 2000's), Brazil's Selic before October 1996 and China's interbank rate before June 1997 (FRED's series begin then). Each section lists its own.
