# Pricing: agreed specification

A new section after triage. It keeps people in sync on who prices what and where each pricing
stands. No figures are entered in the app for now: results stay in the actuaries' Excel workbooks
(they will become a database object later). All demo data is **synthetic**.

## What gets priced

- **One pricing per contract.** Every contract of a deal that reaches **Triage completed · Ready for
  pricing** automatically becomes a pricing in the pricing lead's queue ("to assign").
- **A contract is all the layers of one structure** (agreed): a Cat XL with three layers is one
  contract and one pricing ("Cat XL · layers 1-3"). The layers are never priced separately, and they
  share the same attributes through the flow: one pricing (type, actuaries, status, due date) and the
  contract's terms (commission, profit commission, reinstatements, deviations: entered once in the
  setup). The shares (quoted, FOT, written, signed) stay per layer.
- The deal keeps its status; its page shows each contract's pricing status.

## Roles

| Role | Who | Does |
|---|---|---|
| **Pricing actuary** | Every member of the pricing team | Prices as first actuary, reviews as reviewing actuary. Sees all pricings, acts on their own |
| **Pricing lead** | Exactly one pricing actuary at a time | Assigns each pricing: type, first actuary, reviewing actuary; can change the pricing due date |
| **Underwriter** | The deal's underwriter | Sets the pricing due date; is notified when pricings are ready |
| **Admin** | | Can revoke the lead function; settings |

**Lead function:** any pricing actuary can step in as pricing lead (e.g. when the lead is on
vacation); doing so takes the function from the current lead. The admin can revoke it.

## Dates and priority

- **Quote deadline:** when the underwriter answers the client (already on the deal).
- **Pricing due date:** when the underwriter needs the pricing, to study it and discuss it with the
  CUO. It defaults to a few working days before the quote deadline (admin setting), and can be changed
  by the underwriter and by the pricing lead.
- **Pricing priority (0-1)**, ordering the lead's queue: the pricing due date weighs most, then the
  quote deadline, size (at our share, EUR), client tier, and **complexity**, which is the time the same
  contract took in past years: first actuary (start to hand-over) and review (hand-over to both done).
  Weights are admin-editable, and every factor is shown.

## Typical durations

First actuary (from the business): roll-forward at most 2 hours, standard 6 hours to 2 days, in-depth
about 2 days, summer study like a standard. Reviews (assumption, to confirm): 1-8 hours, in-depth 2-12
hours. The app measures durations in hours; the demo history follows these figures.

## Pricing types

Roll-forward, standard, in-depth, summer study. **Suggestion (rules):** new business -> in-depth,
otherwise standard. The lead confirms it and can set roll-forward or summer study.

## Assignment

The lead picks the first actuary and (except for roll-forwards) the reviewing actuary, who must be a
different person. The app suggests both from:
- experience with the contract's **line of business** and the **cedent's country** (past pricings),
- **workload** (open pricings against capacity),
- **continuity**: who priced this contract before.

Suggestion score (0-1, admin-editable weights, every factor shown with its reason):
`0.30 × line + 0.25 × country + 0.20 × continuity + 0.25 × availability`, where line and country are
completed pricings in the last 3 years (as first actuary 1, as reviewer 0.5) relative to the most
experienced actuary; continuity is 1 for the same role on this contract last time, 0.5 for having
worked on it before; availability is 1 - (open pricings + 0.5 × open reviews) / capacity.

Most contracts were priced before. The earlier pricing of the same contract is found in three steps:
1. the **renewal link** (the pricing covering the same structure in the renewed deal),
2. the same **cedent + programme name** (unified wording) and structure,
3. **by meaning**: embeddings of the contract identity in the unified wording, but only among earlier
   pricings with the same cedent, layer, structure **and line**, above 0.85 similarity. Measured: a
   renamed contract scores 0.89-1.00, but another programme of the same cedent and structure reaches
   0.87-0.92, always with a different line; so the structured fields filter and the embedding ranks.

The screen says how the match was found; the lead can relink it or mark "not priced before". It feeds
continuity and complexity.

## The loop

Roll-forward (no reviewer):

```
To assign -> Assigned -> First actuary: in preparation -> done  => Pricing completed
```

Standard / in-depth / summer study (with reviewer):

```
First actuary:     in preparation -> handed over -> done
Reviewing actuary: (waiting) -> in review -> done
Pricing completed when BOTH have marked done (any order).
```

- At hand-over, the reviewing actuary is **notified**.
- Questions and corrections between the two go by email; the app only tracks status.
- Every step is timestamped (this is the history that complexity uses).

## Notifications (in-app inbox)

