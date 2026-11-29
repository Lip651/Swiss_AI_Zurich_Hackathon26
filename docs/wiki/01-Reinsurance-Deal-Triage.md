# 1 · Reinsurance deal triage

Reinsurance **deals** go through a **submission setup**, a fixed-rules **gate**, and when needed a **triage with the CUO**,
until they are **ready for pricing**. The agreed requirements are in
[docs/deals/SPEC.md](../deals/SPEC.md); this page is the guide to using it.

All people, cedents, brokers, guidelines and deals are **synthetic**. The AI features send deal text
to the configured model (OpenAI by default), so use real deal data only with a provider your company
has approved (for example Azure OpenAI in your own tenant, see [Configuration](04-Configuration.md)).

![The CUO's triage queue](../images/deals/queue.png)

## Run it

```bash
make up-local        # start everything (keep this terminal open)
make seed-deals      # in a second terminal, once: 80 synthetic deals over the past 8 weeks
```

Open **http://localhost:5173**. `make clear-deals` removes the demo deals; deals people create are never touched. Without an AI key everything except the AI
features works, and the briefing falls back to a rule-based version.

## Who does what

Use the persona button (top right) to act as anyone. There is no login in this prototype.

| Role | Sees | Does |
|---|---|---|
| **Underwriting assistant** (Lena Vogel, Marco Bianchi, Priya Nair) | Every deal: they work for the whole pool | Creates deals, does the submission setup, attaches cedent files, picks the underwriter |
| **Underwriter** (8, across CH, DE, FR, UK, US) | Deals covering one of their countries (their "team" is their country office) | Reviews the setup, **submits it to the gate**, completes or declines deals without triage, attends the weekly 1:1 with the CUO. Acts only on their own deals |
| **CUO** (Sofia Brandt) | Every deal | Runs the triage: accept, accept with conditions, send back, reject. Books ad-hoc slots, changes weekly 1:1s |
| **Admin** | Every deal | Gate and priority rules, exchange rates; can act on any deal |

## The lifecycle

```mermaid
flowchart LR
  R[Received] --> S[Setup in progress]
  S -->|underwriter submits| G{Gate: fixed rules}
  G -->|any criterion fires| T[Triage required]
  G -->|none| N[Triage not required]
  T -->|CUO accepts / with conditions| P[Ready for pricing]
  T -->|CUO sends back| S
  T -->|CUO rejects| X[Triage rejected]
  N -->|underwriter completes| P
  N -->|underwriter declines| D[Declined]
  S -.->|decline, any time before pricing| D
```

"Ready for pricing" hands every contract to the **Pricing section**; once all are priced the deal goes
through **referral** (CUO or underwriter) to the **offer** (quote, FOTs, write, signed line, SAP): see
[Pricing](02-Pricing.md).

## A five-minute demo

1. **As Lena Vogel (assistant)**, click **New deal**. Paste a broker email into *Submission* and
   click **Pre-fill with AI**: the form fills in, and every value the AI set is marked **AI · check**
   until you touch it. Type a cedent and deal name you've seen before (e.g. *Lago Assicurazioni*,
   *Property Cat XL*): **"We have seen this programme before"** offers last year's deal; **Copy from
   it** takes every field, with the dates rolled forward a year. Pick the underwriter and create. Under **Contracts**, the
   layers are grouped by structure: all layers of a structure are one contract (e.g. a Cat XL with
   three layers), priced together, with its terms entered once.

   ![AI pre-fill](../images/deals/new-deal-prefill.png)

2. **As the underwriter**, open the deal from **My to-do**. The **gate preview** already shows whether
   triage will be needed and why. Click **Submit to the gate**.
3. **As Sofia Brandt (CUO)**, open **Triage meetings**: each underwriter's next weekly 1:1 with its
   agenda, highest priority first, and the deals whose **quote deadline comes before their meeting**
   (book an **ad-hoc slot** for those).

   ![Triage meetings](../images/deals/meetings.png)

4. Open a triage deal and click **Draft briefing**: a one-page note for the discussion, citing last
   year's deal, similar deals and the guidelines. Record the **decision** (conditions and notes are
   kept in the deal's history).

   ![Deal with briefing](../images/deals/deal-briefing.png)

5. Press **⌘K / Ctrl+K** for the **Deal Copilot** ("Which guidelines apply to this deal?"), and open
   the **Dashboard**.

## The gate (never the AI)

Evaluated per contract; **any hit makes the whole deal "Triage required"**, and each hit says why,
with the numbers and the contract layer. The admin changes thresholds and lists on **Gate & priority
rules**; every save is a new rule version, and past results keep the version they used.

