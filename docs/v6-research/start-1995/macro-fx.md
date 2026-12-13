# Macro, currencies and the boom: 1995-1999 (M50c)

Files: `backend/data/macro_history.yaml`, `fx_history.yaml`, and every file's `cpi` (government, media, power, robotics, space, telecom, vehicles, finance_services) and `power.yaml` `fx`. `first_year` moves from 2000 to 1995 in `macro_history.yaml` and `fx_history.yaml` (their validators and index offsets read it). Every row from 2000 on is unchanged: a 2000 game reads exactly what it read on `main` (the identity guard, `tests/fixtures/m50c_identity_hashes.json`).

FRED series were fetched on 2026-12-12 from `https://fred.stlouisfed.org/graph/fredgraph.csv?id=<series>&cosd=1994-12-01&coed=2000-01-31`; monthly values are the month's mean (daily series averaged), rounded as the file's 2000 rows are.

## Macro (`macro_history.yaml`)

| Series | 1995-1999 | Source | Tag |
|---|---|---|---|
| base_rate | monthly, 60 values | FRED FEDFUNDS (5.53% in January 1995, 4.63% in January 1999 after the autumn 1998 cuts, 5.30% in December 1999) | V |
| confidence | monthly, 60 values | FRED UMCSENT (97.6 in January 1995 to 105.4 in December 1999) | V |
| climate | monthly, 60 values | min(1.8, (NASDAQ's monthly mean / January 1995's 758.0) ^ 0.35) | D (from V) |
| gdp (7 regions) | a 1995 anchor | IMF WEO, recalled by country and summed into the game's regions, as M50b did | R |

**The climate.** The venture climate is the game's heat index: a multiplier on the ARR multiple investors pay and on each firm's chance of answering (§14.3-§14.5; capped at 1.8, `balance.yaml` `macro.climate.bounds`). M50b derived 2000-2007's from each quarter's venture dollars against 2010's average quarter, which reads 1995's $7.6B as a deep trough (0.31, under 2002's 0.76). 1995-1999 was a rising market: venture dollars, IPO counts and valuations all climbed to 2000. The NASDAQ Composite carries that rise, so the climate follows it: 1.00 in January 1995, 1.12 by the end of 1995, 1.21 (1996), 1.29 (1997), a dip in autumn 1998 (1.30 in October) and 1.75 in December 1999, which joins January 2000's 1.80 (M50b's cap) without a seam. The exponent 0.35 is chosen so December 1999 lands under the cap and the path is continuous (A); the shape is the index's (V).

**GDP, 1995 (R: IMF WEO, recalled, trillions of US dollars):** North America 8.6 (US 7.64, Canada 0.60, Mexico 0.36 after the peso crisis); Europe 10.3 (EU15 8.6: Germany 2.59, France 1.60, UK 1.34, Italy 1.17; Russia 0.34, Turkey 0.23, Switzerland 0.34, Norway 0.15, the rest about 0.6); East Asia 7.4 (Japan 5.55 at the yen's peak, China 0.73, Korea 0.57, Taiwan 0.28, Hong Kong 0.14); South and Southeast Asia 1.0 (India 0.37, ASEAN about 0.6 before the 1997 crisis); Latin America 1.5 (Brazil 0.77, Argentina 0.26, the rest about 0.45); Africa 0.45; Oceania 0.44. About $29.7T against a world of about $31T.

## Currencies and policy rates (`fx_history.yaml`)

| Series | 1995-1999 | Source | Tag |
|---|---|---|---|
| GBP, CHF, CNY, JPY, KRW, INR, MXN, AUD, ZAR | monthly | FRED EXUSUK, EXSZUS, EXCHUS, EXJPUS, EXKOUS, EXINUS, EXMXUS, EXUSAL, EXSFUS | S |
| BRL | monthly | FRED EXBZUS (begins January 1995, the real from July 1994) | S |
| EUR | 1995-1998 a basket; 1999 FRED EXUSEU | see below | D / S |
| US, GB, CH, JP, KR, IN, MX, ZA, AU rates | monthly | FRED FEDFUNDS and IRSTCI01{GB,CH,JP,KR,IN,MX,ZA,AU}M156N | S |
| EA rate | 1995-1998 Germany's and France's call rates; 1999 ECBDFR | FRED IRSTCI01DEM156N, IRSTCI01FRM156N, ECBDFR | D / S |
| CN rate | June 1997 on FRED IR3TIB01CNM156N; January 1995-May 1997 held at June 1997's 10.75% | FRED; A | S / A |
| BR rate | October 1996 on FRED IRSTCI01BRM156N; January 1995-September 1996 the Selic, annualised (47-65% in 1995 after the Mexican crisis, 35% falling to 25% in 1996) | FRED; BCB, recalled | S / R |

**Europe before the euro** (the brief's default 6). The euro began on 1 January 1999, so 1995-1998 has no EUR/USD. The euro's dollar value is replaced by a basket of the Deutsche Mark, French franc and pound: weights from the ECU's composition of September 1989 (DEM 30.1%, FRF 19.0%, GBP 13.0%, R), renormalised over the three to 0.485, 0.306 and 0.209 (D); each currency converted to euros at its conversion rate (DEM 1.95583 and FRF 6.55957 a euro, fixed on 31 December 1998, S) and the pound at January 1999's 0.7021 a euro (EXUSEU / EXUSUK, S). So the basket's dollar value in month t = 0.485 x 1.95583 / DEM-per-USD(t) + 0.306 x 6.55957 / FRF-per-USD(t) + 0.209 x 0.7021 x USD-per-GBP(t) (FRED EXGEUS, EXFRUS, EXUSUK). At January 1999 the basket reads EXUSEU's 1.1591 to within 0.001% (D: the scale factor 1.000009 is applied), so December 1998 (1.172) joins the euro's first month without a seam. The basket reads 1.23-1.34 in 1995 (the strong DM) and 1.07-1.19 in 1997-1998. Europe's region basket (EUR 0.80, GBP 0.16, CHF 0.04) is unchanged; its EUR leg is this basket before 1999. The euro area's policy rate before 1999 is Germany's and France's call rates at the basket's own weights renormalised (0.613, 0.387; D).

## CPI

Every file's `cpi` (BLS CPI-U annual averages) gains 1995-1999 from FRED CPIAUCNS's monthly values averaged by year: 152.383, 156.85, 160.517, 163.008, 166.575 (S), rounded to one decimal where the file's 2000 row is (152.4, 156.9, 160.5, 163.0, 166.6, the BLS annual averages). `power.yaml`'s annual EUR rate is held at 2000's (A: its readers convert 2010-dollar costs; no pre-2000 cost moves with it).

## Could not check

MoneyTree's quarterly 1995-1999 dollars (annual totals recalled, so no dollar-based climate was attempted); IMF WEO's 1995 country table (recalled); BCB's monthly Selic for 1995-1996 (recalled to about 2 points); China's interbank rate before June 1997.
