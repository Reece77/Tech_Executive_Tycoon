# Markets, rivals, eras and entrants: 1995-1999 (M50c)

Files: `backend/data/categories.yaml` (`early_growth`), `eras.yaml` (`history_eras`), `incumbents.yaml`, `entrants.yaml`. Tags: **S** read this session on en.wikipedia.org (2026-12-12; the pages named), **R** recalled from the named filing or report, not re-read, **D** derived, **A** an assumption with its basis.

## Categories (`early_growth`, formulas §60.8)

Demand before 2008 is the 2008 world's first month divided by each earlier month's growth (M50b decision 3), so 1995-1999's growth sets how small each market was in 1995; a 2000 game reads none of it. Categories whose own system sets demand (operating systems, vehicles, robots, pharma, telecom, finance, media) keep 0.0. The resulting 1995 size as a share of 2010's (D, the product of 1995-2009's growth), beside M50b's 2000 share:

| Category | 1995-1999 growth | Basis | 1995 / 2010 | 2000 / 2010 |
|---|---|---|---|---|
| b2b_saas | 0.30, 0.30, 0.40, 0.50, 0.60 | A: hosted software (ASPs) from 1998; closed until the Hosted software era | 0.011 | 0.061 |
| dev_tools | 0.12, 0.14, 0.15, 0.15, 0.18 | R: software tools in the client-server, web and Y2K boom (Gartner and IDC software about +12-15% a year) | 0.297 | 0.592 |
| consumer_apps | 0.50, 0.60, 0.50, 0.45, 0.45 | R: the web arrives (US internet users about 25M in 1995 to about 100M in 1999) | 0.017 | 0.131 |
| cybersecurity | 0.20, 0.25, 0.25, 0.25, 0.30 | R: firewalls and antivirus with the web (Check Point's revenue about doubling a year to 1998) | 0.083 | 0.252 |
| fintech | 0.25, 0.30, 0.35, 0.40, 0.45 | R: online banking and brokerage (Schwab online 1996), Intuit | 0.022 | 0.097 |
| ai_models | 0.05 each | A: machine learning a niche after the AI winter | 0.171 | 0.218 |
| cloud_hosting | 0.40, 0.50, 0.50, 0.50, 0.50 | R: web hosting and colocation (Exodus); closed until public cloud (2006) | 0.013 | 0.093 |
| devices | 0.15, 0.20, 0.20, 0.15, 0.15 | R: PDAs (Palm Pilot, March 1996); closed until smartphones (2007) | 0.221 | 0.484 |
| servers | 0.08, 0.10, 0.10, 0.08, 0.12 | R: IDC server revenue about $50-60B a year | 0.562 | 0.889 |
| chips_mobile_soc | 0.35, -0.05, 0.05, -0.08, 0.20 | R: WSTS world semiconductors +42%, -9%, +4%, -8%, +19%, damped | 0.275 | 0.408 |
| chips_server_cpu | 0.30, 0.00, 0.08, -0.05, 0.15 | D: WSTS, damped (Pentium Pro 1995, Xeon 1998) | 0.565 | 0.866 |
| chips_ai_accelerator | 0.50, 0.60, 0.50, 0.40, 0.35 | R: 3D graphics (3dfx Voodoo 1996, RIVA 128 1997, GeForce 256 1999) | 0.049 | 0.331 |
| contract_manufacturing | 0.20, 0.18, 0.20, 0.18, 0.25 | R: EMS outsourcing (Solectron, Flextronics, SCI) | 0.207 | 0.520 |
| wearables_diagnostics | 0.08 each | A: 2000's rate | 0.267 | 0.393 |
| imaging | 0.05, 0.05, 0.05, 0.06, 0.06 | A: about 2000's rate | 0.511 | 0.665 |
| surgical_robotics | 0.0, 0.0, 0.2, 0.6, 0.8 | R: Intuitive Surgical founded 1995, da Vinci's CE mark 1999 | 0.012 | 0.042 |
| implantables | 0.06 each | A: 2000's rate | 0.407 | 0.545 |
| samd | 0.15 each | A: under 2000's 0.2 | 0.080 | 0.162 |
| launch | 0.05, 0.08, 0.05, 0.0, -0.05 | R: the LEO constellations' launches (Iridium 1997-1998), then 1999's fall | 1.012 | 1.145 |
| satellite_broadband | 0.05 each | A: 2000's rate | 0.519 | 0.663 |
| earth_observation | 0.08, 0.08, 0.10, 0.08, 0.10 | A: about 2000's rate (IKONOS 1999) | 0.288 | 0.439 |

## Eras (`eras.yaml` `history_eras`, formulas §60.9)

| Era | Domain | Arrival | Opens | Basis |
|---|---|---|---|---|
| Hosted software | software_platform | March 1999 | b2b_saas | S: Salesforce founded 8 March 1999 (en.wikipedia.org "Salesforce"); the ASPs of 1998-1999 (R) |

It is listed first in `history_eras` (a history era waits for those before it in its domain, so social networks, 2004, follows it). A history era is played only in a world begun before its month, so a 2000 game never plays it (no state, stream or threshold of a 2000 game reads it: era thresholds count only `eras`, not `history_eras`). Salesforce's Sales Cloud, on sale from a 2000 world's first month, is dated March 1999 (A: the service went live in February 2000, after a 2000 world's first month, which has it; as M50b held electric cars to January 2008).

## Rivals of 1995 (`incumbents.yaml`)

Revenue, staff and cash in the company's 1995 fiscal year (R: annual reports and 10-Ks, recalled, about +/-15%; not re-read). The file has no revenue, staff or cash field: incumbents' sizes come from their products' shares and `early_scale` (formulas §11.9, §60.2), their cash from key people's costs (§60.6). These figures are the basis of the 1995 `early_scale` values and are recorded for the targets.

| Company | 1995 revenue | Staff | Cash | In the game |
|---|---|---|---|---|
| Microsoft (FY Jun 1995) | $5.94B | 17,800 | $4.8B | existing record; Windows 95 retail 24 August 1995 (S) |
| Intel | $16.2B | 41,600 | about $3B | Intel Xeon (the server line; Pentium Pro from November 1995): `early_scale` 1995 0.30 (D: Intel's 1995 server CPU revenue against its 2010 Xeon business) |
| IBM | $71.9B | 225,000 | $7.7B | existing record |
| Oracle (FY May 1995) | $2.97B | 16,900 | about $0.5B | existing record (its CRM On Demand from 2003) |
| Sun Microsystems (FY Jun 1995) | $5.9B | 14,500 | about $1.2B | M50b's 2000-world record (servers) |
| Novell (FY Oct 1995) | $2.04B | 7,900 | about $1.3B | not added: NetWare is a network operating system and the game's `os` category is built through devices |
| Netscape | $80.7M (1995) | about 800 | about $0.2B after the IPO | **added**: Netscape Navigator (consumer_apps); listed August 1995 (S: IPO 9 August 1995); exits into AOL, March 1999 (S: acquired by AOL in 1999; R: completed 17 March 1999) |
| AOL (FY Jun 1995) | $394M | about 2,500 | about $0.1B | M50b's record; on sale from 1995 |
| Compaq | $14.8B | 17,000 | about $0.75B | M50b's record (servers; exits into HPE in 2002) |
| Dell (FY Jan 1996) | $5.3B | 8,400 | about $0.6B | PowerEdge: `early_scale` 1995 0.08 (R: Dell's servers were a small line before 1997) |
| Gateway | $3.7B | 9,700 | about $0.4B | not added: PCs are not a game category |
| HP (FY Oct 1995) | $31.5B | 102,300 | $3.3B | HPE ProLiant (HP's own servers): `early_scale` 1995 0.10 |
| Apple (FY Sep 1995) | $11.1B | 17,600 | about $1.0B | existing record (devices open with smartphones in 2007; near its low, Jobs returns in 1997) |
| Motorola | $27.0B | 142,000 | about $1.5B | M50b's record (DragonBall, 1995) |
| Nokia | about $8.4B (FIM 36.8B) | 34,000 | | existing record (network equipment) |
| Ericsson | about $13.9B (SEK 98.8B) | 84,500 | | existing record (network equipment) |
| Lucent | about $21B | 131,000 | | not added: network-equipment vendors need telecom.yaml vendor rows (M50b's follow-up) |
| Nortel | $10.7B | 63,000 | | not added, as Lucent |
| Cisco (FY Jul 1995) | $2.23B | 4,100 | about $1.0B | M50b's record; PIX Firewall from November 1995 (R: Cisco bought Network Translation, November 1995) |

**Entrants at their real months** (incumbents' first products, in a world begun before them; a 2000 world has every one on sale from its first month, as on `main`):

| Company | Product | Launched | Basis |
|---|---|---|---|
| Yahoo | Yahoo! | March 1995 | the brief: incorporated March 1995 (the directory dates from January 1994, S) |
| eBay | eBay | September 1995 | S: founded 3 September 1995 |
| Google | Google Search | September 1998 | S: incorporated 4 September 1998 |
| Salesforce | Sales Cloud | March 1999 | S: founded 8 March 1999 (see the era above) |
| PayPal | PayPal | October 1999 | S: "the first version of the PayPal electronic payments system was launched in 1999" (month R: October 1999) |
| Amazon | none | | Amazon.com opened in July 1995 (R; Amazon founded 5 July 1994, S), but online retail is not a game category: the Amazon Web Services record keeps its 2006 launch |

## Entrants founded 1995-1999 (`entrants.yaml`)

Appended at the file's end (list order is the `entrants` stream key). Each is founded only when a game reaches its month, so a 2000, 2008 or 2010 game never founds one. Cash and staff A, on M50b's scale.

| Entrant | Founded | Tag | Category, segments | Personality | Cash, staff |
|---|---|---|---|---|---|
| VeriSign | April 1995 | S (12 April 1995, en.wikipedia.org "Verisign") | cybersecurity: smb, mid_market, enterprise | premium | $5M, 6 |
| Excite | October 1995 | R (Architext renamed Excite, launched October 1995) | consumer_apps: consumer | aggressive | $3M, 6 |
| Inktomi | February 1996 | R | consumer_apps: consumer | fast_follower | $4M, 6 |
| Ask Jeeves | June 1996 | S (3 June 1996, en.wikipedia.org "Ask.com") | consumer_apps: consumer | cost_leader | $1M, 4 |
| E-Loan | June 1997 | S year (en.wikipedia.org "E-Loan"), A month | fintech: consumer | aggressive | $2M, 5 |

Not added: Lycos (founded May 1994, S: on sale before 1995, and a portal like Yahoo), Akamai (1998, S: its category, cloud hosting, opens in 2006), NetSuite (November 1998, R: B2B SaaS opens in March 1999).

## Could not check

Every 1995 revenue, staff and cash figure above (R); Inktomi's and Excite's founding months; PayPal's launch month.
