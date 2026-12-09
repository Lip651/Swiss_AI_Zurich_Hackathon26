# 2 · Pricing

After triage, every contract of a deal that is **Triage completed · Ready for pricing** is priced by
the pricing team: **one pricing per contract** (one cedent, one structure; see the deal structure in
[Deal triage](01-Reinsurance-Deal-Triage.md#deal-structure)). Its layers are always priced together ("Cat XL · layers 1-3"),
and the pricing takes the contract's cedent and countries and its program's lines. The app keeps everyone in sync: who prices what, where each pricing stands, and
when it is ready. It records no figures (the results stay in the actuaries' workbooks for now). The
agreed requirements are in [docs/pricing/SPEC.md](../pricing/SPEC.md); this page is the guide.

All actuaries, deals and the pricing history are **synthetic**.

![The pricing lead's queue](../images/pricing/queue.png)

## Run it

Pricing comes with the deal module: `make up`, then `make seed-deals` once (it also creates 3
years of simulated pricing history). Open **Pricing** in the sidebar, and use the persona button
to act as an actuary (the group "Pricing actuaries").

## The pricing list

One table of every pricing, filtered by **status**: **All open**, **To assign**, **Repricing** (when
there are some), **Assigned**, **In progress**, **Completed** and **All**, each with its count.
Actuaries also choose whose: **My pricings** (as first actuary), **My reviews** or **Everyone**.
Actuaries start on "All open" of My pricings; the pricing lead starts on "To assign" of Everyone
(contracts to assign have no actuary yet).

Above the list, the pricing lead (and the admin) see **Team workload**: every actuary's **current**
open work, live from the pricings: open pricings as first actuary, open reviews (open = assigned or in
progress), the pricings they completed as first actuary in the last 30 days (history, not load), and a load bar (open pricings + half the open reviews) against the **actuary
capacity** (10 by default; one number for every actuary, set by the admin under **Rules → Actuary
capacity**). Other actuaries don't see the card. The **Pricing dashboard** shows the same load as a
percentage per actuary (100% = at capacity).

## Who does what

| Role | Does |
|---|---|
| **Pricing lead** (one actuary at a time, Mathilde Roux in the demo) | Assigns each pricing: type, first actuary, reviewing actuary. Can change a pricing's due date and relink its earlier pricing |
| **Pricing actuary** (Stefan Huber and the lead, 2 in the demo) | Prices as first actuary or reviews as reviewing actuary; sees every pricing, acts on their own. **Any actuary can "Act as pricing lead"** (e.g. while the lead is away): the function moves to them |
| **Underwriter** | Sets the pricing due date; is notified when pricings are ready |
| **Admin** | Can revoke the lead function; sets the pricing weights on **Gate & priority rules** |

## The loop

```mermaid
flowchart LR
  A[To assign] -->|lead assigns| B[Assigned]
  B -->|first actuary: start| P[In preparation]
  P -->|roll-forward: done| C[Pricing completed]
  P -->|hand over| H[Handed over]
  H -->|reviewer notified| R[Reviewer: in review]
  R -->|both mark done, any order| C
  C -->|underwriter notified| U[Ready for the underwriter]
```

- **Roll-forward**: no reviewer; completed as soon as the first actuary marks it done.
- **Standard, in-depth, summer study**: the first actuary hands over, the reviewer is notified, and
  the pricing is completed when **both** have marked it done. Questions between the two go by email.
- The underwriter gets **"pricing ready"** per contract and **"deal fully priced"** when every
  contract is done. Notifications are in the 🔔 inbox (top right).

![The reviewer's view](../images/pricing/review.png)

## Bundled and split pricings

Not every pricing is one contract:

- **Layers**: always together. A contract's layers are one pricing, with the contract's terms
  (commission, reinstatements, deviations) entered once in the setup.
- **Several lines**: a program can have several lines of business; its contracts are priced with all of
  them (the first actuary can split by line).
- **Merge** (bundle): the **first actuary** can price several of *their* pricings of the same deal
  together, e.g. a quota share and its Cat XL ("QS + Cat XL (bundle)").
- **Split**: the first actuary can price a contract in **parts with free names** ("Motor TPL", "Motor
  own damage"); every part covers all the layers. A multi-line contract is naturally split by line, and
  each part can name the lines it covers ("Casualty part"). Every part keeps the type and the people;
  the type can change per part.
- Only **before the hand-over**; recorded in the pricing's history.
- A contract is **priced** when every pricing covering it is completed; the deal page shows, per
  contract, the pricings covering it. "Deal fully priced" comes when all are done.

![Splitting a multi-line contract](../images/pricing/scope.png)

## Contract chat

Every contract has a small **chat**, on the deal page and on the pricing's page: the underwriter and the
actuaries ask and answer questions about the contract there (a bundle shows one tab per contract).
**Every message notifies the deal's underwriter and the contract's first actuary** (not the author):
the 🔔 inbox refreshes every 10 seconds, and a new notification pops up at the bottom right. Click
**Desktop alerts** in the inbox to also get a system notification while the app is in the background.

![A contract chat on a bundled pricing](../images/pricing/chat.png)

## Dates and priority

- **Quote deadline**: when the underwriter answers the client.
- **Pricing due date**: when the underwriter needs the pricing, to study it and discuss it with the
  CUO. Default: 5 working days before the quote deadline. The underwriter sets it (deal page or
  setup form), and the lead can change a single pricing's date.

`priority = 0.35 × due date + 0.15 × quote deadline + 0.20 × size + 0.15 × client + 0.15 × complexity`

**Complexity** is how long the same contract took in past years (first actuary + review), e.g.
"took 1.6 days on average over the last 3 years"; 48 hours scores the full factor. Without history,
the typical time for the line is used. Every factor is shown on the pricing. Durations are measured in
hours (roll-forwards take up to 2 hours; standard pricings 6 hours to 2 days; in-depth about 2 days;
summer studies like a standard).

## Assignment help

When assigning, the app ranks the actuaries (a suggestion; the lead decides):

`score = 0.30 × line + 0.25 × country + 0.20 × continuity + 0.25 × availability`

- **line / country**: completed pricings in the contract's line of business and for cedents of the
  same country in the last 3 years (reviews count half), relative to the most experienced actuary.
  Experience is about the line and the country, not the contract type.
- **continuity**: had the same role on this contract last time (1), worked on it before (0.5).
- **availability**: 1 - (open pricings + half the open reviews) / capacity. Over capacity is flagged.
  **Capacity** is one number for every actuary, set by the admin under **Rules → Actuary capacity**
  (default 10): how many open pricings an actuary can carry at once. Example: capacity 10 with 4 pricings
  and 2 reviews open is (4 + 1) / 10 = 50 % loaded, availability 0.50.

The number next to each name (**match %**) is this score, not the load: the higher, the better the
fit. The load is in the row's text ("4 pricings + 2 reviews open, capacity 10").

Once assigned, the card shows **Assigned** with the type and both actuaries; **Adjust assignment**
reopens the choice (changing a person resets their progress and notifies the new one).

Each row shows why, e.g. *"12.5 Aviation pricings in 3 years · 3 for France cedents · was the first
actuary on this contract last time · 1 pricing + 1 review open, capacity 10"*. The reviewer list never
contains the chosen first actuary. The suggested type: new business in-depth, otherwise standard.

![Assigning with suggestions](../images/pricing/assign.png)

## Earlier pricings of a contract

Found in three steps: the **renewal link**, then the same **cedent + programme name** and structure, then
**by meaning** (embeddings) for renamed programmes. All in the unified wording ("Excess of Loss" →
XL, "Surplus" → Spls, …).

The embedding step only compares earlier pricings with the **same cedent, layer, structure and line**
(above 0.85 similarity). Measured: a renamed contract scores 0.89–1.00, but another programme of the
same cedent and structure reaches 0.92 (Motor XL vs Marine XL), always with a different line; so the
structured fields filter and the embedding ranks. The pricing says how its earlier pricing was found
(e.g. "by meaning, 93%"), and the lead can **relink** it or mark it **not priced before**.

## After pricing: referral

When every pricing of a deal is completed, the deal enters **referral** (🔔 to the underwriter). A
referral gate (placeholder rules on **Gate & priority rules**: deal size, exposure per country, CUO
conditions at triage) decides whether the **CUO** decides (in the weekly 1:1 or an ad-hoc slot) or the
**underwriter** alone (who may still refer to the CUO). The decision: **complete** (the deal goes to the
**offer**), **decline** (final), or **repricing**: the chosen pricings reopen as round 2 with the same two
actuaries and a new due date, and wait in the lead's queue until the lead re-prioritises them
(urgent / normal / low) and releases them. Then the referral starts again.

## The offer

After the referral the deal is at the **offer** (deal page, **Offer** card). The underwriter may place a
**quotation** (quoted share per layer of each contract), then records the **FOTs** when they arrive (share
offered per layer, the **offer deadline**). Then: **write** (our written share per layer), **repricing per FOTs**
(chosen pricings go back to pricing with the same actuaries, prioritised against the offer deadline;
afterwards referral again or straight back to the offer), or **decline**. Once written, the **cedent's
answer** is recorded: the signed share per layer (**Signed**), or 0% everywhere (**Not taken up**).
Either way the conditions go to **SAP**: download the export (CSV, one row per layer with its contract's
SAP number, cedent and program), upload it, and an assistant or the underwriter confirms; contracts without
a SAP number get it entered there (every contract needs one).

## Dashboard

**Dashboard → Pricing**: open pricings, pricings past their due date, pricings in review, the on-time
rate (completed by the pricing due date, last 12 months) and the median time to complete; workload
per actuary, median time per pricing type (hover for the first-actuary / review split), and pricings
completed per month, on time and late (with a table view). Underwriters see their country offices.

![Pricing dashboard](../images/pricing/dashboard.png)

## Settings

On **Gate & priority rules** (admin): the default pricing due date (working days before the quote
deadline), the pricing priority weights and horizons, the complexity reference, and the assignment
weights. Saving recalculates the priority of every open pricing.

## Known limits

- No figures are recorded yet; pricing results stay in the workbooks.
- The demo history (source "archive") stands in for pre-app pricings; with real data it would be
  imported once.
- Capacity is one number for the whole team (no vacations or part-time calendar).
