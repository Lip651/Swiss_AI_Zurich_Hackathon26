# Reinsurance deal triage: agreed specification

Triage of reinsurance deals, from submission to "Ready for pricing". All demo data is **synthetic**.

## Roles

| Role | Sees | Does |
|---|---|---|
| **Underwriting assistant** | All deals (works for the whole pool of underwriters) | Creates deals, does the submission setup data entry, uploads cedent files, picks the underwriter |
| **Underwriter** | Deals whose countries include one of their country office(s). Never deals of underwriters outside that | Reviews the setup, submits to the gate, declines (any time before pricing), marks "Triage completed" when no triage is required, attends the weekly 1:1 with the CUO |
| **CUO** (a single person) | All deals | Runs the triage discussions: accept / accept with conditions / reject (final) / send back for rework. Books ad-hoc slots |
| **Admin** | Everything | Gate rules and thresholds, cedent list with tiers, FX rates to EUR, roster, meeting slots |

"Team" = country office. A deal can cover several countries.

## Lifecycle

```
Received → Setup in progress → (underwriter submits) → Gate
  ├─ Triage required → CUO triage queue (on the underwriter's next weekly 1:1)
  │     ├─ Accepted / Accepted with conditions → Triage completed → Ready for pricing
  │     ├─ Rejected (final)
  │     └─ Sent back → Setup in progress (resubmit through the gate)
  └─ Triage not required → underwriter: Triage completed → Ready for pricing, or Declined
Declined: by the underwriter, at any stage before Ready for pricing, with a reason.
```

"Ready for pricing" hands over to the **Pricing section** (a separate topic, later).
CUO conditions and discussion notes are recorded in the deal's activity history.

## Data

A deal is a hierarchy: **deal → programs → contracts → layers**.

**Deal**: the contracts the underwriter treats as one for the underwriting decision (it should hold
every contract whose decision depends on the others; unlike a bouquet, which the cedent defines with a
commercial focus). Name, broker (or direct), underwriting year, inception, expiry, multi-year flag,
business type (treaty / facultative), new vs. renewal, submission text (broker email / slip), optional
cedent files (triangles, historical losses, exposures: Excel / CSV / PDF upload, none compulsory),
underwriter, "renewal of" link, priority (0–1). Its **cedents, countries, lines of business and SAP
numbers** are the union of its programs and contracts (shown on the deal, used for search and visibility).

**Program** (1..n per deal): contracts (or parts of them) with a **common exposure**. A name and **one
or more lines of business**.

**Contract** (1..n per program): the legally binding agreement with **one cedent**. One **structure**
(quota share, surplus, XL per risk, XL cat, stop loss), one currency, the **countries** it is exposed to
(usually the underwriter's country, others can be added), its **SAP number** (known for renewals,
required to confirm the SAP registration), and its **terms** (commission, profit commission, unlimited
reinstatements, deviations from guidelines). A deal can hold contracts of several cedents.

**Layer** (1..n per contract): limit, retention / attachment, premium (EPI), our share %. The layers of
a contract always go through the flow together (one pricing, one chat); the offer shares (quoted, FOTs,
written, signed) are per layer.

Amounts are converted to **EUR** with an admin-editable rate table.

## Intake and renewals

Deals are created manually by an assistant (or the admin) on **New deal**; only the name is needed to
save. Beside the setup, **similar past contracts** are ranked against the contract being edited (cedent,
structure, deal name, the program's lines, countries; RAG over past deals when embeddings are configured,
see AI below). Picking one copies its **whole deal** (name, broker, flags, programs, contracts with SAP
numbers, layers with amounts marked "copied · check" until edited). The new deal keeps its own
underwriting year; the past dates (period, quote deadline, pricing due) move by the difference in years.
Only a past deal of the **same programme** (same cedent, nearly the same deal name) is linked as
"renewal of" and sets the deal to renewal; its gate result, CUO decision, conditions and notes are then
shown on the new deal, and the pricing finds the previous year's pricing through the link.

## Gate (fixed, admin-editable rules; never AI)

Client and line criteria are checked for every cedent and every program line, territory and terms per
contract (its own countries), size per layer; **any hit makes the whole deal "Triage required"**. Each result shows which
criteria fired, on which contract, and the rule version.

