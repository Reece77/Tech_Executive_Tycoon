# Claude's playtest 8 (M74, 2026-12-26, on `main` at v7.2.0)

The 13 cards of playtest 7 and four new talent cards, played through the browser (Playwright, 1440×900) in template mode, so talks run on the move buttons. No API set-ups, no database edits, no hidden values read. No game code changed.

About 50 years of game time: a 2010 Standard campaign played from January 2010 to April 2025, the 1995, 1998 and 2000 starts, two tutorial chapters, a custom scenario, and the practice saves for between one year and several.

**Read the verdicts with these limits in mind:**

- **Practice cash was cut to realistic levels** when the saves were built: telecom $1.5B, bank $500M, media $80M, rivals $40M, talks $30M, talent $25M. Several of these were $20B in playtest 7.
- **My browser script answered most routine events with their first choice.** Some of the slow declines below are therefore a lazy player's, not a careful one's.
- **I read code in three places only:** to find routes, to explain the telecom coverage result (card 8), and to check whether What next covers departed delegates (card 13).
- **Not played:** tutorial chapters 2, 4 and 5; fibre beyond placing one order.

Medical and pharma: I met no clinical content this time, so there is nothing for Reece to judge.

## The short version

- **20 of playtest 7's 27 bugs are fixed. The other 7 are changed:** better, with something left. None is untouched.
- **Four of 13 cards improved to "works well"** (poach, start1995, talks and editor), and start2000 is no longer broken. **The bank got worse,** because realistic cash exposed it.
- **The talent pipeline works** and is the best addition since the IPO.
- **The biggest problem is still silence.** In the long campaign all five delegates resigned, automation stopped, the company fell from 41 staff to 18, and nothing told me.
- **One question for Reece:** a good scout's report ends as a single number at 100% confidence ("potential 146"). See card 14.

## Verdicts

| Card | M69 | Now | Note |
| --- | --- | --- | --- |
| tutorial | needs a fix | **needs a fix** | The coach is on every screen I opened and chapters can be played alone. Chapter 3 won in 18 months. Chapter 1 lost at its deadline with the product one feature point short, and Until needed never warned me. |
| nav | works well | **works well** | Ctrl K now finds products and concepts (currency, hedge, supplier, scout). |
| rivals | works well | **works well** | Zoho started a price war "answering Rook". Poach offers now beat current pay, but they arrive every month for the same people. |
| people | needs a fix | **needs a fix** | Promises keep their amount and date, and Promote no longer cuts pay. One-to-ones are still thin, and Nathan's page contradicts itself. |
| poach | needs a fix | **works well** | The counter talk opens with the rival's offer and a range for the person's limit. |
| start2000 | broken | **needs a fix** | The world is mostly right and the bust bites. Humanoid robots and AI models can still be started in 2000. |
| start1995 | needs a fix | **works well** | *Cash out* is still the best sequence in the game. The garage went bankrupt again, this time with fair warning. |
| telecom | needs a fix | **needs a fix** | The idle-network stop works. At realistic cash, mobile is a trap: $553M of towers won 70 customers, and the screen says my appeal beats China Telecom's. |
| bank | works well | **needs a fix** | The capital warning works. At realistic cash the parent went bankrupt while its bank was profitable and full of deposits. |
| media | needs a fix | **needs a fix** | Overrule now explains itself and the ad tier is clear. My own series still did nothing visible for my own service. |
| talks | needs a fix | **works well** | Agreed prices are applied, and an earnings-call commitment is recorded, tracked and judged. |
| editor | needs a fix | **works well** | The estimate finishes, and Start shows progress and took 34 to 68 s. One of three starts never opened its game. |
| long | needs a fix | **needs a fix** | Holiday is quick and explains its stops. The company still withers unseen. |
| **talent (new)** | n/a | **works well** | Ranges narrow, a weak scout misleads, interns join, training pays, and a rival took a prospect. |

Screenshots are in `docs/playtests/8/`, one per card.

## Card notes

### 1. Tutorial: needs a fix

![](8/01-tutorial-lost.png)

**What I did:** started chapter 3 directly and won it in June 2014. Then played chapter 1: one of three offers accepted, a B2B SaaS built with one engineer, lost in December 2011.

**Good:**
- "Tutorial · next step" sits on Inbox, Recruitment, Products and Overview, with a Go there link.
- The hiring advice now says that interests matter as well as pay.
- Chapter 3's advice (a fifth of revenue on marketing) worked.

