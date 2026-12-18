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

How it was checked (18 Dec 2026):

- `tsc` shows 0 errors and `vite build` passes.
- 115 pages of the test data were opened at 1440 and 390 wide. They showed no console or page errors, no sideways scroll, no non-ASCII text and no placeholder words.
- The screens for the LC plan, the funding quote and the LC application were clicked through on test data as Trade, Treasury, Finance, Import/Export and Audit.
- The same screens were then used against the server code with made-up data. Checked there: a plan file with two header rows, correcting the columns, using a file that a colleague outside finance sent, one email to each of two banks for three LC lines, the replies of both banks, a final quote email that gives the go-ahead, moving a quote as Treasury and as Trade, and two LCs from the plan to the recorded LC number.
- Not checked against the server: a .xls file, and a plan file for which the system suggests the columns by itself. The Excel export of the LC plan does not work yet, because the server has no such export.
- Steps 1 to 3, the mailbox, MIS and admin were clicked through earlier against the real server with made-up trades and four users.

## Across all screens

| Area | Screen | Status | What the user sees |
|---|---|---|---|
| Roles (Q14) | Every trade step, top bar | added | Each step is editable only by the roles that own it. Other roles see "View only for your role" with who can change it. The server enforces the same rule (403). The test setup has a "Sign in as" menu to check each role. |
| Values not stored | Masters, MIS, steps | fixed | A value the system has no source for shows "Not recorded" or "Not found yet", never 0, empty, null or a guess. |
| Trade not found | Trade workspace | added | "There is no trade T-xxx" with a link to all trades and a hint to use search. |
| Trade names | Every screen that names a trade | added | Both the trade ID and the broker's TC number are shown, and both can be searched in the trade list, the mailbox and the top search. |
| Trade header | Trade workspace | fixed | The header shows the TC number and who confirmed it and when. It shows the contract status: not received, received or approved. A contract-only trade says "No trade confirmation". A value not read yet shows "Not found yet". |
| Reopen a step | Trade workspace | fixed | Only roles that can edit the step see Reopen. Step 4 has no Reopen button: a change on an LC line, or a go-ahead taken back, opens it again. Step 5 has no Reopen. |
| Admin overview | /admin | fixed | Flags issuing banks with no LC document templates, banks with no quote request text or contact email, active suppliers with no documents required (46A) and empty admin lists. Bank limits are not kept in the system (D40). |
| Outbound email (D17) | Every screen | fixed | Emails go to banks (quote request, copy of the LC documents) and to finance (request for the go-ahead, and the quote request while asking the banks is off). An email to a bank goes only from a draft the user sees and changes before pressing send. It cannot go while a field of the text is still open. Every reminder and counterparty email button is removed. |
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
| S2-F05, S2-W04 | Step 2 | added | Other clauses are named: Conditions, Presentation period, Instructions. A date the system worked out needs a check before approval. |
| S6-M02 (supplier link) | Steps 1 and 2 | added | When no supplier in the master has exactly the seller's name, the Trade team links it once. The name in the document stays as written. |
| S2-A04 | Step 2 | fixed | Six terms are compared: quantity, price, shipment period, payment terms, quality and origin. Each difference from the TC shows its nature and size. The user accepts or rejects it, with a reason either way (Q4). Approval needs a decision on every difference. |
| S2-A01, S2-A03, Q-S1-F02-1 | Step 2 | added | A contract with no TC is reviewed line by line, and the user also chooses the commodity from the master here. The contract cannot be approved without it. The header and step 1 say that there is no trade confirmation. |
| S2-M01 | Step 2 | added | "Not found in the contract" per term. |
| S2-M02 | Step 2 | covered | A contract with no TC is reviewed line by line, with bulk approval of high-confidence lines. |
| Q5 | Steps 1 and 2 | added | A revised TC or contract shows a banner, and says when more than one is waiting. Accepting it, with a reason, reopens that step and every later step. |

