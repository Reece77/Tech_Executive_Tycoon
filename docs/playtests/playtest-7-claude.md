# Claude's playtest 7 (M69, 2026-12-19, on `main` at v7.1.0)

All 13 cards of Playtest Log 7 played through the browser (Playwright, 1440×900): clicking and typing as a player would, in template mode (no API key, so talks run on the move buttons). No API calls, no database edits. I read code only to find where a screen lives once I had given up looking for it (Currency, supplier talks), or to understand a bug (the disabled Start button in the editor). Practice saves came from `tools/e2e_*_save.py`; my own games were new campaigns, tutorial chapters and scenarios started from the main menu.

About 70 years of game time in all: the tutorial (3 chapters, 43 months), a new campaign (24 months), the 2000 start (30 months), the 1995 garage (44 months, bankrupt), *Cash out before the crash* (1998 to 2001), and the practice saves for 3 to 12 years each. The long runs were telecom (2018 to 2023 on Until needed), media (2016 to 2023), the bank (2019 to 2031 with Holiday) and the 1998 scenario.

Medical and pharma: the only clinical content I met was the press conference on a glucose monitor's class I recall (card 11). Whether its outcome is realistic is Reece's call; as a player, all I can say is that a brand lift after a class I recall felt light.

## Verdicts

| Card | Verdict | Note |
| --- | --- | --- |
| tutorial | **needs a fix** | Chapters 1 and 2 teach well (17 and 18 months). Chapter 3 was won in 8 months and the rival never acted. The coach's advice misleads three times, and chapter 3 is locked although the card says it can be played alone. |
| nav | works well | Keyboard groups, 1–9 and Ctrl K feel quick. Search misses products and concepts ("currency", "hedge", "supplier"). Old routes redirect. |
| rivals | works well | PayPal and Fiserv started a price war answering me, and the Details panel says why. Rival poach offers are about 0.7× the target's pay, so they never land. |
| people | **needs a fix** | One-to-ones are canned ("That's good to hear" to everything, with the speakers swapped). A broken promise's amount and date moved. Promote opens a raise dialog pre-filled with a 10% cut. |
| poach | **needs a fix** | The APPROACHED badge gives a fair warning. The counter talk never shows the rival's offer. "Poach from Salesforce" hired Salesforce's CEO as a senior engineer. |
| start2000 | **broken** | The 2000 world has Facebook, GitHub and Tesla, and Microsoft has 8 staff. A social network was buildable for 8 months before the era block appeared. The bust never bit: in Aug 2001, four of four firms offered on $12k ARR. |
| start1995 | **needs a fix** | The garage went bankrupt after a bridge offer lapsed without ever reaching Needs you. In *Cash out*, the IPO chain (S-1, roadshow, dual class, pricing night) is the best sequence in the game, but Series A and SAFE stay on offer after listing. |
| telecom | **needs a fix** | Lost the UK auction and won Korea's. But a line must launch at home before the region where its spectrum is, and Until needed ran five years while both lines lost their teams and $1.15B of network sat idle with nothing flagged. |
| bank | works well | Charter, deposit beta and the 2022 rate rise read clearly (NIM 0.2% → 4.2%, unrealised losses, stress tests). Capital fell under the 4.5% minimum with no warning. Currency is hidden until you have foreign revenue. |
| media | **needs a fix** | Overrule is one click with no explanation (morale 76 → 59). The series and the streaming service look unconnected (no subscriber change, engagement 0.00 for 6 years). The ad tier itself is clear and works. |
| talks | **needs a fix** | The supplier negotiation's debrief table is excellent. But the contract then pays the quote, not the price I agreed. Skip beats negotiating. Board and earnings talk repeat the same fact and record no commitment. |
| editor | **needs a fix** | Open, edit, save, export and import all work. Estimate the difficulty never finished, and while it ran Start was disabled with no reason. Starting took 6 minutes behind a spinner. |
| long | **needs a fix** | Holiday is clear and fast (24 months in 36–44 s). But while I was away the company shrank from 16 to 4, hosting cost more than revenue, an emergency recruiter cost $761M, and the score sat flat for a year. |