**Wrong:**
- **Until needed ran to the chapter's deadline.** The product sat at quality 40 of 25 and features 29 of 30. No stop said the goal was in danger.
- **"Likely to accept" was declined** at full asking pay, with no reason given.
- **A message contradicts itself:** "team is too small to maintain it (output about 2.2 of 1.5 needed)".
- The game still opens on an empty Inbox.

### 2. Navigation: works well

![](8/02-nav-search.png)

**What I did:** used G groups and Ctrl K throughout.

**Good:** searches for currency, hedge, supplier, negotiation, offtake, scout, Sales Cloud and Verizon Wireless all found something useful.

**Wrong:**
- "Capital ratio" finds only guides.
- New game still says "Unlocks in v3." on Mineral-First Prospector.

### 3. Rivals: works well

![](8/03-rivals-approaches.png)

**What I did:** pt-rivals from January 2026 to April 2027, with $40M.

**Good:**
- Zoho's page gives the reason for its stance: "Zoho started a price war on Zoho CRM in SMB, answering Rook (Apr 2026)".
- An approach shows the offer against current pay, and a read ("might go", "likely to stay").

**Wrong:**
- **Approaches never let up.** Zoho, then Oracle, then Salesforce tried Taylor Gonzalez in consecutive months. Each one stops Until needed twice.
- **Undercut is still implausible:** $423.7M ARR with 14 staff.
- Intelligence is still a long list of "Not enough to go on".

### 4. People: needs a fix

![](8/04-people-nathan.png)

**What I did:** pt-people from 2010 to October 2012. Held one-to-ones, promised Nathan a raise and broke it, looked at Promote and at chemistry.

**Good:**
- The broken promise kept its terms: $138,600 by February 2011, made and judged alike. Morale fell by 12.
- "Why Nathan's morale is moving" is clear.

**Wrong:**
- **Nathan's page still says "No promises made to Nathan"** while the Career panel shows the broken one.
- **"Promise a promotion" does nothing:** the talk answers "no effect; noted".
- **One-to-ones open the same way every time,** and one person said "their manager is what's weighing on me" about themself.
- **A contract ran out unnoticed.** Grace's contract ended in February 2012. It has cost Grace 10.6 morale, but in October neither What next nor the inbox had mentioned it; only Grace's own page says "Up for renewal".
- **Chemistry stayed "neutral 0%"** all through.

### 5. Poaching: works well

![](8/05-poach-counter.png)

**What I did:** pt-talks. Countered Salesforce's approach to Eric Brown and used "Poach from Salesforce".

**Good:**
- The talk opens with Salesforce's offer ($200,000 to $220,000) and shows Eric's limit as a range.
- Poaching brought ordinary staff, not the CEO.

**Wrong:** Skip is the only way to leave a talk, and the progress is lost.

### 6. Start in 2000: needs a fix

![](8/06-start2000-humanoid.png)

**What I did:** Dotwave, from January 2000 to bankruptcy in April 2002.

**Good:**
- Social networks, streaming, devices and EVs are blocked, with the date they open.
- The seed round drew no term sheets on $67k ARR. The bust is real now.

**Wrong:**
- **Humanoid robots, AI models, industrial robots and satellite broadband can be created in 2000 and in 1995.** The humanoid dialog shows a market of "$0 a year" and still offers Create.
- **Some companies are still far too small in 2000:** IBM ~26 staff, SAP ~8, VW and Toyota ~2.
- After the bankruptcy, Until needed and Continue stay in the top bar.

### 7. Start in 1995, and *Cash out before the crash*: works well

![](8/07-1999-ipo.png)

**What I did:**
- **Garage (1995):** SAFE, bridge, product, $1M seed; bankrupt in March 1999 after 51 months.
- ***Cash out*, first try:** missed March 2000 because the board would not approve an IPO below 50 confidence.
- ***Cash out*, second try:** listed in October 1999 at $86.73 ($1B). The price was $26.91 by May 2002, with $293M in cash.

**Good:**
- Banks, S-1, roadshow, pricing and listing day still make the best sequence in the game, and the placeholders are gone.
- Series and SAFE rounds are refused after listing, with the reason.
- The garage's end was fair: runway, payroll and bridge all reached What next.

**Wrong:**
- **A launch-ready product sat for seven months.** Dialtone Guard met every launch bar except a price, while Until needed played on to a payroll crisis (new bug 2).
- **1995 and 1996 news has IBM's "Watson"** entering markets.
- **With no guidance set, results are still a miss** in the chart and in "last earnings weighs on: miss".

