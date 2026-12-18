# Trade to LC: API contract for the web frontend

The frontend talks to the Django REST API through one interface, `Api` in `src/api/contract.ts`.
`src/api/live.ts` implements it and calls the Django API under `/api`.

The app holds no demo data. The test data in `test/data` implements the same interface. It is used
only by `npm run dev:test`, and the build never includes it.

The data shapes are in `src/api/types.ts`. The backend returns the same field names, in camelCase.
Every field in `types.ts` carries a comment with the BRD row or open-question default it comes from.
A value the build has no source for is `null`; the screens show "Not recorded" or "Not found".

## Rules for every call

1. Authentication uses the Django session cookie from Microsoft Entra ID sign-in. The browser stores
   no token.
2. Every POST, PUT, PATCH and DELETE sends the `X-CSRFToken` header with the value of the
   `csrftoken` cookie.
3. A 401 response sends the user to `/api/auth/login?next=<current path and query>`.
4. A 403 response means the user's role may not do this (role matrix, open question Q14). The
   server enforces every role rule; the screens only hide what the role cannot use.
5. An error response carries `{ "detail": "<message>", "code": "<CODE>" }` or DRF field errors
   `{ "field": ["message"] }`. The screen shows the first message to the user, so it must be a plain
   sentence with no stack trace and no internal names. The screens act on one code, `QUOTE_DIFFERS`.
6. A 409 response means the action is not allowed in the trade's current state, for example
   approving a step with fields still to check. The `detail` says what is missing.
7. Every change is written to the audit log on the server with the user and the time. A field edit
   also records the field, the old value and the new value (`AuditEntry.field`, `from`, `to`).
8. Emails that leave the system: the quote request to a bank (while asking the banks is on, which is
   the default), the quote request to finance (while it is off), the request for the go-ahead to finance
   and the copy of the LC documents to a bank. An email to a bank goes only when Treasury or Finance
   presses send after seeing the draft (D17, D35). The request to finance goes by itself.

## Read calls