Screenshots: `docs/playtests/7/01-…` to `13-…`, one per card, in the order above.

## Card notes

### 1. Tutorial: needs a fix

![](7/01-tutorial-coach.png)

**What I did:**
- Chapter 1: posted a job, hired 2 of 4 offers, and built a B2B SaaS. Launched Dec 2010 and won at 100 customers in May 2011.
- Chapter 2: raised prices, raised a $1.5M seed at $8.7M pre after a $2M target got no sheets, and won at $1M ARR in Jun 2012.
- Chapter 3: set marketing to a fifth of revenue as the coach said, launched Europe, and won in Aug 2013.

**Good:** chapters 1 and 2 have the right length and tension. The chapter goals are concrete.

**Wrong or tedious:**
- **The coach only appears on Overview.** The game opens on an empty Inbox, and Recruitment and Products, where you act, have no coach.
- **Chapter 3 is locked** until chapters 1 and 2 are done, though the card says "each chapter … can be played alone".
- **Double numbering:** "CHAPTER 1: 1. FOUND AND SHIP".
- **Chapter 3's Overview contradicts itself.** In Jan 2013 it says "Press Continue to play January 2010". It also shows "No priced round" on a venture-backed company, and MRR $0 beside a projected $107k.
- **Coach advice that misleads:**
  - "Offer the best one their asking salary": the candidate read "Unlikely" and declined. Interests matter and the coach doesn't say so.
  - "The reference price (shown beside it)": it isn't beside the price input.
  - "On Finance": the screen is Capital › Fundraising.
- **Events out of context:**
  - Zoho's sales team "calling your customers by name" when I had no customers.
  - "Platforms is open … sold through app stores" on a web B2B product.
- **Forms below the fold:**
  - The offer form opens under a 16-row candidate table, so nothing seems to happen.
  - The price preview opens under the Regions table.
- **Seed failure has no reason:** a seed round with no term sheets closed without saying why.
- **Chapter 3 is too easy:** won in 8 months, and the rival never visibly acted.

### 2. Navigation: works well

![](7/02-nav-search.png)

**What I did:** a 24-month campaign (Guided, Ex-Big-Tech). Used G D/P/R/F/W, 1–9, [ ] and Ctrl K throughout, and tried old routes.

**Good:**
- Shortcuts are fast and consistent.
- Ctrl K finds people, rivals and screens.
- `/finance/*` routes redirect to `/capital/*`.

**Wrong or tedious:**
- **Search gaps:**
  - Results read "Rival · Rival".
  - Products are not searchable ("Zoho CRM" finds nothing).
  - Concepts find nothing ("hedge", "currency", "supplier", "negotiation").
- **Broken routes:**
  - `/rivals` is "Not found".
  - `/world`'s heading reads "Geopolitics".
  - The inbox's "Open Finance" button lands on Capital › Fundraising.
- **Guided checklist:** it vanished at year end with 3 of 7 steps done.
- **Hiring:**
  - "Likely to accept" offers at the asking salary were declined with no reason.
  - The runway warning came only at 2 months.
- **Stale text:** the new-game screen still says "Unlocks in v3".
- **Score mismatch:** the saves list shows score 26 while Overview shows 232.

### 3. Rivals: works well

![](7/03-rivals-intelligence.png)

**What I did:** pt-rivals (Rook, Jan 2026), 12 months. Staffed and marketed Undercut ($200k a month) and watched Intelligence.

**Good:**
- Rivals answered me: "PayPal is coming for Consumer" in June, then price wars from PayPal and Fiserv "answering Rook" in December.
- PayPal's guess moved from fast follower to cost leader.
- The Details panel lists the reasons for a stance by month. This is the rival system working.

**Wrong or tedious:**
- **Intelligence is noisy:** an unfiltered 200-row list, mostly "Not enough to go on".
- **Details hides the table:** it scrolls the table sideways and the Company column goes out of view.
- **The 2026 world is hollow:** SAP has ~2 staff and AMD has closed.
- **Implausible growth:** Undercut went from 0 to 68M customers with 1 builder.
- **Rival poach offers sit below pay:** $105,120 to someone earning $150,000. They never land.
- **Sub-dollar prices show as "$0".**
- I saw no copying and no bids in the year.