## Step 3: Vessel

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S3-O01, S3-A05, S3-W07 | Step 3 | fixed | Approve the vessel, or "Mark vessel as not accepted" with a reason and no email. Who and when are recorded. |
| Q-S4-A02-1 (several vessels) | Step 3 | added | "The contract also ships on this vessel" keeps a replaced vessel beside the newer one. Each vessel has its own tab, details and checklist. Step 3 is approved once for all vessels. A replaced vessel can also be used again when the newer one was not accepted. |
| S3-W01, S3-A01 | Mailbox, step 3 | fixed | Nomination and vessel update email types, with link and confirm. |
| S3-W02, S3-W03, S3-D01 | Step 3 | fixed | "Open Q88". When there is no Q88, a "Q88 not received" state offers upload or typing by hand. An old Word file is kept as the Q88 and its values are typed by hand. |
| S3-W04, S3-A03 | Step 3 | fixed | Trade card, vessel details and checklist on one screen. |
| S3-W05, S3-F04 | Step 3 | fixed | Capacity is compared only in the same unit. Cubic metres only means "Check by hand". |
| S3-W06, S3-F03 | Step 3 | fixed | Insurance covers P and I, and hull and machinery. Each is flagged when missing or when it expires before the ETA, or before today when there is no ETA (Q8). |
| S3-W08, S3-A06, S3-A07, S3-F07, S3-F08 | Step 3 timeline | fixed | Vessel events in time order with ETA, ETD, discharge quantity per event and "Discharged so far". A forwarded email shows who forwarded it, and says so when its original date could not be read. The user accepts a port change, and closes the voyage of each vessel by hand. |
| S3-W09, P-M18 | Mailbox | fixed | A vessel email is linked by vessel name. When two trades share the vessel, it shows "Not linked. Choose a trade" with the candidate trades. |
| S3-D02 | Test data T-208 | fixed | A made-up vessel shaped like the BRD sample Q88: IMO number, capacity in cubic metres only, class society and P and I expiry. |
| S3-F01, S3-F02 | Step 3 | fixed | Vessel name and IMO number. When the email IMO differs from the Q88, both are shown and the check uses the Q88. |
| S3-F05 | Step 3, admin | fixed | Class is checked against the approved class society list. While the list is empty, the class is checked by hand. |
| S3-F06 | Step 3 | fixed | Discharge port from the nomination, flagged when it differs from the contract. The user also matches it to the port master, with the suggested port one click away. |
| S3-F09 | Step 3 | added | Contract reference in the nomination, with "Confirm link". |
| S3-A02 | Step 3 | fixed | Every vessel detail needs a check, and a value or "Not given". Details can be reviewed while step 2 is still open; the vessel is approved later. |
| S3-A04 | Step 3, admin | fixed | Seven checks: IMO number, capacity, insurance, class society, discharge port, vessel age and demurrage. Admin sets the limits for age and demurrage; with no limit the line is checked by hand (Q7). A flagged or check-by-hand line needs a reason to approve. |
| S3-M01 | Step 3 | added | Nominated-without-Q88 state. |
| S3-M02 | Mailbox | added | Unlinked emails with candidate trades and the reason. |
| S3-M03 | Mailbox | covered | Manual upload of a vessel update. |
| P-M19 | Step 3 timeline | covered | Follow-ups appear on the vessel timeline. |

## LC plan (decisions D31 to D33, D40, D42 and D43)

| Decision | Screen | Status | What the user sees |
|---|---|---|---|
| D31 | LC plan, LC lines | added | Every LC line of the plan that finance sends as an Excel file, with bank, supplier, vessel, quantity, value, payment, trade and status. Search, status groups, a bank filter and "Export to Excel". |
| D31 | LC plan, Changes | added | What changed from the last version, with the old and the new value. A value set by a person, a value read with low confidence and a line that is not in the new plan are questions with two buttons. All other changes are already in the list. |
| D31, D43 | LC plan, Choose the columns | added | The system suggests the columns and the user compares them with the rows of the file. With two rows of names, a repeated name shows its group, for example "Letter of Credit / Rate". Later files in the same format are read without a question. "Check the columns" corrects the version in use. |
| D40 | none | no UI | Bank limits and an exchange rate are not kept in the system, so no screen shows them. |
| D31 | LC plan, All versions | added | Every version with its file, sender, time, number of lines and status. Both .xls and .xlsx files can be uploaded. |
| D43 | LC plan, All versions | added | A file that came from a person outside finance is not used. Treasury or Finance can put it in use with "Use this version". Only they upload plan files and choose columns. |
| D32 | Line panel | added | A line can be changed until it is given to the bank, with its history. Only Treasury and Finance change the LC date. The panel says what a change resets. A locked line says why. |
| D42 | Step 4, line panel | added | An approved quote can move to another LC line, also of another trade, until the application is given to the bank. When supplier, LC bank, amount, payment or commodity differ, the screen names each difference and the user confirms. When the Trade team confirms, finance gives the go-ahead again. |
| D33 | Steps 4 and 5 | added | Both steps can be prepared before steps 1 to 3 are done. The screen names the step that still has to be completed first. |