- Size: limit, premium or exposure at our share (EUR) above thresholds
- Client / broker: new cedent, new broker, cedent on the watch list
- Line / territory: lines of business needing triage, sanctioned or cat-exposed territories
- Terms: multi-year, unlimited reinstatements, retro, deviations from guidelines

## Priority (0–1, weighted rules, every factor shown with its contribution)

Deadline (days to the broker's quote deadline / inception), size (premium / limit at our share in
EUR), client importance (cedent tier: Key / Standard / Other). Orders the CUO queue and each 1:1
agenda.

## CUO meetings

Each underwriter has a **weekly 1:1** with the CUO (never all together): a weekday and a time in
Zurich time (`DEALS_TIMEZONE`), seeded from `kb/deals/people.yaml` and changeable by the CUO or the
admin on the Triage meetings page. Triage-required deals go on that underwriter's next 1:1 agenda,
ordered by priority. If a deal's deadline (the quote deadline, else the inception) falls before the
meeting where it would be discussed, or the underwriter has no weekly slot, the deal is **flagged**
and the CUO can book an **ad-hoc slot** (or move / cancel it). Resubmitting a sent-back deal starts
a new round: any ad-hoc slot is cleared.

## AI (reads and drafts; never decides)

1. **Pre-fill** the submission setup from a pasted broker email / slip. Nothing is saved: every field the
   AI filled is marked "AI · check" until a person touches it. Cedent and broker names are snapped to the
   lists when close. Without a model, the button says so.
2. **Similar past contracts** (beside the setup; "same programme" = renewal). Every text is first put in one **unified
   wording**, for word comparisons and embeddings alike: "Excess of Loss" -> "XL", "Aggregate Excess of
   Loss" -> "Agg XL", "Surplus" -> "Spls", "Quota Share" -> "QS" (and "Catastrophe" -> "Cat"). The
   contracts in the database are ranked against the contract being edited: cedent 35%, structure 20%,
   deal name 20%, the program's lines 15%, countries 10% (re-weighted over what is filled in; best
   contract per deal; below 40% not shown). A match with the same cedent and nearly the same deal name
   (legal suffixes and typos tolerated) is marked **same programme**: most likely last year's version.
   The embedding similarity of "cedent - deal name" adds 10% to the score. Measured on the unified wording: embeddings
   put a renamed programme (0.90) in the same range as another programme of the same cedent (0.86-0.95,
   e.g. "Motor XL" vs "Motor Agg XL" 0.95), so they support but don't decide. A same-year match of the same
   programme is shown as a possible duplicate.
   Using one copies its whole deal (name, broker, dates, programs, contracts with SAP numbers, layers with amounts marked
   "copied · check"). The deal keeps its underwriting year and every date (period, quote deadline, pricing due) moves to it; only the same
   programme is linked as "renewal of" (the pricing's previous year), and the earlier triage outcome is then shown on the deal.
3. **Similar past deals**: closed deals (ready for pricing, declined, rejected) closest by embedding.
4. **Triage briefing** for the CUO: summary, key risks, precedents, questions. Grounded only in the deal,
   the gate result, last year, similar deals and matching guideline sections; citations it wasn't given are
   removed; it never recommends a decision. Drafted by the CUO, the admin or the deal's underwriter and
   stored on the deal. Without a model, a rule-based briefing is built from the same facts.
5. **Deal Copilot** (⌘K on the deal screens): answers only from the guidelines and the deals the asker may
   see, citing [D-123] / [G-...]; refuses anything that isn't underwriting work. When a deal is open, the
   search also uses what the deal is about.

All data sent to the model is synthetic.

## Messages, team workload, knowledge base

Reinsurance versions of the service-desk features of the same names.

- **Messages.** Team channels and direct messages; only members read and write a channel.
  - One channel per **country office** (its underwriters, the assistants, the CUO), the **pricing team**
    (actuaries, the CUO) and **underwriting** (everyone). The admin is in every team channel.
  - **Direct messages** between any two people on the roster.
  - **About a deal:** "Message / escalate" on a deal sends a message that links to it, to a person or
    a channel. Every recipient must be allowed to see the deal (an underwriter of another office can't
    be sent one). An **escalation** is recorded in the deal's activity. The AI drafts the text from the
    deal's facts (status, deadline, triage reasons, setup), with a template when no model is available;
    the sender edits it and sends.
  - Unread counts per channel and in the sidebar. Direct messages and escalations also go to the bell;
    team-channel messages don't (they would drown it).
- **Team workload.** For everyone: each underwriter's active deals by phase (setup, gate decided,
  pricing, referral, offer), due within 7 days, overdue, flagged (deadline before the triage meeting),
  next deadline. The deadline is the FOT deadline at the offer, else the quote deadline. Counts cover the
  whole team; deal names only the deals the viewer may see. Also the assistants' deals in setup and the
  actuaries' open pricings and reviews against capacity.