### 4. People: needs a fix

![](7/04-people-promise.png)

**What I did:** pt-people (Lark, 2010), 12 months.
- Hired two people.
- Held one-to-ones with all four staff.
- Promised Grace a promotion (kept, Jan 2011) and Nathan a raise (broken).
- Renewed Grace as a talk.
- Mentored Ashley with Ethan.

**Good:**
- Promises are tracked with deadlines.
- The renewal negotiation shows the person's range.

**Wrong or tedious:**
- **One-to-ones read as canned and backwards:**
  - Every employee line is "That's good to hear".
  - The employee is shown asking the founder's questions: "Grace Nguyen: How are things going for you, Grace?".
- **The broken promise changed after I made it:** the talk said $132,000 within 6 months; the promise judged was "$138,600 by Jul 2010".
- **Nathan's page contradicts itself:** it says "No promises made to Nathan" beside a BROKEN promise. Its button reads "Hold aone-to-onewith Nathan".
- **Promote** opens "Give Grace a raise" pre-filled at the senior market rate: "Down 10.05%, morale −10".
- **The renewal closed at once** at a pay cut ($120k → $112k), with no pushback.
- **Mentoring shows no effect** ("helps: some").
- **Team chemistry stayed neutral 0%** all year.

### 5. Poaching: needs a fix

![](7/05-poach-ceo.png)

**What I did:** pt-talks (Quill, 2019), 3 months.
- Countered Eric's approach (he took $206k).
- Let Jasmine go to Oracle.
- Used "Poach from Salesforce".

**Good:**
- The APPROACHED badge and the one-to-one header warned me a month ahead.
- Jasmine's departure felt fair, and Recruitment offered a "Replace".

**Wrong or tedious:**
- **The counter talk is blind:** it never shows the rival's offer. Eric speaks as "us … our position".
- **Poach from Salesforce delivered Salesforce's CEO,** Trevor Edwards, as a $149.5k senior engineer. Salesforce replaced its CEO, and the feud went to 30.
- **Wages never grew:** a senior engineer's market rate is $100,740 in both 2010 and 2019.

### 6. Start in 2000: broken

![](7/06-start2000-era-block.png)

**What I did:** a new game in January 2000, 30 months.
- Built a social network for 8 months and hit the era block.
- Cancelled it and built B2B SaaS instead; launched Apr 2001.
- Raised a seed in the bust.

**Good:**
- The era block itself is clear once it appears: "Still needs: the Social networks era (Feb 2004…)".

**Wrong:**
- **The start button** reads "Start in January 2010" for any start year.
- **The 2000 world is anachronistic:**
  - Facebook, Zynga, GitHub, Evernote, Atlassian, AWS, Azure and Tesla exist.
  - Microsoft, Oracle and IBM have about 8 staff each.
  - 2001's seed investors include First Round, Union Square and Founders Fund.
- **The era gate comes too late:**
  - New product offers every category with a market size and no era warning ("Social networks: 595,000 businesses at $15").
  - The gate appears only when you try to launch, and cancelling loses the progress.
  - Creating the social product opened four "… is open" cards at once.
- **Term sheets lapsed silently twice.** Overview's What next never mentioned them.
- **The bust never bit:**
  - In Aug 2001, four of four firms offered $3.5–5.6M pre-money on $12k ARR.
  - No crash news appeared.
  - The score showed "growth 200".
- **Out-of-period events:** "Platforms is open … sold through app stores" in 2001.

### 7. Start in 1995, and *Cash out before the crash*: needs a fix

![](7/07-1995-ipo-stock.png)

**What I did:**
- **pt-1995 (Dialtone):** built Cybersecurity solo, raised a $250k SAFE and a $1M seed, and hired. Went bankrupt in Aug 1998.
- ***Cash out before the crash* (Jan 1998):**
  - Launched Europe.
  - Became eligible for an IPO in Jan 1999 and hired Goldman.
  - Answered the S-1 questions, sold 15%, pushed for the top of the range, and chose dual-class shares.
  - Priced at $89.83 ($1.1B, 32.6× ARR) and listed in May 1999. The first day fell 26% (estimated −10%).
  - Held through Jan 2001 ($37.55).