| Method | Path | Returns |
|---|---|---|
| GET | `/api/me` | `Me`, including `access` per area for the signed-in user |
| GET | `/api/settings/mailbox` | `MailboxSettings` (trade mailbox address, last check, confidence thresholds) |
| GET | `/api/settings/lists` | `Lists` (approved class societies, OGL statuses). An empty list means the value is typed or checked by hand |
| GET | `/api/settings/company` | `Company` (LC applicant for field 50, copy address for emails to banks, company mail domain, `financeEmail`, `askBanks`, `packCheck`) |
| GET | `/api/masters` | `Masters` (suppliers, banks with their document templates, commodities, ports, vessels) |
| GET | `/api/rules` | `Rule[]` (the limits for vessel age and demurrage that step 3 checks; while a limit is off, its line is checked by hand) |
| GET | `/api/users` | `User[]` |
| GET | `/api/roles` | `RoleMatrix` (each area has a `key`). For reading only: the access rules are fixed on the server |
| GET | `/api/templates` | `Template[]` (email templates). `quote_request` goes to finance; `rfq` is the quote request every bank shares; `rfq_bank_<bankId>` is one bank's own text |
| GET | `/api/plan` | `Plan`: versions, lines, changes with their questions, and `columns` while a file waits for its columns. `versions[].canUse` marks a left out version that can be put in use |
| GET | `/api/plan/versions/{id}/columns` | `PlanColumns` of the version in use, to correct a wrong choice. `sheets[].titles` holds the texts to send, with the group name of the row above when a title repeats. Treasury and Finance only |
| GET | `/api/plan/lines/{id}` | one `PlanLine` with its `history` |
| GET | `/api/audit` | `AuditEntry[]`, newest first |
| GET | `/api/reports` | `Report[]` (R1 to R12, each with its schedule, last runs, `failure` of the last scheduled run and `canRun` for the signed-in user) |
| GET | `/api/trades` | `Trade[]` (list view; `next` and `needsMe` are worked out for the signed-in user's role) |
| GET | `/api/trades/{id}` | `TradeDetail` (everything one trade screen needs) |
| GET | `/api/mails` | `Mail[]` (inbox and the emails the system sent) |
| GET | `/api/lcs` | `Lc[]` (LC register). `status` is one of `draft`, `documents`, `submitted`, `approved`, `given` and `issued`. `tc` is the broker's TC number. `fundingCode` and `confPct` are null for users without financing view |
| GET | `/api/mis?trade&supplier&commodity&bank&vessel&stage&status&from&to` | `MisData` (consolidated rows, supplier and bank statistics, measures) for the filters given. `choices` lists the suppliers and vessels the filters can use. A price or amount in another currency than USD is null |
| GET | `/api/files/{id}` | The stored or generated file. PDF and images open inline; other types download. |

A contract can ship on more than one vessel, so `TradeDetail` holds lists:

- `vessels`: one review for each vessel in play, newest first, with its `checks`, accepted reasons,
  emails and whether its voyage is closed.
- `lines`: the LC lines of the trade, each with its quote and go-ahead. `suggestedLines` are free lines of
  the plan that may belong to it. `lineTotals` checks the quantity against the contract.
- `financing`: whether step 4 can be completed, and what is still open.
- `bankAsks` holds the requests to banks. `texts` has the text of each LC line and `banks` has the email of each
  bank, in which the screen fills `{lines}` and `{parts}`. `quoteRequest` is the last request to finance, used
  while asking the banks is off.
- `quote.goAhead.byEmail` is true when the final quote email of finance was the go-ahead. `quote.toCheck` can hold a
  part, `validUntil` and `match`, and `quote.doubts` has the sentences for the user. `validUntil` null means no end date.
- `packs`: one LC application for each line, found by `line`. The list is empty for users without view
  rights on LCs.

Values a user may not see come as null with the rest of the record. The screen shows "Hidden".
`TradeDetail.log` holds the audit entries for that trade.

`Mail.files` holds every attached file. `candidates` are the trades an unlinked email can belong to,
`duplicateOf` is the earlier email with the same TC number, and `notEnglish` marks a document whose
values are typed by hand. A failed send has its reason in `kind`. A file uploaded by hand has an id
that starts with `up-` and can be linked or marked as not relevant like an email.

## Write calls

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/trades/{id}/actions` | one `TradeAction` (below) | the updated `TradeDetail` |
| POST | `/api/plan/actions` | one `PlanAction` (see LC plan below) | the updated `Plan` |
| POST | `/api/mails/process` | `{ "ids": ["m2", "m3"] }` | `{ "processed": 2 }` |
| PATCH | `/api/mails/{id}` | `MailPatch`: any of `trade` (id or null to unlink), `type`, `notRelevant`, `confirmLink` | `Mail` |
| POST | `/api/uploads` | multipart: `file`, `kind` (`DocumentKind`), optional `trade` | `Mail` (stored and queued for reading). A sales contract with no trade starts a contract-only trade. The kind `lc_plan` adds a version of the LC plan (.xls or .xlsx, Treasury and Finance only). A Q88, a vessel nomination and a cost statement are kept in any file type except a program, also when they cannot be read. |
| POST | `/api/mailbox/sync` | none | `MailboxSettings` |
| PUT | `/api/masters/{kind}/{id}` | the row; `kind` is suppliers, banks, vessels, commodities or ports; vessels use the IMO number as id | the saved row |
| POST | `/api/masters/banks/{id}/templates` | multipart: `file` (Word), `kind` (`TemplateKind`), `name`, optional `replaces` (template id; the old file is kept) | `Bank` |
| DELETE | `/api/masters/banks/{id}/templates/{templateId}` | none | `Bank` |
| PUT | `/api/rules/{id}` | `Rule`; `on` true with a whole number sets the limit (age up to 100 years, demurrage up to 1,000,000 USD per day), `on` false clears it | `Rule` |
| PUT | `/api/settings/lists` | `Lists` | `Lists` |
| PUT | `/api/settings/company` | `applicant`, `rfqCc`, `financeEmail`, `askBanks`, `packCheck`; both addresses must be on the company mail domain | `Company` |
| PUT | `/api/templates/{id}` | `Template`; `rfq_bank_<bankId>` gives one bank its own quote request text. The server refuses a field the template does not know | `Template` |
| PUT | `/api/users/{id}` | `User`; a new user has an id the server replaces | `User` |
| PUT | `/api/settings/thresholds` | `{ "high": 90, "medium": 80 }`; high must be above medium | `MailboxSettings` |
| POST | `/api/reports/{id}/excel` | the filters on screen | `{ "fileName", "url" }` |
| PUT | `/api/reports/{id}/schedule` | `{ "schedule": ReportSchedule or null }`; administrators only; scheduled reports are saved for download only, never emailed | `Report` |
| POST | `/api/exports/{view}` | `{ "filters": { ... } }`; `view` is trades, plan, pack, lcs, audit, mis, mis-suppliers, mis-banks, mis-compare or mis-measures. `plan` sends `group`, `bank` and `q`; `pack` sends `trade`, `line` and `lc`; `mis-compare` sends `pick` as a list | `{ "fileName", "url" }`: an Excel file with the rows and columns on screen |

User emails must end in `@emamiagrotech.com`. The server checks this too.

## Trade actions

Every change to a trade is one command sent to `POST /api/trades/{id}/actions`. The `type` field
names the command. The server checks the user's role for the step, checks the trade's state,
applies the change, writes the audit log and returns the whole `TradeDetail`, which the screen puts
in place without reloading. `doc` is `tc`, `contract` or `q88` and defaults to `tc`.

### Steps 1 and 2: trade confirmation and contract (area `trade`; `doc: q88` is area `vessel`)

| type | Fields | What it does |
|---|---|---|
| `editField` | `doc`, `key`, `value` | Changes an extracted field. The original value is kept; the edit is logged with old and new value. |
| `revertField` | `doc`, `key` | Restores the value the system read. |
| `checkField` | `doc`, `key` | Marks a field as checked by the user. |
| `pickValue` | `doc`, `key`, `from` (pdf or body) | The email body and the PDF differ; the user picks which value is used (Q2). |
| `linkSupplier` | `supplier` | Links the seller of the trade to a Supplier Master record when no record has exactly its name. 422 for an unknown supplier, 409 when the trade is linked already. |
| `countersigned` | none | Marks an Emami-issued trade confirmation as counter-signed when the copy came outside the mailbox. |
| `decideVariance` | `field`, `decision` (accepted, rejected or null to clear), `note` | Accepts a difference with a reason, or rejects it (Q4). |
| `setLine` | `index`, `state` (approved, edited, rejected), `value` | Decides one line of a contract that has no trade confirmation. |
| `approveHighConfidenceLines` | none | Approves every pending line at or above the high threshold. |
| `decideRevision` | `accept`, `reason`, `reading` | A revised TC or contract arrived. `reading` is the one the user looked at, from `pendingRevision`; `waiting` there says how many are open. Accepting it reopens step 2 and every later step (Q1, Q5). |
| `editField` with `doc: contract`, `key: commodityMaster` | `value` (commodity id) | Only for a contract with no TC: the user chooses the commodity in step 2. With a TC it is chosen in step 1. |

The row `commodityMaster` in `tcFields` is the commodity the user chooses from the commodity master. It
is not read from the document, so `edited` and `found` are always false.

- `value` is the id of the chosen record, or empty. `raw` is the id the server suggests, or empty.
- `checked` is true once a record is chosen.
- `editField` chooses a record. `revertField` clears the choice. `checkField` answers 404.
- `approveStep` for step 1 answers 409 until a record is chosen.
- A trade confirmed before this choice existed has an empty `value`. The screen says so quietly.

### Step 3: vessel (area `vessel`)

With several vessels, send `nomination` with `ackCondition`, `closeVoyage` and every field command with
`doc: q88`. The row `portMaster` is the discharge port the user chooses from the port master. Every
vessel detail needs a check, and a value or "Not given". Approving step 3 approves all vessels at once.

| type | Fields | What it does |
|---|---|---|
| `confirmNominationLink` | `nomination` | Confirms the contract the nomination was linked to. |
| `keepVessel` | `nomination` | Brings a replaced vessel back: beside the newer one when the contract ships on both, or alone when the newer one was not accepted. |
| `ackCondition` | `rule`, `reason` (null withdraws), `nomination` | Accepts a flagged or check-by-hand line with a reason (Q-S3-A05-1). |
| `rejectVessel` | `nomination`, `reason` | Marks the vessel as not accepted. No email is sent; the user asks the seller outside the system. |
| `acceptPortChange` | `event` | Accepts a discharge port change from a vessel update. The earlier port stays in the history. |
| `closeVoyage` | `reason`, `nomination` | Closes the voyage of one vessel by hand (Q-S3-A07-1). |

### LC plan (`POST /api/plan/actions`, area `lc_plan`)

| type | Fields | What it does |
|---|---|---|
| `changeLine` | `line`, `changes` (any of trade, vessel, supplier, bank, qty, rate, currency, date, payment), optional `confirm` | Changes a line until it is given to the bank. Only Treasury and Finance change the LC date. |
| `linkLines` | `trade`, `lines`, optional `confirm` | Links free lines to a trade. |
| `moveQuote` | `line`, `to`, optional `confirm` | Gives the approved quote of a line to another line, also of another trade. |
| `answerChange` | `change`, `yes` | Answers a question of the new version. |
| `mapColumns` | `version`, `sheet`, `headerRow`, `columns` | Tells the system once which column is which, then reads the file. Also for the version in use (Treasury, Finance). |
| `useVersion` | `version` | Puts a version in use that the system left out (Treasury, Finance). |

A line that is given to the bank is locked: every change answers 409.

`changeLine`, `linkLines` and `moveQuote` answer 409 with the code `QUOTE_DIFFERS` when the approved quote was given
for other values. The screen shows the message and sends the same body again with `confirm: true`. When the Trade
team confirms, finance must give the go-ahead again.

### Step 4: financing (area `go_ahead`)

| type | Fields | What it does |
|---|---|---|
| `saveQuote` | `line`, `parts` (conf, interim, ra; each a bank and a rate, or null), `validUntil` (empty for no end date), `fundingCode`, `checked` (`validUntil`, `match`) | Saves the three-part quote of one line. |
| `giveGoAhead` | `lines` | Gives the finance go-ahead. 409 when a value is still to check, or the quote ends before the LC date. |
| `takeBackGoAhead` | `line` | Takes the go-ahead back, until the line is given to the bank. |
| `sendQuoteRequest` | none | Sends the request to finance again. 409 while asking the banks is on. |
| `askGoAhead` (area `lc`) | none | Asks finance for the go-ahead by email. |
| `setCostStatement` | `line`, `fileId` (null removes) | Attaches a cost statement, uploaded first with kind `cost_statement`. |
| `askBank` | `lines`, `bank`, `parts`, `email` | Asks one bank for a quote for one or more lines. 409 while the setting is off. |
| `chooseReplies` | `line`, `choices` | Fills the quote from the bank replies. |
| `approveStep` | `step: 4` | Completes the financing. `financing.reasons` says what is still open. When a line changes later, step 4 stays `done` and `financing.ready` becomes false; the screen then shows the reasons. |

### Step 5: LC application (area `lc`)

Every command names the `line`. The draft exists as soon as a line is linked to a trade.

| type | Fields | What it does |
|---|---|---|
| `editSwift` | `key`, `value` (empty restores) | Changes one field of a draft. 409 for locked fields. |
| `setDeclaration` | `key` (fema, femaValues, ogl, insuranceValue, policyFileId, expiry), `value` | Sets a value the user enters on the draft. |
| `generatePack` | none | Fills the bank's documents from its templates, as Word and PDF. `pack.blocks` says why this is not possible yet. |
| `submitPack`, `approvePack` | none | The second check. Used while `pack.needsCheck` is true. 409 when the same user prepared it (Q10). |
| `returnPack` | `reason` | Returns it to the preparer. |
| `giveToBank` | `date` | Records the day the signed documents were given to the bank, and locks the line. Not before the LC date, not after today, not after the quote ends. |
| `emailPack` (area `go_ahead`) | `email` | Sends an optional copy to the bank. The state does not change. |
| `recordLc` | `lcNo`, `issuedOn` | Records the LC number and issue date the bank gave (Q12). |

### Any step

| type | Fields | What it does |
|---|---|---|
| `approveStep` | `step` (1 to 4), `note` | Approves the step and opens the next. 409 if anything is open. |
| `undoApprove` | `step` | Undoes an approval made in the last few seconds (the Undo on the message). |
| `rejectStep` | `step`, `reason` | Leaves the step unconfirmed with a reason. No email is sent. |
| `reopenStep` | `step`, `reason` | Reopens a completed step. Later steps close again. LC lines that are given to the bank stay as they are. |
| `reassign` | `owner` | Makes another user the owner of the trade. |

Removed from the earlier contract: every command with `Allocation` in its name, `setVesselQuantity`,
`sendRfq`, `editQuote`, `createLc`, `remakeLc`, `cancelDraft`, `lockAllocation`, `reopenPack`,
`requestNewVessel`, `remindCounterparty`, `addVesselItem`, `ignoreQ88Item`.

`EmailDraft` is `{ to, cc, subject, body, attachments }`. The user sees and can change every
email before the system sends it from the trade mailbox.
