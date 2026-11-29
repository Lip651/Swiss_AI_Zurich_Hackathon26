# Frontend

React 19 + TypeScript + Vite + Tailwind CSS v4, TanStack Query for data, React Router for pages,
lucide icons. See the [root README](../README.md) for running everything and the
[wiki](../docs/wiki/Home.md) for the screens.

```
src/
  api/
    schema.d.ts       GENERATED from ../contracts/openapi.json. Never edit by hand (npm run gen:api)
    client.ts         typed fetch client (openapi-fetch)
    types.ts          friendly aliases for the generated types
    hooks.ts          system hooks (available models)
    dealHooks.ts      one React Query hook per deal endpoint
    pricingHooks.ts   one React Query hook per pricing endpoint
    teamHooks.ts      messages, team workload, knowledge base
    dealCopilot.ts    Deal Copilot chat stream (sources, tokens)
  components/         UI primitives (ui.tsx), SVG charts, avatars, the model picker
  deals/
    DealsLayout.tsx   sidebar, top bar, role-based navigation, badges, "View as" switcher
    pages/            one file per screen (queue, deal, new deal, meetings, dashboard, rules,
                      pricing list, pricing, messages, team workload, knowledge base)
    pricing/          pricing cards: assignment help, scope (merge / split), repricing, dashboard
    SetupForm.tsx     the submission setup     ReferralCard / OfferCard   referral and offer steps
    ContractChat.tsx  the chat of a contract   NotificationBell           the inbox
    MessageDialog.tsx "Message / escalate" on a deal, with the AI draft
    DealCopilot*      the Copilot panel and its state
  model/              the model picker state
```

Rule of thumb: pages call hooks, hooks call `api`, and nothing else calls `fetch` directly (the
Copilot stream in `api/dealCopilot.ts` and the file upload in `dealHooks.ts` are the exceptions). If the backend changes an endpoint,
`make contract` and the TypeScript compiler shows every place that must change.

The UI hides what a role can't do, and restricted pages are blocked by URL too, but the backend
enforces every permission itself.