**Good:**
- The IPO is a real sequence of decisions, with a clear steps panel and dramatic pricing.
- Watching the stock slide through 2000 was the best "era" moment of the playtest.

**Wrong:**
- **The bankruptcy came from a lapsed offer:** the garage's second bridge "lapsed without an answer"; it never appeared in Needs you.
- **1995 network candidates ask $0:** their offers ("0 bp") can't be sent.
- **The solo product contradicts itself:** quality fell from 10 to 4. Overview said "Nobody is working on it"; the product said "1 builder".
- **Scenario start:**
  - The button reads "Start in January 2010".
  - The saves list labels *Cash out* "Funded Spinout".
  - Fundraising said "ARR now $0" in the first month on $815k of MRR.
- **Too easy:** ARR went from $9.8M to $22.3M in 9 months just by launching Europe. Profitable from March, never threatened, and $221M of cash at the trough.
- **IPO eligibility message:** "needs 4 quarters profitable … or 20% growth" while growing 127%. It doesn't say it needs a year of history.
- **Roadshow placeholders:** the summary showed "… ambition, sell …, …", then jargon ("sell middle").
- **The pricing modal duplicates itself:** A/B/C choices plus a separate four-option panel.
- **After listing:** Series A and SAFE are still offered, and the dividend counts 10,764,706 shares against 11,764,706.
- **Guidance and misses:**
  - Without guidance, the consensus sat just above actual every quarter: six straight "Miss".
  - The price rose after two of those misses.
  - In Jan 2001 "Market mood: lifts · the venture climate".

### 8. Telecom: needs a fix

![](7/08-telecom-idle-network.png)

**What I did:** pt-telecom (Nova, 2018).
- Bid on 2 UK blocks with a $20M limit and lost (cleared at $23.0M).
- Bid on 6 Korean 5G blocks with a $40M limit and won 60 MHz (~$11M a block).
- Built 2,500 4G Samsung sites in East Asia ($365M) and 500k homes of fibre in North America ($530M).
- Made Mobile and Fixed broadband lines.
- Then pressed Until needed.

**Good:**
- Auctions are tense and the results are clear in the inbox, including the next auction's date.
- One telecom screen holds the whole business.

**Wrong:**
- **Selling where the network is takes a detour:** a line must be live at home (North America) before it can launch in East Asia, where my only spectrum is. This shows only as a tooltip on a disabled button.
- **Launch thresholds disagree:** "Launch needs quality 30" against "launch once quality reaches 25". Readiness says both "10 of 25" and "10 of the 30 needed".
- **Until needed ran from Jul 2018 to Jun 2023 without stopping for anything that mattered:**
  - The Engineering team emptied, and Nova Mobile lost its unit.
  - Nova Fibre's quality fell to 0.
  - Towers and fibre sat live with 0 subscribers.
  - Payback reached −$554.7M in North America and −$600.4M in East Asia.
  - Nothing in Needs you or What next.
- **Text and number faults:**
  - Fibre priced at $1,254.89 a home × 500k came to $530.2M, and the order had no confirmation.
  - Coverage shows "mid 2 MHz" while I hold 60 MHz.
  - "3G: commercial since Oct 20014G: …" (no separators).
  - The ban shows a raw id: "rest_of_east_asia".
  - Consumer segments are counted as "businesses", and markets grow "about 0% a year".

### 9. Bank: works well

![](7/09-bank-rate-rise.png)

**What I did:** pt-bank (Fin, 2019).
- Applied for a US charter (granted Jul 2020).
- Set deposit beta 0.30, loans 70%, securities 20%, duration 3.
- Launched Europe and set a 50% rolling hedge.
- Moved $300M of capital, and played through 2022–23.

