# Design check against the BRD

This file checks every in-build BRD row that needs a screen against the web frontend in `frontend/`.
Each row names the screen and gives its status:

- **covered**: the screen already met the row.
- **fixed**: the screen existed but was wrong or incomplete, and it has been corrected.
- **added**: the screen or state did not exist, and it has been built.
- **no UI**: the row is an assumption, a volume or a server rule with nothing to show.

Where a row and an open-question default in `docs/OPEN_QUESTIONS.md` differ, the default is followed,
and the row says so. The data shapes are in `frontend/src/api/types.ts` and the calls in
`frontend/API_CONTRACT.md`.

How it was checked (17 Dec 2026, on test data):

- `tsc` shows 0 errors and `vite build` passes.
- 47 routes were opened at 1440 x 900 and 390 x 844. They showed no console or page errors, no sideways scroll, no non-ASCII text and no placeholder words.
- Click-through flow scripts passed for steps 1 to 5, the mailbox, MIS and reports, bank templates, role switching, and the audit log.

## Across all screens

| Area | Screen | Status | What the user sees |
|---|---|---|---|
| Roles (Q14) | Every trade step, top bar | added | Each step is editable only by the roles that own it. Other roles see "View only for your role" with who can change it. The server enforces the same rule (403). The test setup has a "Sign in as" menu to check each role. |
| Values not stored | Masters, MIS, steps | fixed | A value the system has no source for shows "Not recorded" or "Not found yet", never 0, empty, null or a guess. |
| Trade not found | Trade workspace | added | "There is no trade T-xxx" with a link to all trades and a hint to use search. |
| Trade header | Trade workspace | fixed | The header shows the TC number and who confirmed it and when. It shows the contract status: not received, received or approved. A contract-only trade says "No trade confirmation". A value not read yet shows "Not found yet". |
| Reopen a step | Trade workspace | fixed | Only roles that can edit the step see Reopen. Reopening step 4 reopens the allocation and puts LC drafts on hold. Step 5 has no Reopen. |
| Admin overview | /admin | fixed | Flags issuing banks with no LC document templates, banks with no RFQ template or contact email, active suppliers with no documents required (46A) and empty admin lists. Bank limit warnings are removed. |
| Outbound email (D17) | Every screen | fixed | Only the RFQ to a bank and the LC pack to a bank can be sent, each from a draft the user sees and changes before pressing send. Every reminder and counterparty email button is removed. |
| Times | Every screen | fixed | Server times show as "17 Dec 2026, 10:42". |

## Step 1: Trade confirmation

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S1-O01 | Step 1 | covered | One trade per TC; the terms are reviewed and confirmed. |
| S1-W01, S1-A01 | Mailbox | fixed | The email is typed as a TC, with the proposed trade and the reason, and "Confirm link". |
| S1-W02, S1-A02 | Step 1 | fixed | "Open original TC (PDF)". When there is no PDF, the email body is read. |
| S1-W03, S1-W04, S1-A04 | Step 1 | fixed | Each field shows its confidence, with check, edit and undo. |
| S1-W05 | Step 1, timeline, audit | fixed | Every edit is logged with the old value, the new value, who changed it and when. |
| S1-W06 | none | no UI | The confirmed TC is stored on the server. |
| S1-W07 | Trade list | added | Column "TC confirmed", "TC not confirmed" or "No TC". |
| S1-W08, S1-A05 | Step 1, header | fixed | "Confirmed by {name} at {time}"; the trade moves to the contract stage. |
| S1-W09 | Step 2 | added | Waiting-for-contract state with "Upload contract". |
| S1-D01 | Step 1 | fixed | The read method is shown: PDF, email body or OCR for a scanned file. |
| S1-D02 | Test data T-208 | fixed | Made-up values shaped like the BRD sample (CDSBO, origin written in short form, shipment worked out from a month). No client document content is in the code. |
| S1-F01 to S1-F08 | Step 1 | fixed | TC number (contract reference), commodity with its master, quantity, price, shipment from and to (marked "Worked out, not read" when taken from a month), payment, origin and destination port. Any field can show "Not found in the TC". |
| S1-A03, P-X23 | Step 1 | fixed | Scanned files are read with OCR. An unreadable TC lets the user type the terms, marked "Entered by hand". |
| S1-M01 | Step 1 | added | Unreadable TC state and not-English state. |
| S1-M02 | Step 1 | added | Seven required fields. "n fields not found" is shown, and confirm is blocked until they are filled. |
| S1-X02 | Step 1 | covered | No broker-side check and no email to the broker. "Leave this trade unconfirmed" takes a reason and sends nothing. |
| Q1, Q2 | Step 1, mailbox | added | A duplicate TC is stored as a copy and makes no new trade. When the email body and the PDF differ, both values are shown; the PDF value is used until the user picks. |