## Step 4: Financing

Decisions D31 to D35 and D40 to D42 replace the bank split, the quote comparison and the approval of the allocation.

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S4-O01, P-M16 | Step 4 | fixed | "Complete financing" needs a correct total, and a quote with the finance go-ahead for every LC line. |
| S4-W01, S4-A01, P-M20 | Step 4 | fixed | The LC lines of the trade come from the LC plan. Free lines of the same supplier and commodity are suggested, with "Link it" or "Choose LC lines". |
| S4-W02, S4-F02, S4-F09, S4-A02 | Step 4 | fixed | Quantity in MT for each LC line and a total, checked against the contract quantity plus or minus tolerance (Q9). |
| S4-W03, S4-A03, S4-M01, P-M14, D35 | Step 4, Ask banks | fixed | Treasury or Finance picks the LC lines, the banks and the parts. The system writes one email for each bank, and each goes only after the user checks it. A failed send says why. |
| D35 | Step 4, setting off | added | With the setting "Ask banks" off, the quote request goes to finance by itself when trade, vessel, bank and quantity are known. "View request" shows it, and it can be sent again. |
| S4-W04, S4-A04, P-M17 | Funding quote | fixed | The quote has three parts: confirmation, interim funding and RA funding, each with a bank and a rate. It is read from the email of finance, or typed. The terms of a rate are shown (base rate, margin, minimum, days). A value read with low confidence, or an email that does not fit the LC line, must be checked first. |
| S4-W05, S4-A05 | Compare replies | fixed | Replies of the banks asked, side by side for each part, with no ranking (Q-S4-A05-1). |
| S4-W06, S4-A06, S4-M03 | Funding quote | fixed | The final quote email of finance is the go-ahead and shows "Given by email" (D41). A typed quote or a chosen bank reply needs "Give go-ahead", for one LC or for several, by Treasury or Finance. It can be taken back until the line is given to the bank. Trade and Import/Export can ask finance for it. |
| S4-W07, S4-W08, S4-A07 | Step 4, timeline | fixed | The trade team sees who gave the go-ahead and when. A change of the bank, quantity, rate or payment removes it, and the screen says so before saving. |
| S4-D01 | Step 4 | fixed | LC lines with a total. "Export to Excel" is on the LC plan. |
| S4-D02, S4-D03, S4-D04 | Funding quote | fixed | Where the quote comes from (email, typed, bank replies) with "Open the email". A newer email for the same line is pointed out. Each edit is logged. |
| S4-D05, S4-F04, P-M21, Q17 | Funding quote | fixed | Rates as the bank wrote them. A cost statement can be attached. |
| Q-S6-A06-1 | Steps 4 and 5, MIS | added | Users without financing view see "Rate hidden" or "Hidden" for rates, funding codes and cost statements. |
| S4-F01 | Line panel | fixed | The LC bank is chosen from the Bank Master. |
| S4-F03 | Funding quote | fixed | Funding code as the bank wrote it, when the bank gives one. |
| S4-F05, S4-F06, S4-F07 | Funding quote | fixed | Tenor is the payment of the LC line. Margin and reference rate are part of the rate text, for example "SOFR + 0.95%". They are shown below the rate and have no fields of their own. |
| S4-F08 | Funding quote | fixed | "Valid until". A quote that ends before the LC date is marked and cannot get the go-ahead. A quote with no date shows "No end date". |
| S4-F10 | Line panel | fixed | The trade and its vessel. |
| S4-A08 | Step 4, timeline, audit | fixed | Every change of a line, request, quote and go-ahead is logged. |
| S4-M02, S4-M04 | none | no UI | Volumes and a substituted vessel. |