**Good:**
- The rate rise reads like a bank: policy rate 0.08% → 5.08%, NIM 0.2% → 4.2%, unrealised losses ($141M, then $228M), and stress tests passed each June.
- The deposit beta line shows what you pay against the market.
- The hedge table shows each forward against spot.

**Wrong:**
- **Partner bank contradiction:** "Use a partner bank while one is decided" returns HTTP 400 after applying.
- **Fin Bank sold nothing for 19 months** with $500k a month of marketing, and the product page gave no reason.
- **The capital breach went unflagged:** CET1 2.8% (under the 4.5% minimum) froze dividends with no inbox item.
- **Currency is hard to reach:** the tab is hidden until foreign revenue exists, and search can't find it.
- **The forwards table** lists hundreds of tiny forwards ($1.2k, $3k) oldest first.
- **Bank money is shown to the cent:** "$21,411,175,059.94".

### 10. Media: needs a fix

![](7/10-media-ad-tier.png)

**What I did:** pt-media (Reel, 2016).
- Signed a creative lead and green-lit an $8M series.
- Overruled the lead once.
- Made and launched a $9 streaming service.
- Played to Nov 2022, turned the ad tier on, and played to mid-2023.

**Good:** the ad tier is clear. Subscription revenue fell $153k → $130k, ads added $50–58k a month, and subscribers grew from 17.0k to 19.9k.

**Wrong:**
- **Overrule is opaque:** a single click with no dialog. Nothing says what was overruled, and morale fell 76 → 59.
- **The series and the service look unconnected:**
  - The green-light form never asks which service the title is for.
  - The series' release didn't move subscribers.
  - "Content last month $0" and "engagement 0.00" for six years.
- **Raw numbers:**
  - Title quality shows as "1.23".
  - Lead reputation shows as "0.00".
- **The lead left silently:** the deal ended in 2021 with no renewal prompt.
- **Story events blocked Continue** (Continue said "Answer 1 event first", the inbox said 2).
- **Ad tier date:** "Ad tiers from Nov 2022" against the card's 2023.

### 11. Talks: needs a fix

![](7/11-talks-board-meeting.png)

**What I did:**
- A press conference on the glucose monitor's class I recall.
- A lithium offtake negotiation with Albemarle: they opened at 106%, I went 88% → 92% → 95%, and we agreed at 12,065 $/t.
- Skipped a copper offtake.
- A board meeting.
- An earnings call (in the listed 1998 company).

**Good:**
- The negotiation's debrief (rounds, my moves, their replies, their revealed limit) is the clearest feedback in the game.
- The board meeting's agenda and its "what the meeting did" table are good.

**Wrong:**
- **Own words were not possible:** template mode only offers the buttons.
- **The agreed price was not applied:** the offtake row then reads "pays 12,700" (the quote) rather than my 12,065, with volume "10 a year" and no unit.
- **Skip beats negotiating:** it closes at today's quote (100%), better than their 106% opening, in zero rounds.
- **The supplier talks are hard to find:** only Markets › Commodities › Sign an offtake › Open negotiation. Search finds none of it.
- **The press conference:**
  - The reporter answers an apology for a class I recall with "That's good to hear".
  - "Make the promise" had nothing to promise.
  - The question is printed twice.
  - It ends in a brand lift (realism: Reece).
- **The board meeting:**
  - "investor director at first_round" (raw id).
  - "Revenue last quarter was $0" on a company projecting $46M a month.
  - "Commit to the figure" recorded no commitment.
  - The "director's concern" was generic, not the recall.
- **The earnings call:**
  - The agenda lists "Growth" twice.
  - "Explain with a fact" answered both questions with the same fact, a miss, and the analysts were "pleased".
  - It calls the consensus "guided" though I gave no guidance.
  - It expects 200% growth from a public company.

### 12. Editor: needs a fix

![](7/12-editor-custom-game.png)

**What I did:**
- Main menu › Scenario editor › The EV maker: doubled cash to $800M and saved as `ev-double`.
- Exported, renamed a copy and imported it ("Custom: The EV maker, imported").
- Started a game from `ev-double` (Claude Volts, $800,000,000 in Jan 2016) and played 3 months.

**Good:** the editor's range hints. The export is readable YAML, and import is one click.

