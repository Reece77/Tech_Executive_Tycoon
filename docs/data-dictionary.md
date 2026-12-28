# Data dictionary

Column-level reference for a save file (`saves/<slug>.tst.sqlite`). Kept current with the Alembic migrations in `backend/migrations/versions/`; ORM models are in `backend/tst/db/models.py`.

- **Schema version:** 27 (migrations `0001_initial`, `0002_people`, `0003_hiring`, `0004_inbox`, `0005_org`, `0006_search_plan`, `0007_plan_focus`, `0008_products`, `0009_finance`, `0010_stage_board_history`, `0011_board_nominee`, `0012_inbox_archive`, `0013_rivals`, `0014_free_agents`, `0015_relationships`, `0016_events`, `0017_save_display_name`, `0018_person_rating_log`, `0019_coo_answer`, `0020_divisions`, `0021_former_staff`, `0022_capital_macro`, `0023_geo`, `0024_inbox_bookmark`, `0025_event_modifiers`, `0026_marketing_split`, `0027_exec_authority`). Alembic also records its revision in its own `alembic_version` table.
- **Conventions:** integer ids; money is integer US cents in `*_cents` columns (ADR-0003); every time-varying row carries a `turn` (0 = January 2010, ADR-0006). History tables are append-only and never updated or deleted (ADR-0004 §6), except that M30 thins `turn_snapshot` and summarises `turn_log` past their retention windows (*Old history summarised*; ADR-0004 §6 as amended 2026-11-14).
- **Connection pragmas:** `journal_mode=WAL`, `foreign_keys=ON`, `synchronous=NORMAL`.

## save_meta

One row describing the save. Current-state table (updated in place each turn).

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Always 1. |
| `name` | VARCHAR(64) | no | Save slug, also the file name stem. |
| `master_seed` | BIGINT | no | 63-bit master seed; every RNG stream derives from it (ADR-0002). Never changes. |
| `scenario_id` | VARCHAR(64) | no | Scenario the game started with (`scenarios.yaml` id). |
| `difficulty` | VARCHAR(16) | no | `easy`, `standard`, `hard`, or `ironman` (ADR-0011). |
| `created_turn` | INTEGER | no | Turn the save was created at (0). |
| `current_turn` | INTEGER | no | Next turn to be played. Incremented once per committed turn. |
| `data_hashes` | JSON | no | `{file name: SHA-256}` of the data files used to create the save (line endings normalized), so later data changes can be detected (ADR-0008). |
| `schema_version` | INTEGER | no | Current schema version; each schema migration sets it (8 after `0008_products`). |
| `next_person_id` | INTEGER | no | Next person id to assign. Ids are never reused, because people leave the live state (M1b sweep rule 2). |
| `next_search_id` | INTEGER | no | Next search id. |
| `next_offer_id` | INTEGER | no | Next offer id. |
| `next_employment_id` | INTEGER | no | Next employment id. |
| `next_unit_id` | INTEGER | no | Next org unit id (M2a). |
| `next_plan_id` | INTEGER | no | Next hiring plan id (M2a). |
| `next_product_id` | INTEGER | no | Next product id (M3a). The 12 incumbent products take 1..12 in a new game. |
| `game_state` | VARCHAR(16) | no | `active`, `bankrupt` or `founder_removed` (ADR-0018 §4). Once ended, turns and actions are refused (HTTP 409); reads still work (M4a). |
| `ended_turn` | INTEGER | yes | Turn the game ended; null while active (M4a). |
| `display_name` | VARCHAR(80) | yes | The save's name on the Saves screen; null shows `name` (M7b, `0017_save_display_name`). Renaming a save changes only this; the company name and the file stay. Mapped as a deferred column, because migration 0013 reads `save_meta` through the current models. |
| `history_pruned_through` | INTEGER | yes | M30 (`0054_m30`): the last month whose old history rows were thinned (`tst.db.history`; see *Old history summarised*); null before any. Deferred, as `display_name`. |
| `start_turn` | INTEGER | no | M50 (`0066_m50`, ADR-0024): the month the game began, default 0 (January 2010; every save from before M50). A game begun in January 2008 has -24, (M50b, no migration) one begun in January 2000 has -120, and (M50c, no migration) one begun in January 1995 has -180; a Sandbox or scenario its start month. Turns before 2010 are negative everywhere (every `turn` column accepts them; SQLite has no checks to widen). Deferred, as `display_name`. M57r-B (`0071_m57rb`, data only, `schema_version` 71): a save from before M50 that began after January 2010 had 0066's 0 here; it now has its `created_turn`. |
| `next_cap_entry_id` / `next_grant_id` / `next_safe_id` / `next_round_id` / `next_term_sheet_id` / `next_seat_id` | INTEGER | no | Next ids for the finance tables (M4a). |
| `mod_name` | VARCHAR(64) | yes | The data-editor mod the game started with (M25, `0040_m25`): a `saves/mods/<name>.yaml` name; null for a game without a mod (and every save from before M25). A modded game earns no achievements and is flagged on the Saves list and in the Hall of Fame. |
| `mod_hash` | VARCHAR(64) | yes | SHA-256 of the merged data files (base files with the overlay merged, canonical JSON) the game started with (M25); a later difference (the base files changed) is logged, as `data_hashes` is. Null without a mod. |
| `mod_overlay` | JSON | yes | A copy of the mod's overlay (`{data file: changed values}`, tst/mods/overlay.py) taken at new game (M25). The save always loads with this copy, so editing or deleting the mod file never changes it. Null without a mod. |

## company

The player company, the 2010 incumbents (M3a, ADR-0017: `is_player` false, no people, no ledger, no decisions until M5) and, from M5, all rivals, handled by the same code (ADR-0010). Current-state table.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Company id. The player company is 1. |
| `name` | VARCHAR(80) | no | Display name. |
| `is_player` | BOOLEAN | no | True for the player's company. |
| `stage` | INTEGER | no | Company stage, 0 (solo founder) to 5 (conglomerate), spec §3. |
| `founded_turn` | INTEGER | no | Turn the company was founded; negative for incumbents (January of `founded_year` in `incumbents.yaml`). |
| `mission` | JSON | no | List of two `interests.yaml` keys (formulas.md §7); empty for saves made before M1b. |
| `work_policy` | VARCHAR(16) | no | The company root's work-location policy, `office` (default) or `remote` (formulas.md §13.9, M2a). Units without their own policy inherit it. |
| `root_product_id` | INTEGER | yes | Product the company root's members (the founder included) work on (formulas.md §11.3, M3a); null = none. No FK (added by `0008_products`). |
| `arr_milestone_cents` | BIGINT | no | Highest ARR milestone (`products.arr_milestones_cents`) already announced in the inbox; 0 = none (M3a). |
| `mrr_history` | JSON | no | MRR in cents at the last 13 month ends, oldest first: the sim's input to `g_6` (formulas.md 14.3) and board confidence (M4a). |
| `insolvent_months` | INTEGER | no | Consecutive month ends with cash below zero after phase 7; 3 is bankruptcy (14.7, M4a). |
| `stage_history` | JSON | no | `[stage, turn]` each time a stage was reached, oldest first; a new game starts with `[0, 0]`. Empty for saves from before M4b (migration `0010_stage_board_history`), whose "since" date is unknown. |

Cash is not stored here; it is the `1000_cash` ledger balance (ADR-0003).

## account

Chart of accounts, copied from `backend/data/accounts.yaml` when the save is created.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `code` | VARCHAR(64) PK | no | Stable account code, e.g. `1000_cash`, `6900_general_admin`. |
| `name` | VARCHAR(120) | no | Display name. |
| `type` | VARCHAR(16) | no | `asset`, `liability`, `equity`, `revenue`, or `expense`. |

## ledger_entry

One balanced double-entry posting. Append-only history.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Entry id; insertion order. |
| `turn` | INTEGER | no | Turn the entry belongs to. Starting cash is posted at turn 0. |
| `company_id` | INTEGER FK → company.id | no | Company whose books the entry is in. |
| `memo` | VARCHAR(200) | no | Short description, e.g. "Base overhead". |

Index `ix_ledger_entry_company_turn (company_id, turn)`.

## ledger_line

One line of a ledger entry. The lines of an entry sum to zero. Append-only history.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Line id. |
| `entry_id` | INTEGER FK → ledger_entry.id | no | Owning entry. |
| `account_code` | VARCHAR(64) FK → account.code | no | Account posted to. |
| `amount_cents` | BIGINT | no | Signed cents: debit positive, credit negative. |
| `division_id` | INTEGER | yes | M8 (migration `0020_divisions`; formulas.md 18.1): the division the line reports to (an `org_unit` id, no FK); null = corporate. A product's revenue, hosting and marketing go to its division; an employee's salary, benefits, office, tools, recruiting fee and severance to the division containing their unit. Lines before M8 stay null. Server default NULL, deferred in the ORM. |

Index `ix_ledger_line_entry (entry_id)`.

## turn_snapshot

Month-end KPIs per company per turn, written by phase 11. Append-only history.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Row id. |
| `turn` | INTEGER | no | Turn the snapshot closes. |
| `company_id` | INTEGER FK → company.id | no | Company. |
| `kpis` | JSON | no | `{cash_cents, monthly_burn_cents, headcount, payroll_cents, avg_morale, mrr_cents, arr_cents, founder_bp, board_confidence}`. `founder_bp` is the founder's shares in bp of fully diluted shares, rounded down, and `board_confidence` the average investor and independent director confidence, null without a board (M4a). Only companies with a ledger (the player until M5) get a row. `mrr_cents` is this month's subscription revenue and `arr_cents` 12 × MRR (formulas.md §11.8, M3a). `cash_cents` equals the `1000_cash` balance through this turn; `monthly_burn_cents` is the net cash decrease this month (0 if cash did not fall); `headcount` counts the company's `active` and `notice` employments (1 for the founder from turn 0). |

Unique index `ux_turn_snapshot_turn_company (turn, company_id)`; index `ix_turn_snapshot_company_turn (company_id, turn)` (M30: a company's history, the screens' query). Rows older than `retention.snapshot_months` are thinned (M30, *Old history summarised*).

## decision_log

Decisions applied each turn, for replay and narrative. Append-only history.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Row id. |
| `turn` | INTEGER | no | Turn the decisions were applied in. |
| `company_id` | INTEGER FK → company.id | no | Deciding company. |
| `kind` | VARCHAR(64) | no | `turn_decisions` for the per-turn `Decisions` object. |
| `payload` | JSON | no | Serialized `Decisions` (includes its `version`), or an action's fields. |
| `seq` | INTEGER | yes | Order of an action within its turn (1, 2, 3…; ADR-0014): player actions first, then delegate actions in the order phase 2 took them; null for the per-turn `turn_decisions` row. |
| `source` | VARCHAR(16) | no | `player` (re-applied by replay) or `delegate` (taken in phase 2, recomputed by replay and checked against this row; ADR-0015). Default `player` (M2a). |
| `actor_id` | INTEGER | yes | Person who took the action (the founder or a delegate); null for `turn_decisions` and `new_game`. No FK constraint (added by `ALTER TABLE` in `0005_org`). |

Index `ix_decision_log_turn (turn)`.

## turn_log

Engine log items produced during a turn (month-end report lines, later events). Append-only history.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Row id. |
| `turn` | INTEGER | no | Turn that produced the item. |
| `company_id` | INTEGER FK → company.id | yes | Company the item concerns; null for world-level items. |
| `kind` | VARCHAR(64) | no | Item type, e.g. `month_end`. |
| `message` | TEXT | no | Human-readable text. |

Index `ix_turn_log_turn (turn)`.

## People (migration `0002_people`, M1a)

Current-state tables, updated in place each turn (ADR-0004 §7). They hold **true values** used by the sim; the API never returns them (ADR-0007). Every attribute table keeps a `position` so the data-file order, which fixes the order of random draws (ADR-0013), round-trips exactly.

### person

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Person id. The founder is 1. |
| `first_name` | VARCHAR(40) | no | Given name (from `names.yaml` unless the player chose one). |
| `last_name` | VARCHAR(40) | no | Family name. |
| `region` | VARCHAR(32) | no | `regions.yaml` key. |
| `birth_turn` | INTEGER | no | Turn of birth (negative before 2010); age = `(turn − birth_turn) // 12`. |
| `role` | VARCHAR(64) | yes | `roles.yaml` role the person was generated for; null for the founder, who uses the best-fit role. |
| `level` | VARCHAR(16) | yes | Level the person was generated at (`junior` … `exec`); null for the founder. |
| `work_style` | VARCHAR(16) | no | `builder`, `operator`, `researcher` or `seller`. |
| `salary_expectation_cents` | BIGINT | yes | Expected annual salary in 2010 cents (formulas.md §2.8); null for the founder. |
| `is_founder` | BOOLEAN | no | True for the player character. |

### person_skill / person_personality / person_hidden

One row per attribute. Primary key `(person_id, skill)` or `(person_id, trait)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | Person. |
| `skill` / `trait` | VARCHAR(64) | no | `skills.yaml` key; `personality.yaml` trait; for `person_hidden`, a hidden trait or `potential_ability`. |
| `position` | INTEGER | no | Order within the data file (`potential_ability` comes last). |
| `value` | FLOAT | no | True value: 1–20 for skills and traits; 10–200 for `potential_ability`. |

### person_interest / person_tag

Primary key `(person_id, interest)` or `(person_id, tag)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | Person. |
| `interest` / `tag` | VARCHAR(64) | no | `interests.yaml` key, or the person's **true** behavior tag from `tags.yaml`. |
| `position` | INTEGER | no | Order the interest or tag was drawn in. |

### person_reveal

What one observer company knows about one attribute of a person (ADR-0007 as amended in M1a). Primary key `(person_id, observer_company_id, attribute)`. Displayed min/max are derived on read from the current true value, `hw` and `center_offset` (formulas.md §4); they are never stored.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | Person observed. |
| `observer_company_id` | INTEGER FK → company.id | no | Company whose knowledge this is. |
| `attribute` | VARCHAR(64) | no | A skill, a personality trait, or `potential_ability`. |
| `position` | INTEGER | no | Skills, then personality, then PA (the order offsets were drawn in). |
| `hw` | FLOAT | no | Half-width of the range; only ever shrinks. 0 for the founding company's view of its founder's skills and personality. |
| `center_offset` | FLOAT | no | Fixed offset in [−0.5, 0.5] drawn when the record was created (stream `reveal`). |
| `last_updated_turn` | INTEGER | no | Turn of the last narrowing. |

### person_profile_reveal

When an observer learned a person's interests and work style (shown exactly from then on). Primary key `(person_id, observer_company_id)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | Person. |
| `observer_company_id` | INTEGER FK → company.id | no | Observer. |
| `revealed_turn` | INTEGER | no | First interview or network intro; 0 for the founding company and its founder. |

### person_tag_reveal

Behavior tags an observer has learned (ADR-0007). Primary key `(person_id, observer_company_id, tag)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | Person. |
| `observer_company_id` | INTEGER FK → company.id | no | Observer. |
| `tag` | VARCHAR(64) | no | Revealed tag. |
| `revealed_turn` | INTEGER | no | Turn it was revealed; 0 for the founder's own company. |

### person_state

Energy, stress and morale; one row per person who has any (the founder's and delegates' energy, employees' morale).

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER PK, FK → person.id | no | Person. |
| `energy` | FLOAT | yes | Energy left this month for the founder (formulas.md §6) and for delegates who own a hiring plan (§13.10); reset after phase 12. Null for everyone else. |
| `stress` | FLOAT | yes | 0–100 (M1b+). |
| `morale` | FLOAT | yes | 0–100 for employees; null for the founder (formulas.md §9). |

### employment

A person's job at a company. Rows are closed (`status = ended`, `end_turn`, `end_reason`), never deleted (ADR-0004 §6). Index `ix_employment_company_status (company_id, status)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Employment id. The founder's is 1. |
| `person_id` | INTEGER FK → person.id | no | Employee. |
| `company_id` | INTEGER FK → company.id | no | Employer. |
| `role` | VARCHAR(64) | no | `roles.yaml` key, or `founder`. |
| `level` | VARCHAR(16) | no | `junior` … `exec` (the founder is `exec`). |
| `salary_cents` | BIGINT | no | Annual salary in cents (0 for the founder). |
| `equity_bp` | INTEGER | no | Equity grant in basis points (0 for the founder in M1). |
| `start_turn` | INTEGER | no | First turn employed. |
| `end_turn` | INTEGER | yes | Last turn employed, once known. |
| `status` | VARCHAR(16) | no | `active`, `notice` or `ended`; headcount counts `active` and `notice`. |
| `end_reason` | VARCHAR(16) | yes | `resigned`, `fired`, `retired`, or null while employed. |
| `unit_id` | INTEGER | yes | Org unit (`org_unit.id`) the person belongs to; null = the company root, where the founder always is (formulas.md §13.1, M2a). No FK constraint (added by `ALTER TABLE`). |
| `last_raise_turn` | INTEGER | yes | Turn of the last raise that earned the raise morale bonus (§13.8); null if none. |

### relationship

Created in M1a and **empty**; affinity defaults to 0 (neutral). Primary key `(person_id, other_person_id)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | One person. |
| `other_person_id` | INTEGER FK → person.id | no | The other person. |
| `affinity` | FLOAT | no | Relationship strength; 0 is neutral. |
| `updated_turn` | INTEGER | no | Turn of the last change. |

## Hiring (migration `0003_hiring`, M1b)

Live records are loaded into the game state; finished ones keep their rows with a status (M1b sweep rule 1).

### search

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Search id. |
| `company_id` | INTEGER FK → company.id | no | Searching company. |
| `role` | VARCHAR(64) | no | `roles.yaml` role searched for. |
| `channel` | VARCHAR(16) | no | `network`, `job_post`, `recruiter`, or `poach` (M5: a rival's key people, one batch). |
| `actor_id` | INTEGER FK → person.id | no | Who opened it; their judgment of talent scouts its candidates. |
| `opened_turn` | INTEGER | no | Turn opened. |
| `status` | VARCHAR(16) | no | `open` or `closed`. Network and recruiter searches close after their one batch. |
| `closed_turn` | INTEGER | yes | Turn closed. |
| `plan_id` | INTEGER | yes | Hiring plan whose delegate opened it, or that inherited it (`hiring_plan.id`); null for the player's searches. A filled or closed plan's job posts close (formulas.md §13.10). No FK constraint (added by `ALTER TABLE` in `0006_search_plan`). |
| `rival_id` | INTEGER | yes | A poach search's rival (`company.id`, migration `0013_rivals`, M5); null otherwise. |

Index `ix_search_company_status (company_id, status)`.

M14b: a search's interest filter lives in `search_interest` (migration `0033_press`).

### candidate

A generated person available to one company. Primary key `person_id`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER PK, FK → person.id | no | The candidate. |
| `company_id` | INTEGER FK → company.id | no | Company that found them. |
| `search_id` | INTEGER FK → search.id | no | Search that found them. |
| `channel` | VARCHAR(16) | no | That search's channel, kept because one-batch searches close (decides the recruiter fee on hire). |
| `created_turn` | INTEGER | no | Turn whose phase 12 generated the batch. |
| `expires_turn` | INTEGER | no | They leave in phase 12 of this turn unless hired. |
| `status` | VARCHAR(16) | no | `open`, `hired`, `declined`, `expired`, or `withdrawn` (reserved for M2). |
| `resolved_turn` | INTEGER | yes | Turn the status left `open`. |
| `interviewed_turn` | INTEGER | yes | Turn the company first interviewed them (founder or delegate); an offer needs one (ADR-0016, M2a). Backfilled from `decision_log` by `0005_org`. |

Index `ix_candidate_company_status (company_id, status)`. M67r-A (`0074_m67ra`, `schema_version` 74): partial expression index `ix_candidate_closed (COALESCE(resolved_turn, expires_turn), person_id) WHERE status != 'open'`, which June's candidate prune reads a chunk at a time in (closed, id) order with no scan or temporary sort.

### offer

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Offer id; offers resolve in id order. |
| `company_id` | INTEGER FK → company.id | no | Offering company. |
| `candidate_id` | INTEGER FK → person.id | no | Candidate. |
| `actor_id` | INTEGER FK → person.id | no | Who made the offer. |
| `salary_cents` | BIGINT | no | Annual salary offered. |
| `equity_bp` | INTEGER | no | Equity offered, in basis points (option pool rules, formulas.md §7). |
| `made_turn` | INTEGER | no | Turn made; resolved in phase 1 of that turn's Continue. |
| `status` | VARCHAR(16) | no | `pending`, `accepted`, `declined`, or `withdrawn` (by the player). |
| `resolved_turn` | INTEGER | yes | Turn resolved or withdrawn. |
| `plan_id` | INTEGER | yes | Hiring plan a delegate made it under (`hiring_plan.id`); null for the player's offers (M2a). |
| `unit_id` | INTEGER | yes | Org unit the hire joins; null = the company root (M2a). |

Index `ix_offer_company_status (company_id, status)`.

### person_morale_log

Month-end morale per employee, append-only. Primary key `(person_id, turn)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | Employee. |
| `turn` | INTEGER | no | Turn closed. |
| `morale` | FLOAT | no | Morale after phase 8. |

### person_rating_log

Month-end shown rating per player employee, append-only (M7b, migration `0018_person_rating_log`). Primary key `(person_id, turn)`. Written with each turn for the player's staff, the founder excepted; History's best hires and notable departures read it (formulas.md 17.2). It holds only what the player could see (ADR-0007). Saves from before 0018 start logging at their next turn.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER FK → person.id | no | Employee. |
| `turn` | INTEGER | no | Turn closed. |
| `rating` | FLOAT | no | The mean midpoint of the displayed ranges of the role's primary skills, 1–20. |

## Organization (migration `0005_org`, M2a)

Active units and hiring plans that are not closed are loaded into the game state; dissolved units and closed plans keep their rows with a status.

### org_unit

A department or team (formulas.md §13.1). The company root is implicit and has no row. Index `ix_org_unit_company_status (company_id, status)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Unit id. |
| `company_id` | INTEGER FK → company.id | no | Owning company. |
| `kind` | VARCHAR(16) | no | `department` (parent is the root) or `team` (parent is the root or a department). |
| `name` | VARCHAR(64) | no | Display name, unique among the company's active units. |
| `parent_id` | INTEGER FK → org_unit.id | yes | Parent unit; null = the company root. |
| `leader_id` | INTEGER FK → person.id | yes | Leader, a member of this unit who leads no other; null if none. |
| `policy` | VARCHAR(16) | yes | `office` or `remote`; null = inherit the parent's (§13.9). |
| `created_turn` | INTEGER | no | Turn created. |
| `status` | VARCHAR(16) | no | `active` or `dissolved`. |
| `dissolved_turn` | INTEGER | yes | Turn dissolved. |
| `product_id` | INTEGER | yes | Product the unit's members work on (formulas.md §11.3, M3a); a unit works on at most one. No FK (added by `0008_products`). |

### hiring_plan

Delegated hiring (formulas.md §13.10, ADR-0015). Index `ix_hiring_plan_company_status (company_id, status)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Plan id; plans act in id order in phase 2. |
| `company_id` | INTEGER FK → company.id | no | Hiring company. |
| `owner_id` | INTEGER FK → person.id | no | The delegate (any staff member except the founder). |
| `unit_id` | INTEGER FK → org_unit.id | yes | Unit the hires join; null = the company root. |
| `role` | VARCHAR(64) | no | `roles.yaml` role hired for. |
| `target` | INTEGER | no | Hires wanted in total. |
| `channel` | VARCHAR(16) | no | `job_post`, `recruiter`, `network`, or `any` (searches as a job post). |
| `ratio_bp` | INTEGER | no | Salary offered as basis points of the candidate's ask, at most `delegates.max_ratio_bp`. |
| `equity_bp` | INTEGER | no | Equity per offer, in basis points. |
| `created_turn` | INTEGER | no | Turn created. |
| `status` | VARCHAR(16) | no | `active`, `paused` (its owner left), `filled` (target reached), or `closed`. |
| `hired` | INTEGER | no | Offers made under the plan that were accepted. |
| `closed_turn` | INTEGER | yes | Turn closed. |
| `last_activity` | JSON | yes | `{turn, searches, interviews, scouted, offers}` for the last turn the delegate worked the plan. |
| `focus` | VARCHAR(16) | no | `current` ("Best now", default) or `potential` ("Spot potential": juniors and mids ranked by the displayed PA midpoint, formulas.md §13.10). Added by `0007_plan_focus` (M2b). |

M14b: a plan's `interest`, `replace_of` and `level` live in `hiring_plan_detail` (migration `0033_press`).

## Products and markets (migration `0008_products`, M3a)

Products that are not retired, their segments, and every market segment are loaded into the game state; retired products keep their rows with a status. An existing save upgraded by `0008_products` gets the 2010 market from the current `categories.yaml` and `incumbents.yaml`, with demand grown to the save's turn (ADR-0017).

### product

A product of the player or an incumbent (formulas.md §11.2, §11.9). Index `ix_product_company_status (company_id, status)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Product id. |
| `company_id` | INTEGER FK → company.id | no | Owner. |
| `category` | VARCHAR(32) | no | `categories.yaml` category key, e.g. `b2b_saas`. |
| `name` | VARCHAR(80) | no | Display name. |
| `status` | VARCHAR(16) | no | `in_development`, `live`, `sunset`, or `retired` (a sunset product with no customers left, or one cancelled in development, M3b). |
| `quality` | FLOAT | no | Quality, 0–100 (§11.4). |
| `feature_points` | FLOAT | no | Accumulated feature points F; the feature score is 100 × F / F_exp(t), clamped to 0–100. |
| `brand` | FLOAT | no | Brand, 0–100 (§11.5). |
| `marketing_budget_cents` | BIGINT | no | Monthly marketing budget, posted to `6400_marketing` in phase 6. |
| `created_turn` | INTEGER | no | Turn created. |
| `launched_turn` | INTEGER | yes | Turn launched. |
| `sunset_turn` | INTEGER | yes | Turn sunset. |
| `retired_turn` | INTEGER | yes | Turn its last customers left, or the turn it was cancelled. |
| `held_feature` | FLOAT | yes | Incumbents only: the fixed feature score; F follows F_exp so the score stays here (§11.9). Null for products that develop. |
| `first_customer_turn` | INTEGER | yes | First month with at least one paying customer (inbox note). |
| `rotting` | BOOLEAN | no | The last phase 3 found no team working on it (output below a quarter of scope); the inbox notes the change. |

### product_segment

A segment a product sells to. Primary key `(product_id, segment)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `product_id` | INTEGER FK → product.id | no | Product. |
| `segment` | VARCHAR(32) | no | `categories.yaml` segment key: `consumer`, `smb`, `mid_market`, or `enterprise`. |
| `price_cents` | BIGINT | yes | Monthly price per customer (revenue per user for consumer apps); null until set. |
| `customers` | FLOAT | no | Customers, stored as a float and shown rounded (§11.7). |
| `capacity_limited` | BOOLEAN | no | Sales capacity bound new customers in the last phase 5 (sales segments only, §11.13). |
| `added_turn` | INTEGER | no | Turn the segment was added. |

### market_segment

Addressable customers for one category and segment (§11.1). Primary key `(category, segment)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `category` | VARCHAR(32) | no | Category key. |
| `segment` | VARCHAR(32) | no | Segment key. |
| `addressable` | FLOAT | no | Addressable customers D; grows by (1 + g)^(1/12) in phase 9. |

### product_month

Month-end history per product and segment, append-only. Primary key `(product_id, segment, turn)`; index `ix_product_month_turn (turn)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `product_id` | INTEGER FK → product.id | no | Product. |
| `segment` | VARCHAR(32) | no | Segment. |
| `turn` | INTEGER | no | Turn closed. |
| `quality` | FLOAT | no | Quality at month end. |
| `feature_score` | FLOAT | no | Feature score against F_exp(turn). |
| `brand` | FLOAT | no | Brand after phase 9. |
| `appeal` | FLOAT | yes | Appeal at month end (§11.6); null while the segment has no price. |
| `customers` | FLOAT | no | Customers after phase 5. |
| `new` | FLOAT | no | Customers won this month. |
| `churned` | FLOAT | no | Customers lost this month. |
| `revenue_cents` | BIGINT | no | Revenue booked this month (0 for incumbents, who have no ledger until M5). |

