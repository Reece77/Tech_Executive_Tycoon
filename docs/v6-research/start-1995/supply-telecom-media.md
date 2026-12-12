# Telecom, media, supply and the rest: 1995-1999 (M50c)

Every other series the coverage check reads gained 1995 entries. Where a recalled shape exists, the 2000 value (M50b's, unchanged) is scaled by a ratio for each year, so the join at 2000 holds by construction; where nothing better than 2000's value was found, it is held back to 1995 (A, the comment on each row says so). An annual series takes 1995-1999; a series of anchor years takes a 1995 anchor only (five entries would make it read as annual, and its later gaps would then fail the coverage check). How the entries were written: a one-off tool inserted each before its series' 2000 entry, keeping the file's layout (flow maps on one line, block maps a row each), with the tag and comment beside it; every row from 2000 on is byte-for-byte unchanged.

## Researched series

| File | Series | 1995-1999 | Source | Tag |
|---|---|---|---|---|
| telecom | regions' mobile subscriptions | ratios to 2000: North America 0.28, 0.37, 0.46, 0.59, 0.76 (US 33.8M in 1995, 86M in 1999, CTIA); Europe 0.076, 0.11, 0.17, 0.30, 0.53 (EU15 about 22M to 150M, GSM); East Asia 0.095, 0.17, 0.27, 0.40, 0.63 (Japan 11.7M with PHS, China 3.6M, Korea 1.6M in 1995); the rest the world's shape 0.123, 0.196, 0.29, 0.43, 0.66 (91M, 145M, 215M, 318M, 490M against 740M in 2000) | ITU World Telecommunication Indicators, recalled | R |
| telecom | regions' fixed broadband | ratios to 2000: North America 0, 0.002, 0.01, 0.06, 0.31 (US about 2.8M at the end of 1999, FCC); Europe 0, 0, 0.005, 0.03, 0.15; East Asia 0, 0, 0, 0.01, 0.10 (Korea's ADSL from 1999); the rest 0 to 1998 and 0.05 of 2000 in 1999 | FCC, OECD, recalled | R |
| telecom | households | a 1995 anchor at 0.95 of 2000 | census growth, recalled | R |
| telecom | mobile ARPU | a 1995 anchor at 1.15 (North America: CTIA $51 in 1995), 1.4 (Europe) and 1.3 (elsewhere) of 2000, before prepaid | CTIA, operators, recalled | R |
| media | internet users | North America 28, 50, 67, 95, 115M; Europe 9, 17, 30, 50, 75; East Asia 2.5, 6.5, 14, 23, 48; South and Southeast Asia 0.3, 0.6, 1.5, 3, 7; Latin America 0.5, 1.2, 2.5, 5, 8; Africa 0.2, 0.5, 1, 2, 3; Oceania 0.8, 1.6, 2.5, 4.5, 6 (world 16M, 36M, 70M, 147M, 248M) | ITU, recalled | R |
| media | advertising spend | ratios 0.76, 0.80, 0.84, 0.89, 0.955 of 2000's $450B (about $340B in 1995) | Zenith/McCann, recalled | R |
| media | digital share of advertising | a 1995 anchor of 0.0 (internet ads US $0.27B in 1996, $0.9B 1997, $1.9B 1998, $4.6B 1999) | IAB, recalled | R |
| media | games market, box office | 1995 anchors at 0.68 (about $15B) and 0.88 (about $14.5B) of 2000 | recalled | R |
| robotics | installations (7 regions) | ratios 0.70, 0.81, 0.86, 0.70, 0.80 of 2000 (IFR world 69k, 80k, 85k, 69k, 79k against 99k) | IFR World Robotics, recalled | R |
| robotics | labour cost | a 1995 anchor at 0.86 of 2000, in 1995 dollars | BLS compensation growth about 3% a year | D |
| vehicles | light-vehicle sales | ratios to 2000: North America 0.89, 0.91, 0.92, 0.94, 0.995 (US 15.1M to 17.4M); Europe 0.85-1.0; East Asia 1.03, 1.06, 1.03, 0.90, 0.95 (Japan's 1998 dip, Korea's crisis); South and Southeast Asia 1.0, 1.1, 1.05, 0.6, 0.8 (the 1997-1998 crisis); Latin America 1.0, 1.05, 1.2, 1.0, 0.9 (Brazil's boom, 1999's devaluation); Africa 0.85-0.95; Oceania 0.9-1.0 | OICA, Ward's, recalled | R |
| space | orbital launches (world) | 80, 77, 89, 82, 78 | en.wikipedia.org's "1995 in spaceflight" to "1999 in spaceflight", recalled | R |
| government | defence budgets (12) | ratios to 2000 (SIPRI current US$): US 0.87, 0.85, 0.86, 0.86, 0.88; Germany 1.6, 1.5, 1.3, 1.25, 1.2 and France 1.35-1.1 (the strong DM and franc); Japan 1.2, 1.06, 0.95, 0.84, 0.95; Korea 1.25, 1.35, 1.2, 0.75, 0.85 (the won's fall); China 0.55-0.9; the rest in the file | SIPRI Milex, recalled (`sources.sipri_milex_1995`) | R |
| government | US civil IT | a 1995 anchor of $27B | OMB, recalled (`sources.it_1995`) | R |
| nodes | foundry capacity | 1995 anchors at 0.3 (TSMC, about 1M 8-inch wafers a year against 3.4M in 2000), 0.6 (Intel), 0.35 (UMC), 0.4 (Samsung) of 2000; GlobalFoundries and SMIC 0 as in 2000 | company reports, recalled | R |
| commodities_history | copper, nickel, tin prices | annual means of FRED PCOPPUSDM (copper in cents a pound: 133, 104, 103.2, 75, 71.3), PNICKUSDM and PTINUSDM | FRED (IMF primary commodity prices) | V |
| every file | cpi | FRED CPIAUCNS (macro-fx.md) | FRED | S |

## Held at 2000's value (A)

The other 592 entries are 2000's value held back to 1995 (or a 1995 anchor equal to 2000's), tagged A with the comment "M50c A: 1995-1999 held at 2000's value". By file: operators' shares and the vendors (telecom), media lines, licences and ARPU, robot makers' shares, finance's payments, rivals and insurance, pharma's indications and rivals, regulators' strictness (regulation), medical device classes, platforms' user shares, tech_frontier's per-year baselines, power prices, generation and capex, power_history, every good but copper, nickel and tin (commodities_history and their shocks' 1995-01 points), world supply (chain_companies), components indices, equipment, vehicles' EV rows (no EV industry before 2008: GM's EV1, 1996-1999, is inside 2000's tiny EV share), battery and tariff steps, countries' tension history, `balance.yaml` `vehicles.bom.drive_cents`. Most are systems a 1995 game meets only through prices or rivals' shares that 2000's values already describe; every such series is listed under "Could not check" for a later pass.

## Could not check

ITU's 1995-1999 regional tables (shapes recalled), IFR's regional tables, OICA's regional car sales, SIPRI's 1995-1999 columns, USGS prices and supplies for every good but copper, nickel and tin (held), power prices and generation before 2000 (held), every operator's, vendor's, pharma company's and bank's 1995 share (held).
