# ADR-001: One command endpoint per trade, served by shared engines

**Status:** Accepted
**Date:** 17 Dec 2026
**Deciders:** Iksula build lead. The owner reviews it in the morning report.

## Context

- The owner stopped the build because the first code guessed business rules. The owner also asked
  for a fully modular build that reuses classes and functions, with no logic written twice
  (rule G202).
- The first code had one REST endpoint per step action (`trades/<pk>/confirmation/<action>`,
  `trades/<pk>/contract/<action>`, and so on). Each step module repeated the same pattern: load,
  check the role, check the state, change, audit, answer.
- The production frontend (decisions D20, D22) talks to the backend through one interface,
  documented in `frontend/API_CONTRACT.md`. Every change to a trade is one command sent to
  `POST /api/trades/{id}/actions`, and the answer is the whole trade (`TradeDetail`).
- Six steps share the same kinds of work:
  - reading documents
  - reviewing extracted fields
  - comparing two documents
  - approving, rejecting or reopening a step
  - sending an email
  - filling templates
  - exporting to Excel

## Decision

1. **One command endpoint.** `POST /api/trades/{id}/actions` takes a typed command.
   - A registry maps each command type to its step, its role area and its handler.
   - The dispatcher, written once, does five things:
     - validates the body
     - checks the role for the area
     - runs the handler in a database transaction
     - writes the audit entry
     - returns the rebuilt `TradeDetail`
2. **Shared engines in `apps/core/engines/`.** They know nothing about trades or steps:
   - `commands`: the registry and dispatcher.
   - `steps`: the step workflow (state per trade and step; approve, reject, reopen). Each step
     registers a readiness check that returns the reasons it is not ready. A non-empty list means
     409 with those reasons.
   - `review`: field review (edit, revert, check) on extracted fields. Every document kind uses it.
   - `compare`: compares two sets of values by field specification. The result is match, variance,
     new or missing, with a decision and a note.
   - `outbound`: outbound email (draft, queue, send through the mail adapter, record the outcome).
   - `documents`: fills Word templates and converts them to PDF when a converter is configured.
   - `excel`: rows to an `.xlsx` file.
   - `sections`: assembles `TradeDetail` from sections that each step module registers.
3. **Step modules only declare.** Each step module registers its pieces in `AppConfig.ready()`:
   - field specifications
   - business rules, each one citing its BRD row
   - command handlers
   - readiness checks
   - detail sections

   A step module never re-implements an engine.
4. **The document pipeline stays as built** (mail intake, reader, AI extraction, routing by
   document kind). Step modules register a handler per document kind, as today.

## Options considered

### Option A: one endpoint per action (the first build)

| Dimension | Assessment |
|---|---|
| Complexity | Low for each endpoint, high in total: about 25 endpoints, each repeating the same checks |
| Fit with the frontend | Poor. The frontend sends commands to one endpoint. |
| Reuse | Low. The role, state, audit and answer logic is repeated per step. |

### Option B: one command endpoint with a registry and shared engines (chosen)

| Dimension | Assessment |
|---|---|
| Complexity | Medium, and written once |
| Fit with the frontend | Exact. It matches `API_CONTRACT.md`. |
| Reuse | High. A new step or command is a handler plus a registration. |
| Testability | Each engine is tested once. Each step tests only its own rules. |

### Option C: generic REST per resource (DRF viewsets per model)

| Dimension | Assessment |
|---|---|
| Complexity | Low to start |
| Fit with the frontend | Poor. The frontend expects one rebuilt trade after each command. |
| Business rules | They would spread across serializers and signals, so they would be hard to trace to the BRD. |

## Trade-off analysis

- Option B moves complexity into one dispatcher and one registry, and every step gains from that.
- The cost is one level of indirection: a command type is found through the registry, not through
  a URL. The registry is printed in the API docs, and every handler cites its BRD row.
- Returning the whole `TradeDetail` after each command costs one extra read per command. For a few
  users working on a few trades at a time, that cost does not matter.

## Consequences

- Easier:
  - adding a command, a check or a step
  - tracing a rule to its BRD row
  - testing each engine once
- Harder: reading the flow from URLs alone. The command table in `docs/api/openapi.yaml` is the
  index.
- The old step endpoints (`trades/<pk>/confirmation/<action>` and the others) are removed. The
  upload, file view and health endpoints stay.
- To revisit: whether the read-only MIS calls need caching once real volumes are known.

## Action items

1. [ ] Build `apps/core/engines/` with tests.
2. [ ] Move Steps 1 and 2 onto the engines, and remove the duplicated logic.
3. [ ] Build Steps 3 to 6 as declarations on the engines.
4. [ ] Keep `docs/api/openapi.yaml` and `TRACEABILITY.csv` in step with the registry.