## Step 5: LC application

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S5-O01 | Step 5 | fixed | One LC application for each LC line, from draft to issued. |
| S5-W01, S5-M06, S5-M07 | Step 5 | fixed | The draft exists as soon as a line is linked to a trade. The documents can be made when steps 2 and 3 are approved, the total is correct and finance gave the go-ahead. Until then the screen lists what is open. |
| S5-W02, S5-F20, S5-F21 | Step 5 header | fixed | Bank, quantity, LC amount, amount in words, payment, LC date, vessel and funding code come from the LC line and its quote, and are locked. "Built from" shows which sources are complete. |
| S5-W03, S5-W04, S5-W05, S5-W11 | LC fields tab | covered | MT 700 fields filled from the contract, the masters and the LC line, each with its source. |
| S5-W06 | Step 5 | fixed | One tab for each LC line, with its bank, quantity and status. |
| S5-W07, S5-W08, P-X01 | Documents tab | covered | Exactly the issuing bank's own template set. |
| S5-W09, S5-W10 | LC fields 59 | covered | Beneficiary name and address from the contract. |
| S5-W12, S5-F22, S5-D10, P-M15 | Fields 46A and 47A, Suppliers admin | fixed | Taken from the Supplier Master. A supplier with no documents required (46A) blocks the documents with the reason. Without additional conditions (47A) a draft can be made but not submitted. |
| S5-W13, S5-F17, S5-F18, S5-F19, S5-D08 | Declarations tab | added | FEMA declaration with the values the bank's form asks for, and OGL status (picked from the admin list, or typed while the list is empty). Insurance value in USD with the LC amount beside it, and an upload for the policy copy. |
| S5-W14 | Documents tab | covered | The covering letter lists its enclosures. |
| S5-W15 | Step 5 | covered | A list of what is missing; submit is blocked until it is empty. There is no check of the draft against the contract (Q11). |
| S5-W16, S5-M05, P-M05 | Documents tab | covered | Open PDF, Download Word, Download PDF and "Export to Excel" of the draft fields. |
| S5-W17, S5-M08 | Step 5 | added | While the setting "second check" is on: "Submit for approval", then a different user sees "Approve" or "Return for changes" with a reason (Q10). With the setting off, this stage is left out. |
| S5-D01 to S5-D06 | Documents tab | covered | Generated from the bank's templates, each shown as ready or missing. |
| S5-D07 | Documents tab | covered | Stamp paper shows "Arranged by hand" when the bank has no stamp paper template. A document with no PDF says so and offers the Word file. |
| S5-D09, S5-M04, P-M04 | Banks admin | added | Any number of Word templates per bank, each with a type. Replacing a template keeps the old file; templates can be removed. |
| S5-F01 to S5-F16 | LC fields tab | covered | Each field shows its MT 700 tag and source. Quantity, price, amount and currency are locked (Q-S5-A08-1). A required field with no value shows "To fill". The contract's own words are shown beside a value that differs from them, and a value the server doubts carries its reason. The SWIFT codes of the issuing, reimbursing and advising banks, the shipment extension clause and the price basis are fields of their own. The user types the expiry date, with the contract's expiry rule shown beside it. |
| S5-A01 to S5-A04 | Step 5 | fixed | Drafts are made by the system, so there is no create button. A bank with no templates is named. |
| S5-A05, S5-A06 | Documents tab | covered | Generate again with the current templates. |
| S5-A07, S5-A08 | LC fields tab | covered | Edits are logged with old and new value; Restore is available. Locked fields explain why. |
| S5-A09 | Step 5, LC register | fixed | Six statuses: Draft, Documents ready, Submitted for approval, Approved, Given to bank, Issued. |
| Q13 (cancel a draft) | none | no UI | A draft goes away when its line is taken off the trade, so there is no cancel button. |
| S5-X04, P-M28, P-X20, D36 | Step 5 | fixed | "Record as given to bank" records the day the printed and signed documents were given to the bank, and locks the line. "Email a copy" is optional, for Treasury and Finance, and does not change the status. |
| P-M27 | Step 5, LC register | covered | "Record LC number" with the issue date (Q12) sets Issued; the register feeds MIS. |
| Q-S4-A07-1 | Step 5 | fixed | When the go-ahead is removed, the documents must be made again. The screen says so. There is no hold and no "remake" any more. |
| S5-M01, S5-M02, S5-M03 | none | no UI | Volume assumptions. |