## Finance (migration `0009_finance`, M4a)

Shares are integer counts (ADR-0018). Fully diluted shares (FD) = every `cap_table_entry` (the unallocated pool included) + every grant's `granted - forfeited`. On upgrade an existing save gets its scenario's cap table; each employment's `equity_bp` becomes a grant of `equity_bp x 1000` options from the pool at its `start_turn`, vested to the save's turn; a funded spinout also gets its closed seed round and the lead's board seat with a generated director.

### cap_table_entry

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Entry id (`save_meta.next_cap_entry_id`). |
| `company_id` | INTEGER FK → company.id | no | Company. |
| `holder_kind` | VARCHAR(16) | no | `person` (the founder), `firm` (an investor in `investors.yaml`), `group` (e.g. "Former colleagues", "SAFE holders") or `pool` (the unallocated option pool, one per company). |
| `share_class` | VARCHAR(24) | no | `common`, `preferred_seed`, `preferred_a`, `preferred_b`, `safe_conversion` or `option_pool`. |
| `shares` | BIGINT | no | Shares held. |
| `acquired_turn` | INTEGER | no | Turn the shares were issued. |
| `person_id` | INTEGER | yes | Holder when `holder_kind` is `person`. |
| `firm` | VARCHAR(32) | yes | `investors.yaml` key when `holder_kind` is `firm`. |
| `name` | VARCHAR(80) | yes | Holder name when `holder_kind` is `group` or `pool`. |
| `round_id` | INTEGER | yes | The priced round that issued the shares. |

### option_grant

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Grant id (`save_meta.next_grant_id`). |
| `company_id` | INTEGER FK → company.id | no | Company. |
| `person_id` | INTEGER FK → person.id | no | Holder. |
| `employment_id` | INTEGER FK → employment.id | no | The hire the grant came with (one grant per employment). |
| `granted` | BIGINT | no | Options granted: `round(offer bp x FD / 10000)` at hire (14.2). |
| `start_turn` | INTEGER | no | Hire turn; vesting counts from here. |
| `vested` | BIGINT | no | Vested options: 0 before the 12-month cliff, then `floor(granted x min(48, months) / 48)`. |
| `forfeited` | BIGINT | no | Unvested options returned to the pool when the person left. |
| `status` | VARCHAR(16) | no | `active` or `ended` (the person left; vested options stay theirs). |

### safe

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | SAFE id (`save_meta.next_safe_id`). |
| `company_id` | INTEGER FK → company.id | no | Company. |
| `kind` | VARCHAR(16) | no | `safe` (raised by the founder) or `bridge` (offered by existing investors while insolvent, 14.7). |
| `amount_cents` | BIGINT | no | Money raised. A bridge's amount is set again when it is accepted: 3 × that month's projected net burn plus any deficit (14.7, M4b); while offered it holds the amount at the offer. |
| `cap_cents` | BIGINT | no | Post-money valuation cap (ADR-0018 §2). |
| `status` | VARCHAR(16) | no | SAFE: `pending` → `outstanding` or `declined`. Bridge: `offered` → `accepted` → `outstanding`, or `lapsed`. An outstanding SAFE becomes `converted` at the next priced round. |
| `raised_turn` | INTEGER | no | Turn raised (or offered). |
| `resolved_turn` | INTEGER | yes | Turn answered, funded or lapsed. |
| `expires_turn` | INTEGER | yes | Bridge: last turn it can be accepted. |
| `converted_round_id` | INTEGER | yes | The round it converted in. |

### funding_round

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Round id (`save_meta.next_round_id`). |
| `company_id` | INTEGER FK → company.id | no | Company. |
| `series` | VARCHAR(8) | no | `seed`, `a` or `b`. |
| `status` | VARCHAR(16) | no | `open` → `accepted` (a term sheet accepted) → `closed`; or `failed` (no term sheets) or `lapsed` (none accepted in time). |
| `target_cents` | BIGINT | no | The amount the founder asked for. |
| `opened_turn` | INTEGER | no | Turn started. |
| `expires_turn` | INTEGER | no | Last turn a term sheet can be accepted. |
| `accepted_sheet_id` | INTEGER | yes | The accepted term sheet. |
| `closed_turn` | INTEGER | yes | Turn it closed (phase 1). |
| `lead_firm` | VARCHAR(32) | yes | The lead investor. |
| `pre_money_cents` / `amount_cents` | BIGINT | yes | Agreed pre-money valuation and new money. |
| `fd_before` | BIGINT | yes | `E`: FD before the round. |
| `pool_shares` / `safe_shares` / `new_shares` | BIGINT | yes | `X` (pool top-up), `C` (SAFE conversion), `N` (new preferred), 14.5. |
| `fd_pre` | BIGINT | yes | `E + X + C`; the price is `pre_money_cents / fd_pre` cents a share. |
| `down_round` | BOOLEAN | no | The price was below the previous round's. |

### term_sheet

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Term sheet id (`save_meta.next_term_sheet_id`). |
| `round_id` | INTEGER FK → funding_round.id | no | Round. |
| `firm` | VARCHAR(32) | no | `investors.yaml` key. |
| `pre_money_cents` | BIGINT | no | The firm's quoted pre-money valuation. |
| `amount_cents` | BIGINT | no | What the firm offers to invest. |
| `status` | VARCHAR(16) | no | `offered`, `accepted` or `lapsed`. |
| `offered_turn` / `expires_turn` | INTEGER | no | Turn it arrived and the last turn it can be accepted. |

### board_seat

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Seat id (`save_meta.next_seat_id`; the `board` stream key for generating its director). |
| `company_id` | INTEGER FK → company.id | no | Company. |
| `kind` | VARCHAR(16) | no | `common` (the founder or their nominee), `investor` or `independent` (14.6). |
| `person_id` | INTEGER FK → person.id | yes (from `0011_board_nominee`, M4c) | Director: the founder; on the second common seat, the founder's nominee (an employee); on investor and independent seats, a generated person with role `board_member` and no employment. Null for an empty common seat (the nominee left, or none was named); it still votes with the founder. |
| `seated_turn` | INTEGER | no | Turn the seat was created. |
| `firm` | VARCHAR(32) | yes | Investor seats: the firm. |
| `round_id` | INTEGER | yes | The round that created the seat. |
| `confidence` | FLOAT | yes | Investor and independent seats: confidence 0–100 (starts at 70). Null for common seats, which always back the founder. |
| `months_below` | INTEGER | no | Consecutive month ends below the removal threshold (25). |

### round_nominee (migration `0011_board_nominee`, M4c)

The founder's board nominee named when accepting a term sheet for a round that adds a common seat (14.6). A table of its own rather than a column on `funding_round`, because migration `0009_finance` builds `funding_round` rows from the current models. `0011` also empties any common seat held by a generated person, adding a `board_seat_empty` inbox item, and gives the founder back their own seat where `0009` had seated a generated person in it (funded spinout saves upgraded from before M4).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `round_id` | INTEGER PK, FK → funding_round.id | no | The round. |
| `person_id` | INTEGER | yes | The nominee (an employee when named); null when the round adds no common seat or there was no one to name. |

### board_seat_history (migration `0010_stage_board_history`, M4b)

One row per seat. A table of its own rather than a column on `board_seat`, because migration `0009_finance` builds `board_seat` rows from the current models.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `seat_id` | INTEGER PK, FK → board_seat.id | no | The seat. |
| `history` | JSON | no | The director's confidence at the last `board.history_months` (6) month ends, oldest first; empty for common seats. Upgraded saves start with the current confidence. |

## Inbox (migration `0004_inbox`, M1b)

### inbox_item

Messages for the player company, rendered from `inbox_templates.yaml` when the turn or action that produced them is saved. Rows are only appended, except `read`, `archived` and `bookmarked`. Index `ix_inbox_item_company_read (company_id, read)`.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Message id; newest has the highest id. |
| `turn` | INTEGER | no | Turn that produced it. |
| `company_id` | INTEGER FK → company.id | no | The player company. |
| `template` | VARCHAR(64) | no | `inbox_templates.yaml` key, e.g. `offer_accepted`. M29: `unlock` (a screen opened, formulas.md 42.1) is written by `tst.db.unlocks` with its words, not from the YAML; it is the only record of what was announced (no schema change). |
| `title` | VARCHAR(200) | no | Rendered title. |
| `body` | TEXT | no | Rendered body; amounts are formatted as money. |
| `link_kind` | VARCHAR(16) | yes | `person`, `candidate`, `search`, or null. |
| `link_id` | INTEGER | yes | Id of the linked person or search. For `link_kind` `guide` (M29), the stable id of a `tst.sim.unlocks.SYSTEMS` entry. |
| `read` | BOOLEAN | no | Marked read by the player. |
| `archived` | BOOLEAN | no | Archived by the player (migration `0012_inbox_archive`, M4c): hidden from the inbox unless the Archived filter is on; archiving also marks it read. Since M10b (formulas.md 23.1) an answered event's item archives itself, and a read, unbookmarked item `inbox.auto_archive_months` (3) old archives at month end. UI state only: no game effect, not in `decision_log`. |
| `bookmarked` | BOOLEAN | no | Starred by the player (migration `0024_inbox_bookmark`, M10b): never auto-archived; starring an archived item brings it back. UI state only. |
| `in_digest` | BOOLEAN | no | Produced by an automated area (migration `0049_m27a`, M27a, formulas.md 40.4): the inbox's default view leaves it out and the month's digest links to it. |

## Rivals (migration `0013_rivals`, M5)

Rivals are ordinary `company` rows with `is_player = 0` (ADR-0010). From M5 they have key people (persons with an `employment` at the rival), workforce pools, a ledger, and decisions (formulas.md §15). Rivals' own people and employments take ids from 1,000,001 (`save_meta.next_rival_person_id`, `next_rival_employment_id`), so the player's ids are as before M5. An upgraded save's incumbents become rivals at its turn, as at a new game (§15.1).

### company (M5 columns)

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `personality` | VARCHAR(16) | yes | `aggressive`, `fast_follower`, `premium` or `cost_leader`; null for the player. |
| `builder_skill` | FLOAT | yes | An incumbent's builder pool skill `d` (§15.1). |
| `target_margin_bp` | INTEGER | yes | The margin an incumbent's staff was sized for. |
| `is_startup` | BOOLEAN | no | A rival startup founded in play (§15.4). |
| `failed_turn` | INTEGER | yes | The turn a rival went bankrupt (§15.1, §14.7). |
| `last_raise_turn` | INTEGER | yes | A startup's last funding attempt (§15.4). |

### save_meta (M5 columns)

`next_rival_effect_id`, `next_rival_move_id`, `next_approach_id` (from 1) and `next_rival_person_id`, `next_rival_employment_id` (from 1,000,001): id counters.