## Step 2: Sales contract

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S2-O01, S2-A05 | Step 2 | fixed | Approve the contract; its values feed the trade and the LC draft. |
| S2-W02, S2-A01 | Mailbox, step 2, trade list | fixed | Link the contract email to its trade, or upload a contract. A contract with no TC starts a contract-only trade. |
| S2-W03, S2-W07, S2-A02 | Step 2 | fixed | "Open contract file". |
| S2-W04, S2-W05, S2-W06, S2-A03 | Step 2 | added | "Contract terms" card, term by term, with confidence, not found, edit, undo and check. Other clauses are kept as clause text. |
| S2-W08 | Step 2 | covered | Every signed-in role with view access can read it. |
| S2-W09 | none | no UI | The confirmed terms are handed to step 5 on the server. |
| S2-D01 | Step 2 | fixed | Scanned contracts are read with OCR, and the read method is shown. |
| S2-D02 | Test data T-208 | fixed | Made-up contract shaped like the BRD sample; payment "Irrevocable, confirmed LC at sight". |
| S2-F01 to S2-F05 | Step 2 | added | Terms grouped as Trade, Quantity, Logistics, Finance and Legal. |
| S2-A04 | Step 2 | fixed | Each difference from the TC shows its nature and size. The user accepts or rejects it, with a reason either way (Q4). Approval needs a decision on every difference. Shipment period is one combined row. |
| S2-M01 | Step 2 | added | "Not found in the contract" per term. |
| S2-M02 | Step 2 | covered | A contract with no TC is reviewed line by line, with bulk approval of high-confidence lines. |
| Q5 | Steps 1 and 2 | added | A revised TC or contract shows a banner. Accepting it, with a reason, reopens that step and every later step. |

## Step 3: Vessel

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S3-O01, S3-A05, S3-W07 | Step 3 | fixed | Approve the vessel, or "Mark vessel as not accepted" with a reason and no email. Who and when are recorded. |
| S3-W01, S3-A01 | Mailbox, step 3 | fixed | Nomination and vessel update email types, with link and confirm. |
| S3-W02, S3-W03, S3-D01 | Step 3 | fixed | "Open Q88". When there is no Q88, a "Q88 not received" state offers upload or typing by hand. |
| S3-W04, S3-A03 | Step 3 | fixed | Trade card, vessel details and checklist on one screen. |
| S3-W05, S3-F04 | Step 3 | fixed | Capacity is compared only in the same unit. Cubic metres only means "Check by hand". |
| S3-W06, S3-F03 | Step 3 | fixed | Insurance covers P and I, and hull and machinery. Each is flagged when missing or when it expires before the ETA, or before today when there is no ETA (Q8). |
| S3-W08, S3-A06, S3-A07, S3-F07, S3-F08 | Step 3 timeline | fixed | Vessel events in time order with ETA, ETD, discharge quantity per event and "Discharged so far". The user accepts a port change, and closes the voyage by hand. |
| S3-W09, P-M18 | Mailbox | fixed | A vessel email is linked by vessel name. When two trades share the vessel, it shows "Not linked. Choose a trade" with the candidate trades. |
| S3-D02 | Test data T-208 | fixed | A made-up vessel shaped like the BRD sample Q88: IMO number, capacity in cubic metres only, class society and P and I expiry. |
| S3-F01, S3-F02 | Step 3 | fixed | Vessel name and IMO number. When the email IMO differs from the Q88, both are shown and the check uses the Q88. |
| S3-F05 | Step 3, admin | fixed | Class is checked against the approved class society list. While the list is empty, the class is checked by hand. |
| S3-F06 | Step 3 | fixed | Discharge port from the nomination, flagged when it differs from the contract. |
| S3-F09 | Step 3 | added | Contract reference in the nomination, with "Confirm link". |
| S3-A02 | Step 3 | fixed | Fields read from the Q88 can be reviewed, edited and checked. |
| S3-A04 | Step 3, admin | fixed | Exactly four checks (IMO, capacity, insurance, class). Admin keeps a vessel age limit for reference only; step 3 does not check it (Q7). A flagged or check-by-hand line needs a reason to approve. |
| S3-M01 | Step 3 | added | Nominated-without-Q88 state. |
| S3-M02 | Mailbox | added | Unlinked emails with candidate trades and the reason. |
| S3-M03 | Mailbox | covered | Manual upload of a vessel update. |
| P-M19 | Step 3 timeline | covered | Follow-ups appear on the vessel timeline. |

