# API for the LC plan, the funding quote and the LC application

Source: decisions D31 to D36 and D40 to D43 (Emami meeting and the owner's answers, 18 December 2026). This file describes what changed for the
screens. `openapi.yaml` holds the shapes. Design reference: `prototype_v8.html`.

## 1. What replaces what

| Before | Now |
|---|---|
| `financing`, `financings` (one request per vessel, banks inside) | `lines` (one entry per LC line) |
| Commands name a `bank` | Commands name a `line` |
| `submitAllocation`, `approveAllocation`, `returnAllocation`, `reopenAllocation` | Finance go-ahead per line, then `approveStep {step: 4}` |
| `createLc`, `remakeLc`, `cancelDraft`, packs on hold | A draft exists as soon as a line is linked to a trade |
| `emailPack` changes the state | `giveToBank` changes the state; the email is an optional copy |
| `limitM` and `usedM` of a bank, every limit and the exchange rate | Nothing. Bank limits are not kept in the system (D40) |

Steps 4 and 5 are open at any time. `status` of the trade still says which step is next.

## 2. Rights

| Right | Change | View |
|---|---|---|
| LC plan and lines | Trade, Treasury, Finance | Import/Export, Audit |
| Plan files (upload, columns, choose a version), LC date of a line, go-ahead, emails to banks | Treasury, Finance | - |
| Funding quote values | Treasury, Finance | Audit. Others get `null` rates |
| LC application | Trade, Import/Export | Treasury, Finance, Audit |

`GET /api/me` gives the rights by rule area: `lc_plan` and `go_ahead` are new.

## 3. `GET /api/plan`

```
{
  "versions": [{"id", "no", "file", "sender", "receivedAt", "lines", "mailId",
                "status": "inUse" | "replaced" | "needsColumns" | "notUsed", "reason",
                "canUse": true}],   newest first; canUse: `useVersion` can put it in use
  "lines":    [Line],
  "changes":  [Change],          changes of the version in use
  "openQuestions": 2,
  "columns":  Columns | null     set while a version waits for its columns
}
Line = {
  "id": "12", "name": "LC-12", "trade": "3" | null, "tradeName", "vessel", "nomination",
  "vesselChoices": [{"id", "name"}],      filled when the trade has several vessels
  "bank", "bankText", "supplier", "supplierText", "commodity", "commodityText",   ids are null when not in the master
  "date", "qty", "rate", "value", "currency",
  "payment": {"kind": "usance" | "sight" | "cad" | "", "days", "text"},
  "state": "free" | "missing" | "quote" | "goAhead" | "ready" | "given" | "issued" | "cad",
  "waitingFor": ["vessel", "quantity"],
  "locked": false, "givenOn", "lcNo", "changedBy", "fromVersion",
  "quote": Quote | null
}
Change = {"id", "line", "lineName", "label", "what", "from", "to", "confidence",
          "question": null | "conflict" | "lowConfidence" | "missing",
          "ask": "sentence" | null, "yes": "button", "no": "button",
          "result": "Applied" | "Not updated" | "New line" | "Line removed" | ..., "why"}
Columns = {"version", "file", "fields": [{"key", "label", "needed"}],
           "sheets": [{"name", "rows": [["cell", ...]], "titles": [["title", ...]]}],   first 15 rows of each
                                                                                       visible sheet
           "saved": {"sheet", "headerRow", "columns": {"bank": "LC Bank"}} | null,
           "suggested": the same shape as saved | null, "missing": ["LC Bank"]}
```

`titles` has the same rows and places as `rows`. When one title stands in several columns of a row, the group name
of the row above is put before it, for example `Letter of Credit / Rate`. Send these texts in `mapColumns`.
`suggested` is the choice to show first while `saved` is null. Hidden sheets are left out. `.xls` and `.xlsx` are
read. `reason` of a version in use can say which rows were not read, for example loose notes below the table.

`GET /api/plan/versions/{id}/columns` gives the same `Columns` for the version in use, to correct a wrong choice.

`GET /api/plan/lines/{id}` gives the line with `"history": [{"t", "who", "what"}]`.

## 4. `POST /api/plan/actions`

Every call gives the new `GET /api/plan` answer.

| Body | What it does |
|---|---|
| `{"type": "changeLine", "line", "changes": {"trade"?, "vessel"?, "supplier"?, "bank"?, "qty"?, "rate"?, "currency"?, "date"?, "payment"?: {"kind", "days"}}, "confirm"?}` | Changes a line until it is given to the bank. `trade: null` takes it off its trade |
| `{"type": "linkLines", "trade", "lines": ["12"], "confirm"?}` | Links free lines to a trade. The supplier becomes that of the trade |
| `{"type": "answerChange", "change", "yes": true}` | Answers a question of the new version |
| `{"type": "mapColumns", "version", "sheet", "headerRow", "columns": {"bank": "LC Bank"}}` | Tells the system once which column is which, then reads the file. Works for the version that waits and for the version in use. 422 `PLAN_TITLES` when a title is not in that sheet |
| `{"type": "useVersion", "version"}` | Puts a version in use that the system left out, for example because a colleague outside finance sent it |
| `{"type": "moveQuote", "line", "to", "confirm"?}` | Gives the funding quote of one LC line to another line, also of another trade. The first line then has no quote |

**Moving an approved quote (D42).** `changeLine` to another trade or supplier, `linkLines` and `moveQuote` keep the
quote and its go-ahead. When the supplier, LC bank, amount, payment or commodity is not what the go-ahead was given
for, the answer is 409 `QUOTE_DIFFERS` and `detail` names each difference. Show it and send the same body again with
`"confirm": true`. Finance or Treasury: the quote stays approved. The Trade team: the quote moves, and finance must
give the go-ahead again.

A locked line answers 409 `LINE_LOCKED`. A version that comes by email is read by itself. A file can also be
uploaded: `POST /api/uploads` with `kind: "lc_plan"`.

What a change resets:

| Changed | Removed |
|---|---|
| Trade or supplier | The LC draft. The quote stays (see above) |
| Bank, quantity, rate, currency or payment | The go-ahead, the documents made and the values typed in the LC fields and declarations (the expiry date stays) |
| The quote moved to another line | The documents made of both lines |
| LC date | The go-ahead, only when the quote ends before the new date |
| Vessel | The documents made |

When a change breaks a completed Step 4, the trade goes back to Step 4 by itself.

## 5. Trade screen (`GET /api/trades/{id}`)

```
"lines": [Line],
"suggestedLines": [Line],                         free lines, same supplier and commodity
"lineTotals": {"total", "low", "high", "ok", "text"},
"financing": {"ready": true, "reasons": ["..."]},           what approveStep 4 still needs
"quoteRequest": {"to", "subject", "body", "lines": ["12"], "sentAt", "problem"} | null,
"bankAsks": {"on": true, "texts": {"12": "text of the LC line for the email"},
             "banks": [{"bank", "to", "subject", "body", "problem"}],
             "asks": [{"id", "line", "bank", "parts", "state", "sentAt", "failure",
             "reply": {"conf": "rate" | null, "interim", "ra", "validUntil", "mailId", "at"} | null}]}
Quote = {"conf": Part | null, "interim": Part | null, "ra": Part | null,
         "validUntil", "fundingCode", "source": "email" | "hand" | "banks", "mailId", "receivedAt", "by",
         "toCheck": ["conf", "validUntil", "match"], "doubts": ["sentence"], "endsBeforeLcDate": false,
         "expired": false, "newerMailId": null,
         "goAhead": {"by", "at", "byEmail": true} | null, "costStatement"}
Part  = {"bank", "rate", "confidence", "checked", "terms"}
terms = {"base": "1M SOFR" | null, "margin": 0.5 | null, "minimum": "USD 350" | null, "days": 14 | null} | null
```

**Final quote email of finance (D41).** An email from a user with the go-ahead right is the go-ahead itself:
`goAhead.byEmail` is true. It still waits for a person when a value is in `toCheck`. `doubts` says what in the email
does not fit the line. `validUntil` can be null; then the quote has no end date. One email can fill several lines.

**Asking the banks (D35).** This is on by default. The screen makes one email for each bank: `body` of the bank with
`{lines}` replaced by the `texts` of the chosen lines (an empty line between them) and `{parts}` by the names of the
chosen parts. Finance sees it, may change it, and sends it with `askBank`. Nothing goes out by itself. With the
setting off, `quoteRequest` shows the request to finance as before and `on` is false.

## 6. Commands on a trade (`POST /api/trades/{id}/actions`)

Step 4, for Treasury and Finance:

| Body | Notes |
|---|---|
| `{"type": "saveQuote", "line", "parts": {"conf": {"bank", "rate", "checked"} or null, "interim", "ra"}, "validUntil"?, "fundingCode"?, "checked"?: ["validUntil", "match"]}` | One part or more; bank and rate go together. `checked` confirms the values of `toCheck` that are no part |
| `{"type": "giveGoAhead", "lines": ["12"]}` | 409 with the reason: a value to check, or the quote ends before the LC date |
| `{"type": "takeBackGoAhead", "line"}` | Until the line is given to the bank |
| `{"type": "sendQuoteRequest"}` | Only while asking the banks is off; 409 `ASK_BANKS_ON`. Sends the request to finance again. The first one goes by itself when trade, vessel, bank and quantity are known |
| `{"type": "setCostStatement", "line", "fileId"}` | As before, by line |
| `{"type": "askBank", "lines": ["12"], "bank", "parts": ["conf"], "email": {"to", "cc", "subject", "body"}}` | One email for one or more lines of the trade. Only while the setting is on; 409 `ASK_BANKS_OFF` |
| `{"type": "chooseReplies", "line", "choices": {"conf": "askId"}}` | Fills the quote from the bank replies |
| `{"type": "approveStep", "step": 4}` | Completes the financing |

`{"type": "askGoAhead"}` (Trade, Import/Export too) emails finance to ask for the go-ahead.

Step 5. Each command names the `line`: `editSwift`, `setDeclaration`, `generatePack`, `submitPack`,
`approvePack`, `returnPack`, `recordLc`, and:

| Body | Notes |
|---|---|
| `{"type": "giveToBank", "line", "date"}` | Not before the LC date, not after today, not after the quote ends. Locks the line |
| `{"type": "emailPack", "line", "email"}` | Optional copy, sent by Treasury or Finance. The state does not change. Not before the LC date and not after the quote ends |

`packs[]` gets `line` and these states: `draft`, `documents`, `submitted`, `approved`, `given`, `issued`.
`packs[].blocks` lists why the documents cannot be made yet: Step 2 or 3 is open, the total quantity is wrong,
or the finance go-ahead is missing. `packs[].needsCheck` is true while a second person must approve the pack
in the system (a setting).

## 7. Other

- `packs[]` has no `onHold` and no `holdReason` any more. It has `line`, `cancelled`, `state`, `givenOn`, `givenBy`,
  `blocks` and `needsCheck`. `tenorDays` 0 means at sight. `amountWords` is empty while the amount is not known.
- `GET /api/lcs`: each row has `line` and `cancelled`; `qty` and `amount` are null while the line has none.
- Masters: a bank has no `limitM`, `usedM` or `limitCr`.
- The access map of `GET /api/me` has the area `plan`.
- LC register and MIS: the status "Sent to bank" is now "Given to bank". `dates.allocationApproved` is the time
  of the finance go-ahead of that row.
- Mailbox types: `plan` (LC plan) is new. `quote` is called "Funding quote".
- `GET/PUT /api/settings/company` adds `financeEmail`, `askBanks` (true/false, true from the start) and `packCheck` (true/false).
- Email templates: `quote_request` (to finance) is new.