**Wrong:**
- **Estimate the difficulty stalled:** it showed "Playing seeds 1, 2, 3… 0 done" for over two minutes and never finished. Meanwhile "Start the game" was disabled with no reason; only a page reload cleared it.
- **Starting took about 6 minutes** with only a spinner on the button (the 2010–2015 world is simulated first). It needs progress and a warning.
- **Preview the start** showed nothing I could see.
- **Raw ids and odd formats:** roles "hardware_engineer", category "vehicles", and "Range 1,995 to 2,030".
- **The save controls confuse:** the top File name field is read-only, and a second unlabeled one sits under "Save and share".
- Not tried: the 2069 sandbox.

### 13. The long run: needs a fix

![](7/13-long-run-2031.png)

**What I did:**
- pt-bank from Jun 2023 to Mar 2031 with Holiday (Critical only, 24 months at a time).
- The other long runs were telecom (5 years), media (7 years) and the 1998 scenario (3 years).

**Good:**
- Holiday is easy to find (Menu, H) and says why it stopped.
- 24 months took 36–44 s.

**Wrong:**
- **The emergency recruiter costs $761,567,903:** critical "Austin Miller is leaving" (option C, one hire). The same event came back 10 months later at $742M.
- **A MAJOR outage event blocked Continue** after the holiday, though the inbox says "Minor and major ones take their first choice at Continue".
- **The company withered while I was away:** headcount 16 → 4 with nothing hiring, and both products unstaffed. Hosting cost $9.8M a month against $7.0M of revenue, yet Overview showed "Monthly burn $0".
- **The bank shrank unexplained:** deposits fell $21.4B → $11.2B.
- **The score was static:** 468 against 466 a year earlier.
- **The 2031 world:**
  - "Facebook started a brand push on OpenAI", "Zynga Fintech", "Evernote Fintech".
  - Almost every incumbent is in AI models.
  - IBM has ~120 staff and SAP ~4.

## The five biggest new-player problems

1. **The game lets important things pass silently.**
   - Term sheets lapsed twice and a bridge lapsed into bankruptcy; none reached Needs you or What next.
   - Capital fell under the regulatory minimum unflagged.
   - Until needed and Holiday ran years past an idle billion-dollar network and unstaffed products.
   - New players don't know to look; the game must tell them.
2. **Gates are found too late.**
   - A social network built for 8 months in 2000 before the era block.
   - Telecom's home-launch rule as a tooltip on a disabled button.
   - Launch quality 25 or 30 depending on the line.
   - IPO history needs that the message doesn't name.
   - The new-product dialog should say what blocks a launch before you spend a year on it.
3. **The tutorial's advice contradicts the rules.**
   - Asking-salary offers get declined.
   - The reference price "beside" the input isn't there.
   - "Finance" is Capital.
   - The coach is only on Overview.
   - Chapter 3 is locked.
4. **Controls sit far from where you act.**
   - Offer and price forms open below the fold.
   - Currency is hidden.
   - Supplier talks live only in Markets › Commodities.
   - Search finds neither products nor concepts.
5. **Conversations and actions don't say what they did.**
   - "That's good to hear" to everything, with the speakers swapped.
   - Overrule, mentoring and chemistry have no visible effect.
   - A negotiated price is not applied.
   - A board "commitment" isn't recorded.

## The five best moments