## Step 4: Financing (Treasury)

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S4-O01, P-M16 | Step 4 | fixed | Approval needs a quote and a funding code for every bank. Step 5 opens only after approval. |
| S4-W01, S4-A01, P-M20 | Step 4 | fixed | "Financing request for contract X, vessel Y", made by System when the vessel is approved. Approving the vessel again makes no second request. |
| S4-W02, S4-F02, S4-F09, S4-A02 | Step 4 | fixed | Quantity in MT per bank and a total, checked against the contract quantity plus or minus tolerance (Q9). Only Treasury and Finance can change it. |
| S4-W03, S4-A03, S4-M01, P-M14 | Step 4 | fixed | The RFQ is built from the bank's own template, naming the contract and the vessel and asking for the four values. It is sent only from the email drawer. Each bank shows "RFQ sent {time}" and "View the sent email". A failed send shows "RFQ not sent. The mailbox could not send it. Try again." A bank with no RFQ template or contact email shows what is missing. |
| S4-W04, S4-A04, P-M17 | Step 4 | fixed | Values from each reply, per bank. A value not in the reply shows "Not in the reply" with an input. Nothing is guessed. |
| S4-W05, S4-A05 | Step 4 | fixed | Quote comparison with one row per allocated bank, banks that did not reply included. No ranking and no total (Q-S4-A05-1). |
| S4-W06, S4-A06, S4-M03 | Step 4 | fixed | "Submit for approval". Then a different user sees "Approve allocation" or "Return with a reason". Refusal reasons are listed. |
| S4-W07, S4-W08, S4-A07 | Step 4, timeline | fixed | An "Approved allocation" card for the trade team. "Reopen allocation" takes a reason and puts LC drafts on hold. |
| S4-D01 | Step 4 | fixed | Bank lines with a total, and "Export to Excel". |
| S4-D02, S4-D03, S4-D04 | Step 4 | fixed | Quote source (email, attachment, scanned, typed by hand) with "Open the email". Each edit is logged with old and new value. |
| S4-D05, S4-F04, P-M21 | Step 4 | fixed | Confirmation cost as "0.45% per year" and "45 bps". All amounts are in USD. |
| S4-F01 | Step 4 | fixed | Banks are added only from the Bank Master issuing banks, and can be removed. |
| S4-F03, S4-F05, S4-F06 | Step 4 | fixed | Funding code as the bank wrote it, tenor in days and margin in percent. Each is editable, with an "Edited" tag showing the reply value and who changed it. |
| S4-F07 | Step 4 | fixed | Reference rate: LIBOR, SOFR, Term-SOFR or Other with a typed name. |
| S4-F08 | Step 4 | fixed | "Valid until". A passed date shows "Validity passed" and blocks approval. |
| S4-F10 | Step 4 | fixed | Contract and vessel link to steps 2 and 3. |
| S4-A08 | Step 4, timeline, audit | fixed | Every bank add, remove, quantity, RFQ, quote, edit, submit, approve, return and reopen is logged. |
| S4-M02, S4-M04 | none | no UI | Volumes and a substituted vessel; the existing request is kept. |

