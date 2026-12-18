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
5. An error response carries `{ "detail": "<message>" }` or DRF field errors
   `{ "field": ["message"] }`. The screen shows the first message to the user, so it must be a plain
   sentence with no stack trace and no internal names.
6. A 409 response means the action is not allowed in the trade's current state, for example
   approving a step with fields still to check. The `detail` says what is missing.
7. Every change is written to the audit log on the server with the user and the time. A field edit
   also records the field, the old value and the new value (`AuditEntry.field`, `from`, `to`).
8. Only two emails ever leave the system: the RFQ to a bank and the LC pack to a bank, each only
   when a user presses send after seeing the draft (D17). No other action sends an email.

## Read calls

| Method | Path | Returns |
|---|---|---|
| GET | `/api/me` | `Me`, including `access` per area for the signed-in user |
| GET | `/api/settings/mailbox` | `MailboxSettings` (trade mailbox address, last check, confidence thresholds) |
| GET | `/api/settings/lists` | `Lists` (approved class societies, OGL statuses, reference rates). An empty list means the value is typed or checked by hand |
| GET | `/api/settings/company` | `Company` (LC applicant for field 50, copy address for RFQ emails, company mail domain) |
| GET | `/api/masters` | `Masters` (suppliers, banks with their document templates, commodities, ports, vessels) |
| GET | `/api/rules` | `Rule[]` (the vessel age limit, kept for reference; no check reads it. The four checks of step 3 are fixed on the server) |
| GET | `/api/users` | `User[]` |
| GET | `/api/roles` | `RoleMatrix` (each area has a `key`). For reading only: the access rules are fixed on the server |
| GET | `/api/templates` | `Template[]` (email templates) |
| GET | `/api/audit` | `AuditEntry[]`, newest first |
| GET | `/api/reports` | `Report[]` (R1 to R10, each with its schedule and last runs) |
| GET | `/api/trades` | `Trade[]` (list view; `next` and `needsMe` are worked out for the signed-in user's role) |
| GET | `/api/trades/{id}` | `TradeDetail` (everything one trade screen needs) |
| GET | `/api/mails` | `Mail[]` (inbox and the emails the system sent) |
| GET | `/api/lcs` | `Lc[]` (LC register; `fundingCode` and `confPct` are null for users without financing view) |
| GET | `/api/mis?trade&supplier&commodity&bank&vessel&stage&status&from&to` | `MisData` (consolidated rows, supplier and bank statistics, measures) for the filters given |
| GET | `/api/files/{id}` | The stored or generated file. PDF and images open inline; other types download. |

`TradeDetail.checks` holds the vessel checks worked out on the server. `TradeDetail.log` holds the
audit entries for that trade.

## Write calls

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/trades/{id}/actions` | one `TradeAction` (below) | the updated `TradeDetail` |
| POST | `/api/mails/process` | `{ "ids": ["m2", "m3"] }` | `{ "processed": 2 }` |
| PATCH | `/api/mails/{id}` | `MailPatch`: any of `trade` (id or null to unlink), `type`, `notRelevant`, `confirmLink` | `Mail` |
| POST | `/api/uploads` | multipart: `file`, `kind` (`DocumentKind`), optional `trade` | `Mail` (stored and queued for reading). A sales contract with no trade starts a contract-only trade. |
| POST | `/api/mailbox/sync` | none | `MailboxSettings` |
| PUT | `/api/masters/{kind}/{id}` | the row; `kind` is suppliers, banks, vessels, commodities or ports; vessels use the IMO number as id | the saved row |
| POST | `/api/masters/banks/{id}/templates` | multipart: `file` (Word), `kind` (`TemplateKind`), `name`, optional `replaces` (template id; the old file is kept) | `Bank` |
| DELETE | `/api/masters/banks/{id}/templates/{templateId}` | none | `Bank` |
| PUT | `/api/rules/{id}` | `Rule`; `on` true with a whole number from 1 to 100 sets the limit, `on` false clears it | `Rule` |
| PUT | `/api/settings/lists` | `Lists` | `Lists` |
| PUT | `/api/settings/company` | `{ "applicant": "...", "rfqCc": "..." }`; the copy address must be on the company mail domain | `Company` |
| PUT | `/api/templates/{id}` | `Template` | `Template` |
| PUT | `/api/users/{id}` | `User`; a new user has an id the server replaces | `User` |
| PUT | `/api/settings/thresholds` | `{ "high": 90, "medium": 80 }`; high must be above medium | `MailboxSettings` |
| POST | `/api/reports/{id}/excel` | the filters on screen | `{ "fileName", "url" }` |
| PUT | `/api/reports/{id}/schedule` | `{ "schedule": ReportSchedule or null }`; scheduled reports are saved for download only, never emailed | `Report` |
| POST | `/api/exports/{view}` | `{ "filters": { ... } }`; `view` is trades, allocation, pack, lcs, audit, mis, mis-suppliers, mis-banks or mis-compare | `{ "fileName", "url" }`: an Excel file with exactly the rows and columns on screen |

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
| `countersigned` | none | Marks an Emami-issued trade confirmation as counter-signed when the copy came outside the mailbox. |
| `decideVariance` | `field`, `decision` (accepted, rejected or null to clear), `note` | Accepts a difference with a reason, or rejects it (Q4). |
| `setLine` | `index`, `state` (approved, edited, rejected), `value` | Decides one line of a contract that has no trade confirmation. |
| `approveHighConfidenceLines` | none | Approves every pending line at or above the high threshold. |
| `decideRevision` | `accept`, `reason` | A revised TC or contract arrived. Accepting it reopens step 2 and every later step (Q1, Q5). |

The row `commodityMaster` in `tcFields` is the commodity the user chooses from the commodity master. It
is not read from the document, so `edited` and `found` are always false.

- `value` is the id of the chosen record, or empty. `raw` is the id the server suggests, or empty.
- `checked` is true once a record is chosen.
- `editField` chooses a record. `revertField` clears the choice. `checkField` answers 404.
- `approveStep` for step 1 answers 409 until a record is chosen.
- A trade confirmed before this choice existed has an empty `value`. The screen says so quietly.

### Step 3: vessel (area `vessel`)

| type | Fields | What it does |
|---|---|---|
| `confirmNominationLink` | `nomination` | Confirms the contract the nomination was linked to. |
| `ackCondition` | `rule`, `reason` (null withdraws) | Accepts a flagged or check-by-hand line with a reason (Q-S3-A05-1). |
| `rejectVessel` | `nomination`, `reason` | Marks the vessel as not accepted. No email is sent; the user asks the seller outside the system. |
| `acceptPortChange` | `event` | Accepts a discharge port change from a vessel update. The earlier port stays in the history. |
| `closeVoyage` | `reason` | Closes the voyage by hand (Q-S3-A07-1). |

### Step 4: financing (area `financing`)

| type | Fields | What it does |
|---|---|---|
| `addAllocationBank` | `bank` | Adds an issuing bank from the Bank Master to the allocation. |
| `removeAllocationBank` | `bank` | Removes a bank line. |
| `setAllocation` | `bank`, `qty` | Sets the quantity for one bank. Marks that bank's quote "quantity changed". |
| `sendRfq` | `bank`, `email` (EmailDraft) | Sends the RFQ as shown and changed by the user. 409 when the bank has no RFQ template or contact email. |
| `editQuote` | `bank`, `key` (QuoteKey), `value` | Confirms or changes one quote value; on a bank with no quote it starts a quote typed by hand. |
| `submitAllocation` | none | Sends the allocation for approval. 409 when the total is outside the contract quantity plus or minus tolerance, a bank line has no quote or no funding code, or a quote is past its validity. |
| `approveAllocation` | none | Approves it. 409 when the same user submitted it (Q-S4-A06-1) or a rule above fails. |
| `returnAllocation` | `reason` | Sends it back to Treasury with a reason. |
| `reopenAllocation` | `reason` | Reopens an approved allocation. Every LC draft made from it goes on hold (Q-S4-A07-1). |

### Step 5: LC drafts (area `lc`)

| type | Fields | What it does |
|---|---|---|
| `createLc` | none | Makes one LC draft per allocated bank. 409 when the supplier has no documents required (46A), or while live drafts exist. A bank without document templates is skipped with a message; the others are made. |
| `remakeLc` | `reason` | Cancels the on-hold drafts (kept as cancelled) and makes new ones from the approved allocation. |
| `editSwift` | `bank`, `key`, `value` (empty restores) | Changes one field of a draft. 409 for locked fields (quantity, price, amount, currency, issuing bank, funding code, confirmation cost). |
| `setDeclaration` | `bank`, `key` (fema, ogl, insuranceValue, policyFileId, expiry), `value` | Sets a value the user enters on the draft. |
| `generatePack` | `bank` | Fills the bank's document set from its templates, as Word and PDF. |
| `submitPack` | `bank` | Submits the draft for approval. 409 names what is missing (a field to fill, FEMA, OGL status, insurance value, policy copy, expiry date). |
| `approvePack` | `bank` | Approves it. 409 when the same user prepared it (Q10). |
| `returnPack` | `bank`, `reason` | Returns it to the preparer with a reason. |
| `emailPack` | `bank`, `email` | Emails the approved pack to the bank. 409 unless the draft is approved. |
| `recordLc` | `bank`, `lcNo`, `issuedOn` | Records the LC number and issue date the bank gave (Q12). |

### Any step

| type | Fields | What it does |
|---|---|---|
| `approveStep` | `step` (1, 2 or 3), `note` | Approves the step and opens the next. 409 if anything is open. Approving step 3 creates the financing request. |
| `undoApprove` | `step` | Undoes an approval made in the last few seconds (the Undo on the message). |
| `rejectStep` | `step`, `reason` | Leaves the step unconfirmed with a reason. No email is sent. |
| `reopenStep` | `step`, `reason` | Reopens a completed step. Later steps close again; LC drafts go on hold. |
| `reassign` | `owner` | Makes another user the owner of the trade. |

Removed from the earlier contract: `lockAllocation`, `reopenPack`, `requestNewVessel`,
`remindCounterparty`, `addVesselItem`, `ignoreQ88Item`.

`EmailDraft` is `{ to, cc, subject, body, attachments }`. The user sees and can change every
email before the system sends it from the trade mailbox.