## Step 6: MIS and reports

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| S6-O01, S6-W01, S6-W02, S6-A02, S6-D01, S6-D04, S6-F01 to S6-F17 | MIS, consolidated view | added | One row for each LC line, or one row for a trade with no LC line. Every column F01 to F17 plus the TC number. Each row names the vessel of its LC line. Quantity and price are marked "From TC" until the contract is confirmed. |
| S6-A01 | MIS filters | fixed | Supplier, commodity, bank, vessel, lifecycle stage, LC status, TC received from and to, and trade. They combine and stay in the page address. "No records match these filters." |
| S6-W03, S6-A03, S6-D02 | MIS, Suppliers | added | Every supplier: LC count, total value, simple average confirmation cost, discharged MT, on time and delayed. The counted statuses and the on-time rule are stated. |
| S6-A04, S6-D03 | MIS, Banks | fixed | Every bank, including banks with no LC. |
| S6-A05 | MIS, Compare | added | Two or more suppliers or banks side by side. |
| S6-W05 | MIS measures, timeline | added | The five measures of BRD section 7, with no targets. The timeline shows the stage dates. |
| S6-W04, S6-A07, P-M22 | MIS, Reports | fixed | Reports R1 to R12 with Excel on demand; R11 is the consolidated view and R12 compares suppliers and banks side by side. An administrator sets a schedule per report: every day, week or month, a time and the filters. The files are kept for download and never emailed. "Last runs" lists them, and a run that failed says when and why. |
| S6-A06, P-M23 | MIS, audit | fixed | Excel export on every view; no PDF anywhere. Funding codes and confirmation costs are hidden from roles without financing view. |
| S6-M01 to S6-M03 | MIS | added | Only confirmed records are counted. A supplier or commodity that is not in its master is marked "Not in master". |

## Mailbox, trade list and admin

| BRD row | Screen | Status | What the user sees |
|---|---|---|---|
| P-M10 | Trade list | added | "Upload contract" and "Export to Excel" of the rows shown. |
| P-M11, P-M12 | Mailbox | fixed | Email types include "LC plan", "Funding quote", "Vessel update" and "Not identified". An LC plan belongs to many trades, so it asks for no trade and opens the LC plan. The user can change the type. A "Not linked" filter shows a count. |
| P-M13 | Mailbox | added | "Upload a file" dialog for a document that came outside the mailbox. |
| P-M26 | Steps 1 to 3 | covered | Every extracted value is checked and confirmed by the user before it is used. |
| P-X02, P-X12 | All screens | covered | Custom user screens and admin screens. Microsoft Entra ID sign-in; no other system is integrated. |
| P-M02, P-M03, P-M09 | none | no UI | Supplier and bank volume assumptions, and free icons. |

## Not done yet, and decisions taken

- **Added after the first build:** these are built and work against the server:
  - The admin page "Email templates and lists" also holds the company details (LC applicant for field 50, address of finance, copy address for emails to banks) and two settings: the second check of the LC documents, and asking banks from the system (on by default). Each email template offers only the fields the server fills in it.
  - Separate 46A and 47A supplier clause lists.
  - The bank's own text for fields 48, 71B and 78.
  - Send time and sender on an LC draft.
  - LC submitted and LC sent dates in MIS.
  - The list of changed values on a revision.
- **Template limit:** the earlier limit of 12 templates per bank is removed.
- **Defaults that overrule the audit:**
  - The total of the LC lines is checked against the tolerance band, not for equality (Q9).
  - "Record LC number" stays (Q12).
  - A flagged vessel line can be approved with a reason (Q-S3-A05-1).