## Step 5: LC drafts

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S5-O01 | Step 5 | covered | One LC draft per allocated bank, from draft to issued. |
| S5-W01, S5-M06, S5-M07 | Step 5 | covered | Uses the confirmed contract and the approved allocation; blocked with the reason until both exist. |
| S5-W02, S5-F20, S5-F21 | Step 5 header | covered | Bank, quantity, LC amount, amount in words, funding code, confirmation cost and tenor come from the approved allocation and are locked. |
| S5-W03, S5-W04, S5-W05, S5-W11 | LC fields tab | covered | MT 700 fields filled from the contract, the masters and the allocation, each with its source. No Excel input. |
| S5-W06 | Step 5 | covered | One tab per allocated bank. |
| S5-W07, S5-W08, P-X01 | Documents tab | covered | Exactly the issuing bank's own template set. |
| S5-W09, S5-W10 | LC fields 59 | covered | Beneficiary name and address from the contract. |
| S5-W12, S5-F22, S5-D10, P-M15 | Fields 46A and 47A, Suppliers admin | fixed | Taken from the Supplier Master. A supplier with no documents required (46A) blocks LC creation with the reason. Without additional conditions (47A) a draft can be made but not submitted. |
| S5-W13, S5-F17, S5-F18, S5-F19, S5-D08 | Declarations tab | added | FEMA declaration and OGL status (picked from the admin list, or typed while the list is empty). Insurance value in USD with the LC amount beside it, and an upload for the policy copy. |
| S5-W14 | Documents tab | covered | The covering letter lists its enclosures. |
| S5-W15 | Step 5 | covered | A list of what is missing; submit is blocked until it is empty. There is no check of the draft against the contract (Q11). |
| S5-W16, S5-M05, P-M05 | Documents tab | covered | Open PDF, Download Word, Download PDF and "Export to Excel" of the draft fields. |
| S5-W17, S5-M08 | Step 5 | added | "Submit for approval". A different user with LC rights sees "Approve" or "Return for changes" with a reason. A returned draft shows who returned it and why (Q10). |
| S5-D01 to S5-D06 | Documents tab | covered | Generated from the bank's templates, each shown as ready or missing. |
| S5-D07 | Documents tab | covered | The screen can show stamp paper as "Arranged by hand". The server does not send this line when the bank has no stamp paper template, so Admin tells the user to arrange it outside the LC pack. |
| S5-D09, S5-M04, P-M04 | Banks admin | added | Up to 12 Word templates per bank, each with a type. Replacing a template keeps the old file; templates can be removed. |
| S5-F01 to S5-F16 | LC fields tab | covered | Each field shows its MT 700 tag and source. Quantity, price, amount and currency are locked (Q-S5-A08-1). A required field with no value shows "To fill". An edit that differs from the contract shows "Differs from contract". The user types the expiry date, with the contract's expiry rule shown beside it. |
| S5-A01 to S5-A04 | Step 5 | covered | "Create LC drafts" logs "Created N LC drafts". The vessel name and IMO come from the approved nomination. A bank with no templates is skipped and named. Creation is refused while live drafts exist. |
| S5-A05, S5-A06 | Documents tab | covered | Generate again with the current templates. |
| S5-A07, S5-A08 | LC fields tab | covered | Edits are logged with old and new value; Restore is available. Locked fields explain why. |
| S5-A09 | Step 5, LC register | covered | Five statuses: Draft, Submitted for approval, Approved, Sent to bank, Issued (Q13). |
| S5-X04, P-M28, P-X20 | Step 5 | covered | "Email to {bank}" works only on an approved draft, through the email drawer after the user sees it. The files can also be downloaded. |
| P-M27 | Step 5, LC register | covered | "Record LC number" with the issue date (Q12) sets Issued; the register feeds MIS. |
| Q-S4-A07-1 | Step 5 | added | When the allocation is reopened, the drafts go on hold and show the reason. "Remake LC drafts" keeps the old ones as cancelled. |
| S5-M01, S5-M02, S5-M03 | none | no UI | Volume assumptions. |