- Reviewing actuary: "the first actuary has handed over the pricing".
- Underwriter: "pricing of contract X is ready (both actuaries agreed)", plus "deal fully priced"
  when every contract of the deal is completed.
- Actuaries: when a pricing is assigned to them.

## Demo data

6 pricing actuaries with different line and country experience, and 3 years of simulated pricing
history (for experience, continuity and complexity).

## Pricing scope: bundled and split pricings

Not every pricing is exactly one contract:
- **Bundled**: one pricing covers several contracts of the same deal (e.g. a quota share and the Cat XL
  protecting its retention, priced together). A contract's own layers are always in the same pricing.
- **Split**: one contract is priced in several parts (rarer), e.g. per line of business.

So a pricing has a **scope**: a set of pieces, each a contract (optionally with the part it covers).

| Case | Scope |
|---|---|
| Normal | 1 pricing -> contract A (all its layers) |
| Bundle | 1 pricing -> contracts A + B (e.g. QS + Cat XL) |
| Split | pricing "Motor TPL" -> contract A · pricing "Motor own damage" -> contract A |

Agreed rules:
- **Setup**: each contract lists its **lines of business** (one or more; default the deal's line). Just
  the lines, no per-line amounts. The **gate is unchanged** (it keeps using the deal's line).
- Pricings are created **one per contract** (all its layers) when the deal is ready for pricing.
- The **first pricing actuary** decides the scope (not the reviewer, not the lead):
  - **merge**: pricings of the **same deal** where they are **already the first actuary** into one;
  - **split**: a pricing into parts with **free names** (e.g. "Motor TPL", "Motor own damage"); every
    part covers all the layers, and keeps the type, first actuary and reviewer (the first actuary can
    change the type per part). A split never separates the layers;
  - only **before the hand-over** (not started or in preparation); after that the scope is fixed;
  - recorded in the pricing's history, **no notification**.
- A split part can name the lines it covers (a multi-line contract split by line: "Casualty part" = Casualty);
  otherwise it covers all the lines. Merging parts back combines their lines.
- A contract is priced when **every** pricing covering it is completed; "deal fully priced" likewise.
- Size: a bundle adds up its contracts; a split contract's size is shared equally among its parts.
- Complexity: a merge adds the earlier pricings of the merged contracts; a split shares the expected time
  among the parts ("split into 3 parts, so about 9 hours each").
- Experience, continuity, complexity and the earlier-pricing search work on the scope (all its lines;
  a bundle or split this year can link to one or several earlier pricings).

## The pricing list

One list of every pricing (the actuaries see all, underwriters those of their countries), filtered by
**status**: All open · To assign · Repricing (only when there are some) · Assigned · In progress ·
Completed · All, each with its count. Actuaries can narrow it to **my pricings** (first actuary) or **my
reviews**. The pricing lead and the admin start on "To assign", everybody else on "All open".

## Contract chat

Each contract (all its layers) has a small **chat** on the deal page and on its pricing's page (a
bundled pricing shows one tab per contract). Anyone who may see the deal can write; the underwriters and
the actuaries use it for questions about the contract. **Every message notifies** the deal's
**underwriter** and the contract's **first actuary** (the author excepted) in the in-app inbox. The
inbox refreshes every 10 seconds; new notifications pop up as a toast, and as a desktop alert when the
person turned them on (bell -> "Desktop alerts") and the app is in the background.

## Referral (after pricing)

Once **every pricing of a deal is completed**, the deal enters **referral**: does the deal touch
delicate aspects of the underwriting strategy (limits, exposure per country…)?

- A **referral gate** (fixed, admin-editable rules; **placeholders** until the real CUO referral
  requirements are known) decides who takes the decision. Any hit means a **CUO referral**:
  - deal limit / premium at our share above a threshold (default EUR 100m / 20m);
  - **exposure per country**: our live limit at share (deals in pricing, referral or offer, this one
    included) above that country's budget (default EUR 250m; JP 150m, US 400m, NZ 80m, CL 60m);
  - the CUO **accepted the deal with conditions** at triage.
- **CUO referral** (discussed in the underwriter's weekly 1:1, or an ad-hoc slot, like triage): the CUO
  **completes** it (-> offer), asks for a **repricing**, or **declines** the deal.
- **The underwriter decides alone**: **complete** (-> offer), **repricing**, **decline**, or **refer to the
  CUO** voluntarily.
- **Declined**: final, nothing else happens.
- **Repricing**: the decider picks which pricings to redo (default: all), with a reason and a new pricing
  due date. Those pricings reopen as a new **round** with the **same first and reviewing actuaries**, and
  wait as "Repricing: to prioritise" in the pricing lead's queue. The lead re-prioritises them with a
  **boost** (urgent +0.25, normal, low -0.15 on the priority) and releases them; both actuaries are
  notified. When everything is priced again, the referral gate runs again (a new referral round).
- **Offer**: see below.

Deals already fully priced when this phase was added enter referral at startup.

## Offer (after referral)

```
Offer -- quote (optional: date, quoted share per contract, note; no prices)
  -- FOTs arrive (date, share offered per contract, offer deadline = respond-by, note)
       -- repricing per FOTs: chosen pricings back to pricing (same actuaries, the lead re-prioritises);
          afterwards referral again or straight back to the offer (the underwriter chooses)
       -- decline (final)
       -- write: our written share per contract -> Written
            -- the cedent's answer: signed share per contract -> Signed (0% everywhere = Not taken up)
                 -- SAP: the export (CSV, one row per contract) is uploaded; an assistant or the
                    underwriter confirms -> registered
```

- The **deadline** used for pricing is the quote deadline before the FOTs, and the **offer deadline**
  (from the FOTs) afterwards: a repricing per FOTs is prioritised against the offer deadline.
- Everything is the deal's underwriter's (or the admin's), except the SAP confirmation (assistants too).
- Written and signed deals count in the live exposure of the referral gate; not taken up doesn't.

## Build status

| Milestone | Scope | Status |
|---|---|---|
| 1. Pricing core | Actuaries and the lead function, a pricing per contract (automatic), pricing due date, priority with complexity, the two-actuary loop with timestamps, in-app notifications, pricing queue and screen, pricing status on the deal page, 3 years of simulated history | Done |
| 2. Assignment help | Ranked first actuaries and reviewers with reasons, team workload, earlier pricing found by renewal link / name / embeddings (lead can relink), type reason | Done |
| 3. Dashboard and docs | Pricing dashboard (open work, on time, durations by type, monthly), pricing weights on the rules page, user guide ([wiki page 18](../wiki/18-Pricing.md)) | Done |
| 4. Pricing scope | Contract lines, merge and split by the first actuary (parts can name their lines), completion per contract, scope-aware history, complexity and suggestions | Done |
| 5. Referral | Referral gate (placeholders), CUO or underwriter decision, repricing rounds re-prioritised by the lead, offer status | Done |
| 6. Offer | Quote, FOTs (offer deadline), repricing per FOTs (referral again or not), write, signed / not taken up, SAP export and confirmation | Done |
| 7. Contracts and chat | Layers of a structure = one contract (one pricing, shared terms), the pricing list by status, the contract chat with notifications (toast, desktop alerts) | Done |

## Where the code lives

| Path | What |
|---|---|
| `backend/app/pricing/domain.py` | Types, statuses, the loop (steps, completion), working days |
| `backend/app/pricing/priority.py` | The 0-1 pricing priority |
| `backend/app/pricing/access.py` | Who may see and do what |
| `backend/app/pricing/assignment.py` | The suggestion score |
| `backend/app/pricing/knowledge.py` | Contract embeddings and the by-meaning search |
| `backend/app/pricing/insights.py` | The pricing dashboard numbers |
| `backend/app/models.py` (`PricingScope`) | What each pricing covers: one row per contract |
| `frontend/src/deals/pricing/ScopeCard.tsx` | The first actuary's merge / split / type controls |
| `backend/app/deals/referral.py`, `referral_flow.py` | The referral gate and the referral decisions / repricing |
| `backend/app/deals/offer.py` | The offer phase and the SAP export |
| `backend/app/pricing/service.py` | Creating pricings from a deal (`contract_groups`: layers by structure), previous pricing, history durations, complexity, notifications, the lead |
| `backend/app/api/deal_chat.py`, `frontend/src/deals/ContractChat.tsx` | The contract chat and its notifications |
| `frontend/src/deals/contracts.ts` | Layers grouped into contracts on screen |
| `backend/app/api/pricing.py` | `/api/pricing`, `/api/pricing/lead`, `/api/deals/{id}/pricing-due-date`, `/api/notifications` |
| `backend/app/scripts/seed_pricing.py` | Actuary specialities and the simulated history (run by `make seed-deals`) |
| `backend/tests/test_pricing.py` | Tests for the loop, permissions, priority |
| `frontend/src/deals/pages/PricingQueuePage.tsx`, `PricingPage.tsx`, `frontend/src/deals/pricing/` | The pricing screens and the deal page's pricing card |
| `frontend/src/deals/NotificationBell.tsx` | The in-app inbox, toasts and desktop alerts |

The pricing weights and the default due-date offset are part of the deal rules (`pricing` section), set on
the admin's **Gate & priority rules** page; saving recalculates every open pricing's priority.