### 8. Telecom: needs a fix

![](8/08-telecom-appeal.png)

**What I did:** pt-telecom from 2018 to December 2021, with $1.5B. Won spectrum in Korea's auction, built 3,500 sites, ran marketing at $1.5M a month.

**Good:**
- Until needed stops for an idle network and for an unstaffed line.
- Coverage shows the 60 MHz I hold.

**Wrong:**
- **Mobile can't work at this scale, and nothing says so.** 3,500 sites cost $553M and cover 3% of East Asia. After more than two years I had 70 customers and a payback of −$653M.
- **The Markets table misleads.** It shows my appeal at 82.3, above China Telecom Mobile's 80.0. In the code, coverage multiplies appeal when customers choose; the table leaves it out.
- Explain says only "Not earning yet".

By my estimate a full regional grid needs over 100,000 sites and about $18B. Playtest 7's $20B hid this.

### 9. Bank: needs a fix

![](8/09-bank-bankrupt.png)

**What I did:** pt-bank from 2019 to bankruptcy in May 2022, with $500M. Partner bank, then a charter in July 2020.

**Good:**
- What next: "Your bank in North America is under its capital minimum (3.0% against 4.5%): add capital or cut lending".
- Runway warnings were clear, and the game-over page lists the last six months.

**Wrong:**
- **The bank can't help its parent.** It made about $20M a month while the parent paid $27M a month in hosting and went under with $98.6M ARR. Only capital above the requirement can come back, and there was none.
- **Deposits grew from $1.3B to $22.3B with nothing done to attract them,** each step needing more capital.
- **Venture rounds don't fit.** Offers topped out at $30M for a 12-year-old bank holding $22B.
- **It is labelled "Stage 4 · Public company"** though it never listed, and the board refused an IPO.

### 10. Media: needs a fix

![](8/10-media-ad-tier.png)

**What I did:** pt-media to July 2025, with $80M. Series, licensing, a creative lead and the ad tier.

**Good:**
- **The ad tier is the clearest lever in the game:** 32,579 to 36,643 subscribers, subscription revenue $260.6k to $240.4k, and $107.6k a month in ads.
- Overrule now asks first and shows its cost.
- Titles read "1.22× a typical title".

**Wrong:**
- **My own series had no visible effect on my own service.** Third Rail (February 2022) gave engagement of 0.01, then 0.00, with subscribers flat.
- **$3M a year of licensed content changed nothing I could see,** and the text still said "No title of yours".
- **"On your own service" is unticked by default** even when you own one.

### 11. Talks: works well

![](8/11-talks-earnings-call.png)

**What I did:** an offtake negotiation, board meetings, press moments and an earnings call.

**Good:**
- The offtake pays what I agreed: 98%, $12,446 a tonne.
- I promised an operating margin of at least 74.7% on the earnings call. It was recorded, Until needed stopped when it came due, and it was marked kept.

**Wrong:**
- "Commit to the figure" in a **board** meeting recorded nothing.
- Offtake volume has no unit ("10 a year").

### 12. Editor: works well

![](8/12-editor-estimate.png)

**What I did:** The EV maker with $800M, saved, exported, imported, estimated and started three times.

**Good:**
- Export and import round-trip.
- The estimate finished: "easy · 3 of 3 won · scores 508, 524, 511".
- Start stays enabled while an estimate runs, and shows "Building the world to the start: Jun 2010 (5 of 72 months)".
- Two starts opened their games in 68 s and 34 s.

**Wrong:**
- **One of three starts never opened.** It reached "72 of 72 months" at 59 s and was still there at 101 s, and no such save was listed afterwards. I could not repeat it.
- Three saved scenarios all read "Custom: The EV maker" in the list.

### 13. The long run: needs a fix

![](8/13-long-run-automation.png)

**What I did:** Fernbank, Ex-Big-Tech Founders, Standard, January 2010 to April 2025. I played actively to 2015, handed eight areas to five managers, then used Holiday and Until needed.

**Where it ended:** $152M ARR, $539M in cash, 18 staff.

**Good:**
- Growth was believable up to 2015: launch in November 2010, a payroll scare in 2011, then a Series A and a Series B with four and seven term sheets to compare.
- "Can't automate yet: hire a senior …" tells you exactly what is missing.
- 24 months of Holiday took about 33 s.

