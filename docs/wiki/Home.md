# Reinsurance Deal Triage: project wiki

![The CUO's triage queue](../images/deals/queue.png)

This wiki explains how the app works, how to run it and how to change it. All people, cedents,
brokers, guidelines and deals are **synthetic**.

| # | Page | In one line |
|---|---|---|
| 1 | [Reinsurance deal triage](01-Reinsurance-Deal-Triage.md) | The deal module: roles, gate, CUO triage, meetings, AI, messages, team workload, knowledge base, dashboard |
| 2 | [Pricing](02-Pricing.md) | After triage: the pricing lead, the two-actuary loop, assignment help, referral, offer, dashboard |
| 3 | [Setup and running](03-Setup-and-Running.md) | Install, run, switch databases, deploy, troubleshoot |
| 4 | [Configuration](04-Configuration.md) | Every `.env` setting and the roster files |
| 5 | [Development workflow](05-Development-Workflow.md) | Tests, contract, migrations, CI, where to change what |

The agreed requirements are in [docs/deals/SPEC.md](../deals/SPEC.md) and
[docs/pricing/SPEC.md](../pricing/SPEC.md).

## The deal in 30 seconds

1. An **underwriting assistant** creates the deal and its contracts; the AI pre-fills the setup from
   the broker email and matches last year's deal.
2. The **underwriter** submits it to the **gate**: fixed, admin-editable rules per contract. Any hit
   means the whole deal needs triage. The AI never decides.
3. The **CUO** triages it in the weekly 1:1 with the underwriter (accept, with conditions, send back,
   reject), helped by an AI briefing. Deals without a hit are completed by the underwriter.
4. **Pricing:** the pricing lead assigns each contract to a first and a reviewing actuary;
   roll-forwards skip the reviewer.
5. **Referral:** once everything is priced, the CUO or the underwriter completes it, asks for a
   repricing, or declines.
6. **Offer:** quote, firm order terms, write, signed share (or not taken up), SAP export.