### workforce_pool

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER PK, FK → company.id | no | The rival. |
| `function` | VARCHAR(16) PK | no | `builder`, `seller` or `marketer`. |
| `headcount` | FLOAT | no | People in the pool (key people are counted separately). |
| `skill` | FLOAT | no | Mean skill, 1–20 (builders: the table's `d`; others 12). |
| `morale` | FLOAT | no | Mean morale (60). |

### rival_effect

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Effect id. |
| `company_id` | INTEGER FK → company.id | no | The rival. |
| `kind` | VARCHAR(16) | no | `feature_push`, `quality_push`, `brand_push`, `cut_costs` or `builder_left` (§15.2). |
| `start_turn` / `end_turn` | INTEGER | no | First and last turn it applies. |
| `product_id` | INTEGER | yes | The product; null for a cost cut, which drags every product. |

### rival_move

Append-only; the last 24 months are loaded into the state (news, cooldowns, stance). Index `ix_rival_move_turn (turn)`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Move id. |
| `company_id` | INTEGER FK → company.id | no | The rival. |
| `turn` | INTEGER | no | Turn it happened. |
| `action` | VARCHAR(16) | no | A §15.3 action, or `founded`, `launched`, `funded`, `failed`. |
| `product_id` / `segment` | INTEGER / VARCHAR(32) | yes | Where it applies. |
| `detail` | VARCHAR(200) | no | The news line's words. |

### poach_approach

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Approach id (the `poach` stream key). |
| `rival_id` | INTEGER FK → company.id | no | The rival making the offer. |
| `person_id` | INTEGER FK → person.id | no | The player's employee. |
| `offer_cents` | BIGINT | no | Annual salary offered (1.25 × market rate). |
| `made_turn` / `resolved_turn` | INTEGER | no / yes | When it was made and answered. |
| `status` | VARCHAR(16) | no | `pending`, `accepted`, `declined` or `lapsed`. |

### segment_share

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `product_id` / `segment` | INTEGER / VARCHAR(32) PK | no | The product in one segment. |
| `history` | JSON | no | Its share of the segment's served customers at the last 7 month ends, oldest first (§15.3 needs). |

## Events (migration `0016_events`, M6)

Phase 12 queues next month's events as `pending` rows; after the turn commits the event service writes their words and validated choices (`open`); the player answers (`answered`) or Continue answers minor and major ones with their first choice (`auto`). Replay copies these rows from the original save and never calls an adapter. Effect values are in each effect's own units (formulas.md §16.3): points for morale, relationships, brand, quality, energy and confidence; cents for cash; percent for customers and salary; skill points for growth.

### event

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Event id (next id = max + 1; not in `save_meta`). |
| `company_id` | INTEGER FK → company.id | no | The player's company. |
| `turn` | INTEGER | no | The month it is shown in (queued in phase 12 of the month before). |
| `template_id` | VARCHAR(64) | no | `events/*.yaml` template. |
| `category` / `severity` / `trigger` | VARCHAR | no | From the template and the director: `minor`, `major` or `critical`; the §16.2 trigger, `storyline` or `follow_up`. |
| `strength` | FLOAT | no | The trigger's strength (0–1). Never shown (§16.9). |
| `person_ids` | JSON | no | The trigger's people (a pair: two). |
| `unit_id` / `product_id` / `segment` / `rival_id` / `months` | various | yes | What else the event is about; `months` is the runway for `runway_short`. |
| `cash_base_cents` | BIGINT | no | max(cash, 3 × monthly revenue) when queued: the base of the cash caps. |
| `tone` | VARCHAR(16) | no | `grounded` or `light` (ADR-0011). |
| `storyline_id` | INTEGER FK → storyline.id | yes | The storyline this event is a step of. |
| `status` | VARCHAR(16) | no | `pending`, `open`, `answered` or `auto`. |
| `title` / `body` | VARCHAR(160) / TEXT | no | Written by the LLM or the template (empty while pending). |
| `choices` | JSON | no | `[{key, label, effects: [{type, target, value}]}]`, validated and clamped. Since M10b (23.2) a `modifier` effect also carries `stat` and `months`, and an explicit "Do nothing" choice carries `do_nothing: true` (no effects). |
| `chosen` / `resolved_turn` | VARCHAR(1) / INTEGER | yes | The choice taken and when. |
| `source` | VARCHAR(16) | no | Who wrote the words: `claude`, `template`, `mock` or `replay`. |

### storyline

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Storyline id. |
| `company_id` | INTEGER FK → company.id | no | The player's company. |
| `key` / `title` | VARCHAR | no | The template storyline key and its rendered title. |
| `step` | INTEGER | no | The last step queued. |
| `started_turn` / `ended_turn` | INTEGER | no / yes | When it began and ended. |
| `summary` | TEXT | no | At most 60 words, from the template or the LLM; passed to later requests. |
| `person_ids` / `product_id` / `rival_id` / `unit_id` / `segment` | various | — | What every step is about; it ends when its people leave. |
| `next_turn` / `next_template` | INTEGER / VARCHAR(64) | yes | The next step and the month it is shown in; null at the last step. |
| `status` | VARCHAR(16) | no | `active` or `ended`. |

### event_queue

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Queue id. |
| `company_id` | INTEGER FK → company.id | no | The player's company. |
| `template_id` | VARCHAR(64) | no | The critical event's follow-up template. |
| `due_turn` | INTEGER | no | The month it is shown in (the month after the answer). |
| `source_event_id` | INTEGER FK → event.id | no | The critical event answered. |
| `person_ids` / `product_id` / `unit_id` / `rival_id` / `segment` | various | — | Inherited from that event. |
| `done` | BOOLEAN | no | Queued as an event. |

### llm_text

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Row id. |
| `company_id` | INTEGER FK → company.id | no | The player's company. |
| `turn` | INTEGER | no | The month it is about. |
| `kind` | VARCHAR(16) | no | `headlines` (Market news), `minutes` (quarterly board meeting) or `exit_line`. |
| `ref_id` | INTEGER | yes | The person, for an exit line. |
| `status` | VARCHAR(16) | no | `pending` until the service writes it, then `written`. |
| `text` / `source` | TEXT / VARCHAR(16) | no | The words and who wrote them. |

### llm_call_log

ADR-0005 §5: one row per adapter call. Prompts and responses are stored only with `TST_LLM_DEBUG=1`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Row id. |
| `turn` | INTEGER | no | The save's month when written. |
| `purpose` | VARCHAR(16) | no | `event`, `story`, `headlines`, `minutes` or `exit_line`. |
| `model` | VARCHAR(64) | no | Model id from the response (or `template`). |
| `prompt_hash` | VARCHAR(16) | no | First 16 hex digits of the prompt's SHA-256. |
| `input_tokens` / `output_tokens` | INTEGER | no | From the API response. |
| `cost_cents` | FLOAT | no | Real US cents (tokens × `llm.price_per_mtok_cents`); not game money. |
| `latency_ms` | INTEGER | no | Call time. |
| `outcome` | VARCHAR(16) | no | `ok`, `rejected`, `error` or `budget`. |
| `created_at` | VARCHAR(32) | no | Wall-clock UTC time (outside the sim). |
| `prompt` / `response` | TEXT | yes | Debug only. |

### account (M6 row)

`4900_other_income` (revenue): event cash gains. Costs post to `6900_general_admin`.

## Files next to the saves (M6)

- `saves/llm_settings.json`: the AI writing settings (adapter, monthly budget in cents, model ids, prices per million tokens in cents). Never holds the API key.
- `saves/llm_spend.json`: spend, calls, events written by Claude and rejected drafts per real calendar month (`YYYY-MM`); the meter reads the current month.

## Relationships (migration `0015_relationships`, M6 sub-task 2)

### relationship

Rebuilt by `0015_relationships` (the M1a table with `affinity` and `updated_turn` was never written). Only the player's company has pairs: every two members of a unit (the company root included) and each manager with each report. A pair that is no longer one of these is deleted in phase 8.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `person_id` / `other_person_id` | INTEGER PK FK → person.id | no | The pair, `person_id < other_person_id`. |
| `value` | FLOAT | no | True relationship, −100..100. The API shows only a label (§16.7, §16.9). |
| `start_value` | FLOAT | no | round(15 − 1.5 × \|temperament difference\|), clamped to −20..15; the value drifts 10% a month back toward it. |
| `since_turn` | INTEGER | no | The turn the pair began. |

## Free agents (migration `0014_free_agents`, M6 sub-task 0)

### free_agent

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `person_id` | INTEGER PK FK → person.id | no | A failed rival's former employee. |
| `role` | VARCHAR(32) | no | Their role at the rival (`roles.yaml` key): they join the player's next search for it. |
| `released_turn` | INTEGER | no | The turn the rival failed. |
| `until_turn` | INTEGER | no | They leave the pool in phase 12 of this turn (`released_turn + rivals.free_agent_months`). |
| `status` | VARCHAR(16) | no | `available`, `placed` (joined a search's batch) or `expired`. Only `available` rows are loaded. |

## Files next to the saves

- `saves/index.json`: list of `{slug, company_name, scenario_id, difficulty, current_turn}`; the save's own entry is updated after each create and turn (M6), and the whole list is rebuilt from the save files when it is missing or unreadable. The save files are the source of truth; a missing or corrupt index is rebuilt.
- `saves/backups/<slug>/<slug>.turn-<NNN>.sqlite`: periodic backup after every 12th committed turn; the newest 10 are kept.
- `saves/backups/<slug>/<slug>.turn-<NNN>.pre-migration-<rev>.sqlite`: backup taken before upgrading an older save; never pruned.

## coo_answer

"Ask my COO" questions and answers (M7b, migration `0019_coo_answer`; formulas.md 17.3). Read-only: never fed into events and never part of the game state; the newest `coo.keep_answers` (20) per save are kept and older rows deleted when a new one is written.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Autoincrement. |
| `turn` | INTEGER | no | The month the question was asked in. |
| `person_id` | INTEGER FK → person.id | yes | Who answered; null for the founder's notebook. |
| `speaker` | VARCHAR(120) | no | "Name, Role" or "Founder's notebook", as shown then. |
| `question` | TEXT | no | The player's question, at most `coo.max_question_chars` characters. |
| `answer` | TEXT | no | At most `coo.max_answer_words` words; offline, over budget or after an error, "I can't think that through right now" with the briefing. |
| `source` | VARCHAR(16) | no | `claude`, `mock` or `offline`. |
| `cost_cents` | FLOAT | no | Real cents the call cost (counts toward the monthly AI budget), not game money. |
| `created_at` | VARCHAR(32) | no | Wall-clock time (UTC, ISO 8601), as `llm_call_log`. |

## Divisions, executives and new markets (migration `0020_divisions`, M8)

Side tables rather than columns on `org_unit`, `product` and `search`: migration 0013 loads and syncs those tables through the current models when it upgrades an older save (as `round_nominee`). The migration also adds `market_segment` rows for categories a save lacks (Fintech, AI models and inference), grown to the save's turn; their incumbents and the scheduled entrants come only with new games.

### unit_services

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `unit_id` | INTEGER PK FK → org_unit.id | no | A division. |
| `services` | VARCHAR(16) | no | `central` or `embedded` (18.4). No row means central. |

### product_division

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `product_id` | INTEGER PK FK → product.id | no | The product. |
| `division_id` | INTEGER | yes | Its division (`org_unit` id, no FK); null or no row = corporate (18.1). |

### search_level

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `search_id` | INTEGER PK FK → search.id | no | An exec-level search (18.3, stage 3). |
| `level` | VARCHAR(16) | no | `exec`: every candidate is generated at this level. |

### exec_seat

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `company_id` | INTEGER PK FK → company.id | no | The company (the player's in M8). |
| `seat` | VARCHAR(8) PK | no | `coo`, `cfo`, `cto`, `cpo`, `cmo` or `cro`. |
| `person_id` | INTEGER | yes | The holder; null while vacant (a row exists once the seat was first filled). |
| `since_turn` | INTEGER | no | When the holder was appointed, or the seat became vacant. |

### division_month

Headcount per division at each month's payroll (phase 6), for the shared-services allocation of the division statements (18.1). Written only while the player has divisions. Append-only history.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Autoincrement. |
| `turn` | INTEGER | no | The month. |
| `company_id` | INTEGER FK → company.id | no | The player. |
| `division_id` | INTEGER | yes | The division; null for corporate. |
| `name` | VARCHAR(64) | no | Its name that month ("Corporate" for null). |
| `headcount` | INTEGER | no | Staff in it (corporate counts the founder). |
| `embedded` | BOOLEAN | no | Embedded shared services that month (takes no allocation). |

Index `ix_division_month_company_turn (company_id, turn)`. `save_meta.schema_version` is 20.

## former_staff (migration `0021_former_staff`, M7c)

What the player knew of an employee when they left, frozen at departure (the "Former employee" profile). Written by `sync_state` when one of the player's employments that was on staff ends (resigned, fired, retired, poached, company closed). Displayed ranges and noticed tags only, never a true value (ADR-0007). One row per person: a rehire who leaves again overwrites it. The migration backfills past departures from the stored data; for someone now at a rival, whose true skills may have moved since, those backfilled ranges are a best effort.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER PK FK → person.id | no | The person. |
| `company_id` | INTEGER FK → company.id | no | The player's company. |
| `employment_id` | INTEGER | no | The employment that ended. |
| `role` | VARCHAR(64) | no | Last role (roles.yaml key). |
| `level` | VARCHAR(16) | no | Last level. |
| `unit_name` | VARCHAR(64) | yes | The unit they were in; null for the company root. |
| `start_turn` | INTEGER | no | Hire month. |
| `end_turn` | INTEGER | no | Leaving month. |
| `reason` | VARCHAR(16) | no | `resigned`, `fired`, `retired`, `poached`, `company_failed` (or `left`). |
| `rival_id` | INTEGER | yes | The rival they joined when poached. |
| `knowledge` | JSON | no | `{"ranges": {attribute: [min, max]}, "tags": [[tag, noticed_turn]], "interests": [..] or null, "work_style": .. or null}`; potential is the `potential_ability` range, shown only as a phrase. |

`save_meta.schema_version` is 21 (22 from M10).

## inbox_event_link (migration `0021_former_staff`, M7c)

The events an inbox message links to: the "While you were away" summary lists the events decided for the player while on holiday, each opening that event's card (`/game/:save/events/:id`).

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `item_id` | INTEGER PK FK → inbox_item.id | no | The message. |
| `position` | INTEGER PK | no | Order in the message. |
| `event_id` | INTEGER | no | The event (no FK). |
| `label` | VARCHAR(200) | no | Its title as listed. |

## Capital and macro (migration `0022_capital_macro`, M10)

`save_meta.schema_version` is 22. Loans and the macro month are written by `sync_state`; a save from before M10 has no rows (the API fills months up to 2025 from history, and the covenant history fills as months are played).

### macro_month

One month's macro indicators (formulas.md 20.1), written when phase 1 sets them. Rows exist only for months already played: never a month ahead (20.4).

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `turn` | INTEGER PK | no | The month (0 = January 2010). |
| `base_rate` | FLOAT | no | Base rate, % a year (the US federal funds rate to 2025). |
| `climate` | FLOAT | no | Venture climate multiplier (M4's climate table to 2025). |
| `confidence` | FLOAT | no | Consumer confidence, 100 = the 2010-2019 average. |
| `ai_index` | FLOAT | no | AI compute price against 2010 (compute_index.yaml to 2025). |
| `ai_change` | FLOAT | no | The AI index's change over the year before (steps each January). |
| `downturn_turn` | INTEGER | yes | Start of the latest downturn after 2025, carried forward; null if none. |

### loan

Venture debt and bank loans (formulas.md 20.3).

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Loan id (ids continue from the largest stored). |
| `company_id` | INTEGER FK → company.id | no | The borrower (the player). |
| `instrument` | VARCHAR(16) | no | `venture_debt`, `bank_loan` or `unit_loan` (M78, 72.5). |
| `lender` | VARCHAR(32) | no | investors.yaml `lenders` key. |
| `principal_cents` | BIGINT | no | Amount borrowed. |
| `balance_cents` | BIGINT | no | Principal still owed. |
| `rate_bp` | INTEGER | no | Rate a year in basis points: base rate at signing + spread (+ 200 after a breach's higher-rate choice). |
| `signed_turn` | INTEGER | no | Month signed; its interest is charged in that month's phase 7. |
| `term_months` | INTEGER | no | 36 (venture) or 48 (bank). |
| `interest_only_months` | INTEGER | no | 12 (venture) or 0. |
| `round_id` | INTEGER | yes | Venture debt: the priced round it follows (no FK). |
| `warrant_shares` | BIGINT | no | Warrants issued at signing (a `warrant` cap-table entry); 0 for a bank loan. |
| `status` | VARCHAR(16) | no | `active`, `repaid` or `called`. |
| `closed_turn` | INTEGER | yes | Month repaid or called. |
| `interest_paid_cents` | BIGINT | no | Interest paid so far. |
| `principal_paid_cents` | BIGINT | no | Principal paid so far; never above `principal_cents`. |
| `breach_turn` | INTEGER | yes | The latest covenant breach. |
| `breaches` | INTEGER | no | Breaches so far (the one that called the loan included). |

### finance_history

The player's operating result and burn at the last month ends (oldest first), which covenants and the bank loan's gate read (20.3).

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `company_id` | INTEGER PK FK → company.id | no | The player's company. |
| `op_history` | JSON | no | Operating result (revenue − cost of revenue − operating expenses, before interest) per month, cents, last 6. |
| `burn_history` | JSON | no | Net cash used before financing per month (14.1), cents, last 6. |

### Columns added to existing tables

- `event.loan_id` INTEGER null: a lender event's loan (target `loan:<id>`).
- `event_queue.loan_id` INTEGER null: a lender event the debt phase queued; `event_queue.source_event_id` is now nullable (null for an event the engine queued, not an answer).
- `cap_table_entry.share_class` gains `preferred_c`, `preferred_d` and `warrant`; `funding_round.series` gains `c` and `d`.

## Cities, offices and regions (migration `0023_geo`, M9)

Side tables, as M8's: migration 0013 loads `company`, `person`, `org_unit` and `search` through the current models on older saves, so M9's values for them live in tables of their own. An existing save gets San Francisco as its HQ, each person's home city (the first city of their region; Africa's people take London), every other region's market grown to its turn, and its v1 incumbents' Europe presence at their starting shares. The six regional incumbents (SAP, Kaspersky, Tencent, Alibaba, Baidu, Infosys) come only with new games.

### company_hq

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `company_id` | INTEGER PK FK → company.id | no | The player's company. |
| `city` | VARCHAR(32) | no | `cities.yaml` key of the HQ (19.1). No row: `geo.default_hq_city`. |

### person_city

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER PK FK → person.id | no | The person. |
| `city` | VARCHAR(32) | no | Their home city (19.1): where a candidate lives, where a remote employee works, and where an office worker last moved to. No row: the first city of their region. |

### office

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Counted as max(id) + 1 on load (like M6's counters). |
| `company_id` | INTEGER FK → company.id | no | The leasing company (the player's; rivals have no offices). |
| `city` | VARCHAR(32) | no | `cities.yaml` key. |
| `seats` | INTEGER | no | 25, 50, 100 or 250 (`office.seat_sizes`). |
| `opened_turn` | INTEGER | no | The month the lease started (its fit-out was paid then). |
| `status` | VARCHAR(16) | no | `open` or `closed`. Only open offices are loaded. |
| `closed_turn` | INTEGER | yes | The month the lease was ended early. |

### unit_office

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `unit_id` | INTEGER PK FK → org_unit.id | no | The unit. |
| `office_id` | INTEGER | yes | Its home office; null (or no row) = its parent's office, up to flexible space in the HQ city (19.2). |

### search_city

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `search_id` | INTEGER PK FK → search.id | no | The search. |
| `city` | VARCHAR(32) | no | Where its candidates live (85% local, the rest relocators), or `anywhere` for a remote unit's search (19.3). No row: a search opened before M9, generated as in v1. |

### candidate_relocation

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `person_id` | INTEGER PK FK → person.id | no | A candidate who lives outside their search's city. |
| `city` | VARCHAR(32) | no | The search's city they would move to; hiring them into an office there costs `hiring.relocation_cents`. |

### regional_market

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `category` | VARCHAR(32) PK | no | `categories.yaml` key. |
| `segment` | VARCHAR(32) PK | no | Segment key. |
| `region` | VARCHAR(32) PK | no | A region other than the home region (the home region stays in `market_segment`). |
| `addressable` | FLOAT | no | Addressable customers D: the home D0 x the region's size, grown monthly at the category's growth x the region's `region_growth` (19.5). |

### product_region

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `product_id` | INTEGER PK FK → product.id | no | The product. |
| `region` | VARCHAR(32) PK | no | A region other than the home region. |
| `launched_turn` | INTEGER | no | When it launched there (localization paid). |
| `live_turn` | INTEGER | no | From this month it sells there (`markets.localize_months` later for the player; at once for rivals). |

### regional_segment

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `product_id` | INTEGER PK FK → product.id | no | The product. |
| `region` | VARCHAR(32) PK | no | The region. |
| `segment` | VARCHAR(32) PK | no | The segment. |
| `price_cents` | BIGINT | yes | Monthly price there; defaults to p_ref x the region's price index (19.5). |
| `customers` | FLOAT | no | Customers there. |
| `capacity_limited` | BOOLEAN | no | Last phase 5's sales capacity there bound new customers. |
| `added_turn` | INTEGER | no | When the row was added. |

`save_meta.schema_version` is 23.

## Event modifiers (migration `0025_event_modifiers`, M10b)

### event_modifier

An event choice's lasting percent change to one stat (formulas.md 23.2). It applies every month from `start_turn` up to but not including `end_turn`, then expires at that month end. Rows stay after they expire, for history; the game state loads those still running (`end_turn` > the current turn). Index on `end_turn`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; the next id is max(id) + 1 (not in `save_meta`). |
| `company_id` | INTEGER FK company | no | The company (the player's in M10b). |
| `event_id` | INTEGER FK event | yes | The event whose choice started it. |
| `target` | VARCHAR(32) | no | `product:<id>`, `unit:<id>`, `person:<id>`, `company:<id>` or `founder:<id>`. A company target reaches every product, unit and person. |
| `stat` | VARCHAR(32) | no | `brand_target`, `quality_cap`, `builder_output`, `seller_capacity`, `awareness`, `churn`, `morale_target` or `founder_energy`. |
| `value_pct` | FLOAT | no | Percent; the stat is multiplied by 1 + value_pct / 100. Held to `events.caps.modifier` (5 / 10 / 20 by severity). |
| `start_turn` | INTEGER | no | The month it was chosen; it applies from this month. |
| `end_turn` | INTEGER | no | The first month it no longer applies; at most `events.modifier_months` (6 / 12 / 12) after `start_turn`. |

## Marketing by region (migration `0026_marketing_split`, M10b)

### product_marketing_split

A product's marketing budget split across the regions it sells in (formulas.md 23.5). No rows: the budget follows revenue by region. Rows for regions the product no longer sells in are ignored (the rest are renormalized). Primary key `(product_id, region)`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `product_id` | INTEGER FK product | no | The product. |
| `region` | VARCHAR(32) | no | `regions.yaml` key: the home region or one it is live in. |
| `share_bp` | INTEGER | no | Its share of the budget, basis points; a product's rows sum to 10,000. |

## Executives with authority (migration `0027_exec_authority`, M10c)

### exec_authority

A seat's authority over its function (formulas.md 24.1). Primary key `(company_id, seat)`; a row exists once authority was first given.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | The company. |
| `seat` | VARCHAR(8) | no | `cto`, `cro`, `cmo`, `coo` or `cfo`. |
| `enabled` | BOOLEAN | no | The executive acts in phase 2 while true. |
| `guardrails` | JSON | no | `{key: value}`: `headcount_cap`, `max_salary_ratio_bp`, `protected_units` (CTO), `price_band_pct` (CRO), `marketing_pct_of_revenue` (CMO), `coverage_target`, `lease_approval_rent_cents` (COO), `runway_months`, `repay_above_months` (CFO). Defaults from `exec_authority.defaults`. |
| `since_turn` | INTEGER | no | When authority was last given. |
| `price_anchors` | JSON | no | CRO: `[[product_id, segment, cents], ...]`, the player's sales-led prices when authority was given; the CRO moves prices within its band of these. |

### exec_decision

What an executive with authority did, or got wrong (24.1-24.2). The state holds the last `exec_authority.memory_months` (12); rows are only appended.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The company. |
| `seat` | VARCHAR(8) | no | The seat. |
| `person_id` | INTEGER | no | The executive (no FK). |
| `turn` | INTEGER | no | The month. |
| `text` | TEXT | no | What they did, in words. |
| `mistake` | BOOLEAN | no | They took a plausible but worse option (24.2). |

### exec_proposal

A CFO or COO proposal waiting for the player (24.1). Pending proposals block Continue (23.1).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER FK company | no | The company. |
| `seat` | VARCHAR(8) | no | `cfo` or `coo`; for an area owner's (`auto`, M27a) the area's seat or `lead`. |
| `person_id` | INTEGER | no | The executive or area owner who proposed it. |
| `turn` | INTEGER | no | The month it was made. |
| `kind` | VARCHAR(8) | no | `round`, `loan` or `lease`; `auto` (M27a, formulas.md 40.2): an area owner's decision at or above its limit, or a one-off. |
| `params` | JSON | no | The terms: a round's series and target, a loan's kind and amount, a lease's city and seats. An `auto` proposal: `action` (the action's JSON), `area`, `commitment_cents`, `expires_turn` and `why`; for a founder-only kind (a grey route, a termination, the chain's founder actions) also `actor: "founder"` (M36r). |
| `text` | TEXT | no | The proposal in words. |
| `status` | VARCHAR(10) | no | `pending`, `approved`, `declined` or `lapsed`; `expired` (M27a): an `auto` proposal unanswered for `automation.proposal_months`, counted as declined. |
| `resolved_turn` | INTEGER | yes | When it was answered. |

## Research and eras (migration `0028_research`, M11)

Every row belongs to a company (ADR-0020) except `era_arrival`, which is the world's. Existing saves start with no leads, projects or licences; eras whose historical month is before the save's turn are recorded as arrived on schedule.

### research_lead

A company's lead in one research domain beyond the world's baseline (formulas.md 21.1). Hidden for rivals: the API shows another company's lead only as a range (21.7).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key, with `domain`. |
| `domain` | VARCHAR(32) | no | `tech_frontier.yaml` domain key. |
| `lead` | FLOAT | no | Points of lead, >= 0; decays 1.5% a month. |

### research_project

A research project (21.3), or a rival's research action (21.6) when `unit_id` is NULL.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER FK company | no | The company researching. |
| `domain` | VARCHAR(32) | no | The domain researched. |
| `unit_id` | INTEGER | yes | The org unit working on it; NULL for a rival's research action. |
| `start_turn` | INTEGER | no | The month it started. |
| `status` | VARCHAR(8) | no | `active` or `stopped`. |
| `budget_cents` | BIGINT | yes | Monthly budget; NULL = whatever full funding needs. |
| `end_turn` | INTEGER | yes | The month it stopped, or a rival action's last month. |
| `recent` | JSON | no | Lead gained in the last months (rnd.progress_window), oldest first; a dead end halves them. |
| `gained` | FLOAT | no | Lead gained in total, before decay. |
| `last_event` | VARCHAR(16) | yes | `breakthrough` or `dead_end`, the latest one. |
| `last_event_turn` | INTEGER | yes | When it happened. |

### era_arrival

An era milestone that has arrived (21.4).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `key` | VARCHAR(32) | no | Primary key: `eras.yaml` era key. |
| `turn` | INTEGER | no | The month it arrived. |
| `company_id` | INTEGER | yes | The company whose level reached the threshold; NULL on its historical date. |
| `months_early` | INTEGER | no | Months before its historical date (0 on schedule). |

### research_license

A licence of research lead from one company to another (21.5).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `licensor_id` | INTEGER FK company | no | The company whose know-how it is. |
| `licensee_id` | INTEGER FK company | no | The company that gained the points. |
| `domain` | VARCHAR(32) | no | The domain. |
| `points` | FLOAT | no | Lead points granted. |
| `turn` | INTEGER | no | The month it was signed. |
| `price_cents` | BIGINT | no | Paid once by the licensee (licensing in); 0 for a royalty licence. |
| `royalty_bp` | INTEGER | no | Basis points of the licensee's monthly revenue in the domain's categories (licensing out); 0 if none. |
| `royalty_end_turn` | INTEGER | yes | The last month the royalty is paid. |

## Facilities, market goods and contracts (migration `0029_facilities`, M12a)

One facility model with kinds and one market-good model (ADR-0020 2-3; formulas.md 22). Existing saves start with no rows; their goods follow `components_history.yaml`.

### facility

A facility (22.2): a general or GPU data centre in M12a, more kinds later. The state holds facilities that are not closed; a closed one keeps its row.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The owner. |
| `kind` | VARCHAR(32) | no | `balance.facility.kinds` key: `data_centre_general` or `data_centre_gpu` (M12b adds `assembly_plant`). |
| `region` | VARCHAR(32) | no | regions.yaml key; it serves this region and the region whose neighbour it is (19.5). |
| `city` | VARCHAR(32) | yes | cities.yaml key; null for a regional site (for v3's sited kinds). |
| `capacity` | INTEGER | no | Units ordered (CU for data centres). |
| `on_time` | INTEGER | no | Units live from `ready_turn`; the rest from `late_turn` (a component shortage, 22.4). |
| `ordered_turn` | INTEGER | no | The month the build was ordered. |
| `ready_turn` | INTEGER | no | The month it goes live: ordered + the kind's build months. |
| `late_turn` | INTEGER | no | The month the late units arrive (equal to `ready_turn` when none are late). |
| `capex_cents` | BIGINT | no | The whole build's capex at the input good's index (a contract's for the units it covers). |
| `input_index` | FLOAT | no | The average index the capex was priced at. |
| `capex_paid_cents` | BIGINT | no | Capex paid so far, in equal monthly parts until `ready_turn` (to `1500_ppe`). |
| `depreciated_cents` | BIGINT | no | Depreciation booked so far (to `6700_depreciation` against `1510_accumulated_depreciation`). Book value is paid less depreciated, never below 0. |
| `status` | VARCHAR(16) | no | `building`, `live` or `closed`. |
| `unit_id` | INTEGER | yes | The org unit whose infrastructure people staff it (no FK). |
| `contract_id` | INTEGER | yes | The component contract it drew on. |
| `closed_turn` | INTEGER | yes | When it was sold. |
| `yield_rate` | FLOAT | no | M12b (`0031_hardware`), assembly plants: this month's yield after noise (stream `manufacturing`); 0 for data centres and before a plant's first live month. |
| `run_units` | FLOAT | no | M12b: units a plant ran last month for its company's own products. |
| `sold_units` | FLOAT | no | M12b: units a plant ran last month for contract-manufacturing customers. |

### supply_month

One market good's month (22.4). Rows exist only for months already played; the API shows months up to the current one, never later.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `good` | VARCHAR(32) | no | components_history.yaml key (`server`, `gpu`); with `turn`, the primary key. |
| `turn` | INTEGER | no | The month. |
| `price_index` | FLOAT | no | The index (January 2010 = 1.0). |
| `allocation` | FLOAT | no | Share of a build's units delivered on time (1.0 outside shortages). |
| `base` | FLOAT | no | The index without a shock's rise. |
| `change` | FLOAT | no | The trend's yearly change (fraction); after 2025 an AR(1) step each January. |
| `shock_turn` | INTEGER | yes | The latest shock's first month (after 2025 only). |
| `shock_months` | INTEGER | no | How long it runs. |
| `shock_rise` | FLOAT | no | Its rise on the trend (fraction), fading after it ends. |
| `shock_allocation` | FLOAT | no | Allocation while it runs. |
| `shock_kind` | VARCHAR(32) | yes | M17 (0041): a commodity shock's kind (`export_ban`, `demand_boom`, `supply_disruption`); null for components and history. |

### supply_contract

A component contract (22.4): a locked index for a volume of builds, take-or-pay at the end.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER FK company | no | The buyer. |
| `good` | VARCHAR(32) | no | The component. |
| `price_index` | FLOAT | no | The locked index. |
| `signed_turn` | INTEGER | no | When it was signed. |
| `end_turn` | INTEGER | no | Its last month. |
| `volume` | INTEGER | no | Units of builds it covers. |
| `unit_value_cents` | BIGINT | no | Capex of one unit at the locked index (for take-or-pay). |
| `used` | INTEGER | no | Units built on it. |
| `status` | VARCHAR(16) | no | `active` or `settled`. |
| `settled_cents` | BIGINT | no | The take-or-pay charge when it ended. |

### facility_outage

A data-centre outage (22.5). The state holds the last 24 months.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `facility_id` | INTEGER | no | The facility (no FK). |
| `company_id` | INTEGER FK company | no | Its owner. |
| `turn` | INTEGER | no | The month (indexed). |
| `customers_lost` | FLOAT | no | Customers its hosted products and Cloud hosting lost. |

### company_rival_key

A company's stable identity for its RNG keys (ADR-0013 amendment). Primary key `company_id`; the player's first company and rivals of older saves have no row.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | The rival. |
| `rival_key` | JSON | no | `[0, i]` incumbent at position i of incumbents.yaml, `[1, i]` entrant at position i of entrants.yaml, `[2, c, n]` the n-th startup founded in category c, `[4, n]` the player's n-th venture after the first (a serial founder's, M15r; kept when it is sold). |

New games number incumbents' products from 900,000 (10 per incumbent) and their key people and employments from 5,000,001 (100 per incumbent), by position in incumbents.yaml.

### New accounts

`1510_accumulated_depreciation` (asset, credit balance) and `6700_depreciation` (expense, with compute in cost of revenue). The cash flow counts both with investing, where depreciation cancels and a sale leaves its proceeds.

## Going public and the Chair (migration `0030_public_company`, M13)

A company's IPO chain, its life as a listed company and its appointed CEO (formulas.md 25). Every row belongs to a company (ADR-0020 7), so a v3 subsidiary can list on its own. Existing saves start with no rows: every company is private and founder-led. `save_meta.schema_version` becomes 30.

### listing

A company's IPO chain (25.2), from hiring the banks to the listing or a pull. Primary key `company_id`: hiring banks again after a pull replaces the row. The state holds every row.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key. |
| `bank` | VARCHAR(32) | no | `banks.yaml` key. |
| `hired_turn` | INTEGER | no | The month the banks were hired. |
| `status` | VARCHAR(16) | no | `hired`, `filing`, `roadshow`, `pricing`, `priced`, `listed` or `pulled`. |
| `filed_late` | BOOLEAN | yes | The S-1 choice restated a metric (a month's delay); null before the choice. |
| `roadshow_turn` | INTEGER | yes | The month the roadshow's events are due. |
| `ambition` | VARCHAR(8) | yes | `high`, `middle` or `low`. |
| `share_choice` | VARCHAR(8) | yes | `low`, `middle` or `high` (`ipo.share_sold`). |
| `dual_class` | BOOLEAN | yes | The listing gives the founder a dual-class structure. |
| `demand` | FLOAT | yes | Hidden (25.8): the book's draw; the API shows only its word. |
| `price_choice` | VARCHAR(8) | yes | `range`, `raise`, `cut` or `pull`. |
| `shares_before` | BIGINT | no | Fully diluted shares at the pricing. |
| `new_shares` | BIGINT | no | Shares issued in the offering. |
| `price_cents` | BIGINT | no | Per share: the bank's suggestion at pricing, then the final price. |
| `gross_cents` | BIGINT | no | Gross proceeds. |
| `fee_cents` | BIGINT | no | The banks' fee. |
| `first_day_return` | FLOAT | yes | The first day's return (fraction). |
| `close_cents` | BIGINT | no | The first day's closing price. |
| `listed_turn` | INTEGER | yes | The month it listed. |
| `pulled_turn` | INTEGER | yes | The month it was pulled. |
| `ticker` | VARCHAR(16) | no | The ticker ('' until set). |

### public_company

A listed company's market state (25.3-25.5). Primary key `company_id`. The state holds every row; a sold company's row is deleted when the founder founds again (its `share_month` history stays; M15r).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key. |
| `listed_turn` | INTEGER | no | The month it listed. |
| `ticker` | VARCHAR(16) | no | The ticker. |
| `dual_class` | BOOLEAN | no | Dual-class shares. |
| `listing_price_cents` | BIGINT | no | The IPO price per share. |
| `price_cents` | BIGINT | no | The share price at the last month end. |
| `sentiment` | FLOAT | no | Hidden (25.8): S, which also carries the future's drift. |
| `value_cents` | BIGINT | no | Hidden (25.8): V_f at the last month end. |
| `analysts` | JSON | no | `[[index, target_cents, rating], ...]`: position in `public.analysts.firms`, price target, `buy`/`hold`/`sell`. |
| `below_value_months` | INTEGER | no | Months the price was below the activist share of V_f per share (25.4). |
| `below_takeover_months` | INTEGER | no | Months market cap was below the takeover share of V_f (25.4). |
| `last_activist_turn` | INTEGER | yes | The last activist event. |
| `last_takeover_turn` | INTEGER | yes | The last takeover approach. |
| `beat_streak` | INTEGER | no | Consecutive beats. |
| `miss_streak` | INTEGER | no | Consecutive misses. |
| `results` | JSON | no | Each report's result (`beat`, `inline`, `miss`), oldest first, the last 8. |
| `quarter_revenue_cents` | BIGINT | no | The running quarter's revenue so far. |
| `quarter_op_cents` | BIGINT | no | The running quarter's operating result so far. |
| `dividend_cents` | BIGINT | no | Declared dividend per share, paid at the next month end. |
| `lapsed_seats` | INTEGER | no | Investor board seats lapsed since listing (25.7). |
| `pending` | JSON | no | Event choices done at the next phase 7: `activist_seat`, `activist_buyback`, `activist_fight` (25.4). |

### guidance

One quarter's guidance and, once reported, its result (25.4). Primary key `(company_id, quarter_turn)`. The state holds every row.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | The company. |
| `quarter_turn` | INTEGER | no | The quarter's first month. |
| `revenue_cents` | BIGINT | no | Guided revenue. |
| `margin_bp` | INTEGER | no | Guided operating margin, basis points. |
| `consensus_revenue_cents` | BIGINT | no | The analysts' consensus revenue. |
| `consensus_margin_bp` | INTEGER | no | The consensus margin, basis points. |
| `by_player` | BOOLEAN | no | The player set it (false: the default guidance). |
| `actual_revenue_cents` | BIGINT | yes | Reported revenue. |
| `actual_margin_bp` | INTEGER | yes | Reported margin, basis points. |
| `result` | VARCHAR(8) | yes | `beat`, `inline` or `miss`; null until reported. |
| `price_before_cents` | BIGINT | yes | The share price before the report. |
| `price_after_cents` | BIGINT | yes | The share price after it. |

### share_month

A listed company's month end (25.3): the chart's data. Primary key `(company_id, turn)`. Every month is kept; the state holds the last `public.history_months` (36). Rows are only appended.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | The company. |
| `turn` | INTEGER | no | The month. |
| `price_cents` | BIGINT | no | The month-end share price. |
| `shares` | BIGINT | no | Shares outstanding; market cap is price x shares. |
| `mark` | VARCHAR(16) | no | `listing`, a report's result (`beat`, `inline`, `miss`) or '' for the chart. |

### ceo

An appointed CEO (25.6); the founder is Chair while one serves. The state holds serving CEOs and those ended in the last `ceo.memory_months` (12); an ended one keeps its row.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The company. |
| `person_id` | INTEGER | no | The CEO (no FK). |
| `since_turn` | INTEGER | no | The month appointed. |
| `scopes` | JSON | no | The authority the Chair allows (`config.CEO_SCOPES` keys), a list. |
| `ended_turn` | INTEGER | yes | When the tenure ended; null while serving. |
| `end_reason` | VARCHAR(16) | yes | `replaced` (the board), `dismissed` (the Chair), `left`, or `acquired` (the company was sold, M15r). |
| `low_months` | INTEGER | no | Months of board confidence below `ceo.replace.below`. |
| `price_anchors` | JSON | no | `[[product_id, segment, cents], ...]`: the player's last prices; the CEO moves a price only within `ceo.price_band_pct` of these. |

### ceo_decision

One decision a CEO took (25.6). The state holds the last `ceo.memory_months` (12); indexed on `turn`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The company. |
| `person_id` | INTEGER | no | The CEO (no FK). |
| `turn` | INTEGER | no | The month (indexed). |
| `scope` | VARCHAR(32) | no | The scope it fell under. |
| `text` | TEXT | no | What they did, in words. |
| `mistake` | BOOLEAN | no | A plausible but worse option. |
| `undo` | JSON | no | `[[key, value], ...]`: the action kind and fields that reverse it; `[]` when it cannot be overridden. |
| `overridden_turn` | INTEGER | yes | When the Chair overrode it. |

## Hardware, devices and fabless chips (migration `0031_hardware`, M12b; re-parented after M13's `0030_public_company`)

Assembly plants are the `assembly_plant` kind of `facility` (the three columns above); device, server, equipment and wafer goods are rows of `supply_month` after 2025. Existing saves start with no contracts and no production; M12b's eras the save is past are recorded in `era_arrival` on schedule (future eras at their seeded month).

### production_contract

A contract-manufacturing contract (kind `assembly`, 26.2) or a wafer contract (kind `wafer`, 26.3). The state holds active ones and those ended in the last 24 months.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The company that signed it. |
| `product_id` | INTEGER | no | The device, server or chip product it makes (no FK). |
| `kind` | VARCHAR(16) | no | `assembly` or `wafer`. |
| `supplier` | VARCHAR(32) | no | `hardware.contract.manufacturers` or `chips.contract.foundries` key. |
| `units` | INTEGER | no | A month: units assembled, or wafer starts. |
| `price_millicents` | BIGINT | no | A unit's fee (base x manufacturer x city), or a wafer's price at the foundry_wafer index locked at signing, in exact integer thousandths of a cent (0038_m15r; was FLOAT `price_cents` in 0031). Rounded to cents when a month posts. |
| `signed_turn` | INTEGER | no | The month it was signed; a contract signed before a shortage began keeps full allocation. |
| `end_turn` | INTEGER | no | The last month it covers. |
| `city` | VARCHAR(32) | yes | cities.yaml key where it is made (assembly). |
| `delivered` | FLOAT | no | Units (or wafers) delivered last month after allocation. |
| `used` | FLOAT | no | Units (or wafers) used last month. |
| `charged_cents` | BIGINT | no | Last month's take-or-pay on unused volume (to `6900_general_admin`). |
| `status` | VARCHAR(16) | no | `active` or `ended`. |
| `node` | VARCHAR(16) | yes | M21 (0046_m21, 38.1): a wafer contract at a named process node (a `nodes.yaml` key), priced at the node's market price; null for M12b's wafer of the chip type. |

### production_month

One unit-sale product's month of production (26.2, 26.3), append-only. Primary key (`turn`, `product_id`). The state holds the last month's rows.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `turn` | INTEGER | no | The month. |
| `product_id` | INTEGER | no | The product (no FK). |
| `company_id` | INTEGER FK company | no | Its company. |
| `capacity` | FLOAT | no | Units (chips) it could make this month. Engine and history only; the API shows sources' availability. |
| `units` | FLOAT | no | Units sold (and made: build to order); a chip product's chips sold to the market. |
| `plant_units` | FLOAT | no | Good units from the company's plants. |
| `contract_units` | FLOAT | no | Units from its contracts. |
| `own_chips` | FLOAT | no | The company's own chips used (internal supply at cost, no revenue). |
| `bought_chips` | FLOAT | no | Chips bought at the market price. |
| `internal_units` | FLOAT | no | A chip product: chips its company's devices and servers used. |
| `bom_cents` | BIGINT | no | Bill of materials at the good's index, to `5000_cogs`. |
| `chip_cents` | BIGINT | no | Chips (own at cost, bought at market), to `5000_cogs`; a chip product: its market chips' cost. |
| `assembly_cents` | BIGINT | no | Contract fees and plants' cost per unit run, to `5000_cogs`. Plants' fixed cost posts in phase 6 ("Assembly plant operations", `5000_cogs`). |
| `lost_units` | FLOAT | no | Demand above what it could make, lost to the next-best product. |
| `fab_chips` | FLOAT | no | M23a (0048, default 0): a chip product's chips made in its group's own fabs this month (taken first): their fabs' countries are the chips' origin for tariffs (39.3). |

`5000_cogs` (existing) now carries hardware's cost of goods: the player's from `production_month`, a rival's at its market's `hosting_cents` a unit.

## Executives' pitches and era windows (migration `0032_pitches`, M13b)

Existing saves start with no rows; without a `pitch_policy` row the Holiday spend limit is the default, 5% of cash.

### exec_pitch

A big move an executive proposes (formulas.md 27.1). Every pitch stays: executives' records count them all.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The company. |
| `seat` | VARCHAR(8) | no | The executive's seat (`cpo`, `cro`, `cto`, `coo`, `cmo`, `cfo`) or `ceo`. |
| `person_id` | INTEGER | no | The executive. |
| `turn` | INTEGER | no | The month it was pitched. |
| `kind` | VARCHAR(16) | no | `new_product`, `sunset`, `region`, `research`, `data_centre`, `office`, `plant`, `campaign` or `buyback`. |
| `params` | JSON | no | What approving runs: a category and segment, a product and region, a domain, a facility kind and size, a city, an amount. |
| `title` | TEXT | no | What, in a few words. |
| `why` | TEXT | no | Two or three driver numbers, from what the company can see. |
| `cost_cents` | BIGINT | no | Its cost over `pitch.cost_months` (12): the auto-approve test. |
| `capex_cents` | BIGINT | no | Up-front cost. |
| `monthly_cents` | BIGINT | no | Monthly cost. |
| `hires` | INTEGER | no | People it hires. |
| `unit` | VARCHAR(16) | no | The case's unit: `cents_month`, `cents`, `points`, `people` or `customers`. |
| `low` | BIGINT | no | The low case at 24 months, in `unit`. |
| `high` | BIGINT | no | The high case. |
| `risk` | TEXT | no | The risk, in words. |
| `central` | BIGINT | no | The central case from displayed estimates: a hit reaches it, the same yardstick for every executive. |
| `status` | VARCHAR(16) | no | `pending`, `approved`, `auto_approved` (on Holiday, under the limit), `declined`, `modified` or `lapsed` (still pending at the executive's next quarterly draw). |
| `resolved_turn` | INTEGER | yes | When it was answered. |
| `target_id` | INTEGER | yes | What approving created: a product, unit, facility or office. |
| `baseline` | BIGINT | no | The tracked measure when approved, in `unit`. |
| `outcome` | VARCHAR(16) | yes | `hit` (at or above `central`), `miss` or `too_early`, `pitch.record_months` after approval. |
| `outcome_turn` | INTEGER | yes | When it was scored. |
| `measured` | BIGINT | yes | The tracked measure when scored, in `unit`. |

### pitch_policy

The player's pitch settings per company (27.1).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key. |
| `auto_approve_cents` | BIGINT | yes | The Holiday spend limit; NULL = `pitch.auto_approve_cash_bp` of cash (5%); 0 = always ask. |
| `stop_for_big` | BOOLEAN | no | A Holiday stops for a pitch at or above the limit. |

## Automation (migration `0049_m27a`, M27a)

Existing saves start with no rows, so every area is the player's and they play as before (formulas.md 40.9).

### area_owner

A person who runs an area of a company (formulas.md 40.1). No row: the player manages the area.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key, with `area`. |
| `area` | VARCHAR(32) | no | A `balance.yaml` `automation.areas` key. |
| `person_id` | INTEGER | no | The owner: a seat holder, the CEO, a senior area lead or a subsidiary's CEO; never the founder. |
| `limit_cents` | BIGINT | no | The money limit per decision (40.2): at or above it a decision becomes a proposal. |
| `priority` | INTEGER | no | The order the owner runs its areas in, lowest first (40.3). |
| `since_turn` | INTEGER | no | When it was given (the take-back morale rule, 40.1). |
| `answer_events` | BOOLEAN | no | "Let them answer routine events" (40.5). |
| `allow_bold` | BOOLEAN | no | Press: "allow bold claims" (40.6). |
| `budget_cents` | BIGINT | no | M27b (`0051_m27b`): the area's yearly budget (exploration, lobbying, screening; 40.13); 0 = off. Existing rows: 0. |
| `guardrails` | JSON | no | M27b: the player's guardrails for the area, `{key: value}`; a key not set takes the area's default in `balance.yaml`. Existing rows: `{}`. |

Area owners of a subsidiary of the player's group are rows with the subsidiary's `company_id` (M27b).

### headcount_target

A unit's headcount in one role, which the Hiring owner fills with plans (M27b sub-task 9; migration `0051_m27b`). No row: no target.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key, with `unit_id` and `role`: the player's company or a subsidiary. |
| `unit_id` | INTEGER | no | The unit. |
| `role` | VARCHAR(32) | no | A `roles.yaml` key. |
| `target` | INTEGER | no | Headcount wanted in the role in the unit (1-1,000). |
| `set_turn` | INTEGER | no | When the player set it. |

### area_decision

One line of an owner's month (40.3, 40.4): the visible record and the digest's source. Written once; never changed.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key, with `turn` and `seq`. |
| `turn` | INTEGER | no | The month. |
| `seq` | INTEGER | no | Its order within the company's month (routine events from 10000). |
| `area` | VARCHAR(32) | no | The area. |
| `person_id` | INTEGER | no | The owner. |
| `kind` | VARCHAR(16) | no | `decision`, `mistake` (a visible misstep), `proposal`, `no_time`, `over_budget`, `event` (a routine event answered) or `kpi` (a KPI's month-start value: `text` is its key, `commitment_cents` its value). |
| `text` | TEXT | no | What they did, in words. |
| `commitment_cents` | BIGINT | no | The decision's commitment (12 months' cash cost plus fixed obligations, 40.2), or a `kpi` row's value. |
| `ref_id` | INTEGER | yes | The proposal, pitch or event it concerns. |

### era_window

A player first mover's era window and the baseline its era report compares against (27.3).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `era_key` | VARCHAR(32) | no | Primary key, with `company_id`: `eras.yaml` era key. |
| `company_id` | INTEGER FK company | no | The first mover. |
| `start_turn` | INTEGER | no | The era's arrival. |
| `products` | JSON | no | `[product id, customers, MRR cents]` of each affected product at arrival. |
| `trend` | FLOAT | no | The company's monthly MRR growth over the 12 months before, as a fraction. |
| `demand` | JSON | no | `[category, addressable customers]` at arrival, for each of the era's categories. |
| `reported` | BOOLEAN | no | The era report was sent at the window's end. |

## The founder in public (migration `0033_press`, M14b)

Press moments, public promises, credibility, feuds with rival CEOs, rival CEOs' statements and recent departures (formulas.md 29), plus two side tables for the new hiring fields (29.5). Existing saves start with no rows. The hiring fields are side tables rather than new columns on `search` and `hiring_plan` because migration `0013_rivals` loads and writes those tables through the current models (the same reason as `search_level` and `search_city`). Everything here is public (29.6).

### press_moment

A press moment (29.1). Every moment keeps its row; the state holds the `pending` and `queued` ones and those raised in the last 12 months. Index `ix_press_moment_turn (turn)`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The company in the news. |
| `trigger` | VARCHAR(32) | no | `breach`, `outage`, `layoffs`, `earnings`, `era`, `launch`, `acquisition`, `jab`, `rivalry` or `reminder` (a broken promise's "you said ..."). |
| `turn` | INTEGER | no | The month it was raised. |
| `status` | VARCHAR(16) | no | `pending`, `queued` (its event is set for `event_turn`), `skipped` (over the quarterly cap) or `answered`. |
| `event_turn` | INTEGER | yes | The month its event is shown. |
| `product_id` | INTEGER | yes | The product it concerns. |
| `rival_id` | INTEGER | yes | The rival company it names (`company.id`, no FK). |
| `facts` | JSON | no | `[key, value]` pairs of displayed facts, for the template and the LLM. |
| `tone` | VARCHAR(16) | yes | The answer: `bold`, `measured` or `deflect`. |
| `answered_turn` | INTEGER | yes | When it was answered. |
| `share_bp` | INTEGER | yes | A bold claim: the product's displayed share when it was made, bp. |
| `backfired` | BOOLEAN | no | The bold claim has backfired. |

### press_promise

A public promise (29.2), judged on displayed values only. The state holds every promise.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `company_id` | INTEGER FK company | no | The company that promised. |
| `kind` | VARCHAR(32) | no | `ship`, `beat`, `research`, `no_layoffs` or `no_price_rise`; M48's `commitment` and `guidance`; M49's `promotion` (see the M49 section). |
| `made_turn` | INTEGER | no | When it was made. |
| `deadline_turn` | INTEGER | no | When it is judged. |
| `moment_id` | INTEGER | yes | The press moment it was made in (`press_moment.id`, no FK). |
| `product_id` | INTEGER | yes | Ship, beat, no price rise: the product. |
| `rival_product_id` | INTEGER | yes | Beat: the rival product. |
| `domain` | VARCHAR(32) | yes | Research: the domain. |
| `level` | INTEGER | yes | Research: the displayed lead to reach (M48: a commitment's figure; M49: a promised promotion's person id). |
| `baseline` | INTEGER | no | The displayed value when made (quality or lead). |
| `prices` | JSON | no | No price rise: `[segment, price cents]` displayed when made. |
| `ambition` | FLOAT | no | How ambitious the promise was. |
| `audience` | FLOAT | no | The audience weight `a` when made. |
| `status` | VARCHAR(16) | no | `open`, `kept` or `broken`. |
| `resolved_turn` | INTEGER | yes | When it was kept or broken. |
| `reminder_turn` | INTEGER | yes | A broken promise's "you said ..." month. |

### credibility

A company's public credibility (29.3).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key. |
| `value` | FLOAT | no | Credibility, 0-100. |
| `history` | JSON | no | The last `press.cred_history` changes: `[turn, change, cause in words]`. |
| `fired_turn` | INTEGER | yes | The month `fired` counts, for a layoffs moment. |
| `fired` | INTEGER | no | People fired that month. |
| `staff_start` | INTEGER | no | Staff at the start of that month. |

### feud

The player's founder against one rival's CEO (29.4).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key, with `rival_id`: the player's company. |
| `rival_id` | INTEGER | no | The rival company (`company.id`, no FK). |
| `score` | FLOAT | no | The feud, 0-100. |
| `causes` | JSON | no | Its last changes: `[turn, change, cause in words]`. |
| `rivalry_turn` | INTEGER | yes | When it last reached rivalry. |

### rival_statement

A rival CEO's public statement (29.4). Every statement keeps its row; the state holds the last 24 months. Index `ix_rival_statement_turn (turn)`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key; max(id) + 1 is the next. |
| `rival_id` | INTEGER | no | The rival company (`company.id`, no FK). |
| `person_id` | INTEGER | no | Its CEO. |
| `turn` | INTEGER | no | When it was said. |
| `kind` | VARCHAR(16) | no | `statement` (at its own launch or price cut), `jab` (aimed at the player; opens a moment) or `answer` (to a bold claim that named it). |
| `text` | TEXT | no | What was said. |
| `product_id` | INTEGER | yes | The product it concerns. |

### departure

Someone who resigned or was poached (29.5): the source of a Replace plan once their employment has ended. One row per person (a later departure replaces it); the state holds the last `recruit.replace_window` months (3). Index `ix_departure_turn (turn)`.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `person_id` | INTEGER | no | Primary key: the leaver (no FK). |
| `company_id` | INTEGER FK company | no | The company they left. |
| `role` | VARCHAR(64) | no | `roles.yaml` role. |
| `level` | VARCHAR(16) | no | Their level. |
| `unit_id` | INTEGER | yes | Their unit (`org_unit.id`, no FK); null = the company root. |
| `reason` | VARCHAR(16) | no | `resigned` or `poached`. |
| `turn` | INTEGER | no | The month they left. |
| `name` | VARCHAR(128) | no | Their name when they left, for the Replace plan's words. |

### search_interest

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `search_id` | INTEGER PK FK → search.id | no | The search. |
| `interest` | VARCHAR(32) | no | `interests.yaml` key: candidates with this interest only (29.5). No row: any interest. |

### hiring_plan_detail

A hiring plan's M14b fields (29.5). No row: all null.

| Column | Type | Null | Description |
| --- | --- | --- | --- |
| `plan_id` | INTEGER PK FK → hiring_plan.id | no | The plan. |
| `interest` | VARCHAR(32) | yes | `interests.yaml` key: its searches find candidates with this interest only (a fee per search). |
| `replace_of` | INTEGER | yes | A Replace plan: the leaver it replaces (`person.id`, no FK). |
| `level` | VARCHAR(16) | yes | A Replace plan: the leaver's level; its searches generate candidates at it. |

## Mergers and acquisitions (migration `0034_mna`, M14)

The M&A records keep their fields in a JSON `data` column: each is the frozen record in `backend/tst/sim/mna/models.py` without its key columns, tuples as JSON lists. Saves made before M14 have no rows, so a company that never buys plays as before.

| Table | Key | Columns | Notes |
| --- | --- | --- | --- |
| `rival_listing` | `company_id` | `sentiment` (float) | A listed rival's sentiment S (28.1); its market cap is V_f × S. A row appears in a rival's first listed month (`listed_from` in `incumbents.yaml` / `entrants.yaml`). |
| `company_parent` | `company_id` | `parent_id` | A kept brand's parent (28.5, ADR-0020). No row: an independent company. |
| `mna_target_file` | `acquirer_id`, `target_id` | `data`: `problems` (list of `tech_debt`, `key_person_risk`, `customer_concentration`; **hidden** until diligence or closing), `diligence_turn`, `diligence_done_turn`, `board_bar` (**hidden**), `counter_cents`, `blocked_until` | What one acquirer knows of one target (28.2–28.3). |
| `mna_deal` | `id` | `data`: `acquirer_id`, `target_id`, `price_cents`, `cash_share` (0–1), `made_turn`, `status` (`accepted`, `review`, `blocked`, `refused` (blocked after a review, final), `closed`, `abandoned`, `failed`), `hostile`, `close_turn`, `review_end_turn`, `combined_share`, `market`, `blocked_draw` (**hidden**), `remedy_product_id`, `mode` (`brand`, `integrate`), `resolved_turn`, `loan_cents` | A deal on its way to closing (28.3–28.4). |
| `mna_acquisition` | `deal_id` | `data`: `acquirer_id`, `target_id`, `mode`, `closed_turn`, `price_cents`, `directive` (`grow`, `harvest`, `defend`), `distance`, `cost_before_cents`, `key_people`, `pool_kept`, `let_go`, `departed`, `problems`, `product_ids`, `unit_ids`, `person_ids` (everyone who came over) | A closed acquisition and its integration progress (28.5). |
| `mna_acquired_person` | `person_id` | `data`: `deal_id`, `until_turn`, `brand`, `flight_mult` | An acquired key person during culture clash (28.5); the row goes when clash ends or they leave. |

Rivals now also get a `finance_history` row: their monthly operating result in `op_history`, as the player's, for V_f's trailing margin (28.1). Accounts `1800_goodwill` and `1810_investment_subsidiaries` are new in `accounts.yaml`.

## Modes, scores, rankings and ventures (migration `0035_m15b`, M15b)

Each record keeps its fields in a JSON `data` column: the frozen record in `backend/tst/sim/modes/models.py` without its key columns. Saves made before M15b have no rows: a campaign with no score history, no rankings and no ventures. `save_meta.schema_version` is 35.

| Table | Key | Columns | Notes |
| --- | --- | --- | --- |
| `company_score` | `company_id`, `turn` | `data`: `score` (0–1,000), `value_cents` (market cap if listed, else the displayed value range's midpoint; never V_f), `growth`, `profit`, `leadership`, `reputation` (each 0–1), `revenue_cents` (trailing 12 months) | Every December's snapshot and the month a game ends (30.1). Public inputs only. |
| `game_mode` | `id` (always 1) | `data`: `kind` (`campaign`, `sandbox`, `scenario`), `start_turn`, `scenario` (a `scenarios.yaml` `historical` key), `rivals` (`all`, `half`, `none`), `eras` (`historical`, `seeded`), `result` (`success`, `failure`), `result_turn`, `length` (M37), `challenges` (M51, 63.2: a list of rule keys, empty by default) | How the save plays (30.2–30.3). No row: a standard campaign without challenge rules. |
| `ranking` | `turn`, `kind`, `place` | `data`: `company_id`, `value` (revenue cents, or the list's 0–1 measure) | Each January's lists (30.4): `revenue` (top 50), `places`, `innovative`. |
| `product_quarter_mark` | `product_id` | `data`: `turn`, `quality`, `customers` | A product at the last quarterly reports: the next reports' starting values. Replaced each quarter. |
| `venture` | `company_id` | `data`: `name`, `founded_turn`, `ended_turn`, `outcome` (`exit`), `buyer_id`, `price_cents`, `proceeds_cents` (the founder's share), `kept_cents` (what they kept rather than invest) | A company the player sold (addendum 10). History, the score and the Hall of Fame show each apart. |

Also new: `save_meta.game_state` values `scenario_done` (a historical scenario judged) and `retired` (the founder retired after an exit); the knowledge actions `public_appearance`, `rival_approach` and `rival_diligence` in reveal records of rival CEOs (addendum 11); the `llm_text.kind` value `rival_story` (addendum 12); `mna_target_file.data` gains `counter_exact` (**hidden**), `rounds` and `strikes` (negotiation, addendum 9) and `mna_deal.data` gains `own_remedy_product_id` (addendum 15).

## Small rival startups (migration `0036_m15a`, M15a)

### startup_small

A rival startup's current run of month ends below `rivals.startup.small_staff` people (formulas.md 30.7 V5). At `rivals.startup.small_months` consecutive small month ends it closes (shut down or acqui-hired). No row: not small; the row is deleted when it grows back.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER FK company | no | Primary key: the startup. |
| `since_turn` | INTEGER | no | The first month end of the current small run. |

## The founder's life (migration `0037_founder`, M24)

The founder's own records (formulas.md 32). `founder_life`, `foundation` and `influence` keep their fields in a JSON `data` column: the frozen record in `backend/tst/sim/founder/models.py` without its key columns. Saves made before M24 have no rows: at the next month end their founder starts at stress 20 and every trait at 20. `save_meta.schema_version` is 37.

| Table | Key | Columns | Notes |
| --- | --- | --- | --- |
| `founder_life` | `person_id` | `data`: `stress` (0–100), `visionary`, `ruthless`, `beloved`, `reckless` (0–100 each), `burnout`, `burnout_turn`, `recovered_turn`, `burnouts`, `budget` (this month's energy budget), `rest_turn` (a month off taken at a burnout), `causes` ([turn, change, words] of stress), `trait_causes` ([turn, trait, change, words]), `holiday_months` | Public (32.8). Kept across a serial founder's companies. |
| `personal_entry` | `id` (autoincrement) | `turn`, `person_id`, `memo`, `source` (`secondary`, `dividend`, `exit`, `salary`, `gift`, `grant`), `lines` (JSON list of [account, cents], summing to 0) | The founder's own double-entry book (32.2, ADR-0003), apart from `ledger_entry`: only the `personal_accounts` of `accounts.yaml` (9100 personal cash, 9200 foundation endowment, 9300 personal spending, 9400 personal income), which no company entry may use. Append-only. |
| `foundation` | `person_id` | `data`: `name`, `cause` (`education`, `climate`, `health`, `local`), `created_turn`, `city` (local: a `cities.yaml` key), `region` (the founder's home region when created), `grants_cents` (lifetime), `last_grant_cents`, `last_grant_turn`, `gifts_cents` | 32.3. The endowment is the founder's 9200 balance. |
| `influence` | `company_id`, `region` | `data`: `value` (0–100), `spend_cents` (monthly lobbying), `risk` (**hidden**: the scandal risk), `scandal_turns`, `spent_cents`, `started_turn`, `second_story` (**hidden**: fighting the last scandal brings a second story) | 32.5. The API shows the risk only as an exposure word (low, medium, high) and never `second_story`. |

Also new: company account `6950_lobbying` (expense; monthly lobbying by region; scandal fines post to `6900_general_admin`); `decision_log` payloads carry `holiday` in a turn's `Decisions` (a Holiday month lowers stress); action kinds `sell_founder_shares`, `create_foundation`, `give_to_foundation` and `set_lobbying`; event templates `founder_burnout`, `founder_scandal` and `founder_first_grants` (trigger `founder_life`, effect `founder_step`).

## The founder's own investments (migration `0044_m26`, M26)

The founder's personal investing (formulas.md 37). Each table keeps a frozen record of `backend/tst/sim/founder/investing_models.py` in a JSON `data` column, without its key columns. Money is integer cents; stakes are millionths (ppm) of a startup. Saves made before M26 have no rows: rounds, the index and net worth are recorded from their next month end. `save_meta.schema_version` is 44.

| Table | Key | Columns | Notes |
| --- | --- | --- | --- |
| `startup_round` | `id` | `data`: `company_id`, `turn`, `raised_cents`, `post_cents` (the round's price), `source` (`founded`, `funded`, `venture`, `angel`, `backed`) | Every rival startup's round (15.4), corporate venture investment (31.5) and the founder's cheques (37.2). Public. |
| `angel_stake` | `id` | `data`: `person_id`, `company_id`, `stake_ppm`, `cost_cents`, `from_turn`, `last_post_cents`, `backed`, `founder_known`, `status` (`open`, `acquired`, `listed`, `failed`, `sold`: realised by an estate, M36r), `closed_turn`, `proceeds_cents`, `coi_turn`, `coi_answer` (`disclose`, `conceal`, `found`), `coi_found_turn` (**hidden**: the month a concealed conflict comes out) | The founder's stake in a private startup (37.2). |
| `personal_trade` | `id` | `data`: `person_id`, `company_id`, `turn`, `side` (`buy`, `sell`), `shares`, `price_cents`, `cost_cents`, `filed`, `sensitive_target_id` (the deal in preparation it was ahead of), `risk`, `public_turn`, `investigate_turn`, `gain_cents` (**hidden**: regulatory risk, when the news went public, the investigation's month drawn, the gain), `resolved`, `investigated_turn`, `finding_turn` | Trades of listed shares (37.3). The API shows only `sensitive`, `filed` and an opened investigation. |
| `public_holding` | `person_id`, `company_id` | `data`: `shares`, `cost_cents` | Listed shares held (37.3); for the founder's own company only the shares bought (they sit on its cap table). |
| `family_office` | `person_id` | `data`: `formed_turn`, `manager_id` (a generated person, kept loaded), `mandate` (`conservative`, `balanced`, `aggressive`), `returns` ([turn, return] the last 240 months) | The family office (37.4); its balance is the personal book's 9130. The manager's finance skill is hidden (shown as the revealed range). |
| `wealth_point` | `person_id`, `turn` | `data`: `cash_cents`, `angel_cents`, `public_cents`, `family_office_cents`, `own_stake_cents` | Net worth at each month end (37.5). |
| `market_index` | `turn` | `data`: `level` (1.0 in the first month recorded), `month_return`, `caps` ([company_id, market cap] of every listed company) | The value-weighted market index (37.4), the last 240 months. |
| `founder_network` | `person_id` | `data`: `turn` (the month they left) | People who left the player's companies (37.2), the last `angel.network_size`; their person records stay loaded. |

Also new: personal accounts `9110_angel_investments`, `9120_public_shares`, `9130_family_office` (assets), `9410_investment_gains`, `9430_dividends_received` (revenue), `9420_investment_losses` (expense) in `accounts.yaml`'s `personal_accounts`; `personal_entry.source` adds `angel`, `shares`, `family_office`, `dividends`, `fine`. Action kinds `join_round`, `back_startup`, `trade_shares`, `form_family_office`, `move_family_office`, `set_office_mandate`; event templates `personal_conflict`, `personal_filing`, `personal_investigation`, `personal_finding` (trigger `founder_life`, effect `founder_step` with `disclose`, `conceal`, `accept_finding`, `deny_finding`); RNG stream `personal` (53).

## Exact contract prices (migration `0038_m15r`, M15r)

`production_contract.price_cents` (FLOAT, 0031) becomes `price_millicents` (BIGINT): the unit fee or wafer price in exact integer thousandths of a cent (Codex review 4 finding 8). Existing rows convert once, `ROUND(price_cents x 1000)`. `save_meta.schema_version` becomes 38 (after M24's `0037_founder`).

Also from M15r, without a schema change: a sold company's `board_seat` rows (and their `board_seat_history`) are deleted when the founder founds again; `ceo.end_reason` may be `acquired`; the exit sale's `mna_deal` has `mode` `brand` and an `mna_acquisition` row from the month of the sale.

## The holding company and its subsidiaries (migration `0039_m16`, M16)

### group_ownership

One company's holding of another over a run of turns (formulas.md 31.1; Codex review 4 findings 2 and 3). Group membership, ultimate owners, consolidation and antitrust read it by period: a company is inside its owner's group from `from_turn` (the closing; its lines up to then are opening balances) to `to_turn` (inclusive; a disposal posts then), and inside its owner's owner's group while both hold. A company has at most one open holding. Upgraded saves get an open holding for each kept brand in `company_parent`, from its latest brand closing by that parent; a brand that had already failed is disposed of at the next month end. `save_meta.schema_version` is 39.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER | no | The company held (indexed). |
| `owner_id` | INTEGER | no | Its direct owner. |
| `data` | JSON | no | `from_turn`, `to_turn` (null while held), `book_cents` (the owner's 1810 investment at closing: the company's book equity then), `equity_cents` (the company's equity accounts' balance then, debit positive: the investment now is `book_cents` less the change in the company's equity since), `stake_bp` (10,000 = 100%), `end_reason` (`failed`, `sold`, `spun_off`, `integrated`; null while held). |

### group_holding

The player's holding company (formulas.md 31.2), once formed: a `company` row ("<Name> Holdings", `is_player` true, stage 5, `rival_key` [5, n]) that holds the listing (`public_company`, `guidance`), the board (`board_seat`) and every cap-table holder but the operating company's option pool and grants; the operating company's cap table then holds one `group` entry for the holding company. The IPO chain's `listing` row stays the operating company's history. Events and inbox items for the holding company reach the player's inbox.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER | no | Primary key: the holding company. |
| `data` | JSON | no | `operating_id` (the company it was formed over, the one the player runs), `formed_turn`, `chair_id` (the founder, its Chair). |

### group_stake

A stake the group does not control (formulas.md 31.3, 31.5): bought on the market in a listed rival, a corporate venture investment in a startup's round, or what the group kept of a spin-off. 20–50% is an associate (equity method, `1820`): each month its carrying amount moves by the stake's share of the company's operating result (against `4910`). Under 20% it is a financial investment (`1830`) marked each December to fair value (against `4920`): the stake x the market cap if listed, else x the midpoint of the displayed value range (28.1; never the hidden value).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `owner_id` | INTEGER | no | The group company holding it. |
| `company_id` | INTEGER | no | The company held. |
| `data` | JSON | no | `stake_bp`, `cost_cents`, `carrying_cents` (the owner's balance for it on 1820 or 1830), `from_turn`, `kind` (`market`, `venture`, `retained`), `to_turn` (null while held), `disclosed_bp` (the highest disclosure line crossed: 5%, 10%, 25%). |

### group_mandate

A subsidiary's mandate (formulas.md 31.4): what its CEO runs it for. It sets the directive the subsidiary decides under (grow -> grow, return cash -> harvest, margin -> defend) and the months of costs it keeps before its cash goes up (`group.mandate.*_keep_months`; without a mandate M14's `mna.sweep_months`). Each December its board scores the CEO against it.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER | no | Primary key: the subsidiary. |
| `data` | JSON | no | `kind` (`grow`, `margin`, `return_cash`), `set_turn`, `capex_limit_cents` (0: none), `categories`, `regions` (empty: any), `misses` (Decembers missed in a row), `last_review_turn`, `last_result` (e.g. "missed: revenue growth 12% (target 25%)"), `equity_cents` (its equity balance at the last review: what it paid up since is the change), `proposal` (the board proposes a new CEO). |

### group_pitch

A subsidiary CEO's request to the group for capital (31.4), each quarter on a draw (stream `group`), judged against the mandate; approved, its owner funds it (1810 against the subsidiary's 3000); unanswered by the next quarter, it lapses.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER | no | The subsidiary. |
| `data` | JSON | no | `person_id` (its CEO), `turn`, `amount_cents`, `fits_mandate`, `status` (`pending`, `approved`, `declined`, `lapsed`), `resolved_turn`. |

### group_listing

A company the group listed (formulas.md 31.5): a carve-out (10–40% sold to the public; the group keeps control) or a spin-off (its shares given to the holding company's shareholders: an independent listed rival). Either trades like a listed rival (28.1: V_f x the sentiment in `rival_listing`, which it gets a row in).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `company_id` | INTEGER | no | Primary key: the company listed. |
| `data` | JSON | no | `listed_turn`, `kind` (`carve_out`, `spin_off`), `shares` (shares outstanding at listing, 10,000,000). |

### group_personal_stake

Shares the founder holds in their own name in a spun-off company (31.5): their pro-rata part of what was given out (their share of the holding company x the share distributed), a holding, not cash (M24's book holds cash only).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `person_id` | INTEGER | no | Primary key, with `company_id`: the founder. |
| `company_id` | INTEGER | no | Primary key, with `person_id`: the spun-off company. |
| `data` | JSON | no | `stake_bp`, `turn`. |

### group_transfer_flow

One company of the player's group supplying another (formulas.md 31.6): compute (the buyer's `6300_compute`) or chips (`5000_cogs`). Each month the buyer's spend on the good is supplied in-group: its outside purchase is reversed, the seller's cost is `group.supply_cost` (80%) of it, and the buyer pays the seller the transfer price (`5900_intercompany_purchases` / `4300_intercompany_sales`, both removed in consolidated statements). A flow ends when either company leaves the group.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `data` | JSON | no | `seller_id`, `buyer_id`, `good` (`compute`, `chips`), `kind` (`cost`, `cost_plus`, `market`), `margin` (cost plus; null: `group.cost_plus`), `set_turn`, `unfair_months` (months running more than `group.fairness_band` from market while a company of the flow has minorities), `complaint` (a minority complaint stands: the minority-held company pays `group.complaint_legal` of its revenue a year in legal costs, 6900, and is valued `group.complaint_discount` lower), `complaint_turn`, `trailing` (the transfer price paid at the last 12 month ends: the intra-group share of 31.7's conglomerate discount), `ended_turn`. |

Event template `minority_complaint` (trigger `group`, critical; effect `group_step`: `correct_price` moves the flows under complaint to market, `defend_price` keeps them).

A subsidiary's cap table (`cap_entry`) opens the first time outsiders buy in: its owner's `group` entry for 10,000,000 shares, then `firm` entries for investors who bought a stake (an `investors.yaml` firm drawn on stream `group`) and a `group` "Public float" entry for a carve-out. A buyout removes them.

With minorities (a stake under 100%), a subsidiary's spare cash goes up as a **dividend** to every holder pro rata (its memo "Dividend to shareholders"; the owner's share against its 1810) instead of M14's sweep, and its owner no longer funds its shortfalls.

`group_ownership.data` also carries `rebases` ([turn, stake_bp, book_cents, equity_cents] at each stake change: from that turn the stake and the investment's basis are the rebase's; the investment is `book − stake × (equity now − equity)`), `goodwill_cents` (the goodwill an owner carries for a company passed to it inside the group; null: from the acquisition) and `common_control` (a reorganization: forming the holding company; the group's entry difference is equity, not goodwill). `end_reason` may be `transferred` (a brand passed from the operating company to the holding company).

Also new: company accounts `1820_investment_associates` (asset: 20–50% stakes, equity method), `1830_financial_investments` (asset: stakes under 20% at fair value, marked each December), `3500_non_controlling_interest` (equity: outside holders' share of consolidated subsidiaries, in consolidated statements), `4910_share_of_associates`, `4920_fair_value_gains` and `4930_gain_on_disposal` (revenue type, shown below the operating result as "other gains" and included in the net result), and `4990_nci_share_of_profit` (expense type, consolidated statements only: the outsiders' share of the net result, shown below it; the balance sheet's accumulated result is the owners'). A holding's end posts the owner's 1810 investment and the goodwill it booked out, any cash received in, and the difference to 4930 (a debit is a loss). `company_parent` stays the current direct owner; `group_ownership` is the history. RNG stream `group` (45). Balance keys `group.*` (balance.yaml).

## Prospecting and exploration (migration `0042_m18`, M18)

Each record keeps its dataclass fields in a JSON `data` column (`tst/db/exploration_io.py`). Upgraded saves get their geology at the migration, drawn exactly as a new game of the same seed draws it at turn 0 (stream `geology`). Account `6600_exploration` (expense): everything spent on exploration, expensed as spent; a project's sale posts to `4930_gain_on_disposal`. `save_meta.schema_version` is 42.

### exploration_block

Every block's hidden truth (formulas.md 34.1; ADR-0007). Read by the sim only; the API never reads it.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `region` | TEXT | no | Primary key with `idx`: a regions.yaml key. |
| `idx` | INTEGER | no | The block's index in its region, 0 to `geology.blocks_per_region` - 1. |
| `data` | JSON | no | `depth_m` (to the top of the ore; every block has one), `true_commodity` (a geology.yaml key, null: nothing), `true_kind` (hard_rock, brine, placer), `true_tonnage_mt`, `true_grade` (a fraction of ore), `true_recovery`, `true_infra_km`, `true_difficulty` (permitting, x the region's years), `true_sensitivity` (community, 0-1). |

### exploration_supplier_licence

A supplier's exploration licence (34.4): from game start, or from buying a project. Public.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `region` | TEXT | no | Primary key with `block`. |
| `block` | INTEGER | no | The block's index. |
| `data` | JSON | no | `supplier` (M17's suppliers.yaml key), `name`. |

### exploration_desk_study

A desk study of one commodity in one region (34.2).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER | no | The group company that ran it. |
| `data` | JSON | no | `region`, `commodity`, `start_turn`, `done_turn` (the month it reports), `factor` (the team's reading factor: hidden, it would reveal skill; never sent to the API), `bands` (one of low, medium, high per block in index order once done; empty while it runs). |

### exploration_project

A licensed block and its pipeline (34.2-34.3). Revealed results, plus one hidden field.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER | no | The group company exploring. |
| `data` | JSON | no | `region`, `block`, `licence_turn`, `expires_turn` (first month without the licence), `renewals`, `status` (active, permitted, refused, sold, relinquished, lapsed), `commodity`, `stage` (running now), `stage_start`, `stage_due`, `holes_left`, `paused_until` (an accident), `spent_cents`; survey `reading` (none, weak, strong) and `kind`; sampling `sample_center` and `sample_hw` (log grade, half-width at the stated confidence); estimate `category`, `est_holes`, `est_grade_center`/`_hw`, `est_tonnage_center`/`_hw` (log Mt), `est_turn`; the latest study's `level`, `capex_center`/`_hw` (log dollars), `opex_center`/`_hw` (log dollars a tonne of product), `recovery_center`/`_hw`, `npv_lo_cents`, `npv_mid_cents`, `npv_hi_cents`, `study_turn`; permitting `permit_start`, `hidden_due_turn` (the decision month, drawn from the block's hidden difficulty: never sent to the API), `benefit`, `pushes`, `protest_turn` (the month an open protest event is shown), `protests`, `permit_turn`; sale `sold_to`, `sale_cents`; `ended_turn`. |

### exploration_hole

A drill hole's assay (34.2): public once drilled; never changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `project_id` | INTEGER | no | Primary key with `n`. |
| `n` | INTEGER | no | The hole's number within the project, from 1. |
| `data` | JSON | no | `turn`, `assay` (a fraction of ore), `factor` (the team's range factor when drilled: hidden), `cost_cents`. |

## Mining operations (migration `0043_m19`, M19)

Each record keeps its dataclass fields in a JSON `data` column (`tst/db/mining_io.py`). A mine is also a `facility` row of kind `mine` (balance.yaml `facility.kinds.mine`, module `mining`): owner, region, capacity (t a year, rounded), status, the staffing unit and the study's capex estimate; the generic capex, depreciation, operating cost and sale skip it. A founded subsidiary is a `company` row (`is_player` false, no personality, `rival_key` (6, n)) with its parent in `company_parent` and its holding in `ownership`. New accounts: `1520_mineral_properties` (asset: a mine's capex as paid and its project's capitalized exploration spend, less depletion, write-offs and stakes sold), `2610_asset_retirement_obligation` (liability: reclamation provisioned a tonne from first output, paid after closure; 2600 is SAFEs'), `4400_revenue_commodities` (revenue: a mine's spot, contract and offtake sales), `6750_depletion` (expense: units-of-production depletion and closure write-offs), `6960_royalties` (expense: royalties and a state partner's share of the cash margin). `save_meta.schema_version` is 43.

### mine

A mine (formulas.md 35.2-35.4), by its facility's id. The hidden_* fields are true values (ADR-0007): read by the sim only; the API never reads them.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key: the mine's facility id. |
| `company_id` | INTEGER | no | The group company that owns it. |
| `data` | JSON | no | `project_id` (M18's project), `region`, `block`, `commodity` (geology.yaml key), `subtype` (open_pit, underground, brine), `level` (the study it was built on), `capacity_t` (product a year at the design grade), `design_grade`, `design_recovery` (the study's centres), `ordered_turn`, `ready_turn` (first production month), `estimate_cents` (the study's capex for this capacity), `hidden_overrun` (share over the estimate, hidden until revised), `hidden_ore_mt`, `hidden_grade`, `hidden_recovery` (the deposit's truth), `status` (building, producing, care, restarting, seized, closed), `revised_cents` (the whole capex once revised; null before), `capex_paid_cents`, `moved_cents` (exploration spend capitalized at the build), `depleted_cents` (1520 credited: depletion, write-offs, a state stake), `ore_mined_mt`, `product_t`, `first_output_turn`, `buyer_id`, `price_kind`, `margin` (group sales at the transfer price; null buyer: spot), `safety` (low, normal, high), `aro_cents`, `aro_paid_cents` (reclamation provisioned and paid), `closed_turn`, `close_reason` (depleted, chosen, sold_to_state, seized, sold), `below_months` (months running under the all-in cost), `crash_turn`, `crash_answered`, `care_since`, `restart_due`, `stopped_until` (no output through this month: an investigation, consultation or blockade), `accident_turn`, `accidents`, `protest_turn`, `protests`, `benefit` (a community benefit agreement), `state_share` (a state partner's stake), `ban_until` (an export ban's last month), `takeover_turn`, `arbitration_due`, `seized_book_cents`; `*_turn` fields of an open event are the month it is shown; `history` (the last 24 months, each `[turn, output_t, grade, price_usd_t, cost_usd_t, revenue_cents, margin_cents, energy_mwh, power_cents]`: revealed as mined; M32 added the last two, the energy part of variable cost / the reference price and that energy at the grid price; older rows have seven). |

### mine_deal

A sale a mine signs as seller (35.3).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `mine_id` | INTEGER | no | The mine. |
| `data` | JSON | no | `kind` (contract: a fixed price; offtake: a collar around the price at signing), `buyer`, `signed_turn`, `end_turn` (last month covered), `volume_t_year`, `signing_usd_t`, `floor_usd_t`, `ceiling_usd_t`, `delivered_t`, `last_usd_t`. |

### mine_rival_bid

A rival miner's bid for a group project or mine (35.5), open three months.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER | no | The group company holding the asset. |
| `data` | JSON | no | `supplier` (suppliers.yaml key), `project_id` or `mine_id`, `cents`, `turn`, `expires_turn`, `status` (open, accepted, declined, lapsed). |

## Refining and wafers (migration `0045_m20`, M20)

A refinery is a `facility` row of a refinery kind (`silicon_smelter`, `poly_plant`, `poly_plant_semi`, `wafer_plant`, `li_converter`, `co_refinery`, `ree_separator`, `byproduct_recovery`; formulas.md 36.1); its `capex_cents` is the true capex with the hidden overrun, never sent to the API. Each record below keeps its dataclass fields in a JSON `data` column (`tst/db/refining_io.py`). Account `4410_materials_sales` (revenue): refined goods and wafers sold at spot or under contract; refineries' inputs, power and operations post to `5000_cogs`; supply between two group companies uses M16's `4300`/`5900`. RNG stream `refining` (51). Balance keys `refining.*` and `facility.kinds.<refinery kinds>`. Existing saves have no refineries. `save_meta.schema_version` is 45 (re-parented after M19's `0043_m19` and M26's `0044_m26`). Own-group mines (M19) feed refineries: `mine_fed` and `mine_protected` on a refinery.

### refinery

A refinery's own state beside its facility row (36.1-36.4).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `facility_id` | INTEGER | no | Primary key: the plant's `facility.id`. |
| `company_id` | INTEGER | no | The owner. |
| `data` | JSON | no | `recipe` (a `refining.recipes` key), `estimate_cents` (the quoted capex the player saw), `host_id` (a by-product line's host plant), `curb_until` and `curb_run` (a power curb's last month and the share of capacity run), `stop_until` (an incident's stop and investigate: the last month at zero output), `incident_turn` (an open incident event's month), `incidents`, `last_depreciated_cents` (the facility's accumulated depreciation at the last month, for the month's charge), `mine_fed` (input units the group's mines supplied this month, in place of spot), `mine_protected` (last month's: input that keeps 100% allocation this month), `month` (the latest month: `turn`, `output`, `capacity`, `yield_`, inputs from `input_group`/`input_contract`/`input_spot` and `input_short`, `input_cents`, `power_cents`, `power_index` (M32: the grid multiple), `energy_mwh` (M32: output x the recipe's MWh a unit), `other_cents`, `fixed_cents`, `depreciation_cents`, `staff_cents`, output `to_group`/`to_contract`/`to_spot`, `revenue_cents`, `market_cents` and `unit_cost_cents` a unit), `history` (`[turn, output, unit cost, market price]` for the last `refining.history_months`). |

### refining_deal

A refinery contract (36.1): buy an input or sell an output at the signing month's price.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER | no | The company. |
| `data` | JSON | no | `side` (`buy`, `sell`), `good`, `signed_turn`, `end_turn` (the last month covered), `monthly_volume` (volume units a month), `price_cents` (cents a unit), `taken` (so far), `last_taken` (last month), `charged_cents` (a buy contract's take-or-pay so far), `status` (`active`, `ended`). |

### refining_supply

The latest month's own-group supply lots (36.1-36.2), replaced each month.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the lot's order. |
| `data` | JSON | no | `turn`, `facility_id` (the plant), `seller_id`, `buyer_id`, `good`, `volume`, `unit_cents` (the transfer price), `market_cents`, `product_id` (a wafer lot's chip product; null for commodities), `taken` (what the buyer used after production; the rest sold at spot). |

## Fabs and process nodes (migration `0046_m21`, M21)

A fab is a `facility` row of kind `fab` (module `fabs`; formulas.md 38.2): `capacity` is wafer starts a month; `capex_cents` is the true capex with the hidden overrun, never sent to the API; `ready_turn` is the month shown as ready (a future node: its window's midpoint, never the drawn month). Its own state is in `fab`, the dataclass fields in a JSON `data` column (`tst/db/fab_io.py`). A wafer contract may name a node (`production_contract.node`). Account `4420_foundry_sales` (revenue): spare wafer starts sold as foundry slots; a fab's fixed running cost, materials and power post to `5000_cogs`, its depreciation to `6700` (each capex part from the month it went live, over `facility.kinds.fab.life_months`). Process nodes, future nodes' windows and rival foundries are data (`nodes.yaml`), their timeline a pure function of the seed (nothing stored). RNG stream `fab` (54); future nodes' months on `era_window` (31) at keys 1000 + j. Balance keys `fab.*` and `facility.kinds.fab`. Existing saves have no fabs and no node contracts. `save_meta.schema_version` is 46.

### fab

A fab's own state beside its facility row (38.2).

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `facility_id` | INTEGER | no | Primary key: the fab's `facility.id`. |
| `company_id` | INTEGER | no | The owner. |
| `data` | JSON | no | `node` (a `nodes.yaml` key), `estimate_cents` (the quoted capex the player saw), `build_months` (construction), `duv` (7 nm by DUV), `tools` (EUV tools it needs) and `tools_turn` (their arrival), `live_turn` (when it may start, or started, production), `yield_`, `months_run` (months of production at its node), `parts` (`[{cents, live_turn}]`: capex that has gone live, each depreciating from its month), a conversion's `upgrade_node`, `upgrade_ready`, `upgrade_started`, `upgrade_cents` (with its hidden overrun) and `upgrade_paid_cents`, `month` (the latest month: `turn`, `available`, `own` and `sold` starts, `yield_`, `reliability`, `depreciation_cents`, `fixed_cents`, `materials_cents`, `power_cents`, `energy_mwh` (M32: starts run x the node's MWh a start), `outage_starts` (M32: starts lost to a grid outage), `staff_cents`, `revenue_cents`, `slot_price_cents`, `market_cents`, `cost_per_start_cents`, `customers` as `[name, starts]`), `history` (`[turn, yield, use, cost a start, market price]` for the last `fab.history_months`). |
## Geopolitics and export controls (migration `0047_m22`, M22)

Countries, blocs, export controls and tariffs are data (`countries.yaml`, `export_controls.yaml`, `tariffs.yaml`; formulas.md 39), the same on every seed; `cities.yaml` gains `country` on every city. What play adds lives in `geo_record`, one row a record (`tst/db/geopolitics_io.py`). Accounts `5100_tariffs` and `5110_local_partner_share` (expense, cost of revenue). RNG stream `geopolitics` (55). Balance keys `geopolitics.*`. Existing saves have no records; history applies to them from data. `save_meta.schema_version` is 47 (re-parented after M21's `0046_m21`). Never stored ahead of its month: a seeded tension month, an escalation's rule and a détente's suspension are added in phase 12 for the next month only.

### geo_record

Every geopolitical record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `tension` (`turn`, `value` 0-100, `shock` `none`/`escalation`/`detente`: seeded months after 2025), `seeded_rules` (`rule_key` an export_controls.yaml `seeded` key, `start_turn`, `end_turn`), `suspensions` (`rule_key`, `start_turn`, `end_turn`: a seeded détente's), `licences` (`id`, `company_id`, `product_id`, `rule_key`, `country`, `requested_turn`, `decide_turn`, `status` `pending`/`approved`/`denied`/`expired`/`grey`, `until_turn`), `variants` (`product_id`, `turn`: a compliant variant's launch), `entity_listings` (`company_id`, `actor` a country or bloc, `turn`, `reason`), `sites` (`kind` `company`/`facility`, `id`, `country`, `local_partner`), `exits` (`product_id`, `region`, `segment`, `remaining` customers in closed destinations still on the books, `share` the blocked share last month), `geo_notices` (`turn`, `company_id`, `template_id`, `rule_key`: what a geopolitical event's {rule} names); M23a, appended so earlier rows keep their numbers: `relations` (`counterparty` a supplier, manufacturer or foundry key, `traders:<good>`, `refining:<good>` or a buyer's name; `score` 0-1 as of `turn`, recovering contracts.relationship_recovery a month; `breaks`), `foundry_contracts` (`id`, `fab_id` the fab's facility, `company_id` its owner, `customer` a rival designer's name, `monthly_starts`, `price_cents` a start, `signed_turn`, `end_turn`, `delivered` last month's starts, `status` `active`/`ended`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## M25: files beside the saves (not tables)

`saves/profiles/<profile>.json` (M25 section 2, `tst/profile/store.py`): the player profile's achievements across every save; the profile is `TST_PROFILE` (default `default`). Written atomically under a lock after each committed turn and player action; never read by the sim and never part of a save. Keys: `version` (1), `profile`, `earned` (`{achievement key: {save, company, turn, date_label, earned_at (UTC ISO), seen}}`; `seen` is false until its toast has shown), `watch` (`{save slug: {downturn_from}}`: the month a running downturn began, for "a downturn without layoffs"). Sandbox and modded games add nothing. Achievements are defined in `backend/data/achievements.yaml` (key, title, description, kind, threshold or param, hidden), validated at startup and not hashed into saves.

`saves/mods/<name>.yaml` (M25 section 3, `tst/mods/store.py`): a named mod: `mod_format` (1), `description`, `files` (`{data file: changed values only}`, in each file's own shape; lists of records match by `key`, `id` or `name`). A new game started with it records `save_meta.mod_name`, `mod_hash` and `mod_overlay`.

`backend/data/advisor.yaml` (M25 section 1): the Explain panel's and Ask why's settings (`explain.history_months`, `events_months`, `drivers_named`; `ask.max_question_chars`, `max_answer_words`). Not game data and not hashed. Ask why's calls go to `llm_call_log` with `purpose` `explain`.

## Commodities, offtake and regional power (migration `0041_m17`, M17)

The twelve commodities (`commodities.yaml`; `quartz_hp`, `silicon_metal`, `polysilicon`, `gallium`, `germanium`, `copper`, `tin`, `tantalum`, `cobalt`, `lithium_carbonate`, `ndpr_oxide`, `neon`) and power by region (`power_<region>`, North America 1.0) are rows of `supply_month` (formulas.md 33.1, 33.5): `price_index` is a commodity's price over its 2010–2019 mean (a power row's index against North America), `base` the trend under a shock, `change` 0, and `shock_turn`, `shock_months`, `shock_rise`, `shock_allocation` and `shock_kind` the latest seeded shock after 2025 (a history row carries the history's shortage: its first month and the share). History to December 2025 comes from `commodities_history.yaml` and `power_history.yaml`, never the table. RNG stream `commodity` (47). Balance keys `commodity.*`, `offtake.*` and `power.*` (balance.yaml).

### commodity_deal

A company's commodity contract or offtake agreement (formulas.md 33.3). Prepayments sit in the existing `1200_prepaid` account until drawn against purchases.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `company_id` | INTEGER | no | The buyer (indexed). |
| `data` | JSON | no | `kind` (`contract`: a fixed price for 6–36 months, take-or-pay on the unused volume at the end; `offtake`: 3–10 years with a supplier inside a collar, take-or-pay each month), `good`, `supplier` (suppliers.yaml key; offtakes), `signed_turn`, `end_turn` (the last month covered), `volume_year` (volume units a year), `signing_price`, `floor` and `ceiling` (the collar, the good's price unit; a contract's are its price), `prepaid_cents` and `prepaid_left_cents` (paid at signing, and not yet drawn), `status` (`active`, `ended`, `breached`), `taken` (volume taken so far), `last_taken` and `last_price` (last month's), `hedge_cents` (cost of goods saved against spot so far; negative when the deal cost more), `charged_cents` (take-or-pay so far), `closed_turn`. |

## M23a: v3 integration (migration `0048_m23a`)

`production_month.fab_chips` (above) is the only new column; `save_meta.schema_version` is 48. New `geo_record` kinds: `relations` and `foundry_contracts` (above). New fields inside existing JSON `data` columns (absent in older saves: their defaults):

- `fab.data.month.group`: `[[company_id, starts, transfer_cents, market_cents], ...]`, the month's starts by group company (31.6: a sister company pays the transfer price, 4300/5900); `fab.data.month.contracted`: starts sold under foundry contracts (part of `sold`).
- `refining_supply.data.fab_id`: a lot of substrate wafers for a group fab's starts (null for chip products' wafer starts and commodities).
- `company` sites (`geo_record` `sites`) now also record a country chosen when founding a subsidiary or ordering a fab or refinery.

Accounts: none new (termination fees post to `6900_general_admin`; border tariffs on intra-group chips to `5100_tariffs`). Balance keys `contracts.*`, `geopolitics.rivals_controlled`. Data: `export_controls.yaml` `rival_variants`, `entrants.yaml` `region` and `quality` (Huawei Ascend), `countries.yaml` rivals' `Huawei Ascend: china`.

## M23r: Codex review 6 fixes (no migration)

No new table or column; `save_meta.schema_version` stays 48. Changed fields inside existing JSON `data` columns:

- `exploration_project.data.depleted_mt`: ore the project's closed mines took from the deposit, cumulative (a rebuilt mine starts here); `exploration_project.data.capitalized_cents`: the project's spend already moved to 1520 with its mines (capitalized once). Both absent in older saves (0): a rebuild there reads the latest closed mine's cumulative `ore_mined_mt` and the sum of the closed mines' `moved_cents`.
- `geo_record` `foundry_contracts`: `price_millicents` (integer thousandths of a cent a start) replaces M23a's float `price_cents`; an older save's `price_cents` is converted on load (half to even).

A facility transfer (`group.assets.move_facility`) now also moves the fab's foundry contracts (`company_id`), and staffing a group facility with another group company's unit moves that unit and its active people to the facility's owner (`org_unit.company_id`, `employment.company_id`).

## A living world (migration `0050_m28`, M28)

Chain companies (miners, refiners, gas companies and foundries; formulas.md 41.1) are rows of `company` from January 2026, with a `company_rival_key` of `[7, position]` (position in `chain_companies.yaml`'s companies, then one "other producers" company per good). Everything else the living world adds lives in `world_record`, one row a record (`tst/db/world_io.py`). No new account: chain companies post to `4400_revenue_commodities` (foundries `4420_foundry_sales`), `5000_cogs`, `6900_general_admin` (fixed costs), `6700_depreciation`/`1510`, `7000_interest`, `1500_ppe`, `2500_debt`, `3000_common_equity`; China's catch-up research to `6500_research_development` against a grant in `4900_other_income`; a rival's purchase to `1810_investment_subsidiaries`. A rival owning another company is an `ownership` row (the M16 model) with its owner a rival. RNG stream `world` (57). Balance keys `world.*`. Data: `chain_companies.yaml`. `save_meta.schema_version` is 50 (re-parented after M27a's `0049_m27a`). Existing saves have no records; a save past January 2026 starts its world at its next month.

### world_record

Every living-world record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `chain_companies` (`company_id`, `key` the data key or `other_<good>`, `index` the stable key's position, `country`, `region`, `executives` [[role, name], ...] the CEO first, `ceo_since`, `insolvent_months`, `is_other`, `revenue_cents` and `costs_cents` last month's, `ebitda` the last 12 months' cents), `world_facilities` (`id`, `company_id`, `good`, `country`, `region`, `capacity` units a year, `cost` the cost position 0-1 (hidden: the API shows its third), `status` `building`/`live`/`mothballed`/`closed`, `ordered_turn`, `ready_turn`, `capex_cents`, `depreciated_cents`, `below_months`, `above_months`, `mothballed_turn`, `closed_turn`, `output` last month's units), `world_goods` (`good`, `turn`, `capacity`, `supply` (normal running), `demand`, `player_supply`, `player_demand`, `factor` the balance factor the next month's price takes, `prices` the last 12 months' in dollars a unit, `contracted` rivals' offtakes a year, `output` actual output a year, `short_months`), `region_cycles` (`region`, `turn`, `level`, `phase` `none`/`recession`/`boom`/`global`, `phase_start`, `phase_months`, `depth`, `multiplier`, `previous`; hidden: never in the API), `world_news` (`id`, `turn`, `kind`, `message`, `company_id`, `other_id`, `region`, `good`; the last `world.news_months`), `rival_deals` (`id`, `agreed_turn`, `buyer_id`, `target_id`, `price_cents`, `kind` `vertical`/`horizontal`, `status` `review`/`closed`/`blocked`, `close_turn`, `share` the antitrust test's combined share, negative while a review that will block runs), `rival_mandates` (`company_id`, `owner_id`, `kind` `grow`/`margin`/`cash`, `set_turn`), `world_offtakes` (`id`, `buyer_id`, `seller_id`, `good`, `volume` units a year, `start_turn`, `end_turn`), `world_bids` (`id`, `rival_id`, `turn`, `price_cents` a share, `status` `open`/`accepted`/`rejected`/`lapsed`; the rival's valuation is never stored), `china_lags` (`foundry`, `turn`, `behind` generations, `reached` [[node, turn], ...] after 2025, `binding`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Family and succession (migration `0053_m36`, M36)

The player's family (formulas.md 45). Family members are rows of `person` (role `family` while outside any company, level null; a child who joins a company takes the role and level of the job; an old founder who hands over becomes role `board_member`, `is_founder` false, and the heir `is_founder` true). A person row's `role`, `level` and `is_founder` are now updated when they change (they were written once before; no existing flow changed them). The player's view of each member is a `reveal_state` row like anyone's. Two tables, JSON like M24's (`tst/db/family_io.py`); a game with Family set to none has no rows. No new account: education, counselling, gift and estate tax and the trust's fees are personal spending (`9300_personal_spending`, sources `education`, `family`, `gift_tax`, `estate`, `trust`); a divorce's settlement and an inheritance move balances between two personal books (Dr 9300 / Cr the account in one, Dr the account / Cr `9400_personal_income` in the other; sources `settlement`, `estate`). Cap-table holders: a divorced partner is a `person` holder; the family trust, shares given to the foundation and a private estate's buyers are `group` holders named `Family trust`, `Foundation` and `Estate sale buyers`. RNG stream `family` (59). Balance keys `family.*` and `estate_tax.*`. Data: `events/family.yaml`. `save_meta.schema_version` is 53 (re-parented after M31's `0052_m31`).

### family

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key: the first head's person id (never changes). |
| `data` | JSON | no | `setting` (`partner`/`children`), `head_id` (the player's founder), `created_turn`, `family_time` (energy a month), `relationship` (0-100 with the head's partner), `partner_since`, `married`, `marriage_asked`, `low_months` (months below `family.divorce_below`), `strain_turn`, `strain_until` (a promise of more time), `next_index` (the next member's stream key), `step_back_delays`, `step_back_open`, `succession_open` (`choice`/`health`/`board` while the choice is open), `head_mode` (`founder`/`family_head`), `adviser_id`, `adviser_seat_id`, `opinions` [{`turn`, `subject` `proposal`/`pitch`/`one_off`, `subject_id`, `title`, `stance` `support`/`oppose`, `text`, `overruled`}], `generations` [{`person_id`, `from_turn`, `to_turn`, `legacy`, `how`}], `lifetime_gifts_cents`, `gift_tax_cents`, `estate_tax_cents`, `trust_turn`, `foundation_share_cents`, `control_losses`, `had_control`, `notes` [{`turn`, `kind`, `text`}]. All public (45.9). |

### family_member

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `person_id` | INTEGER | no | Primary key: the member's `person.id`. |
| `data` | JSON | no | `relation` (`partner`/`child`/`ex_partner`), `member_index`, `head_id` (the head when they joined), `joined_turn`, `parent_ids`, `closeness` (a child's, 0-100), `school` (`standard`/`elite`), `university` (`none`/`standard`/`top`), `degree`, `mba`, `mba_turn`, `milestones` (ages passed), `mentored`, `company_id`, `company_turn`, `seats_held`, `own_way` (`rival`/`founded`), `left_turn`. Never potential or hidden traits (they are the person's, hidden as for anyone). |
## Platforms and ecosystems (migration `0052_m31`, M31)

Platforms (formulas.md 44, ADR-0021) live in `platform_record`, one row a record (`tst/db/platforms_io.py`). Accounts `4150_platform_fees` (revenue: a store owner's fees on other companies' app sales, and an own OS's licence from other makers) and `5150_platform_fees` (expense, cost of revenue: store fees on app sales, Android's licence a device unit, an own OS's licence); between companies of the player's group the pair is `5900_intercompany_purchases` / `4300_intercompany_sales`, which consolidation removes. Fees post from `platforms.fees_from` (January 2010): to 2025 as a cash-neutral gross-up (5150 against 4000), from 2026 against cash with a "Store price calibration" revenue entry; licences from `platforms.start` (January 2026). RNG stream `platforms` (58). Balance keys `platforms.*`. Data: `platforms.yaml` (historical platforms, regional user shares by year to 2025 from StatCounter, fee schedules, dated rules, developers by year, app counts, standards and open-source cases, each with its source) and the `os` pseudo-category in `categories.yaml` (`pseudo: true`, no markets; loaded into `GameData.pseudo_categories`, not `categories`). Event templates in `events/platforms.yaml` (trigger `platforms`; effect `platform_step`). `save_meta.schema_version` is 52. Existing saves have no records; the historical platforms materialise in their next month. Never stored: a gatekeeper's review chance or draw, or an appeal's chance (drawn on its answer month).

### platform_record

Every platform record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `platforms` (`id` the platforms.yaml position, or 100+ for one founded in play; `key`, `name`, `store`, `kind` `device`/`developer`, `owner_id` a company id or null for an owner outside the game, `owner_label`, `regions`, `launched_turn`, `ended_turn`, `historical`, `product_id` the OS or developer product it is built on, `licensable`, `licence_cents` an own OS's licence a unit (null = not offered), `side_loading`, `fee` the owner's standard fee after 2025 (null = the data's), `strictness` `lenient`/`standard`/`strict`, `self_pref` `off`/`mild`/`strong`, `anti_steering`, `tools` T_p, `open_turn`), `platform_regions` (`platform_id`, `region`, `users` share of the region's device users (a developer platform's: of its category's customers), `dev_share` share of developer attention, `catalogue` C_p in developer-months, `goodwill` G_p, `rest` its share of the devices not modelled in the game, from 2026), `device_runs` (`product_id`, `platform_id`, `since_turn`, `previous_id`, `previous_share` customers still on the previous platform), `platform_listings` (`product_id`, `platform_id`, `region`, `status` `listed`/`removed`/`appealing`/`regulators`, `since_turn`, `until_turn` an answer's month, `lost` customers lost while removed, `winback_until`, `event_id`; no row = listed), `platform_reviews` (`turn`, `product_id`, `platform_id`, `action` `rejected_update`/`fee_dispute`/`removal`; a year kept), `open_sources` (`product_id`, `turn`, `base_customers`, `closed_turn`), `standards` (`id`, `key`, `category`, `label`, `formats` [a, b], `sponsors` [platform id or null, ...], `adoption` share on the first format, `started_turn`, `winner`, `tipped_turn`, `historical`), `product_standards` (`product_id`, `standard_id`, `format`, `adopting_until`), `steering_products` (`product_id`: the player's apps that link to pay outside), `rival_stores` (`platform_id`, `region`, `name`, `rate`, `opened_turn`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Old history summarised (migration `0054_m30`, M30)

Past a retention window (`balance.yaml` `retention`) old history rows are summarised, not lost, at each month's commit for the months that just left the window (`tst.db.history`); migration `0054_m30` thins an existing save once to its current month. The engine reads none of these rows back, so a game plays exactly as before.

- `turn_snapshot` rows older than `retention.snapshot_months` keep the quarter's last month (March, June, September, December), every month of the company's first year (from `company.founded_turn`), and every month that set a new high of `arr_cents` or `headcount` (the Hall of Fame's peaks, which are therefore unchanged). History and Finance charts show the older years quarterly.
- `turn_log` rows older than `retention.log_months` become counts in `turn_log_summary`, a whole year at a time.
- World news leaves the state after `world.news_months` (unchanged); items of the `retention.major_news` kinds go to `world_news_archive` as they leave, and World news lists them after the state's.
- Closed candidates' records (M45, no migration): each June (half a year from the December backup), a person who was only ever a candidate (not a founder, not in the state, named by no row but their own `candidate`, `offer` and person records), whose candidacy closed more than `retention.candidate_people_months` ago, loses their `person_skill`, `person_personality`, `person_hidden`, `person_interest`, `person_tag`, `person_tag_reveal`, `person_reveal`, `person_profile_reveal`, `person_state`, `person_city` and `candidate_relocation` rows (`tst.db.history.prune_candidates`, at most 1,500 people a June, the longest-closed first, read from the backlog a chunk at a time; 3,000 until M62's timing fix). The `person`, `candidate` and `offer` rows stay, so the Timeline's names and the hiring history are unchanged; nothing reads the removed rows back.
- Indexes for the screens' and loads' queries: `ix_turn_snapshot_company_turn (company_id, turn)`, `ix_candidate_status (status)` (a load reads the open candidates among every one ever made) and `ix_person_is_founder (is_founder)`.

### turn_log_summary

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | Row id. |
| `year` | INTEGER | no | Game year, 0 = 2010. Index `ix_turn_log_summary_year`. |
| `company_id` | INTEGER | yes | The company the items concerned; null for world-level items. No FK. |
| `kind` | VARCHAR(64) | no | `turn_log.kind`. |
| `items` | INTEGER | no | How many `turn_log` rows of that year, company and kind there were. |

### world_news_archive

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER PK | no | The World news item's own id. |
| `turn` | INTEGER | no | The month it was published. |
| `kind` | VARCHAR(32) | no | Its kind, one of `retention.major_news`. |
| `message` | TEXT | no | Its text. |
| `company_id` | INTEGER | yes | The company it is about (no FK). |
| `other_id` | INTEGER | yes | The other company it links to (no FK). |
| `region` | VARCHAR(64) | yes | The region it links to. |
| `good` | VARCHAR(64) | yes | The good it links to. |

## Regulation with teeth (migration `0055_m34`, M34)

Regulation (formulas.md 48) lives in `regulation_record`, one row a record (`tst/db/regulation_io.py`). History's designations, cases, fines and rulings to 2025 are `regulation.yaml`'s (regulators with their region, part and strictness by year; regimes with their users and money thresholds, duties, fine caps and periodic penalties; designations; cases with dated stages, fines in their currency and outcomes; precedents; each value with its source), read by `tst.sim.regulation.data`, never rows: a game posts and logs nothing for them. The model starts at `regulation.start` (January 2026). Account `6970_fines` (expense): regulators' fines, settlements and periodic penalties (an annulled fine returns there). Compliance work posts to `6900_general_admin`. Platforms gain `regulated` rows (below). RNG stream `regulation` (62). Balance keys `regulation.*`. Event templates in `events/regulation.yaml` (trigger `regulation`; effect `regulation_step`). `save_meta.schema_version` is 55. Existing saves have no records. Never stored: an opening's chance or draw, an outcome's chance (drawn in its range when decided).

### regulation_record

Every regulation record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position. |
| `kind` | VARCHAR | no | The collection: `designations` (`regime`, `company_id`, `from_turn`, `duties_from`; the model's, history's are data), `designation_warnings` (`regime`, `company_id`, `turn`), `duties` (`id`, `company_id`, `regulator`, `kind` `side_loading`/`alt_payments`/`anti_steering`/`interoperability`/`no_self_preferencing`/`data_portability`/`fee_cap`, `from_turn`, `source` `designation`/`remedy`/`commitment`, `regime`, `case_id`), `reg_cases` (`id`, `regulator`, `company_id` the group's ultimate owner, `conduct`, `market` a category, `opened_turn`, `stage` `inquiry`/`objections`/`ruling`/`appeal`/`closed`, `stage_turn`, `due_turn` the stage's drawn end (never shown), `outcome` `open`/`settled`/`dismissed`/`fined`/`remedied`/`structural`/`annulled`, `fine_cents`, `remedy` a duty kind, `contested`, `lobbied`, `asked_turn` and `asked_template` the player's event on the stage, `ruled_turn`, `closed_turn`, `noncompliant`, `steps` [[stage or outcome, turn], ...]), `reg_watches` (`company_id`, `regulator`, `market`, `first_turn`, `signs` [[`press`/`report`/`political`/`board`, turn], ...]), `reg_turnover` (`company_id`, `months`: its booked operating revenue, 4000-4899 but intercompany sales, in each of the last 12 months, from 2026: the regulators' turnover), `reg_orders` (`id`, `company_id`, `regulator`, `case_id`, `unit_kind` `platform`/`company`/`products`, `unit_id`, `product_ids`, `unit_label`, `ordered_turn`, `deadline_turn`, `status` `open`/`appealing`/`spun_off`/`sold`/`overturned`/`lapsed`, `appeal_until` (drawn; never shown), `asked_turn`, `asked_template`, `closed_turn`, `warned_from`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

`platform_record`'s `platforms` records gain `regulated` [[region, part or "", kind, from turn, rate], ...]: rows regulators' duties add (kind `alt_payments` a regulated payment path at `rate`, `fee_cap` a capped standard rate, `side_loading` and `anti_steering_banned` dated rules), read with platforms.yaml's.
## Semiconductor equipment (migration `0056_m33`, M33)

Semiconductor equipment (formulas.md 47) lives in `equipment_record`, one row a record (`tst/db/equipment_io.py`). Accounts `1530_tool_inventory` (asset: lithography tools held and not yet in a fab, bought from ASML into stock at their price, a stock order's prepayment until delivery, or made by the player's own line at cost; a fab that takes them moves their value to `1500_ppe`), `4430_tool_sales` (revenue: own tools sold to rival foundries) and `5200_tool_cost` (expense, cost of revenue: their made cost). A fab's tools from ASML stay inside its capex as before M33; from `equipment.start` the order's price above or below list changes the capex, a prepayment adds to it, and tools from stock reduce it. A prepayment on a stock order that is lost to a rule is written off to `6900_general_admin`. The lithography programme spends on `6500_research_development`. RNG stream `equipment` (61). Balance keys `equipment.*`. Data: `equipment.yaml` (ASML, Nikon and Canon; tool generations with models, throughput, uptime, prices, shipments a year to 2025 and buyers' shares; queue rules; China's own EUV-class window; the programme's stages, each value tagged and sourced) and the `lithography` domain in `tech_frontier.yaml`. `save_meta.schema_version` is 55. Existing saves have no records; their next month rebuilds rivals' order book and recent deliveries from the data. Never leaves the engine: an order's `jitter` (part of its allocation weight), a programme's `work`, `overrun` and `success_u`, and a supplier year before its December.

### equipment_record

Every equipment record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `tool_orders` (`id`, `buyer` a nodes.yaml foundry key, `memory`, `other` or `player`, `generation` an equipment.yaml generation, `tools`, `placed_turn`, `company_id` the player's group company (null for a rival), `facility_id` the fab it equips (null: into stock), `country` where the tools go, `delivered`, `price_cents` a tool's price locked at the order, `prepaid`, `prepaid_cents` a stock order's prepayment held in 1530, `jitter` hidden, `status` `open`/`done`/`lost`/`cancelled`, `done_turn`; open orders and those ended in the last `equipment.queue.history_years`), `tool_deliveries` (`turn`, `buyer` as above or `rivals` for the player's sales, `generation`, `tools`, `company_id`, `source` `asml`/`own`; the last `history_years`), `supplier_years` (`generation`, `year`, `capacity` tools a year set by ASML's December rule from 2026, `price_mult` its response to the player's sales), `tool_stock` (`company_id`, `generation`, `tools`, `source`, `value_cents`), `programmes` (`company_id`, `stage` `litho_1`/`litho_2`/`litho_3`, `attempt`, `started_turn`, `funding` x the reference budget, `work` hidden, `overrun` hidden, `success_u` hidden, `progress` months of work done, `spent_cents`, `status` `running`/`succeeded`/`failed`/`stopped`, `ended_turn`, `throughput` and `yield_cut` drawn at success), `own_tools` (`company_id`, `stage`, `generation`, `made`, `carry` a part-made tool, `tool_months` installed tool-months, `sold`, `sales_cents`), `fab_tools` (`facility_id`, `generation`, `tools`, `source`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Power and owned plants (migration `0057_m32`, M32)

Power (formulas.md 46, ADR-0022) lives in `power_record`, one row a record (`tst/db/power_io.py`). RNG stream `power` (60). Balance keys `power.*` (M17's `phi`, `vol`, `base_region`, `paid_by`, and M32's `start`, `grid_charge_share`, `export_discount`, `hours_a_month`, `history_months`, `plants.*`, `ppa.*`, `queue.*`, `carbon.*`, `outage.*`). Accounts `5950_energy` (expense, cost of revenue: the month's power settlement, ADR-0022 3) and `4950_energy_sales` (revenue: own plants' surplus sold to the grid). Facility kind `plant` (module `power`; a plant's `capacity` is its MW). The world's power goods `power_<region>` (MWh a year) and power producers' chain companies follow every earlier chain key (M28's `world_record` rows). Data: `power.yaml` (plant types' capex, build months, capacity factors, operating costs and heat rates by year; regions' gas prices, generation, grid carbon intensity, carbon prices, queue waits, outage rates and load growth; facility draws; power producers), every value with its source tag, money converted to 2010 dollars at load (`cpi`, `fx`). `save_meta.schema_version` is 55. Existing saves have no records: a company meters its energy from its next month. Never stored: a queued project's connection month (a monthly hazard), outage draws, and any region's path beyond the current year.

### power_record

Every power record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `plants` (`facility_id` its facility row, `company_id`, `type` a power.yaml plant type, `mw`, `estimate_cents` the quoted capex, `complete_turn` the true completion (hidden until it happens), `monthly_capex_cents`, `site_id` the facility it sits behind the meter of, `queue_id`, `connected`, `live_turn`, `outage_until` a forced outage's last month, `month` the last month: `turn`, `output_mwh`, `used_mwh`, `exported_mwh`, `curtailed_mwh`, `fuel_cents`, `om_cents`, `carbon_cents`, `grid_charge_cents`, `export_cents`, `displaced_cents`, `tonnes`, `offline`), `ppas` (`id`, `company_id`, `region`, `producer` a power.yaml producer key, `mwh_month`, `price_cents` a MWh, `signed_turn`, `start_turn`, `end_turn`, `status` `active`/`ended`/`terminated`, `used_mwh` and `paid_cents` last month's), `grid_queue` (`id`, `company_id`, `region`, `facility_id`, `kind` `plant`/`load`, `mw`, `joined_turn`, `median_months` the region's median wait when it joined, `connected_turn`), `power_months` (`company_id`, `region`, `turn`, `demand_mwh`, `plant_mwh`, `ppa_mwh`, `grid_mwh`, `exported_mwh`, `grid_price_cents` a MWh, `grid_cents` what facilities paid at the grid price, `net_cents` after settlement, `scope1_tonnes`, `scope2_tonnes`, `peak_mw`, `outage`, `wafers_lost`; `power.history_months` kept), `grid_outages` (`turn`, `region`), `region_paths` (`region`, `year`, `carbon` $/t in 2010 dollars, `intensity` tCO2 a MWh, `queue_months` the median wait; after 2025, the current year's only), `power_world` (one row: `learning` [[type, yearly capex decline], ...], `smr_year` the SMR era's first year, `unlocked` companies whose plant unlock was announced, `revenue_marks` [[company, revenue-account total at the last December], ...], `brand` [[company, consumer brand points from the last emissions disclosure, until turn], ...]). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

Electric vehicles (formulas.md 49, M38) live in `vehicle_record`, one row a record (`tst/db/vehicle_io.py`). RNG stream `vehicles` (63). Balance keys `vehicles.*` (`start`, `category`, `scale`, `replacement_months`, `plant.*`, `cell_plant.*`, `charging.*`, `s_curve.*`, `learning.*`, `software.*`, `spec.*`, `bom.*`, `levels.*`, `incident.*`, `approval_chance`, `tariff_block`, `rival_refresh*`, `rival_cash_cents`, `energy`, `cell_good`, `unlock_year`), plus `hardware.bom.vehicles`, `products.seller_rate.fleet` and `.commercial`, `commodity.vol` for the four new goods, `geopolitics.tariff_goods.vehicles` and `rivals.function_mix.vehicles`. Account `4440_charging_sales` (revenue: energy a charging network sells). Facility kinds `vehicle_plant` (cars a month), `cell_plant` (MWh of cells a month) and `charging_network` (chargers), on the generic lifecycle. Category `vehicles` (segments `consumer`, the new `fleet` and `commercial`), thirteen car makers appended to incumbents.yaml, commodities `nickel`, `manganese`, `graphite` and `battery_cells` (with suppliers and chain companies), the components good `vehicle_bom`, the research domain `autonomy`. Data: `vehicles.yaml` (regions' car sales, EV shares and chargers; BNEF pack prices and chemistries; cell makers; rivals' shares and launches; subsidies; tariffs, appended to tariffs.yaml's schedules at load; automotive regulators' approvals), every value with its source tag, money converted to 2010 dollars at load (`cpi`). `save_meta.schema_version` is 58. Existing saves have no vehicles market and no records. Never shown: a region's drawn S-curve speed (`k`), the learning rate, a cell plant's overrun, incident draws and chances.

### vehicle_record

Every vehicle record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `vehicle_specs` (`product_id`, `pack_kwh`, `chemistry` `nmc`/`lfp`, `charge_kw`, `autonomy` the level aimed for, `platform` `own`/`licensed`/`closed`, `cells` a cell maker key or `own`, `origin` a country key, `os_product_id`), `cell_plants` (`facility_id`, `company_id`, `chemistry`, `estimate_cents` the quoted capex, `months_run`, `yield_rate`, `overrun` the hidden capex overrun, `month` the last month: `turn`, `capacity_kwh`, `made_kwh`, `to_group`, `to_spot`, `inputs` [[commodity, volume], ...], `input_cents`, `power_cents`, `other_cents`, `fixed_cents`, `revenue_cents`, `unit_cents`, `yield_rate`; `history` the last `vehicles.history_months` months), `charging_networks` (`facility_id`, `company_id`, `region`, `exclusive`, `month` and `history`: `turn`, `kwh_sold`, `revenue_cents`, `energy_cents`, `use`), `cell_lots` (this month's own cells to the group's cars: `turn`, `facility_id`, `seller_id`, `buyer_id`, `product_id`, `kwh`, `unit_cents` the transfer price, `market_cents`, `taken`), `vehicle_months` (`turn`, `product_id`, `units`, `battery_cents`, `drive_cents`, `chips_cents`, `body_cents`, `assembly_cents` a car, `own_kwh`, `software_cents`, `licence_cents`, `level`, `range_km`, `subsidy_regions` [[region, eligible], ...]; `vehicles.history_months` kept), `incidents` (`turn`, `product_id`, `company_id`, `region`, `level`, `cars_recalled`, `cost_cents`), `vehicle_world` (one row: `logit` [[region, the EV share's logit], ...] and `k` [[region, its drawn yearly speed], ...] from December 2025, `learning_rate` drawn once, `cumulative_gwh` and `base_cumulative_gwh` the world's cumulative EV cells, `approved` [[region, level, turn], ...] after 2025, `suspensions` [{`company_id`, `region`, `level`, `until_turn`}, ...]). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Medical devices (migration `0059_m41`, M41)

Medical devices (formulas.md 50) live in `medical_record`, one row a record (`tst/db/medical_io.py`). Categories `wearables_diagnostics`, `imaging`, `surgical_robotics`, `implantables` and `samd` (family `medical`, appended to categories.yaml) and twelve medical incumbents (appended to incumbents.yaml) come with new games; existing saves keep the markets and rivals they started with. Data: `medical.yaml` (sub-categories with real 2010 and 2024 market sizes, consumables, coverage needs and intended uses with their US class by date and EU class under the MDD and the MDR; routes by health regulator with review windows by date, request-for-information chances, approval rates and fees; reliance by region; dated rules; studies; coverage by region; quality levels; inspection findings; recall classes; precedents; each value with its source or marked A) and `regulation.yaml`'s `health_regulators` (FDA, EU notified bodies, PMDA, NMPA: M34's regulator record with kind `health`). Accounts `4050_revenue_consumables` (revenue: instruments, sensors and service a month per installed unit), `6980_recalls` (expense: field actions and class I lawsuits) and `6985_quality_regulatory` (expense: plants' quality systems, post-market surveillance and review fees); studies post to `6500_research_development`, clinical education to `6400_marketing`, consent decrees to `6970_fines`. RNG stream `medical` (64). Balance keys `medical.*`. Event template `medical_class_i_recall` in `events/medical.yaml` (trigger `medical`; effect `medical_step`). `save_meta.schema_version` is 59. Never stored before it happens: a study's result, a review's outcome, a coverage decision, an inspection or a recall (each drawn in its month); a submission's `due_turn` and `more_info` and a coverage request's `due_turn` are drawn at filing and never shown (the API shows the range).

### medical_record

Every medical record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `med_designs` (`product_id`, `use` an intended use of its sub-category, `pccp`, `training_cents` a month a region, `surveillance`, `evidence` 0-1 from studies, `cleared_features` SaMD feature points at its last US clearance, `redesign_until` the month a refused design may be refiled, null for never refused (M72 `0076_m72`, `schema_version` 76: was -1)), `med_submissions` (`id`, `company_id`, `product_id`, `regulator` a health regulator key, `route` a medical.yaml route, `filed_turn`, `due_turn` hidden, `more_info` hidden until `info_turn`, `status` `review`/`more_info`/`cleared`/`refused`/`withdrawn`, `info_turn`, `decided_turn`, `pccp`), `med_clearances` (`product_id`, `authority` a regulator key or `rely:<region>`, `region`, `from_turn`, `route`, `submission_id`), `med_studies` (`id`, `company_id`, `product_id`, `kind` `feasibility`/`pivotal`/`post_market`, `patients`, `start_turn`, `due_turn` the planned readout, `cost_cents`, `spent_cents`, `status` `running`/`succeeded`/`failed`, `read_turn`), `med_coverage` (`product_id`, `region`, `requested_turn`, `status` `pending`/`covered`/`denied`, `due_turn` hidden, `decided_turn`), `med_adoption` (`product_id`, `region`, `share` of clinicians), `plant_quality` (`facility_id`, `level` `low`/`standard`/`high`), `med_inspections` (`id`, `company_id`, `regulator`, `turn`, `finding` `none`/`observations`/`warning_letter`/`import_ban`/`consent_decree`, `until_turn`, `fine_cents`, `for_cause`), `med_recalls` (`id`, `company_id`, `product_id`, `turn`, `klass` `I`/`II`/`III`, `units`, `cost_cents`, `caught_early`, `block_until`), `med_drift` (`regulator`, `year`, `factor` on review times after 2025). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |
## Dynasty mode (migration `0060_m37`, M37)

Dynasty mode (formulas.md 52, M37): a campaign's length is `game_mode.data.length` (`standard`, the default and every save before M37, to December 2039; or `dynasty`, to December 2069); a standard save without a `game_mode` row is a standard campaign. A standard campaign with December 2039 played waits at its end (derived, not stored: the API reports `game_state` `campaign_end` until the player ends it or continues). New `save_meta.game_state` values: `campaign_end` (ended at December 2039), `dynasty_end` (after December 2069), `founder_died` (a founder without a family died), `founder_retired` (one retired in dynasty years). RNG stream `dynasty` (65). Balance keys `dynasty.*` (`start_year`, `end_year`, `nodes.*`, `frontier.*`, `markets.*`, `carbon.*`, `rivals.*`, `mortality.*`). Data: eras.yaml's seven eras with windows from 2040, nodes.yaml's `successors` (their windows from `dynasty.nodes` at load), and at load every domain's baseline rate and every category's base growth from 2040 (`tst/sim/dynasty/frontier.py`, `markets.py`). `save_meta.schema_version` is 60. Never shown: an era's or a successor node's drawn month before it arrives, mortality draws, rivals' succession draws.

### dynasty_record

The game's dynasty-years records (`tst/db/dynasty_io.py`): no row before January 2040.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key: always 1. |
| `data` | JSON | no | `leader_changes` (`company_id`, `turn`, `old_person_id`, `new_person_id`, `how` `heir`/`insider`/`outside`, `old_age`, `personality_before`, `personality_after`), `deaths` (`person_id`, `turn`, `age`, `role` `head`/`member`/`adviser`), `relaunches` (`company_id` the new entrant, `brand_of` the failed company whose brand it carries, `turn`), each oldest first. |

## Robotics and robotaxis (migration `0061_m39`, M39)

Robotics and robotaxis (formulas.md 53, M39) live in `robotics_record`, one row a record (`tst/db/robotics_io.py`). RNG stream `robotics` (66). Balance keys `robotics.*` (`start`, `industrial`, `humanoid`, `mobility`, `scale`, `growth_after`, `replacement_months`, `units_per_customer`, `cobot_share`, `automation.*`, `humanoids.*`, `robotaxi.*`, `depot_kind`, `rival_cash_cents`, `history_months`, `energy`, `unlock_year`, `incident_event.*`), plus `hardware.bom.industrial_robots` and `.humanoid_robots`, `products.seller_rate` for the six new segments, `rivals.function_mix.industrial_robots` and `.humanoid_robots`, and the facility kind `depot` (cars a depot serves) on the generic lifecycle. Categories `industrial_robots` (segments `automotive`, `electronics`, `general_industry`), `humanoid_robots` (`logistics`, `retail`, `manufacturing`, `consumer`) and the pseudo-category `mobility` (robotaxi services, no segments); twelve robot makers appended to incumbents.yaml; event templates `robotaxi_collision` and `robotaxi_pedestrian` (trigger `robotics`, effect `robotics_step`). Data: `robotics.yaml` (IFR installations, their buyer industries, labour costs and robot density by game region; robot prices; makers' shares; humanoid makers, announcements and worker pools; robotaxi cities, operators' services, fleets and rides, the Cruise suspension), every value with its source tag, money converted to 2010 dollars at load (`cpi`). `save_meta.schema_version` is 61. Existing saves have no robotics markets and no records. Never shown: the installations' drawn growth, the home humanoid window, a zone's decision month, incident and approval draws and chances.

### robotics_record

Every robotics record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `plant_automations` (`facility_id`, `company_id`, `robots`, `capex_cents` installed, `depreciated_cents`, `own_robots` of them the group's own, `unit_saving_cents` line labour saved a unit run this month, `month` and `history` the last `robotics.history_months`: `turn`, `units`, `saved_cents`, `service_cents`, `depreciation_cents`, `level`), `humanoid_specs` (`product_id`, `ai_product_id` an own AI model or null for licensed, `chip_product_id` an own accelerator or null for bought), `zones` (`id`, `product_id` the robotaxi service, `company_id`, `city` a robotics.yaml city, `size` `small`/`medium`/`large`, `status` `applied`/`active`/`suspended`/`refused`/`closed`, `applied_turn`, `decision_turn` the review's least end (hidden), `approved_turn`, `suspended_until`, `cars`, `car_product_id` the own car line or null for bought, `capex_cents`, `depreciated_cents`, `price_cents` a ride (0: the city's fare), `km_driven` million km all time, `event_turn` a queued incident event's month, `month` the last zone month), `depots` (`facility_id`, `company_id`, `city`), `zone_months` (`turn`, `zone_id`, `cars`, `rides`, `utilisation`, `revenue_cents`, `energy_cents`, `cleaning_cents`, `insurance_cents`, `remote_cents`, `depreciation_cents`, `km`; `robotics.history_months` kept), `robo_incidents` (`turn`, `zone_id`, `company_id`, `city`, `serious`, `cost_cents`, `suspended_until`; the last `robotics.history_months`), `robotics_world` (one row: `growth` [[region, year, rate], ...] drawn after 2025 (hidden), `adoption` [[region, logit], ...] from the humanoid era, `actuator_units` humanoids made since the era (real), `home_turn` the seeded home window (hidden), `rival_cities` [{`operator`, `city`, `start_turn`, `fleet`}, ...] after 2025). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Pharmaceuticals (migration `0062_m42`, M42)

Pharmaceuticals (formulas.md 55, M42) live in `pharma_record`, one row a record (`tst/db/pharma_io.py`). Seven therapeutic areas are pseudo-categories (`pharma_oncology`, `pharma_metabolic`, `pharma_immunology`, `pharma_neuroscience`, `pharma_infectious`, `pharma_cardiovascular`, `pharma_rare`; family `pharma`, no market segments, appended to categories.yaml); sixteen pharma rivals (twelve big pharma and four generic makers) are appended to incumbents.yaml with no products (their businesses are `pharma.yaml`'s); the R&D domain `drug_discovery` is appended to tech_frontier.yaml; four drug regulators (`fda_drugs`, `ema`, `pmda_drugs`, `nmpa_drugs`: M34's regulator record with kind `drugs`) are `regulation.yaml`'s new `drug_regulators`. Data: `pharma.yaml` (areas with BIO 2021's phase transition rates, cost and month factors, gross-to-net and patients by region; stages' months, patients and costs; modalities' exclusivity, cost of goods and erosion; twenty indications with prevalence, branded market by year, US list price, the standard of care's weight and efficacy, and the Medicare share; US, EU and other exclusivity rules; the IRA's rounds; prices by region and HTA; drug reviews by regulator; AI-discovery evidence; rivals' revenue, key drugs, focus and pipelines; contract manufacturers; plants; licensing terms by stage; dated facts; each value with its source, est. or A). Account `4060_revenue_drugs` (revenue: drug sales, and generic makers' sales); trials and licensing upfronts post to `6500_research_development`, commercial support to `6400_marketing`, royalties to `6960_royalties`, cost of goods and plants' running to `5000_cogs`, plants' quality above standard to `6985_quality_regulatory`, recalls to `6980_recalls`, consent decrees to `6970_fines`, plant capex to `1500_ppe` with depreciation to `6700_depreciation`; licence receipts, milestones and partners' cost shares to `4100_revenue_licenses`; rivals' dividends and buybacks reduce `3000_common_equity`. Pharma revenue joins the month's MRR. RNG stream `pharma` (67). Balance keys `pharma.*`. M29 unlock `pharma` (system 32). Inbox templates `pharma_*`. `save_meta.schema_version` is 62. Existing saves have no pharma rivals and no records. Never shown: a programme's or an asset's `efficacy` and `safety` (hidden values), a review's `due_turn` and whether an advisory committee will meet before it does, an HTA's `due_turn`, seeded rules and rival approvals before they happen; efficacy is served only as an estimate's range.

### pharma_record

Every pharmaceutical record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `pharma_programmes` (`id`, `company_id`, `name`, `indication`, `area`, `modality` `small_molecule`/`biologic`/`cell_and_gene`, `stage` `discovery`/`preclinical`/`phase1`/`phase2`/`phase3`/`submission`/`approved`, `start_turn`, `due_turn` the stage's planned end, `efficacy` and `safety` 0-1 HIDDEN, `status` `active`/`ready`/`failed`/`stopped`/`marketed`/`withdrawn`/`out`, `design` `lean`/`standard`/`large`, `patients`, `cost_cents`, `spent_cents`, `ai`, `origin` `own`/`in_license`/`acquire`, `attempt`, `obs_n`, `obs_eff`, `obs_safety` the readouts' observed means, `patent_turn`, `ind_turn`, `filed_turn`, `approved_turn`, `breakthrough`, `accelerated`, `confirm_start`, `confirm_due`, `confirm_cost`, `confirm_spent` a confirmatory Phase III, `partner_id`, `partner_share`, `ended_turn`), `pharma_readouts` (`id`, `programme_id`, `stage`, `turn`, `success`, `chance_lo`, `chance_hi` the range shown before, `observed`, `design`), `pharma_reviews` (`id`, `programme_id`, `regulator`, `application`, `filed_turn`, `due_turn` HIDDEN, `priority`, `adcom` HIDDEN until `adcom_turn`, `adcom_turn`, `adcom_positive`, `status` `review`/`approved`/`crl`/`withdrawn`, `decided_turn`, `resubmission`), `pharma_authorisations` (`programme_id`, `authority` a drug regulator or `rely:<region>`, `region`, `from_turn`), `pharma_drugs` (`programme_id`, `list_cents` real US list a patient-year, `support` 0-2, `launched_turn`, `blocked_until` the month a recall's block ends, null for never blocked (M72 `0076_m72`: was -1, which a game before 2010 read as a block to December 2009)), `pharma_hta` (`programme_id`, `region`, `requested_turn`, `due_turn` HIDDEN, `status` `pending`/`covered`/`refused`, `decided_turn`), `pharma_months` (`turn`, `programme_id`, `company_id`, `patients` real, `revenue_cents`, `us_cents`, `generic`; the last `pharma.history_months`), `pharma_seeded` (`id`, `company_id`, `name`, `area`, `modality`, `approved_turn`, `peak_cents` a year, `loe_turn`: rivals' approvals after 2025), `pharma_rules` (`year`, `kind` `pill_fix`/`ira_round`, `drugs`, `discount`), `pharma_ira` (`year`, `programme_id`, `name`, `discount`), `pharma_plants` (`id`, `company_id`, `kind` `api`/`biologics`, `region`, `ordered_turn`, `ready_turn`, `capex_cents`, `quality`, `closed`), `pharma_supply` (`id`, `company_id`, `cmo`, `kind`, `capacity` real thousand patient-years, `from_turn`, `cmo_company_id`, `ended_turn`), `pharma_inspections` (`id`, `company_id`, `regulator`, `turn`, `finding`, `until_turn`, `fine_cents`), `pharma_recalls` (`id`, `programme_id`, `turn`, `cost_cents`, `block_until`), `pharma_assets` (`id`, `name`, `indication`, `area`, `modality`, `stage`, `efficacy` and `safety` HIDDEN, `obs_n`, `obs_eff`, `upfront_cents`, `milestones_cents`, `royalty`, `listed_turn`, `until_turn`, `taken_by`), `pharma_deals` (`id`, `kind` `in_license`/`acquire`/`out_license`/`co_develop`/`platform`, `company_id`, `counterparty_id`, `counterparty`, `turn`, `programme_id`, `upfront_cents`, `milestones_cents`, `milestones_paid`, `royalty`, `share`, `fee_cents`, `until_turn`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Space and satellites (migration `0063_m40`, M40)

Space and satellites (formulas.md 56, M40) live in `space_record`, one row a record (`tst/db/space_io.py`): every collection of `GameState.space` (`tst.sim.space.models.SpaceState`). RNG stream `space` (68). Balance keys `space.*` (`start`, `launch`, `broadband`, `eo`, `d2d_segment`, `domain`, `scale`, `site_kind`, `plant_kind`, `site_regions`, `reuse.<level>.*` (`lead`, `min_months`, `reused_share`, `flights`, `refurb_share`, `payload_cut`, `pad_rate`), `vehicle.*`, `failure.*`, `satellite.*`, `constellation.*`, `terminal.*`, `licence.*`, `debris.*`, `d2d.*`, `broadband_churn_mult`, `history_split`, `history_share`, `rival_growth`, `rival_cash_cents`, `max_launches_month`, `history_months`, `energy`, `unlock_year`, `event.*`), plus `hardware.bom.launch`, `products.seller_rate` for `satellite_operators`, `government` and `aviation_maritime`, `rivals.function_mix` for the three categories, and the facility kinds `launch_site` (pad units, each flying its reuse level's launches a month through the hardware production path; only in `space.site_regions`) and `satellite_plant` (satellites a month) on the generic lifecycle. Categories `launch` (units; segments `satellite_operators`, `government`), `satellite_broadband` (subscription; `consumer`, `enterprise`, `aviation_maritime`, `government`, `direct_to_device`) and `earth_observation` (subscription; `enterprise`, `government`), all `family: space` (no startups, pitches or angel starts); the research domain `reusability` (tech_frontier.yaml, with `tech_weights.launch`); thirteen space companies appended to incumbents.yaml; event templates `launch_failure_payload` and `launch_failure_upper_stage` (trigger `space`, effect `space_step`). Data: `space.yaml` (world orbital launches 2010-2025, providers' launches, vehicles' payloads and prices, reuse milestones, early failure records, constellations' satellites, subscribers and service dates, direct-to-device's opening, terminal and satellite costs, published market sizes), every value with its source tag, money converted to 2010 dollars at load (`cpi`). `save_meta.schema_version` is 63. Existing saves have no space markets and no records. Never shown: a flight's failure draw, a licence's decision month, the seeded debris rule before it comes, rivals' drawn growth.

### space_record

Every space record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `launch_specs` (`product_id` the launch line, `company_id`, `payload_kg` to LEO expendable, `reuse` the aim `expendable`/`recovery`/`full`, `flights`, `failures`, `grounded_until` the investigation's end, `pending` sold launches not yet flown, `first_flight_turn`), `constellations` (`id`, `company_id`, `name`, `kind` `broadband`/`eo`, `product_id` the line it serves, `shells`, `mass_kg`, `life_months`, `d2d`, `insured`, `build_per_month`, `launches_per_month`, `vehicle_product_id` the own launch line or null for bought launches, `created_turn`, `ground` satellites waiting, `cohorts` [{`shell`, `launch_turn`, `count`, `cost_cents` capitalized, `retire_turn`, `depreciated_cents`}], `capex_cents`, `depreciated_cents`, `cash_cents` cumulative cash flow, `paid_back_turn`, `lost` all time, `event_turn`, `event_sats`, `event_value_cents`, `event_vehicle_id` a queued failure event's, `month` the last constellation month), `licences` (`company_id`, `region`, `status` `applied`/`granted`/`refused`, `applied_turn`, `decision_turn` the review's least end (hidden), `granted_turn`), `launches` (`turn`, `company_id`, `product_id` the line flown or null for bought, `vehicle`, `purpose` `customer`/`own`, `constellation_id`, `satellites`, `ok`, `insured_cents`; the last `space.history_months`), `months` (`turn`, `constellation_id`, `in_orbit`, `built`, `launched`, `lost`, `retired`, `capacity_gbps`, `covered` regions, `subscribers`, `revenue_cents`, `spend_cents`; the last `space.constellation.history_months`), `reuse_started` ({`v`: [company id, the month its reusability programme began]}), `terminal_prices` ({`v`: [product id, a terminal's price in cents]}), `d2d_partners` ({`v`: product id}), `space_world` (one row: `growth` [[year, rate], ...] rivals' drawn growth after 2025 (hidden), `debris_turn` the seeded tighter debris rule's month (hidden before it comes), `terminals` user terminals the player has made). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Defence and government contracts (migration `0064_m44`, M44)

Defence and government contracts (formulas.md 57, M44) live in `government_record`, one row a record (`tst/db/government_io.py`). RNG stream `defence` (69). Balance keys `government.*` (`start`, `tenders.*`, `budgets.*`, `bids.*`, `protests.*`, `delivery.*`, `clearances.*`, `reputation.*`, `itar_keep`, `energy`, `unlock_year`). Accounts `4070_revenue_government`, `5300_contract_costs` (cost of revenue) and `6990_bids_clearances`. Event template `defence_open_letter` (trigger `government`, effect `government_step`). Data: `government.yaml` (governments' SIPRI budgets and civil IT, programme areas and their categories, named tenders to 2025 with their record winners and protests, Section 889, Buy American and trusted-foundry rules with their dates, ITAR's proscribed destinations, clearance times and never-clear shares, GAO protest statistics, defence primes and company bidders), every value tagged with a source key, money converted to 2010 dollars at load (`cpi`). `save_meta.schema_version` is 64. Existing saves have no records; governments start tendering at their next month. Never shown: a rival's bid (never stored), an award or protest draw, a pending clearance's `due_turn` and `outcome`, a pending facility clearance's `due_turn`, a protest's `sustain` before it is decided, a bid's exact score (`terms`; the API shows bands), a tender before its announcement month, and the budgets' seeded growth.

### government_record

Every government record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `tenders` (`id`, `government` a government.yaml key, `area` `cloud`/`ai`/`space`/`chips`/`devices`/`cyber`, `buyer` `defence`/`civil`, `title`, `announce_turn` (hidden before it), `close_turn`, `award_turn`, `value_cents` the ceiling over the term at the game's scale, `term_months`, `base_months` before the options, `contract` `fixed_price`/`cost_plus`/`idiq`, `clearance` `none`/`secret`/`top_secret`, `awards` awardees, `key` a named tender's key or "", `status` `open`/`evaluating`/`protested`/`awarded`/`cancelled`, `winners` names, `winner_ids` game companies among them, `winning_band` the lowest awardee's band, `round` 1 after a sustained protest, `protest_until`), `gov_bids` (`id`, `tender_id`, `company_id`, `product_id`, `price_cents` over the term, `team` person ids, `turn`, `status` `submitted`/`won`/`lost`/`disqualified`/`withdrawn`, `terms` {`price`, `technical`, `past_performance`, `total`} (hidden: the API shows bands), `reasons` requirements not met, `protested`), `protests` (`tender_id`, `by` a name, `company_id` the player's or null, `turn`, `until`, `outcome` `pending`/`denied`/`sustained`, `sustain` (hidden until decided)), `gov_contracts` (`id`, `tender_id`, `company_id`, `product_id`, `government`, `area`, `buyer`, `contract`, `value_cents` the awarded price, `start_turn`, `base_end_turn`, `end_turn`, `awards`, `status` `active`/`completed`/`terminated`/`defaulted`, `performance` 0-100, `months` delivered, `unable_months` in a row, `options` `pending`/`exercised`/`declined`, `revenue_cents`, `cost_cents`, `month` {`turn`, `revenue_cents`, `cost_cents`, `performance`}, `clearance` the awarded tender's `none`/`secret`/`top_secret` (M43r; absent in an older save, filled from its tender on load while the tender is kept)), `clearances` (`person_id`, `company_id`, `level`, `requested_turn`, `due_turn` (hidden while pending), `outcome` `cleared`/`denied` (hidden while pending), `status` `pending`/`cleared`/`denied`/`lapsed`, `decided_turn`), `facility_clearances` (`facility_id`, `company_id`, `requested_turn`, `due_turn` (hidden while pending), `status`), `controlled_products` (`product_id`, `company_id`, `from_turn`), `defence_records` (`company_id`, `awards` defence awards, `first_turn`, `blocs` whose militaries it supplies, `brand_lost` [[turn, points], ...], `reactions` months an open letter was drawn, `letter_turn` a queued letter's month, `objectors` person ids, `contract_id` the letter's contract), `government_world` (one row: `growth` [[government, year, rate], ...] after 2025 (hidden before the year), `drawn_year`, `next_tender`, `next_bid`, `next_contract`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## The conglomerate view and the January letter (M43, no migration)

No table or column is added. Two new values in existing columns:

- `llm_text.kind` `letter`: the January letter to shareholders. Queued by December's turn (`turn` the December played, `ref_id` the year it covers, `status` `pending`), written after the turn commits by the event service from the conglomerate view's figures (LLM within the budget, else the template; `source` `claude`, `mock` or `template`).
- `inbox_item.template` `letter`: the written letter (`title` "Letter to shareholders, <year>", `body` the letter, no link), shown in History under Finance.

The view itself (`GET /api/saves/{save_id}/conglomerate`) is a read model over `ledger_entry`/`ledger_line` (the group's lines summed by company, year, account and memo; index `ix_ledger_entry_company_turn`), the state and `llm_text`: `tst/db/conglomerate.py`, `tst/sim/group/conglomerate.py`.

## Negotiations by conversation (migration `0065_m47`, M47)

Negotiations (formulas.md 58, ADR-0023, M47) run between turns and live outside the game state in two tables (`tst/conversations/service.py`); a negotiation's outcome reaches the game through an ordinary action in `decision_log` (the deal kind's own action with the agreed terms, or `negotiation_walk_away`), so a game replay never reads them and never calls the LLM. RNG stream `negotiation` (70), key `(deal kind index, *deal key)`, drawn when talks open. Balance keys `negotiation.*` (`spread`, `spread_jitter`, `min_spread_bp`, `patience`, `move_step`, `effects`, `appeal_good`, `anchor_gap`, `accept_tolerance`, `close_tolerance`, `max_moves`, `max_rounds`, `shown_round`, `range.*`, `skill.*`, `relationship_*`, `cooldown_months`, `max_message_chars`, `max_reply_words`, `suggestions`, `history_rounds`) and `llm.conversation_budget_cents`. New action kinds `negotiation_retention`, `negotiation_contract`, `negotiation_settlement`, `negotiation_walk_away`; existing actions gain optional agreed terms (`make_offer.agreed`, `sign_commodity_contract.price_bp`, `sign_offtake.price_bp`, `sign_ppa.price_bp`, `sign_foundry_contract.agreed`, `pharma_license_in.upfront_cents`, `pharma_license_out.upfront_cents`), set only by an agreement. `llm_settings.json` gains `conversation_budget_cents` (null: the balance default) and `conversation_mode` (`auto`/`template`); `llm_spend.json`'s months gain `conversation_cents` and `conversation_calls`. `llm_call_log.purpose` `negotiation`. `save_meta.schema_version` is 65. Existing saves have no conversations. Never shown (58.6): `conversation.state`'s `hidden` (reservation values, aspirations, medians, patience, priorities, openness, range offsets, the negotiator's skill factor), `level` and `patience_left`.

### conversation

One negotiation.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `kind` | VARCHAR(32) | no | The deal kind (58.1): `acquisition`, `hire`, `retention`, `supplier`, `offtake`, `foundry`, `ppa`, `government`, `settlement`, `licence_in`, `licence_out`. |
| `deal_key` | VARCHAR(120) | no | The kind and the deal's stream key (`acquisition:12`): one open negotiation a deal. Indexed with `status`. |
| `counterpart_key` | VARCHAR(120) | no | The counterpart (`company:12`, `person:40`, `traders:cobalt`, a supplier or producer key, `regulator:eu_commission`, `biotech:3`): its relationship is the sum of its rows' `relationship_change`, and a walk-away's cool-off applies to it and the kind. |
| `subject` | VARCHAR(200) | no | The deal in words ("Acquire Zoho"). |
| `status` | VARCHAR(16) | no | `open`, `agreed`, `walked`, `skipped`, `lapsed` (still open at the month end: talks run within the month they open) or `failed` (agreed, but the deal's own action refused it; `error` says why). |
| `opened_turn` | INTEGER | no | The month the talks opened (the draws' turn). |
| `closed_turn` | INTEGER | yes | The month they ended. |
| `cooldown_until` | INTEGER | yes | After a walk-away: the turn from which this counterpart talks about this kind of deal again (`negotiation.cooldown_months`). |
| `params` | JSON | no | The deal as its own action takes it (`target_id`, `candidate_id`, `good`, ...). |
| `state` | JSON | no | The engine's record (`tst.sim.negotiation.models.Negotiation`): terms, counterpart, facts, the opening, the counter, rounds with their moves, status and final terms, and the HIDDEN `hidden`, `level` and `patience_left`. |
| `suggestions` | JSON | no | The next round's suggested replies (three strings). |
| `suggestions_source` | VARCHAR(16) | no | `claude`, `mock` or `template`. |
| `relationship_change` | INTEGER | no | What the talks did to the relationship (the rounds' changes, plus `relationship_walk` or `relationship_agree` at the end). |
| `error` | TEXT | yes | Why an agreed deal could not close. |
| `created_at` | VARCHAR(32) | no | Wall-clock time (UTC, ISO) the talks opened. |

### conversation_round

One round.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key. |
| `conversation_id` | INTEGER | no | `conversation.id` (indexed). |
| `n` | INTEGER | no | The round, from 1. |
| `message` | TEXT | no | The player's message as stored (untrusted: control characters removed, at most `negotiation.max_message_chars`), or the picked moves in words in template mode. |
| `message_source` | VARCHAR(16) | no | `free`, `suggested` or `template`. |
| `moves` | JSON | no | The moves it was scored into (`kind`, optional `term`, `other`, `fact`), before the engine's checks; a replay plays these. |
| `moves_source` | VARCHAR(16) | no | `claude`, `mock`, `template` (buttons) or `invalid` (the classifier's JSON failed validation: `neutral`). |
| `offer` | JSON | no | The player's offer, one value a term in its unit (cents, or basis points of the quote). |
| `reply` | TEXT | no | The counterpart's reply. |
| `reply_source` | VARCHAR(16) | no | `claude`, `mock` or `template` (also when the LLM's wording named a number the decision did not give). |
| `created_at` | VARCHAR(32) | no | Wall-clock time (UTC, ISO). |

## Board meetings, earnings calls and investor days (M48, no migration)

Meetings (formulas.md 59, ADR-0023, M48) are conversations: they reuse M47's `conversation` and `conversation_round` tables (`tst/conversations/meetings.py`), with no schema change, so `save_meta.schema_version` stays 65 and existing saves need nothing.

- `conversation.kind` gains `board`, `call` and `investor_day`; `deal_key` is `meeting:<kind>:<turn>` (one meeting of a kind a month); `counterpart_key` is `company:<player id>`; `status` is `open`, `done`, `skipped`, `lapsed` (still open at the month end) or `failed` (the outcome's action refused it); `params` holds an investor day's plan (`plan_kind`, `industry`); `cooldown_until` and `relationship_change` are unused (null and 0). `state` holds the engine's record (`tst.sim.meetings.models.Meeting`): speakers' public facts, the agenda (items with their displayed facts, problem flag and plan figure), the answers with their moves, status and effects, and the HIDDEN `hidden` (each speaker's priority weights over growth, margin, risk and governance, their receptiveness this meeting, the founder's factor), never returned by the API and never put in a prompt (59.5).
- `conversation_round.n` is the agenda item (from 0); a row with `n` = -1 holds the opening question (`reply`, `reply_source`) before any answer. `moves` are the scored moves (`kind`, optional `fact`) a replay plays; `offer` is `[]`.
- The game state gains no field. A meeting's outcome reaches the game through the new action `meeting_outcome` in `decision_log` (directors' confidence by seat, sentiment and analysts' target shares, credibility points, commitments and the quarter's guidance), every value re-checked against `meetings.*`'s bounds; a skipped meeting runs no action. `promise.kind` gains `commitment` (a board commitment to a plan figure) and `guidance` (guidance given on a call), with `domain` the metric (`revenue` or `margin`), `level` the figure (cents or basis points) and `deadline_turn` the quarter's last month. Credibility is 29.3's `credibility` record.
- RNG stream `meetings` (71): key `(kind index, meeting turn)` for a meeting's priorities, receptiveness, askers and investors; `(call index, 0, analyst index)` at the listing month for an analyst's name and focus. Balance keys `meetings.*`. `llm_call_log.purpose` `meeting`; meetings spend from the conversations' cap (`conversation_cents`).

## Press interviews, crisis conferences and one-to-ones (M49, no migration)

Talks (formulas.md 61, ADR-0023, M49) are conversations: they reuse M47's `conversation` and `conversation_round` tables (`tst/conversations/talks.py`), with no schema change, so `save_meta.schema_version` stays 65 and existing saves need nothing.

- `conversation.kind` gains `interview`, `crisis` and `one_to_one`; `deal_key` is `talk:<kind>:<source>:<subject id>:<turn>` (source `press`, `recall`, `robotaxi` or `person`; one talk on a subject a month, so one one-to-one a person a month); `counterpart_key` is `person:<person id>` for a one-to-one and `press:<outlet>` otherwise; `status` is `open`, `done`, `skipped`, `lapsed` or `failed`, as meetings'; `params` holds the open request (`source` and `key`, or `person_id` and an optional `delegate_id`). `state` holds the engine's record (`tst.sim.talks.models.Talk`): the counterpart's public facts (a journalist's outlet, beat and stance; a person's role and shown morale), the subject (the press moment's event, the recall or incident, the person and a pending rival approach's id), the questions with their displayed facts and the promise on offer in words, the answers with their moves, status and effects, and the HIDDEN `hidden` (the other side's receptiveness at each question, the founder's or delegate's factor, a person's personality factors by move), never returned by the API and never put in a prompt (61.3 target 5). The rival's offer amount is never stored in a talk.
- `conversation_round.n` is the question (from 0); `n` = -1 holds the opening question. `moves` are the scored moves (`kind`) a replay plays; `message_source` is `delegate` for a seat holder's one-to-one.
- The game state gains no field. A talk's outcome reaches the game through the new action `talk_outcome` in `decision_log` (the press event's choice by tone, a brand-target change and its months, credibility, a persona trait's points, an inspection's chance; a person's morale, loyalty and stress, a retention chance and the approach it answers, a raise's new salary, options in bp, a reveal, a promise), every value re-checked against `talks.*`'s bounds; a skipped talk runs no action.
- `press_promise.kind` gains `promotion` (a promotion promised in a one-to-one; private: not on the Press screen and not a persona source), with `level` the person's id, `baseline` their rung on the promotion ladder when promised (0 junior to 4 principal) and `deadline_turn` 12 months on. Kept when they are above that rung; broken at the deadline or when they leave. Broken, their resignation chance is doubled for `talks.promises.leave_months`.
- RNG stream `talks` (72): key `(kind index, source index, subject id)` at the opening month; `(kind index, source index, subject id, 1)` for the closing draw (retention, inspection). Balance keys `talks.*`. `llm_call_log.purpose` `talk`; talks spend from the conversations' cap (`conversation_cents`). Inbox templates `talk_held`, `talk_retained`, `promotion_kept`, `promotion_broken`.

Scenarios and challenges (formulas.md 63, M51; no migration): `game_mode.data.challenges` holds a game's challenge rules (`bootstrapped`, `hardware_only`, `no_acquisitions`, `one_region`, `hard_rivals`, `no_automation`); a campaign with rules has a `game_mode` row (`kind` `campaign`), one without has none, as before. The new-game decision log's payload gains `challenges` for a campaign with rules (a mode's are in its `mode`). Six `historical` scenarios in `scenarios.yaml` (`the_crash`, `platform_war`, `ev_maker`, `failing_chipmaker`, `under_controls`, `the_dynasty`) and its new fields: `founder_age`, `founder_region`, `hq_city`, `family.child_ages`, `length`, `sensible_wins`, `fabs` (`node`, `region`, `capacity`, `age_months`, `unit`, `country`), staff `unit`, product `status` and `contract`; goal kinds `solvent_series`, `platform_share`, `vehicles_year`, `fab_catch_up`, `node_volume`, `family_succession` and goal fields `series`, `region`, `units`, `node`, `node_gap`. Balance keys `challenges.rules.<rule>.score_mult`, `challenges.hard_rivals_quality_mult`, `challenges.difficulty_wins`. Outside every save: `<saves>/results/<profile>.json` (`version`, `profile`, `results`: scenario key -> `<save slug>:<seed>` -> `scenario`, `save`, `company`, `result`, `turn`, `date_label`, `score`, `parts` (`value`, `growth`, `profit`, `leadership`, `reputation` points), `challenges`, `score_mult`, `adjusted`, `recorded_at`), written after a committed turn once a scenario save has its verdict. Never shown: nothing hidden is added.

The 1995 start (formulas.md 60.8-60.11, M50c; no migration): `scenarios.yaml` gains `cash_out_before_the_crash` and goal kind `listed_solvent` with goal field `by` ([year, month]: listed on or before it, cash at least zero at the deadline). `incumbents.yaml` gains `world_before` (a `history_only` company exists only in a world begun before that year: Netscape, 2000) and 1995 `early_scale` and `launched` values; `eras.yaml` gains `hosted_software`; `entrants.yaml` gains five 1995-1999 entrants. Never shown: nothing hidden is added.

## Telecom (migration `0067_m53`, M53)

Telecom (formulas.md 62, M53) lives in `telecom_record`, one row a record (`tst/db/telecom_io.py`): every collection of `GameState.telecom` (`tst.sim.telecom.models.TelecomState`). RNG stream `telecom` (73). Balance keys `telecom.*` (`start`, `mobile`, `fixed`, `wholesale`, `equipment`, `scale`, `scale_basis`, `tower_kind`, `radio_kind`, `fibre_kind`, `cable_kind`, `mobile_split`, `fixed_split`, `wholesale_per_sub`, `equipment_sites_per_sub`, `growth_after.<region>`, `traffic_growth_after`, `coverage.*`, `capacity.*`, `fibre.*`, `cable.*`, `auction.*`, `ban.*`, `regulation.*`, `satellite.*`, `g6_window`, `g6_feature_points`, `rival_cash_cents`, `history_months`, `energy`, `unlock_year`), plus `hardware.bom.network_equipment`, `products.seller_rate` for `telecom_business` and `carriers`, `rivals.function_mix` for the four categories, the conglomerate industry `telecom`, and the facility kinds `tower` (sites), `radio` (sites, radios on existing sites), `fibre` (thousands of homes passed) and `subsea_cable` (Tbps) on the generic lifecycle, ordered only from Telecom (`build_facility` refuses them). Categories `mobile` and `fixed_broadband` (subscription; segments `telecom_consumer`, `telecom_business`), `wholesale` (subscription; `carriers`) and `network_equipment` (units; `carriers`), all `family: telecom` (no startups, pitches or angel starts), each with its own `price_index` by region (categories.yaml `price_index`, read by `tst.sim.geo.formulas.price_ratio` for that category only; every other category's prices and appeal are unchanged). Segments `telecom_consumer`, `telecom_business` and `carriers`. Accounts `1540_spectrum_licences` (asset: spectrum won, renewals, less amortization) and `6760_spectrum_amortization`. Telecom regulators: regulation.yaml `telecom_regulators` (kind `telecom`). Twenty-four operators and five equipment vendors appended to incumbents.yaml. Data: `telecom.yaml` (subscriptions, fixed broadband, fibre share, households, ARPU, 4G and 5G launch months, sites a national grid needs and licence areas by region 2008-2025; mobile data a subscription; generations; operators' subscribers; vendors' RAN shares; 28 dated auctions; 15 dated bans; 16 subsea cables; content providers' share; net-neutrality rules; operator mergers; market sizes; site, fibre and cable costs), every value with its source tag, money converted to 2010 dollars at load (`cpi`). `save_meta.schema_version` is 67. Existing saves have no telecom markets and no records. Never shown: an auction's rivals' values (never stored), a seeded auction before it is announced, a seeded ban before its announcement, 6G's month before it comes, the subscriptions' drawn growth after 2025.

### telecom_record

Every telecom record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `radios` (`facility_id` its `tower` or `radio` facility, `company_id`, `region`, `generation` a telecom.yaml generation key, `vendor` a vendors key or `own`, `overlay` true for radios on existing sites, `replaced` sites whose banned radios were swapped, `dark` sites switched off after a ban's deadline, `replaces_facility_id` the record a rip-and-replace order replaces, cleared when it goes live), `fibres` (`facility_id`, `company_id`, `region`), `cables` (`facility_id`, `company_id`, `name`, `regions` its landings, `km`), `licences` (`id`, `company_id`, `region`, `area` a licence area, `band` `low`/`mid`/`high`, `mhz`, `auction_id`, `paid_cents`, `turn`, `expires_turn`, `obligation` coverage owed, `obligation_turn`, `amortized_cents`, `status` `active`/`expired`/`revoked`, `fines` years missed), `auctions` (`id`, `key` a telecom.yaml auction key or a seeded one's, `label`, `region`, `area`, `band`, `mhz`, `blocks`, `reserve_cents` a block, `turn` the month it runs, `term_years`, `obligation`, `obligation_years`, `history`, `status` `announced`/`closed`, `bid_company_id`, `bid_blocks`, `bid_limit_cents` the player's registration, `rounds`, `price_cents` the final price a block, `awards` [{`bidder`, `company_id`, `blocks`, `paid_cents`}]), `settings` (`product_id`, `zero_rating`, `satellite_partner`), `months` (`turn`, `company_id`, `region`, `sites`, `coverage`, `generation`, `capacity_gb`, `demand_gb`, `homes_passed`, `subscribers`, `revenue_cents`, `spend_cents`; the last `telecom.history_months`), `cash` ({`v`: [company id, region, cumulative cash, capex paid]}), `paid_back` ({`v`: [company id, region, the month its cash turned positive]}), `telecom_world` (one row: `g6_turn` 6G's first month (hidden before it), `growth` [[year, region index, rate], ...] after 2025 (hidden), `next_auction` [[area, turn], ...] the seeded schedule (hidden), `bans` [{`vendor`, `region`, `area`, `announced_turn`, `replace_turn`}] seeded bans (hidden before announced)). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## The editor and sandbox (migration `0068_m52`, M52)

Custom scenarios (formulas.md 66, ADR-0026). A game started from a custom scenario is a scenario game (`game_mode.data.kind` `scenario`) whose `scenario` is `custom/<slug>` and which gains `scenario_sha256` (the SHA-256 of the scenario's canonical YAML) and `growth_delta` (a list of [category, + fraction a year], the editor's growth changes; empty by default); every other game's mode record is unchanged (both fields absent or default). `game_mode.data.length` gains `endless` (a sandbox with no end: a dynasty game continued past December 2069, or a Sandbox or custom scenario begun so). Outside every save: `<saves>/scenarios/<slug>.yaml`, one custom scenario each, in canonical YAML (sorted keys, defaults left out, `format` 1): the fields of a `scenarios.yaml` `historical` entry (`key` the slug, `goal` and `deadline` optional together) plus `opened_from` and `overrides` (`company.name`; `rivals`: incumbent name -> `present`, `cash_mult`, `quality_delta`; `added_rivals`: [{`category`, `count`}]; `markets`: category -> `market_mult`, `growth_delta`; `world`: `confidence`, `policy_rate_pct`, `eras`, `commodities` (key -> x); `rules.challenges`). Balance keys `editor.*` (every editable field's range, `macro_from_year`, `preview_seeds`, `preview_months`). `save_meta.schema_version` is 68. Never shown or set: any hidden value.

### custom_scenario

The custom scenario the game was started from: one row (id 1), or none.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `id` | INTEGER | no | Primary key, always 1. |
| `slug` | VARCHAR(64) | no | The scenario's file name (`<saves>/scenarios/<slug>.yaml`) when the game began. |
| `sha256` | VARCHAR(64) | no | SHA-256 of `yaml`, as in `game_mode.data.scenario_sha256`. |
| `yaml` | TEXT | no | The scenario's canonical YAML: the game always plays from this copy, so editing or deleting the file later never changes it. |

## Financial services and currencies (migration `0069_m54`, M54)

Financial services (formulas.md 64.1-64.3, 64.5, M54) live in `finserv_record` and currencies (64.4, ADR-0025) in `fx_record`, one row a record (`tst/db/finserv_io.py`, `tst/db/fx_io.py`): every collection of `GameState.finserv` (`tst.sim.finserv.models.FinservState`) and `GameState.fx` (`tst.sim.fx.models.FxState`). RNG streams `finserv` (74) and `fx` (75). Balance keys `fx.*` (`applies_from`, `home`, `reversion`, `sigma.<region>`, `drift.<region>`, `jump_chance`, `jump_size`, `spread_bp.<region>`, `rate_comove`, `term_months`, `max_hedge_share`, `cfo_limit_share`, `what_if_move`, `history_months`, `unlock_share`) and `finserv.*` (`start`, `banking_category`, `payments_category`, `insurance_category`, `scale`, `scale_basis`, `bank.*`, `payments.*`, `insurance.*`, `growth_after`, `rival_cash_cents`, `history_months`, `unlock_year`), plus `products.seller_rate` for `bank_business`, `pay_merchants` and `pay_networks`, `rivals.function_mix` for the three categories and the conglomerate industry `finance`. Categories `banking` (segments `bank_consumer`, `bank_business`; its own `price_index`), `payments` (`pay_merchants`, `pay_networks`) and `insurance` (`ins_property`, `ins_life`), all subscription and `family: finance` (no startups, pitches or angel starts). Accounts: assets `1060_bank_reserves` (a bank's cash and reserves, apart from the company's cash), `1310_bank_loans`, `1320_bank_securities` (at amortised cost), `1330_insurer_investments` (an insurer's capital and float); liabilities `2310_deposits`, `2320_claims_reserves`; revenue `4500_interest_income`, `4510_interchange`, `4520_investment_income`, `4530_securities_gains`, `4940_fx_gains` (forwards settled, below the operating result); expenses `4945_fx_losses` (likewise), `5500_deposit_interest`, `5510_claims`, `5520_interchange_fees`, `5530_fraud_losses`, `6800_loan_losses`. Twenty-five banks, card networks, acquirers and insurers appended to incumbents.yaml. Data: `finance_services.yaml` (US net interest margin, deposits and loans, adults with accounts by region, account balances, uninsured shares, insured limits, five loan kinds with spreads, risk weights, terms and yearly charge-offs, Basel capital rules, stress tests' first years, fintech charters, failures; card volume by region, four networks' shares, interchange by date, network fee, fraud, merchant discount, rails; premiums by line, region shares, combined ratios, expenses, claims lags, catastrophe losses, solvency rules; rivals' shares; bank and insurance regulators and their dated actions), every value with its source tag, money converted to 2010 dollars at load (`cpi`), and `fx_history.yaml` (each region's basket and its countries' monthly exchange and policy rates, 2008-2025, FRED), whose indexes are built exactly at load. `save_meta.schema_version` is 68. Existing saves have no finance markets and no records. Never shown: a stress test's shock before it runs, a run's draw, a catastrophe year before it comes, the drawn growth after 2025, the indexes' walk beyond this month.

### finserv_record

Every financial services record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection (fields listed in `tst.sim.finserv.models`; filled in by M54's later sub-tasks). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

### fx_record

Every currency record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position. |
| `kind` | VARCHAR | no | The collection: `marks` (`product_id`, `region`, `segment`, `price_cents` the price last set, `turn` the month it was set: its local value is fixed then), `hedges` (`id`, `company_id`, `region`, `notional_cents` the region's money as US cents at the spot index when bought, `turn`, `settle_turn`, `spot_index` and `forward_index` x 1,000,000, `status` `open`/`settled`, `value_cents` the fair value last booked, `settled_cents` the gain at settlement, `programme` true when a hedging programme bought it), `programmes` (`company_id`, `share` of each month's net foreign revenue, `term_months`, `by_cfo`), `walk` ({`region`, `v` the index x 1,000,000 month by month from `fx.applies_from`}), `months` (`turn`, `company_id`, `region`, `revenue_cents` and `cost_cents` as booked, `untranslated_revenue_cents` and `untranslated_cost_cents` at the indexes they were set at, `hedge_cents` forwards settled; the last `fx.history_months`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Media and entertainment (migration `0070_m55`, M55)

Media (formulas.md 65, M55) lives in `media_record`, one row a record (`tst/db/media_io.py`): every collection of `GameState.media` (`tst.sim.media.models.MediaState`). RNG stream `media` (76). Balance keys `media.*` (`start`, `streaming`, `music`, `games`, `social`, `consumer_apps`, `scale`, `scale_basis`, `growth_after.<category>`, `ads.*`, `kinds.<series|film|game>.*`, `quality.*`, `streaming_service.*`, `game_titles.*`, `social_network.*`, `talent.*`, `rival_cash_cents`, `history_months`, `energy`, `unlock_year`, `lead_role`), plus `rivals.function_mix` for the four categories and the conglomerate industry `media`. Categories `streaming` and `music_streaming` (segment `viewers`), `games` (`players`) and `social` (`users`), all `family: media` (no startups, pitches or angel starts), each with its own `price_index` by region. Segments `viewers`, `players` and `users`. Role `creative_lead`. Accounts `1560_content_assets` (asset: titles capitalised in production, less amortization and write-offs), `4080_revenue_advertising`, `4090_revenue_content`, `5160_content_royalties`, `5170_media_operations` and `6770_content_amortization`. Twenty-two media rivals appended to incumbents.yaml. Data: `media.yaml` (ad spend, digital share and regional shares; iOS shares; privacy rules; internet users and multi-homing; social ARPU by region; format eras; divest laws; streaming and music markets; the ad tier's month; licence availability; games revenue and its regional split; console generations; store fees; loot-box rules; strikes; 33 rival lines' customers or revenue and splits; box office), every value with its source tag, money converted to 2010 dollars at load (`cpi`). `save_meta.schema_version` is 68. Existing saves have no media markets and no records. Never shown: a title's audience before release (drawn at release, never stored before), a lead's `ego` and `loyalty`, seeded eras, generations, strikes and laws before they come, the markets' and ad spend's drawn growth after 2025.

### media_record

Every media record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `titles` (`id`, `company_id`, `name`, `kind` `series`/`film`/`game`, `genre`, `budget_cents` game cents in all, `greenlit_turn`, `dev_months`, `release_turn` planned, `lead_person_id`, `unit_id`, `sequel_of`, `platforms`, `monetisation` `premium`/`free_to_play`, `live_service`, `store` `default`/`epic`, `window` `own`/`licensed`, `service_product_id`, `stage` `development`/`released`/`cancelled`, `months_done`, `spent_cents`, `book_cents` carried, `amortised_cents`, `written_off_cents`, `overrules`, `cuts`, `moves`, `events`, `reach`, `released_turn`, `quality` the multiplier at release, `expected` and `audience` millions (both null before release), `players` millions, `revenue_cents` booked, `attributed_cents` a share of its own service's revenue, `walked_turn`), `leads` (`person_id`, `creative`, `vision`, `ego` and `loyalty` hidden, `reputation`, `company_id`, `deal_from`, `deal_to`, `fee_cents` a year, `titles`, `walked_turn`, `walked_to`), `offers` (`year`, `n`, `turn`, `status` `open`/`signed`/`expired`, `person_id`), `settings` (`product_id`, `ad_tier`, `ad_load`, `format`, `format_turn`, `moderation` `light`/`standard`/`strong`, `ad_pricing`), `licences` (`id`, `company_id`, `product_id`, `fee_cents` a year, `from_turn`, `to_turn`), `laws` (`id`, `product_id`, `region`, `announced_turn`, `deadline_turn`, `status` `pending`/`divested`/`banned`), `months` (`turn`, `product_id`, `customers`, `revenue_cents`, `ad_revenue_cents`, `content_cents`, `costs_cents`, `cash_cents` cumulative, `engagement`, `churn_mult`, `share`, `advantage`; the last `media.history_months`), `ad_months` (`turn`, `region`, `spend_cents`, `digital_cents`, `impressions_m`, `cpm_cents`; the last `media.history_months`), `draws` (`kind` `growth`/`ad_growth`/`era`/`generation`/`strike`/`law`, `year`, `key`, `value`; hidden until they apply), `ad_refs` (`region`, `impressions_m`, `cpm_cents`, `digital_cents`: December 2025's market), `rival_formats` (`product_id`, `format`, `since_turn`), `rival_bonus` (`company_id`, `value_cents`, `turn`), `paid_back` (`product_id`, `turn`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## People depth (M63)

People depth (formulas.md 68, M63) lives in `career_record`, one row a record (`tst/db/careers_io.py`): every collection of `GameState.careers` (`tst.sim.people.careers.CareersState`; `clauses` from M77, formulas.md 71.4). RNG stream `careers` (78). Balance keys `careers.*` (`ambitions`, `reveal`, `progress`, `morale`, `passed_over`, `raise_request`, `contract`, `poach`, `reasons`, `reactions`, `hot_below`, `cold_above`), `promises.*` (a person's promises: `months`, `raise_share`, `team_size`, kept and broken amounts, the memory, `key_ca`), `mentoring.*` and `chemistry.*`. Negotiation deal kind `contract` (index 11). `save_meta.schema_version` is 72. Existing saves have no records: their people's ambitions are drawn and stored in the first month played after loading. Never shown: `ambitions`, `ca_mark`, a contract talk's reservation, a person's loyalty, the true relationship values behind chemistry.

### career_record

Every people-depth record, one row each; a changed record is rewritten alone.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `kind` | VARCHAR | no | Primary key with `key`. The collection: `records` (key `person_id`; `company_id`, `ambitions` hidden, one or two of `title`/`money`/`impact`/`autonomy`/`learning`/`stability`/`family_time`, `drawn_turn`, `level` last month's, `level_since`, `ca_mark` hidden and `mark_turn` (the year's CA mark), `joined_turn`, `last_launch_turn`, `contract_until`, `stated` the wishes they said (public, right or wrong) and `stated_turn`, `raise_asked_turn` an open raise request, `last_request_turn`), `reasons` (key `person_id`; `entries`, a list of `[turn, reason key, morale points]`, the last `careers.reasons.keep_months`), `mentors` (key `mentee_id`; `mentor_id`, `company_id`, `start_turn`), `notes` (key `approach_id`; `told`, whether the person told the player of the rival's approach). |
| `key` | INTEGER | no | The record's id: the person, the mentee or the approach. |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Rivals with strategies (migration `0073_m62`, M62)

Rivals' strategies (formulas.md 67, M62) live in `strategy_record`, one row a record (`tst/db/strategy_io.py`): every collection of `GameState.rival_strategy` (`tst.sim.rivals.strategy.models.StrategyState`). RNG streams `strategy` (77), `strategy_review` (79) and `strategy_guess` (80). Balance keys `strategy.*` (`from_turn`, `review.*`, `reposition.*`, `price_war.*`, `copy.*`, `buy_threat.*`, `founding.*`, `guess.*`, `moves_kept`) and `relations.*` (`decay`, `events.*`, `bands`, `grudge`, `ally`, `negotiation`, `memory_years`). Data: `rivals.yaml` (the seven archetypes' lever weights, the default archetype by 15.1 personality, the switch affinity by personality, and the real companies' 2010 strategies with source tags). `save_meta.schema_version` is 73. Existing saves have no records: every rival holds its 2010 strategy and every relation is neutral. Never shown: a strategy's `archetype` and `bad_years`, a relation's `score`; the player sees moves, statements, news, observed `events` and the analysts' guess (67.6).

### strategy_record

Every rival-strategy record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `strategies` (`company_id`, `archetype` hidden, a rivals.yaml archetype key, `since_turn`, `bad_years` hidden, `reviewed_turn`, `share` hidden, the core category's served share at that review, `ceo_id`; only rivals founded by strategy or switched at a review: the others hold their 2010 strategy), `relations` (`a_id` < `b_id`, `score` hidden, -100 to +100), `events` (`turn`, `actor_id`, `other_id`, `kind` `hostile_bid`/`poaching`/`price_war`/`joint_venture`/`supply_deal`/`licence`; kept `relations.memory_years`), `wars` (`company_id`, `target_id`, `product_id`, `segment`, `start_turn`, `end_turn`), `copies` (`company_id`, `product_id` the copy, null until it launches, `source_product_id`, `segment`, `decided_turn`, `launch_turn`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |


The talent pipeline (formulas.md 69, M70) lives in `talent_record`, one row a record (`tst/db/talent_io.py`): every collection of `GameState.talent` (`tst.sim.talent.models.TalentState`). RNG stream `talent` (81). Balance keys `talent.*` (`energy`, `scout`, `find`, `pool`, `watch`, `bias`, `report`, `partnership`, `university`, `intern`, `accept`, `intake_month`, `reputation`, `rivals`, `training`) and the facility kind `training_centre`. Data: `universities.yaml` (47 universities with a stable id, region, prestige 1-5 and strengths 1-5 by skill family; dossier `docs/v8-research/universities-dossier.md`) and the role `talent_scout` (roles.yaml). `save_meta.schema_version` is 75. Existing saves have no records: no scout, partnership, intern or course, and an empty pool. People in the pool, interns, those offered a place and own graduates are loaded with the live set. Never shown: a report's `bias_pa` and `bias_skill`, a graduate's `ca_mark`, and every field of a rival's shortlist (`growing` too). Its inbox items link with `link_kind` `shortlist`, `universities` or `training` (the screen) and no `link_id`; unlock items use `SYSTEMS` ids 44-47 (`scouting`, `shortlist`, `universities`, `training`).

### talent_record

Every talent-pipeline record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `assignments` (`scout_id`, `company_id`, `region`, `family` or null, `specialism`, `since_turn`), `pool` (`company_id`, `person_id`, `found_turn`, `source` `rival`/`freelancer`/`graduate`/`student`, `scout_id`, `university`, `shortlisted`, `approached_turn`, `watcher_id`), `reports` (`scout_id`, `person_id`, `company_id`, `created_turn`, `months`, `attributes` as `[key, hw, offset, last_updated_turn]` lists, skills then `potential_ability`, `bias_pa` hidden, `bias_skill` hidden), `partnerships` (`company_id`, `university`, `kind` `research`/`careers`, `since_turn`, `due_turn` the next yearly fee), `goodwill` (`company_id`, `university`, `value` 0-100), `interns` (`company_id`, `person_id`, `university`, `start_turn`, `end_turn`), `places` (`company_id`, `person_id`, `university`, `offered_turn`, `join_turn`, `status` `pending`/`accepted`/`declined`, `intern`), `graduates` (`company_id`, `person_id`, `university`, `joined_turn`, `ca_mark` hidden, `mark_turn`), `reputation` (`company_id`, `region`, `value` 0-100), `courses` (`company_id`, `person_id`, `family`, `level`, `start_turn`, `end_turn`, `gain`, `cost_cents`), `budgets` (`company_id`, `unit_id`, `cents_year`, `year`, `spent_cents`), `shortlists` (`rival_id`, `person_id`, `turn`, all hidden). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## Succession (M76)

Succession (formulas.md 70, M76) lives in `succession_record`, one row a record (`tst/db/succession_io.py`): every collection of `GameState.succession` (`tst.sim.automation.models.SuccessionState`). RNG stream `succession` (82). Balance keys `succession.*` (`proposal_sd`, `stalled_months`, `key_min_level`, `key_exits`, `key_exit_share`, `key_exit_months`, `headcount_fall`, `headcount_months`, `headcount_min_loss`, `at_risk_morale`). `save_meta.schema_version` is 77. Existing saves have no records: an area that lost its owner before then is not known. Nothing here is hidden.

### succession_record

Every succession record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `deputies` (`company_id`, `area`, `person_id`, `status` `named`/`proposed`/`declined`, `since_turn`), `vacancies` (an area whose owner left with no deputy: `company_id`, `area`, `person_id` who left, `name`, `since_turn`, and the owner's terms `limit_cents`, `answer_events`, `allow_bold`, `budget_cents`, `guardrails`), `stalls` (an owned area that does nothing: `company_id`, `area`, `reason` `budget`/`time`, `since_turn`), `staff` (the player's company by month end: `turn`, `headcount`, `key_exits` the key people who gave notice that month), `notices` (said once: `kind` `launch_ready`/`headcount_fall`/`key_exits`, `turn`, `ref_id` the product, the staff then or how many, `was` the staff it fell from). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

Honest scale (formulas.md 72, M78) lives in `scale_record`, one row a record (`tst/db/scale_io.py`): every collection of `GameState.scale` (`tst.sim.scaleview.models.ScaleState`). No RNG stream. Balance keys `scaleview.*` (`preview`, `mvno`, `city`, `runway`). Data: telecom.yaml `wholesale_share` (an MVNO's rate by region and year) and `cities` (a city's licence area and share of its region's people). A city's spectrum lease is a `licences` record in `telecom_record` whose `area` is `city:<cities.yaml key>` and `auction_id` 0. A bank's `finserv_record.data` gains `minority_bp` (the share sold to outside holders, basis points; absent = 0) and the status `sold`; `loan.instrument` gains `unit_loan`. `save_meta.schema_version` is 78. Existing saves have no agreement and no warning.

### scale_record

Every honest-scale record, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `mvnos` (`company_id`, `region`, `host_id`, `turn` signed) or `warnings` (`company_id`, `months` threshold, `turn` warned). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |

## The board's year (M77)

The board's year (formulas.md 71, M77) lives in `board_record`, one row a record (`tst/db/board_io.py`): every collection of `GameState.board_room` (`tst.sim.finance.board_models.BoardState`). RNG stream `board_year` (83). Balance keys `board_room.*` (`expect`, `decide`, `request`, `ask`) and `careers.clauses.*`; data `noncompete.yaml` (the longest non-compete each country and two cities allow, with sources). Contract clauses are `career_record` rows of kind `clauses` (`key` the person's id; `company_id`, `signed_turn`, `until_turn`, `release_cents`, `bonus_cents`, `bonus_paid`, `noncompete_months`, `notice_months`, `cliff_months`, `vesting_months`). `save_meta.schema_version` is 77. Existing saves have no records: a board sets its expectations in the first month played after loading, and contracts have no clauses. Never shown: `leniency` and `firmness`.

### board_record

Every record of the board's year, one row each, rewritten by collection when it changes.

| Column | Type | Null | Meaning |
| --- | --- | --- | --- |
| `n` | INTEGER | no | Primary key: the collection's index x 1,000,000 + the record's position (keeps each collection's order). |
| `kind` | VARCHAR | no | The collection: `years` (`company_id`, `year`, `set_turn`, `growth_target`, `money_kind` `margin`/`runway`, `money_target`, `growth_now`, `money_now`, `milestone` `launch`/`region`/`ipo_ready`, `milestone_turn`, `warned` lines, `verdict`, `leniency` hidden), `requests` (`company_id`, `made_turn`, `kind` `cut_burn`/`hire_cfo`/`independent`/`delay_region`, `share`, `baseline_cents`, `months`, `status`, `negotiated`, `answered_turn`, `deadline_turn`, `firmness` hidden), `asks` (`company_id`, `turn`, `kind` `budget`/`deal`/`ipo`, `granted`, `until_turn`, `reason`). |
| `data` | JSON | no | The record's fields, as listed under `kind`. |
