# 1 · Reinsurance deal triage

Reinsurance **deals** go through a **submission setup**, a fixed-rules **gate**, and when needed a **triage with the CUO**,
until they are **ready for pricing**. The agreed requirements are in
[docs/deals/SPEC.md](../deals/SPEC.md); this page is the guide to using it.

All people, cedents, brokers, guidelines and deals are **synthetic**. The AI features send deal text
only to Azure OpenAI in your company's own tenant (see [Configuration](04-Configuration.md)).

![The CUO's triage queue](../images/deals/queue.png)

## Run it

```bash
make up              # start everything (keep this terminal open)
make seed-deals      # in a second terminal, once: 80 synthetic deals over the past 8 weeks
```

Open **http://localhost:5173**. `make clear-deals` removes the demo deals; deals people create are never touched. Without an AI key everything except the AI
features works, and the briefing falls back to a rule-based version.

## Who does what

Use the persona button (top right) to act as anyone. There is no login in this prototype.

| Role | Sees | Does |
|---|---|---|
| **Underwriting assistant** (Lena Vogel) | Every deal: works for the whole pool | Creates deals, does the submission setup, attaches cedent files, picks the underwriter |
| **Underwriter** (Jonas Keller: CH, DE, AT, IT, FR, Benelux, ES, PT, PL; Oliver Hughes: GB, IE, US, CA, MX, CL, JP, AU, NZ, TR) | Deals with a contract exposed to one of their countries (their "team" is their country office) | Reviews the setup, **submits it to the gate**, completes or declines deals without triage, attends the weekly 1:1 with the CUO. Acts only on their own deals |
| **CUO** (Sofia Brandt) | Every deal | Runs the triage: accept, accept with conditions, send back, reject. Books ad-hoc slots, changes weekly 1:1s |
| **Actuary** (Mathilde Roux, pricing lead; Stefan Huber) | Every deal | Prices the contracts and reviews each other's pricings: see [Pricing](02-Pricing.md) |
| **Admin** | Every deal | Gate, priority and pricing rules (e.g. actuary capacity), exchange rates; can act on any deal |

## The lifecycle

```mermaid
flowchart LR
  R[Received] --> S[Setup in progress]
  S -->|underwriter submits| G{Gate: fixed rules}
  G -->|any criterion fires| T[Triage required]
  G -->|none| N[Triage not required]
  T -->|CUO accepts / with conditions| P[Ready for pricing]
  T -->|CUO sends back| B[Sent back for rework]
  B -->|underwriter resubmits| G
  T -->|CUO rejects| X[Triage rejected]
  N -->|underwriter completes| P
  N -->|underwriter declines| D[Declined]
  S -.->|decline, any time before pricing| D
```

**Sent back for rework**: the deal is back with the underwriter (in their to-do), with the CUO's note
on what to rework. It leaves the CUO's "Triage & referral" list and the triage meetings, and comes back
only when the underwriter submits it again and the gate again requires triage.

"Ready for pricing" hands every contract to the **Pricing section**; once all are priced the deal goes
through **referral** (CUO or underwriter) to the **offer** (quote, FOTs, write, signed line, SAP): see
[Pricing](02-Pricing.md).

**Where a deal shows up after triage.** Each persona's to-do list shows what is waiting for them:
- The actuary's **Ready for pricing** lists deals being priced.
- The underwriter's **My to-do** lists the referrals they decide themselves, offers (quote, FOTs, write),
  the cedent's answer and SAP.
- The CUO's **Triage & referral** lists CUO referrals.

While a deal is being priced it sits in **My deals** and **My offices**, with "Pricing: 1 of 2 done" under its
status. **Show closed** only adds declined and rejected deals, plus signed or not-taken-up deals already
registered in SAP.

## Deal structure

A deal is a hierarchy, entered in the setup under **Programs and contracts**:

```mermaid
flowchart LR
  D[Deal] --> P1[Program: Property<br/>lines: Property, Engineering]
  D --> P2[Program: Motor<br/>line: Motor]
  P1 --> C1[Contract: Cedent A · Cat XL<br/>countries CH, AT · SAP RV-…]
  P1 --> C2[Contract: Cedent B · QS<br/>country CH]
  P2 --> C3[Contract: Cedent A · Risk XL]
  C1 --> L1[Layer 1]
  C1 --> L2[Layer 2]
```

- **Deal**: the contracts the underwriter treats as one for the underwriting decision; it should hold
  every contract whose decision depends on the others (unlike a bouquet, which the cedent defines with
  a commercial focus). The deal carries the name, broker, period, deadlines and underwriter.
- **Program**: contracts (or parts of them) with a common exposure, on **one or more lines of business**.
- **Contract**: the legal agreement with **one cedent**: one structure (QS, surplus, Risk XL, Cat XL, stop
  loss), one currency, its terms, the **countries** it is exposed to (it starts with the underwriter's,
  others can be added) and its **SAP number** (known for renewals; required before the SAP registration).
  A deal can hold contracts of **several cedents**.
- **Layer**: limit, retention, premium (EPI) and our share.

The deal shows the union of its cedents, countries, lines and SAP numbers. The **countries** decide which
country offices see the deal; the deal list and search find a deal by any of its cedents or SAP numbers.
Each contract is priced on its own (all its layers together) and has its own chat.

### Where each value lives

| Level | Values |
|---|---|
| **Deal** | Name, broker (empty = direct), **underwriting year** (UWY), inception, expiry, quote deadline, pricing due date, business type (treaty / facultative), new or renewal, multi-year, retrocession, broker email / slip text, underwriter, "renewal of" (the previous year's deal), cedent files |
| **Program** | Name, **one or more lines of business** |
| **Contract** | **Cedent**, structure, currency, **countries exposed**, **SAP number**, terms (commission, profit commission, unlimited reinstatements, deviations from guidelines) |
| **Layer** | Layer number, limit (100%), retention / attachment, premium EPI (100%), our share %; later the offer shares (quoted, FOT, written, signed) |

The **year** is the deal's: every contract of a deal belongs to its underwriting year. A contract copied
from a past deal belongs to the new deal's year (see [Creating a new deal](#creating-a-new-deal)).

### What the structure drives

| Step | Works on |
|---|---|
| **Gate** | Client checks (new cedent, watch list) for every cedent; line checks for every program line; territory checks (sanctioned, cat territory) on each contract's own countries; terms per contract; size per layer. Each hit names the contract and layer. Any hit puts the whole deal in triage |
| **Visibility** | An underwriter sees a deal when any contract is exposed to one of their countries |
| **Pricing** | One pricing per contract (all its layers together); the previous year is found through the deal's "renewal of" link (same cedent and structure) |
| **Referral** | Exposure per contract country |
| **Offer** | Shares (quoted, FOT, written, signed) per layer, shown grouped by contract |
| **SAP** | Every contract needs its SAP number to confirm the SAP registration (asked for in the offer card when missing); the export has one row per layer |
| **Chat** | One chat per contract |

What a deal needs before the underwriter can submit it to the gate: an underwriter, the underwriting
year, inception and expiry (expiry after inception), at least one program; every program needs a line
of business and at least one contract; every contract needs its countries and at least one layer.
The deal screen lists what is still missing.

## Creating a new deal

**New deal** (assistants and the admin) is the submission setup: the form on the left, **Similar past
contracts** on the right. Only the deal name is needed to save; the deal is then *Received* (or *Setup
in progress* once it has programs) and the underwriter completes and submits it.

1. **Submission**: paste the broker email or slip. **Pre-fill with AI** reads it into the form: the deal
   fields, and one program whose contracts are the rows of the same structure (a Cat XL with three layers
   is one contract). Every value the AI set is marked **AI · check** until a person touches it.
2. **Deal**: name, broker, business type, new or renewal. Below it, a summary of the cedents, countries,
   lines and SAP numbers entered further down.
3. **Period**: underwriting year (default: next year), inception, expiry, quote deadline (drives the
   priority), pricing due date (empty: a few working days before the quote deadline), multi-year, retro.
4. **Programs and contracts**: **Add program** (name, lines), then contracts inside it (cedent from the
   cedent list, with a hint: key / standard client, on the watch list, or new; structure; currency; SAP
   number; countries; terms) and layers inside each contract. A new contract starts with the previous
   contract's cedent, countries and currency, or with the picked underwriter's countries.
5. **Underwriter**: pick now or later, then **Create deal**.

### Similar past contracts

The panel ranks the contracts already in the database against **the contract you are editing** (outlined
in the form; click into another contract to switch). It updates as you type:

| Compared | Weight |
|---|---|
| Cedent (legal suffixes and typos tolerated) | 35% |
| Structure | 20% |
| Deal name (in the unified wording: "Excess of Loss" → XL, "Quota Share" → QS, …) | 20% |
| The program's lines of business | 15% |
| Countries | 10% |

Only what is filled in counts (with just a cedent, the cedent decides). With the AI configured, the
embedding of "cedent - deal name" adds 10%. Each past deal appears once, with its best contract; below
40% nothing is shown, and only deals you may see are searched. Each card shows the deal (number, name,
**UWY**, status, CUO decision), the matching contract (cedent, structure, layers, program and lines,
countries, SAP number, limit and premium), the match % and what matched. **Same programme** marks the
same cedent with nearly the same deal name: most likely last year's version of this deal. A same
programme in the **same year** is shown as a possible duplicate and can't be copied.

**Use for this deal** copies the **whole past deal**: name, broker, business type, flags, every program,
contract (with its SAP number) and layer. It asks first when contracts were already entered.

- **Year**: the deal keeps its own underwriting year; the period, quote deadline and pricing due date
  move by the difference in years (a 2026 deal copied into 2027 gets its dates a year later).
- **Amounts**: limits, retentions, premiums and shares are copied as a starting point and marked
  **copied · check** until you change them.
- **Previous year**: only a same-programme copy is linked as "renewal of" (and set to *Renewal*); the
  pricing then finds last year's pricing through it, and the earlier triage outcome is shown on the deal.
  Copying another cedent's similar deal leaves the deal as new business, without the link.
- The pasted broker email stays.

On a deal still in setup, the deal screen shows the same form, with the similar contracts above the
deal fields when there are any.

## A five-minute demo

1. **As Lena Vogel (assistant)**, click **New deal**. Paste a broker email into *Submission* and
   click **Pre-fill with AI**: the form fills in, and every value the AI set is marked **AI · check**
   until you touch it. Or type the deal name *Property Cat XL* and, in a contract, the cedent
   *Lago Assicurazioni*: on the right, **Similar past contracts** shows last year's deal first, marked
   **same programme**. **Use for this deal** copies it whole; the year stays this deal's, the dates move
   to it, and the amounts are marked **copied · check** (see [Creating a new deal](#creating-a-new-deal)).
   Pick the underwriter and create.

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

Evaluated on the whole structure; **any hit makes the whole deal "Triage required"**, and each hit says
why, with the numbers, the contract (cedent and structure) and, for the size, the layer. The admin changes thresholds and lists on **Gate & priority
rules**; every save is a new rule version, and past results keep the version they used.

| Category | Criteria (defaults) |
|---|---|
| Size | Per layer: limit at our share above EUR 50m, premium at our share above EUR 10m (converted to EUR with the admin's rates) |
| Client / broker | Every cedent of the deal: new cedent (not on the cedent list), on the watch list; new broker (not a known broker) |
| Line / territory | Any program line Cyber, Credit & Surety; per contract (its own countries): sanctioned territories, cat-exposed territories on a property or cat contract |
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
| **Similar past contracts** (New deal) | Against the contract being edited: cedent 35%, structure 20%, deal name 20%, lines 15%, countries 10% (over what is filled in), best contract per deal. "Same programme" = same cedent + nearly the same deal name, in the unified wording ("Excess of Loss" → XL, "Aggregate Excess of Loss" → Agg XL, "Surplus" → Spls, "Quota Share" → QS), compared as words | The same wording feeds the embeddings, which add 10%: measured, they can't tell a renamed programme (0.90) from another programme of the same cedent (up to 0.95). A same-year match is shown as a possible duplicate |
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
themselves (those you may see). Below: the actuaries' open pricings and reviews against their capacity
(open pricings count fully, open reviews half; capacity 10 by default, set under **Rules → Actuary
capacity**), and the assistants' deals still in setup. Underwriters and assistants have no capacity
number: their rows are counts.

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