## Step 6: MIS and reports

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S6-O01, S6-W01, S6-W02, S6-A02, S6-D01, S6-D04, S6-F01 to S6-F17 | MIS, consolidated view | added | One row per bank tranche, or one row for a trade with no allocation. Every column F01 to F17 plus the TC number. Quantity and price are marked "From TC" until the contract is confirmed. |
| S6-A01 | MIS filters | fixed | Supplier, commodity, bank, vessel, lifecycle stage, LC status, TC received from and to, and trade. They combine and stay in the page address. "No records match these filters." |
| S6-W03, S6-A03, S6-D02 | MIS, Suppliers | added | Every supplier: LC count, total value, simple average confirmation cost, discharged MT, on time and delayed. The counted statuses and the on-time rule are stated. |
| S6-A04, S6-D03 | MIS, Banks | fixed | Every bank, including banks with no LC. |
| S6-A05 | MIS, Compare | added | Two or more suppliers or banks side by side. |
| S6-W05 | MIS measures, timeline | added | The five measures of BRD section 7, with no targets. The timeline shows the stage dates. |
| S6-W04, S6-A07, P-M22 | MIS, Reports | fixed | Reports R1 to R12 with Excel on demand; R11 is the consolidated view and R12 compares suppliers and banks side by side. An administrator sets a schedule per report (every day, week or month, a time and the filters) is saved for download only and is never emailed. "Last runs" column. |
| S6-A06, P-M23 | MIS, audit | fixed | Excel export on every view; no PDF anywhere. Funding codes and confirmation costs are hidden from roles without financing view. |
| S6-M01 to S6-M03 | none | no UI | Only confirmed records are counted. A supplier not in the master is marked "Not in master". |

## Mailbox, trade list and admin

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| P-M10 | Trade list | added | "Upload contract" and "Export to Excel" of the rows shown. |
| P-M11, P-M12 | Mailbox | fixed | Email types include "Vessel update" and "Not identified". The user can change the type. A "Not linked" filter shows a count. |
| P-M13 | Mailbox | added | "Upload a file" dialog for a document that came outside the mailbox. |
| P-M26 | Steps 1 to 3 | covered | Every extracted value is checked and confirmed by the user before it is used. |
| P-X02, P-X12 | All screens | covered | Custom user screens and admin screens. Microsoft Entra ID sign-in; no other system is integrated. |
| P-M02, P-M03, P-M09 | none | no UI | Supplier and bank volume assumptions, and free icons. |

## Not done yet, and decisions taken

- **Added after the first build:** these are built and work against the server:
  - The admin page "Email templates and lists" also holds the company details (LC applicant for field 50, copy address for RFQ emails) and the list of reference rates. Step 4 uses the copy address and the rates.
  - Separate 46A and 47A supplier clause lists.
  - The bank's own text for fields 48, 71B and 78.
  - Send time and sender on an LC draft.
  - LC submitted and LC sent dates in MIS.
  - A closed financing request for a substituted vessel.
  - The list of changed values on a revision.
- **Template limit:** a bank is held to 12 templates, as the scope line says. Q-S5-M01-1 treats volumes as estimates, so this limit can be lifted if Emami needs more.
- **Defaults that overrule the audit:**
  - The allocation total is checked against the tolerance band, not for equality (Q9).
  - "Record LC number" stays (Q12).
  - A flagged vessel line can be approved with a reason (Q-S3-A05-1).