**Wrong:**
- **Automation died in silence.** Megan Lewis (after I let a rival's offer lapse), Laura Williams and Trevor Mitchell resigned in 2018, Trevor Sanchez in 2020 and Derek Clark in 2021. No area went to anyone else, and What next never mentioned it. "Your month" on Overview still showed June 2021 in April 2025.
- **The company then withered:** 41 staff in October 2017, 36 in June 2021, 18 in April 2025.
- **A finished product waited out a holiday.** Fernbank Forge lacked only two prices. Product launches **and** Pricing were both delegated, and nobody set a price or told me.
- **The board blocked an IPO** at 46 confidence, with ARR growing every year and half a billion in cash. I was never told what the board wanted.
- **Money stopped mattering.** From 2015 nothing threatened the company, even with nobody running it.

#### Every stop, and whether it should have

| Period | How I played | Stops | Should it have stopped? |
| --- | --- | --- | --- |
| 2010 to Aug 2015 | Until needed | About 30 | **About a quarter.** Low cash and payroll (Sep 2011) and the term sheets: yes. The rest were filler events and repeat poach offers. |
| Oct 2015 to Oct 2017 | Holiday, Critical only | 0 | **It should have,** for a product ready to launch. |
| Oct 2017 to Mar 2018 | Until needed | 5 | **Two:** the launch press moment, and the offer to Megan Lewis, who ran an area. No: Tyler Edwards leaving, and "Two camps" twice. |
| Apr to Jun 2018 | Holiday, Major and critical | 2 | **Not judged:** each stopped within a month and my script did not record why. |
| Jun 2018 to Nov 2020 | Holiday, Critical only | 4 | **No.** All four were "X is leaving", for an ordinary member of staff. |
| Nov 2020 to Nov 2022 | Holiday, Critical only | 0 | **It should have,** when the last delegate left and automation ended. |
| Nov 2022 to Sep 2023 | Until needed | 7 | **No.** A swipe, a resignation, a salary survey, an advisor, a snap in a meeting, "Two camps", a doctor and a real conversation. |
| Sep 2023 to Apr 2025 | Holiday, Critical only | 2 | **No.** Two more "X is leaving". |

The stop rules are nearly inverted: they stop for one resignation in 36 and stay quiet when nobody runs the company.

### 14. The talent pipeline: works well

![](8/14-talent-two-scouts.png)

**What I did:** pt-talent from 2012 to April 2015, with $25M. One good scout, then three weak ones on the same prospects; interns; training; an approach.

| Question | Answer |
| --- | --- |
| Do a scout's ranges narrow? | **Yes.** Rebecca Thompson on Kayla Thomas: potential 83–200, then 130–173 after 3 months (69%), then 146 by 19 months (100%). |
| Does a weak scout mislead? | **Yes, visibly.** On Brittany Hernandez, Rebecca says 136, "Worth an approach". Lucia Martinez says 147–184, "A future star", and rates nearly every skill 2 to 4 points higher. |
| Does an intern become a graduate hire? | **Yes.** Three were offered places. Joshua Sanchez joined in September 2013 as a junior on $59,300, marked as our own graduate. |
| Does training raise skills? | **Yes.** Marcus Perez, two months and $6k: Software 6–10 to 8–11, Infrastructure 15–18 to 16–19, Security 14–17 to 16–19. |
| Do rivals contest a prospect? | **Yes.** "Tyler Stewart has signed with ABB Robotics", five months after I put a scout on Tyler, who was rated a future star. |
| Does an approach work? | **Yes.** Kayla heard us out, came up as a candidate and joined on $81,000. |

**Does it feel like Football Manager?** Scouting does: two scouts disagreeing about one person, and losing Tyler while I dithered, are the real thing. The academy is halfway there. Interns arrive and join, but nothing follows them afterwards: no progress report, no first-team moment.

**Wrong:**
- **Question for Reece: should a report ever become exact?** At 100% every range closes to one number. ADR-0007 and M70 promise ranges only. I did not read the true values, so I can't say whether 146 is the truth or the scout's biased view of it.
- **What the scout learned is lost on hiring.** Kayla's staff page went back to wide ranges (Product 8–16).
- **A scout sent to a region watches nobody.** Three scouts sat at "0 of 6" and sent no reports until I assigned prospects by hand.
- **The pool list ignores the reports.** It still shows "83–200" beside a report of 146.
- **Approach gives no feedback** when pressed; the answer comes next month.
- Until needed ran past the end of the internship, when places have to be offered.

## The five biggest new-player problems

1. **The game stops for noise and stays quiet for trouble.** See the stop table.
2. **A finished product waits for a price and nothing says so.** It hit me in 1995, in 2000 and in 2017. A typed price is also not saved until you press "Set $35 · 1 energy" further down.
3. **Delegation has no safety net.** When the owner leaves, the area just stops.
4. **Capital-heavy businesses don't say what they need.** Telecom and banking both let you spend everything before you learn the scale required.
5. **The board is a number, not a person.** It blocks an IPO at 46 without saying what would change its mind.

## The five best moments

1. **Listing in October 1999 at $86.73,** five months before the crash.
2. **Two scouts disagreeing about Brittany Hernandez,** then losing Tyler Stewart to ABB Robotics.
3. **The earnings call:** promising a margin, being reminded, and keeping it.
4. **Seven term sheets for a Series B** in one comparison table.
5. **Countering Salesforce** with the rival's offer on the table and a range for the limit.

## Slow

**Months:**

| Save | Seconds per month |
| --- | --- |
| Small saves (1995, tutorial, people) | 0.45–0.7 |
| Fernbank, 2017 to 2023 | 0.65–0.8 |
| Media (2024 and 2025) | about 0.55 |
| Telecom (2021) | 0.55–1.65 |
| Bank (2020 to 2022) | 1.0–1.7 |
| Holiday (Fernbank, 24 months) | about 1.4 |

**Screens:** none I timed was over 2 s, except starts. *Cash out* took 13.5 s to start, and a custom 2016 start took 34 to 68 s.

## Broke

- One of three editor starts never opened its game.
- The mentor picker offers a mentor for a senior, then the server refuses with HTTP 400.
- No server errors were logged.

## Playtest 7's bugs, re-checked

| # | Bug | Now | Evidence, and steps if something is left |
| --- | --- | --- | --- |
| 1 | An offer lapses unseen | **Fixed** | Bridges, term sheets, poach offers and pay requests reach What next, and Continue asks before one lapses. |
| 2 | Until needed passes an idle network or unstaffed product | **Fixed** | "Nobody is working on Reel Stream: give it a team or its quality falls." |
| 3 | Agreed offtake price not applied | **Fixed** | 98% agreed, 12,446 $/t paid. |
| 4 | Emergency recruiter scales with cash | **Changed** | The recruiter now costs $30k to $105k. Other events still scale: a coach at $12.4M to $15.7M (telecom), paid leave at $13.7M, crediting customers at $17.9M. Steps: pt-telecom, play until "Two camps", option B. |
| 5 | Poach offers below current pay | **Fixed** | $160,000 to $180,000 against $150,000. |
| 6 | "Poach from" hires a CEO | **Fixed** | Only ordinary staff came. |
| 7 | One-to-ones inverted and canned | **Changed** | Speakers are right. The opener never varies, and replies to Listen don't fit. Steps: pt-people › Grace › One-to-one › Listen, two months running. |
| 8 | Broken promise changes its terms | **Fixed** | Same amount and date. The "No promises made" box is new bug 5. |
| 9 | Promote suggests a pay cut | **Fixed** | It suggests a raise. |
| 10 | Start button says January 2010 | **Fixed** | "Start in January 1998". |
| 11 | Any category in any year | **Changed** | Most are gated with a date. Steps: New game 2000 › Products › New product › Humanoid robots, AI models, Industrial robots or Satellite broadband: Create is enabled. |
| 12 | Anachronistic rivals and investors | **Changed** | Facebook, GitHub and Tesla are gone from 2000, and 1997 investors fit. Left: tiny IBM, SAP, VW and Toyota in 2000; IBM "Watson" in 1995 news. Steps: New game 2000 › Competitors › Staff. |
| 13 | "Press Continue to play January 2010" | **Fixed** | Shows the save's month. |
| 14 | Capital ratio not flagged | **Fixed** | In What next, with both numbers. |
| 15 | Partner bank refused though offered | **Fixed** | Not offered while a charter is pending. |
| 16 | Currency tab hidden | **Fixed** | Always in Accounts, and in search. |
| 17 | Estimate never finishes and blocks Start | **Fixed** | Finished; Start stays enabled. |
| 18 | Custom start takes 6 minutes behind a spinner | **Fixed** | 34 to 68 s with month-by-month progress. See new bug 11 for the one failure. |
| 19 | Launch thresholds disagree | **Fixed** | One number everywhere. |
| 20 | Private rounds after listing | **Fixed** | Refused with the reason; dividends state the share count. |
| 21 | Every quarter a miss without guidance | **Changed** | The label now says "No guidance given". The chart, the price driver and the call still say "miss". Steps: *Cash out* › list › set no guidance › Stock. |
| 22 | Roadshow placeholders | **Fixed** | "middle ambition, sell 15% of the company". |
| 23 | Overrule unexplained | **Fixed** | It asks first and shows the cost. |
| 24 | Raw floats, engagement 0.00 | **Changed** | Floats fixed. Engagement was 0.00 to 0.04 with my own series. Steps: pt-media › green-light a series on your own service › release › Streaming. |
| 25 | A major event blocks Continue | **Fixed** | The inbox header says which events must be answered. |
| 26 | Coverage shows 2 MHz | **Fixed** | "mid 60 MHz held". |
| 27 | Text faults | **Changed** | The listed ones are gone where I looked. New ones are in new bug 12. |

## New bugs, with steps to reproduce

| # | Bug | Steps |
| --- | --- | --- |
| 1 | When a delegate leaves, their areas lose their owner and nothing says so. | Hand areas to managers on Automation, then Holiday (24 months, Critical only) until one resigns. What next stays silent, and "Your month" freezes at the last delegated month. |
| 2 | A product ready except for a price is never announced, and never stops Until needed or Holiday, even with Launches and Pricing delegated. | Create a product, give it a team, set no price, press Until needed. |
| 3 | "X is leaving" is Critical for any member of staff, so it stops a Critical-only Holiday. | Any company of 20 or more, Holiday, Critical only. |
| 4 | Pay requests and poach offers repeat monthly for the same person, and each stops Until needed twice. | pt-rivals, Until needed from January 2027: Taylor Gonzalez. |
| 5 | A person's page says "No promises made" beside a broken promise. | pt-people › Nathan: promise a raise, let it break. |
| 6 | "Promise a promotion" has no effect. | pt-people › Nathan › One-to-one › Promise a promotion › Make the promise. |
| 7 | The Markets table's appeal leaves out telecom coverage. | pt-telecom with 3% coverage › Markets › Mobile › East Asia. |
| 8 | A company that never listed shows "Stage 4 · Public company". | pt-bank. |
| 9 | A solo founder's product reads "Nobody is working on it" in What next and "1 builder" on its page. | New game 1995, Garage, one product, no hires. |
| 10 | The mentor picker offers a pairing the server refuses (HTTP 400). | A senior's page › Mentor. |
| 11 | A custom start can reach 72 of 72 months and never open. Seen once in three. | Editor › Estimate the difficulty, then Start the game while it runs. |
| 12 | Text: "starts a advanced course"; "1 months"; "The scouts found 1 new names"; "Could the vendors wait?."; an unclosed quote in press items ("We built it to win.); "output about 2.2 of 1.5 needed" called too small; "growing about 0% a year"; cents on large sums ($6,830,562,609.78). | Training; What next; Inbox; Markets; Rankings news. |
| 13 | A search open for years becomes permanent What next noise ("open 154 months"). | Leave a job post open. |

## v8's next round: ranked

1. **Polish: make the game speak up.** Automation died and staff fell from 41 to 18 without a word, while six Critical-only stops were all for single resignations. Fix the stop rules, delegate succession and the launch-ready notice first; it is small work and it changes the most verdicts.
2. **More Football Manager depth,** in this order:
   1. **The board.** It refused an IPO at 46 confidence with $539M in cash and never said what it wanted. Give it stated expectations and a request you can answer.
   2. **Staff roles.** Five delegates left and nobody stepped up: deputies and succession would turn the worst failure of this playtest into a feature.
   3. **Contract clauses.** Poach offers came for Taylor Gonzalez three months running, and a release clause or loyalty bonus would give me an answer other than a raise.
   4. **Chemistry.** It read "neutral 0%" for two and a half years, so it needs to show an effect before it gets deeper.
3. **Anything else: make scale honest in capital-heavy industries.** At realistic cash, telecom won 70 customers for $553M and the bank's parent failed beside a profitable bank. Show the scale needed before the first dollar, and offer a smaller way in, such as a virtual operator or one city.
4. **More of the world.** The auctions and bank charters I met already work well, and nothing I played was held back by too few countries.

## Follow-ups

- Keep the realistic cash levels in the practice-save tools: they exposed the telecom and bank problems that $20B hid.
- Vary the filler events. "Two camps", "snaps in a meeting" and "a researcher found a hole" turned up in nearly every save.
- Decide whether event costs should scale with company cash at all (bug 4).
- Play tutorial chapters 2, 4 and 5, and fibre, in the next playtest.
- Run the talk cards once with an API key.