- **Knowledge base** (admin). The guideline sections with their embedding status; how many deals and
  pricings are embedded; a test search returning exactly what the Copilot would retrieve; **Re-sync from
  files** reloads the roster, cedents and guidelines and embeds what changed. The guidelines are edited
  in the file, not in the app.

## Demo roster and dashboard

1 CUO, 1 admin, 3 assistants, about 8 underwriters across CH, DE, FR, UK and US.
Dashboard: deals per status, % needing triage, CUO decision mix, time from received to triage
completed, the criteria that fire most.

## Build status

| Milestone | Scope | Status |
|---|---|---|
| 1. Workflow core | Tables, roles and visibility, gate, priority, lifecycle, CUO decision, file upload, admin rules page, synthetic demo deals, deal list and deal screen | Done |
| 2. CUO side | Weekly 1:1 agendas per underwriter, "deadline before the meeting" flag, ad-hoc slots, editable weekly slots | Done |
| 3. AI | Setup pre-fill from a broker email, similar past contracts (renewals marked; embeddings support), similar deals, triage briefing, Copilot | Done |
| 4. Dashboard and docs | KPIs dashboard, user guide ([wiki page 1](../wiki/01-Reinsurance-Deal-Triage.md)) | Done |
| 5. Team | Messages (channels, direct messages, AI-drafted escalations), team workload, knowledge base screen | Done |

## Where the code lives

| Path | What |
|---|---|
| `backend/app/deals/domain.py` | Statuses, roles, lines, structures, countries, allowed transitions |
| `backend/app/deals/gate.py` | The gate (plain rules, no AI) |
| `backend/app/deals/priority.py` | The 0-1 priority formula |
| `backend/app/deals/access.py` | Who may see and do what |
| `backend/app/deals/meetings.py` | When a triage-required deal is discussed, and the deadline flag |
| `backend/app/deals/knowledge.py` | Deal embeddings, similar past contracts, similar deals, Copilot retrieval (visibility-filtered) |
| `backend/app/deals/ai.py` | Pre-fill extraction, triage briefing (with a rule-based fallback), Copilot prompts and refusal |
| `backend/app/deals/insights.py` | The dashboard KPIs (plain Python, tested) |
| `backend/app/api/deal_ai.py` | The AI endpoints (`/api/deals/extract`, `/contract-candidates`, `/{id}/renewal-template`, `/{id}/similar`, `/{id}/briefing`, `/copilot/stream`) |
| `backend/app/kb/deals/guidelines.md` | Synthetic underwriting guidelines: one citable document per `##` section |
| `backend/app/api/deals.py` | The `/api/deals` endpoints |
| `backend/app/deals/messaging.py`, `backend/app/api/messages.py` | Channels, membership, messages, escalations and drafts (`/api/messages`) |
| `backend/app/deals/workload.py`, `backend/app/api/team.py` | Team workload (`/api/workload`) and the knowledge base screen (`/api/knowledge`) |
| `backend/app/kb/deals/` | Synthetic roster (`people.yaml`) and cedent list (`cedents.yaml`) |
| `backend/app/scripts/seed_deals.py` | Synthetic demo deals (`make seed-deals`, `make clear-deals`) |
| `backend/tests/test_deals.py` | Tests for the gate, priority, lifecycle and access |
| `frontend/src/deals/` | The deal screens (served at `/deals`) |