| Category | Criteria (defaults) |
|---|---|
| Size | Limit at our share above EUR 50m, premium at our share above EUR 10m (converted to EUR with the admin's rates) |
| Client / broker | New cedent (not on the cedent list), cedent on the watch list, new broker (not a known broker) |
| Line / territory | Cyber, Credit & Surety; sanctioned territories; cat-exposed territories on a property or cat contract |
| Terms | Multi-year, unlimited reinstatements, retrocession, any deviation from the guidelines |

## Priority (0-1)

`priority = 0.45 × deadline + 0.35 × size + 0.20 × client`, every factor shown on the deal:

- **deadline**: 1 when the quote deadline (else the inception) is today or overdue, falling to 0 at 60 days;
- **size**: premium or limit at our share against a reference (EUR 10m / EUR 100m), capped at 1;
- **client**: the cedent's tier (key 1.0, standard 0.5, other or not on the list 0.2).

It orders the CUO's queue and every 1:1 agenda. Weights and references are on the rules page.

## Triage meetings

Each underwriter has a **weekly 1:1** with the CUO (never all together), in Zurich time. A
triage-required deal goes on its underwriter's next 1:1. If its deadline comes **before** that
meeting, or the underwriter has no slot, it is **flagged** (red count in the sidebar) until the CUO
books an **ad-hoc slot** in time. The CUO or admin changes weekly slots with the pencil icon.

## What the AI does (and doesn't)

The AI reads and drafts; the gate and the CUO decide.

| Feature | What it rests on | Guard rails |
|---|---|---|
| **Pre-fill** from the broker email | The pasted text only | Nothing is saved; every AI value is marked until a person touches it; unknown values stay empty |
| **Seen before** (renewals) | Cedent + deal name, in the unified wording ("Excess of Loss" → XL, "Aggregate Excess of Loss" → Agg XL, "Surplus" → Spls, "Quota Share" → QS), compared as words | The same wording feeds the embeddings, which add 10%: measured, they can't tell a renamed programme (0.90) from another programme of the same cedent (up to 0.95). A same-year match is shown as a possible duplicate |
| **Last time** | The renewed deal's gate result and CUO decision | Shown only if the viewer may see that deal |
| **Similar past deals** | Closed deals closest by meaning (embeddings) | Context only |
| **Triage briefing** | The deal, the gate result, last year, similar deals, matching guideline sections | Cites [D-123] / [G-…]; citations it wasn't given are removed; never recommends a decision; rule-based without a model |
| **Deal Copilot** | The guidelines (`backend/app/kb/deals/guidelines.md`) and the deals the asker may see | Cites sources, says so when nothing matches, refuses off-topic questions |

Every text the AI searches (deals, guidelines, questions) is put in the same unified wording first, so
"Motor Excess of Loss" and "Motor XL" are the same thing everywhere.

![Deal Copilot](../images/deals/copilot.png)

## Messages

**Messages** in the sidebar: a channel for your country office (its underwriters, the assistants, the
CUO), the **Pricing team**, **Underwriting** (everyone), and direct messages ("New direct message…").
The sidebar shows how many messages you haven't read; direct messages and escalations also reach the
bell.

On a deal, **Message / escalate** writes to a person or a channel about that deal: pick the recipient,
choose *Escalation* or *Question*, click **Draft with AI** (it uses the deal's status, deadline, triage
reasons and setup; a template when no model is available), edit, send. The message links to the deal,
an escalation is noted in the deal's activity, and you can only send it to people who may see the deal.

## Team workload

**Team workload**: every underwriter's active deals by phase, how many are due within 7 days, overdue,
or flagged (deadline before the triage meeting), and the next deadline; click a row for the deals
themselves (those you may see). Below: the actuaries' open pricings and reviews against capacity, and
the assistants' deals still in setup.

## Knowledge base (admin)

**Knowledge base**: the guideline sections the Copilot cites (green tick = embedded), how many deals and
pricings are embedded, and **Test a question** to see exactly what the Copilot would be given. After
editing `backend/app/kb/deals/guidelines.md`, `people.yaml` or `cedents.yaml`, click **Re-sync from
files** (no restart needed).

## Dashboard

![Deal dashboard](../images/deals/dashboard.png)

Open deals, the share of deals that need triage, deals waiting for the CUO (and how many are
flagged), median time from received to ready for pricing (with and without triage) and from the gate
to the CUO's decision; deals by status, CUO decisions, the gate criteria that fire most (useful for
tuning the rules), and the weekly flow as two small charts on one scale (with a table view).
Underwriters see the numbers for their country offices. With demo data, a badge says so.

## Change the demo data

| File | What |
|---|---|
| `backend/app/kb/deals/people.yaml` | The roster: roles, country offices, weekly 1:1 slots (slots changed in the app are kept) |
| `backend/app/kb/deals/cedents.yaml` | The cedent list with tiers and the watch list |
| `backend/app/kb/deals/guidelines.md` | Underwriting guidelines: one citable document per `##` section |
| `backend/app/scripts/seed_deals.py` | The synthetic deals (`make seed-deals`) |

These files load when the backend starts. Where the code lives: [SPEC.md](../deals/SPEC.md#where-the-code-lives).

## Known limits

- No login: the persona switcher stands in for it, and the backend trusts the email it is sent.
- One currency table and one time zone (Zurich) for the whole module.
- Ad-hoc slots don't check for clashes or length.
- What happens after "Ready for pricing" is described in [Pricing](02-Pricing.md).