1. **Taking a 1998 company public.** Goldman, the S-1 questions, how much to sell, dual-class shares, pricing night at $89.83, a −26% first day, then watching the stock slide through 2000.
2. **Running a bank through the 2022 rate rise.** NIM climbing month by month, the securities book going underwater, stress tests passing each June.
3. **Rivals turning on me with reasons.** PayPal "is coming for Consumer", then a price war "answering Rook", and the Details panel listing why.
4. **The spectrum auctions.** Losing the UK by $3M a block, the inbox naming the next auction, and then winning Korea.
5. **The offtake negotiation debrief.** Every round, my moves, their replies and their revealed limit afterwards: the feedback every other talk should have. (Runner-up: the ad tier's clean before-and-after.)

## Slow

**Months:** about 0.6–1.0 s in 2010-start games. Over the 1 s line in big-world saves:

| Save | Seconds per month |
| --- | --- |
| pt-rivals (2026) | 0.9–1.5 |
| pt-bank (2019) | 1.07–1.30 |
| pt-bank (2031) | 1.23–1.52 |
| pt-telecom (2018) | about 1.2 |
| *Cash out* (first months) | about 1.2 |
| Holiday | 1.5–1.8 |

**Screens:** none I timed was over 2 s (Accounts was the slowest at 0.84 s). The exceptions are the editor:
- Start the game took about 6 minutes with only a spinner.
- Estimate the difficulty never finished (over 2 minutes).

## Broke

- **The 1995 garage went bankrupt** after a bridge offer never reached Needs you (Aug 1998).
- **The editor's Start the game** stayed disabled while a stalled difficulty estimate ran.
- **The partner bank** returned HTTP 400 although the screen offers it.
- **"Poach from Salesforce" hired the rival's CEO** as an engineer.
- **The emergency recruiter** cost $761M.

## Bugs, with steps to reproduce

| # | Bug | Steps |
| --- | --- | --- |
| 1 | An offer lapses without appearing in Needs you or What next. | 1995 garage: raise until a bridge is offered, then press Continue twice without opening the inbox. It "lapsed without an answer", then bankruptcy. Also seed term sheets (2000 start, Apr 2001). |
| 2 | Until needed and Holiday don't stop for an unstaffed product or an idle network. | pt-telecom: build towers and fibre and make two lines, then press Until needed from Jul 2018. It reached Jun 2023 with the Engineering team at 0, quality at 0 and −$1.15B of payback. |
| 3 | The negotiated offtake price is not applied. | pt-talks › Markets › Commodities › Sign an offtake (lithium, Albemarle) › Open negotiation. Agree at 95%; the contract row says "pays 12,700" (100%). |
| 4 | Emergency recruiter cost scales with company cash. | pt-bank on Holiday to 2024: critical "Austin Miller is leaving", option C "costs $761,567,903". |
| 5 | Rival poach offers are below the target's current pay. | pt-rivals, play Aug–Nov 2026: "Stackwise has offered Taylor Gonzalez $105,120 (they earn $150,000)". Same in 2001 (Salesforce, $78,840 against $101,750). |
| 6 | "Poach from" a rival can hire its CEO as an engineer. | pt-talks › Competitors › Salesforce › Poach from Salesforce; next month interview Trevor Edwards and offer. |
| 7 | One-to-one speaker attribution is inverted, and every reply is "That's good to hear". | pt-people › Grace › One-to-one › Listen. |
| 8 | A broken promise's amount and date differ from the promise made. | pt-people › Nathan: Offer a raise + Make the promise ($132,000 within 6 months). Aug 2010 inbox: "raise to $138,600 by Jul 2010", broken. |
| 9 | Promote opens a raise pre-filled with a pay cut. | pt-people, Oct 2010: promote Grace ($120k) and the dialog shows $100,740 "Down 10.05%, morale −10". |
| 10 | The start button reads "Start in January 2010" for any start year or scenario. | New game › Start year January 2000; or Scenarios › Cash out before the crash. |
| 11 | Every product category can be made in any year with no era warning. | New game 2000 › Products › New product › Social networks; build to launch bars, then "Still needs: the Social networks era (Feb 2004)". |
| 12 | Anachronistic rivals and investors in early starts. | New game 2000 › Competitors (Facebook, GitHub, Tesla, Azure; Microsoft ~8 staff); 2001 seed answers from First Round and Founders Fund. |
| 13 | "Press Continue to play January 2010" on any save past its first month. | Open pt-telecom, pt-talks or tutorial chapter 3 › Overview. |
| 14 | Capital ratio under the minimum is not flagged. | pt-bank: charter, deposit beta 0.3, loans 70%, play to Sep 2021: CET1 2.8%, "dividends frozen", no inbox or What next item. |
| 15 | Partner bank refused after applying for a charter, though offered. | pt-bank › Financial services › Apply for a charter, then Use a partner bank: HTTP 400 "the company already has a bank or a partner there". |
| 16 | The Currency tab is missing from Accounts until foreign revenue exists, and search can't find it. | pt-bank, Jan 2019 › Accounts (tabs: Statements, Divisions); Ctrl K "Currency". `/finance/currency` works. |
| 17 | Estimate the difficulty never finishes, and Start the game is disabled meanwhile with no reason. | Scenario editor › The EV maker › Save as › Estimate the difficulty, then fill Company name: Start stays disabled. |
| 18 | Starting a custom game takes about 6 minutes with only a spinner. | Scenario editor › Custom: The EV maker, double cash › Start the game. |
| 19 | Launch quality threshold disagrees (25 against 30). | pt-telecom › New product › Mobile: "Launch needs quality 30", "once quality reaches 25"; readiness shows both. |
| 20 | After listing, Series A and SAFE stay on offer, and the dividend share count differs from shares after listing. | *Cash out* › list via IPO › Capital › Fundraising and Stock. |
| 21 | With no guidance set, every quarter is a "Miss", and the price can rise after a miss. | *Cash out*, listed May 1999, Until needed to 2001 › Stock › Guidance and results. |
| 22 | Roadshow summary shows placeholders. | *Cash out* › Hire banks › next month › Fundraising: "… ambition, sell …, …". |
| 23 | Overrule has no confirmation or explanation. | pt-media › Studio › green-light a series › Overrule. |
| 24 | Released titles show raw floats ("1.23"), and engagement stays 0.00. | pt-media after a title releases › Studio and Streaming. |
| 25 | A MAJOR event blocks Continue though the inbox says majors take their first choice. | pt-bank after Holiday (Nov 2026 outage); pt-media "is running hot" story. |
| 26 | Coverage shows 2 MHz while 60 MHz is held. | pt-telecom after winning Korea › Telecom › Subscribers and coverage. |
| 27 | Text faults. | |
|  | - "Hold aone-to-onewith Nathan" | pt-people › Nathan. |
|  | - "3G: … Oct 20014G" | Telecom › Generations. |
|  | - "Rival · Rival" | Ctrl K "Salesforce". |
|  | - "investor director at first_round" | Board meeting. |
|  | - "rest_of_east_asia" | Telecom › Bans. |
|  | - "between X to Y" | Negotiation debrief. |
|  | - "About 1 more builder reach full speed" | A product page. |
|  | - Consumers counted as "businesses" | New product dialog. |

## v8: ranked

1. **Polish, with the game telling you what matters.** Most of what hurt was the game staying quiet or contradicting itself, not missing systems:
   - a bankruptcy from a bridge that never reached Needs you;
   - five years of idle network on Until needed;
   - a capital breach with no warning;
   - thresholds that disagree;
   - coach advice that misleads.

   One pass on What next, Needs you, stop rules and launch-gate wording would have changed three of my verdicts.
2. **(From play) A world that stays believable over time.** Every era card met the same fault:
   - Facebook and Tesla in 2000, and a dot-com bust that never bit;
   - SAP with 2 staff in 2026, and Facebook pushing OpenAI in 2031;
   - a senior engineer's market rate unchanged from 2010 to 2019.

   The start-year and long-run promises depend on this more than on new content.
3. **More Football Manager depth (staff talks, training, scouting, the board).** People is where it felt thinnest:
   - one-to-ones are canned;
   - mentoring and chemistry show no effect;
   - poach offers never land;
   - the board asks generic questions.

   Make the existing people systems visible and responsive before adding universities or a training ground.
4. **More of the world (countries with their own rules).** The country rules already there worked and read clearly: UK and Korean auctions, a Fed/OCC charter with an 18-month wait, Taiwan's Huawei ban, currency by region. That is good evidence the approach works, but nothing I played was held back by too few countries, so it ranks last.

## Follow-ups

- Practice saves open with "[mock]" effects and $20B of cash, which flatten tension in rivals, telecom, bank and media. A realistic cash level per card would make the playtests closer to real play.
- Run the talk cards once with an API key, so "own words" can be judged.
