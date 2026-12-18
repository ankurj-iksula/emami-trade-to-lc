# Trade to LC: business requirements (BRD)

**Build basis:** the 9 June scope of work (all six steps) and the 9 June proposal, as changed by the
Final decisions in the project register. **Date:** 17 Dec 2026. **Status:** draft for the owner's review.
Not yet played back to Emami.

**How this BRD is built.** Every line of the 9 June scope is one BRD row. The scope workbook shows 855
rows in Excel, but only six of them hold text: one per step. Inside those six rows there are 241
separate lines (objective, current workflow steps, documents, key fields, automation steps, exclusions,
assumptions). Each of those lines is a BRD row. The 9 June proposal adds 40 assumption lines and 25
exclusion lines, which are also rows. So the BRD has 306 rows.

Each row has: the scope line as written, the kind of line, whether it is in the build, the
requirement, business rules with their source, exceptions and how they are handled, acceptance
criteria, exclusions, assumptions, open questions, the rows it links to, conflicts between sources, and
facts from Emami's real documents.

| File | What it holds |
|---|---|
| [BRD.xlsx](BRD.xlsx) | All 306 rows, the open questions sheet (with the default the build follows and an Answer column for Emami), and the conflicts sheet. |
| [BRD_LINES.md](BRD_LINES.md) | The same rows as text, for review in git. |
| [rows/](rows/) | The source data. The workbook, the text and sections 6, 8 and 9 of this file are generated from it by `build_brd.py`. |
| [../OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md) | Every open question with the default the build follows until Emami answers. |
| [../process/PROCESS_MAP.md](../process/PROCESS_MAP.md) | The process the BRD rests on. Rules R1 to R17 and questions Q1 to Q17 come from there. |

**The rule for the build:** every rule in code traces to a BRD row. A rule that is not in the BRD is a
question for Emami, never a guess. Where Emami has not yet answered a question, the build follows the default
stated in section 8, and Emami can change it.

---

## 1. Problem statement

Emami's Trade and Treasury teams handle each import trade through emails from a broker, a seller and
several banks. They read each document by hand, copy the data into separate Excel sheets and Word
templates, and link follow-up emails to the right trade by memory. LC preparation alone takes 17 manual
steps per bank (scope Step 5). Errors in copied data flow into bank documents, and there is no single
view or audit trail of the trade from confirmation to LC.

## 2. Goals

Emami has not set numeric targets. The build records the measures in section 7 so targets can be set.

1. Every TC, contract, vessel nomination and bank quote that reaches the trade mailbox is read,
   extracted and shown for review, with no retyping.
2. Differences between the TC and the contract are shown field by field, and a person decides on each.
3. The vessel is checked against a stated checklist, and every follow-up email is linked to its vessel.
4. Finance's LC plan is read from its Excel with no retyping, each LC line gets its funding quote and the
   go-ahead of finance in one place, and the figures flow into the LC.
5. One click produces the full bank-specific LC document set for each LC line.
6. Management sees one consolidated view across all steps, with Excel export.

## 3. Non-goals (stated in the scope, the proposal or the register)

| Non-goal | Why | Source |
|---|---|---|
| Deal capture before the TC; SAP contract creation | SAP and other systems are not integrated | D21; P-X19 |
| Anything after the LC application: LC issue tracking, amendments, Shipping Guarantee, discrepancies, payment, interest, Bill of Entry, debit notes | Outside the 9 June scope; mapped in the process map section 7 only | Scope Step 5; process map section 2 |
| Bank APIs, SWIFT messaging, FX hedging, live rate feeds | Excluded | S4-X01 to S4-X04; D21 |
| Vessel tracking APIs, AIS, port authority links | Excluded | S3-X01 to S3-X03 |
| BI tools, streaming or predictive analytics, mobile dashboard, PDF reports | Excluded | S6-X01 to S6-X04; P-X10 |
| Digital signature; multi-currency LC | Excluded | S5-X01; P-X11; P-X22 |

## 4. Users

| User | What they do in the system |
|---|---|
| Trade team | Reviews TC, contract and vessel extractions; decides on variances; approves vessels; prepares LC drafts |
| Treasury | Emails the LC plan; checks the quotes; gives the go-ahead for each LC line |
| Finance team | Receives the contract for LC work (scope Step 2, line 8); with Treasury, owns financing (Step 4) and maintains the masters (default for Q14) |
| Approval authority | Approves or returns the LC pack (scope Step 5, line 17); one level, a user with change rights on the LC area who did not prepare the pack (default for Q10) |
| Management and analyst | Use MIS, comparisons and Excel export |
| Admin | Maintains master data (suppliers, banks, templates, ports, commodities) and settings |

## 5. User stories (top level, in priority order)

- As a Trade team member, I want every TC email to become a trade record that I only review and
  confirm, so that I stop retyping deal terms.
- As a Trade team member, I want the contract compared with its TC field by field, so that I see every
  difference before the contract drives the LC.
- As a Trade team member, I want the nominated vessel checked against a clear checklist with expired
  items flagged, so that I approve only a vessel that meets Emami's rules.
- As a Trade team member, I want every ETA, port and discharge email linked to its vessel
  automatically, so that I see the voyage on one timeline.
- As a Treasury user, I want to keep planning in my own Excel and have every new version read by the system,
  so that nobody types the plan again and I only check the quotes and give the go-ahead.
- As a Trade team member, I want one LC draft for each LC line with the full document set filled, so
  that I only check and edit exceptions.
- As an approval authority, I want to approve or return an LC pack with a reason, so that the decision
  is recorded.
- As a manager, I want a consolidated, filterable view with supplier-wise and bank-wise comparison and
  Excel export, so that I do not wait for a manual report.

The full requirements, one per scope line, are in [BRD.xlsx](BRD.xlsx).

## 6. Requirements summary

<!-- SUMMARY:START (generated by build_brd.py; do not edit by hand) -->
Rows by kind and step:

| Kind | Step 1 | Step 2 | Step 3 | Step 4 | Step 5 | Step 6 | Proposal | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Objective | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 6 |
| Manual step replaced | 9 | 9 | 9 | 8 | 17 | 5 | 0 | 57 |
| Document | 2 | 2 | 2 | 5 | 10 | 4 | 0 | 25 |
| Field | 8 | 5 | 9 | 10 | 22 | 17 | 0 | 71 |
| Requirement | 5 | 5 | 7 | 8 | 9 | 7 | 0 | 41 |
| Exclusion | 2 | 2 | 3 | 4 | 4 | 4 | 25 | 44 |
| Assumption | 2 | 2 | 3 | 4 | 8 | 3 | 25 | 47 |
| Project term | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 15 |
| Total | 29 | 26 | 34 | 40 | 71 | 41 | 65 | 306 |

- Rows: 306. In the build: 248. Not in the build: 37. Not a build item: 21.
- Acceptance criteria: 597, on the 248 rows in the build.
- Open questions: 130, of which 63 are blocking and 67 are not. Each has a default the build follows (section 8).
- Rows with a conflict between sources: 78 (section 9).
<!-- SUMMARY:END -->

## 7. Measures

| Measure | How it is measured |
|---|---|
| Time from TC email to trade confirmed | Audit trail |
| Time from vessel approval to LC pack approved | Audit trail |
| Share of extracted fields edited by users, per document type and supplier | Extraction review records |
| TC and contract variances per trade | Comparison records |
| Emails not linked to a record | Mailbox records |

## 8. Open questions

<!-- QUESTIONS:START (generated by build_brd.py; do not edit by hand) -->
There are 130 open questions, 63 of them blocking. The build does not wait for answers: for each question it follows the safest default that fits the 9 June scope and decisions D12 to D22. Emami can change any default later. All questions, defaults and the rows they touch are in [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md).

Blocking questions and the default the build follows:

**Step 1: Trade Confirmation**

- **Q1.** The same TC number arrives again: duplicate or revision? Default: A repeated TC number never creates a second trade and never replaces the first TC on its own.
- **Q2.** The TC email body and the TC PDF disagree: which wins? Default: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check.
- **Q-S1-F01-1.** Is 'Contract Reference' the broker's TC number, and who gives the Trade ID? Default: The 'Contract Reference' field holds the broker's TC number as written in the TC, and the system also gives every trade its own Trade ID.
- **Q-S1-M02-1.** Which TC fields must be present before a trade is confirmed? Default: All seven TC fields in the scope (Contract Reference, Commodity, Quantity, Price, Shipment Window, Payment Terms and Origin) are required before a trade can be confirmed.

**Step 2: Contract**

- **Q3.** What links a contract to its TC when the contract number is not in the TC? Default: A contract is linked by its contract number, else by the TC number found in the email subject or body, else a user links it by hand from an 'unlinked' list.
- **Q4.** Which TC and contract differences block approval, and is there a tolerance? Default: No difference blocks on its own, but Step 2 cannot be approved until a user has accepted (with a reason) or rejected every difference.
- **Q5.** A revised contract arrives: does it replace the earlier one, and what happens to approvals? Default: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Q-S2-F03-1.** Which contract LC clauses are separate fields, and which stay as clause text? Default: The contract values that Step 5 takes 'From Contract' are separate fields, and every other LC clause is kept as clause text.

**Step 3: Vessel nomination and tracking**

- **Q6.** A nomination arrives before the contract: should it wait and link later? Default: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Q7.** Which vessel compliance checks are in the build? Default: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class.
- **Q8.** Which class societies are approved, and against which date is insurance judged? Default: Approved class societies are an admin list that starts empty (empty means 'check by hand'), and insurance counts as expired when its expiry date is before the vessel ETA, or before today when there is no ETA.
- **Q-S3-A02-1.** Are vessel particulars extracted (S3-A02) or entered by hand (D12)? Default: The system fills the vessel fields from the nomination and the Q88 as a proposal, and the user confirms or edits every field by hand before Step 3 can be approved.
- **Q-S3-A04-1.** Which values does the 'mismatch' check compare? Default: The check compares both the nomination email against the Q88 (vessel name and IMO number) and the vessel against the contract (quantity against capacity, and discharge port).
- **Q-S3-A05-1.** May a user approve a vessel with flagged items, and with what reason or approval? Default: A user may approve a vessel with flagged or 'check by hand' lines, but only after giving a reason for each such line.
- **Q-S3-A06-1.** What happens to a follow-up email that cannot be linked to a vessel? Default: It goes to the 'unlinked' list, where a user links it to a vessel and trade by hand or marks it as not relevant.
- **Q-S3-A07-1.** What event marks 'completion' on the vessel timeline? Default: A user closes the voyage by hand; the system never marks a voyage complete on its own.
- **Q-S3-F01-1.** Two live trades use the same vessel, or the vessel returns on a later voyage: how is an email linked? Default: The system links on its own only when exactly one open trade has that vessel; otherwise the user picks the trade from the unlinked list, where the candidate trades are shown.
- **Q-S3-F01-2.** How is a follow-up email linked when the vessel name is written differently or only as 'VSL'? Default: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user.
- **Q-S3-F03-1.** Which insurance decides the Insurance Status: P&I, hull and machinery, or both? Default: Both the P&I club cover and the hull and machinery insurance are checked, and the insurance line is flagged if either is expired (by the Q8 rule) or missing.
- **Q-S3-F04-1.** How is Q88 capacity in cubic metres compared with contract quantity in MT? Default: The capacity check compares only figures in the same unit, and shows 'check by hand' when the Q88 gives cubic metres only.
- **Q-S3-F09-1.** Is the contract reference in the nomination the link key, and what links it when missing? Default: The contract reference in the nomination email is the first key, then the TC number in the subject or body (as for Q3), and otherwise a user links the nomination by hand from the unlinked list.

**Step 4: Financing quotation**

- **Q9.** Must the bank split equal the contract quantity exactly, or may it use the tolerance? Default: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
- **Q-S4-A01-1.** Create the Financing Request when the vessel is approved, or only when contract and vessel are both approved? Default: No Financing Request is created. The financing of a trade is its LC lines, and finance works on them at any time, also while Steps 1 to 3 are open (decisions D31 and D33).
- **Q-S4-A02-1.** One contract on more than one vessel: does each bank split total the full contract quantity? Default: Each LC line can name its own vessel. The LC lines of a contract together must be within the contract quantity plus or minus its tolerance, on whatever vessels they are (decision D31).
- **Q-S4-A03-1.** Which banks receive an RFQ: issuing, confirming or reimbursing, and can one line need more than one quote? Default: Finance asks the banks from the system: it chooses the LC lines, the bank and the parts, sees the email and sends it (decision D35).
- **Q-S4-A04-1.** How is a bank's reply matched to its Financing Request? Default: The quote email of finance is matched by the LC line number in it, else by the contract number, else by the email thread of the request, else by LC bank, supplier, vessel, amount and quantity when exactly one line fits.
- **Q-S4-A06-1.** Is Treasury approval given by one person, or checked by a second person? Default: One level: a user of Treasury or Finance gives the go-ahead for each LC line (decision D34).
- **Q-S4-F03-1.** What is the funding code, which document carries it, and what does it look like? Default: The funding code is recorded as finance or the bank writes it and is never created by the system.
- **Q-S4-F04-1.** Is the confirmation cost stored as percent or basis points, per year or for the full tenor? Default: The rate of each part is stored as it was written, for example 'SOFR + 0.90%'.
- **Q-S4-F08-1.** The quote validity date has passed before approval: approve anyway, or request a new quote? Default: Finance cannot give the go-ahead on a quote that has ended or that ends before the LC date.
- **Q-S4-M01-1.** Which RFQ template and contacts does each bank use, and who keeps them current? Default: Each bank's contact address and its own RFQ text, if it has one, are kept in the Bank Master, beside one shared text.
- **Q-S4-W03-1.** Who sends the RFQs and who may approve the quotes: Treasury, Finance, or both? Default: Only Treasury or Finance can send a request to a bank, after seeing the email (decision D35).

**Step 5: LC preparation**

- **Q10.** Who approves the LC pack, and is it one level or more? Default: One approval level: a user with change rights on the LC area approves the LC pack, and must be a different user from the one who prepared it.
- **Q12.** How does the LC number reach the system after the bank issues the LC? Default: The user types the LC number and the issue date after the bank issues the LC.
- **Q13.** Which statuses does LC Status have? Default: LC Status has five values: Draft, Submitted for approval, Approved, Given to bank and Issued.
- **Q14.** Who does what between the Trade team and the Finance team in Step 5? Default: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
- **Q-S5-A02-1.** 'Create LC' is selected again for a contract that already has drafts: block, replace or add? Default: There is no 'Create LC' action. Every LC line that is linked to a trade and has a bank has one LC draft, which the system makes and keeps up to date, so a second one cannot exist.
- **Q-S5-A03-1.** Treasury changes an approved allocation after LC drafts exist: what happens to the drafts? Default: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays.
- **Q-S5-A04-1.** The issuing bank has no document templates: stop LC creation or mark missing documents? Default: The documents of that line cannot be made, with a message naming the missing templates.
- **Q-S5-A04-2.** Which vessel data goes into which LC documents? Default: Vessel name and IMO number are filled in every document whose bank template has a place for them.
- **Q-S5-A05-2.** Where do the texts for 46A, 47A, 48, 71B and 78 come from? Default: Documents required (46A) and additional conditions (47A) come from the Supplier Master clauses, and presentation period (48), charges (71B) and instructions (78) come from the issuing bank's template.
- **Q-S5-A08-1.** Which LC draft fields may the user edit, and which stay as taken from their source? Default: The quantity, price, LC amount, currency, issuing bank, funding code and confirmation cost cannot be edited on the draft; they are changed on the LC line or its quote.
- **Q-S5-F08-1.** Which banks' SWIFT codes are covered, and where does the nominated bank's code come from? Default: The SWIFT Code field covers every bank named in the LC (issuing, advising and confirming, reimbursing), with codes from the Bank Master.
- **Q-S5-F11-1.** Which contract date fills the latest shipment date (44C), and how is the extension clause handled? Default: The latest shipment date is the last day of the contract shipment period.
- **Q-S5-F12-1.** Does the system work out the expiry date from the contract rule, or does the user enter it? Default: The user enters the expiry date, with the contract's expiry rule shown next to the field; the system does not work the date out from the rule.
- **Q-S5-F16-1.** Which contract terms make up 'Shipment Terms' on the LC? Default: Shipment Terms covers parity, partial shipment (43P), transshipment (43T) and the shipment period extension, each from the confirmed contract.
- **Q-S5-F17-1.** What does the FEMA declaration need: fixed bank text only, or also a user choice? Default: The FEMA declaration is the bank's fixed text filled with the trade data, and any other choice or value the form asks for is entered by the user.
- **Q-S5-F18-1.** What values can OGL Status take, and where does the value come from? Default: The user sets the OGL status on each draft, and the system never fills it on its own.
- **Q-S5-F19-1.** How is the insurance value on the insurance declaration worked out? Default: The user enters the insurance value on each draft, and the system does not calculate it.
- **Q-S5-F22-1.** The contract's supplier has no standard clauses in the Supplier Master: what happens? Default: LC creation is blocked for that supplier until the admin adds its standard clauses in the Supplier Master.
- **Q-S5-X04-1.** Is the approved LC pack emailed to the bank automatically, or when a user sends it? Default: The documents are printed, signed and given to the bank by hand, and a user records the date, which locks the line (decision D36).

**Step 6: MIS and reporting**

- **Q15.** Which 'on-time vs delayed' measure do supplier statistics use? Default: On time means the vessel ETD (or the first load date) is on or before the last day of the contract shipment period.
- **Q-S6-A01-1.** Does the 'Status' filter mean LC Status or the status of each step's record? Default: Status means the LC Status (Draft, Submitted for approval, Approved, Given to bank, Issued).
- **Q-S6-A02-1.** Consolidated view: one row per trade, or one row per bank tranche (LC)? Default: One row for each LC line, as in the scope's sample sheet ('Allocation per Bank').
- **Q-S6-A03-1.** Which LCs are counted in LC counts and values? Default: Only LCs with status Approved, Given to bank or Issued are counted.
- **Q-S6-A03-2.** Is the average confirmation cost a simple average or weighted by LC amount? Default: A simple average across the counted LCs. The screen labels it as a simple average.
- **Q-S6-A07-1.** How is a scheduled report delivered, to whom, and how often? Default: Scheduled reports are saved in the system for download only; they are not emailed (reports are not among the emails the system sends, see Q-P-X20-1).
- **Q-S6-A07-2.** Which reports (up to 10 to 12) does Emami want, with which columns and filters? Default: The build delivers the reports the scope names: the consolidated view, supplier-wise statistics, the bank-wise LC distribution, and the side-by-side supplier and bank comparisons.
- **Q-S6-F08-1.** Is discharged quantity the sum of discharge events, and how is it split when trades share a vessel? Default: The discharged quantity is the sum of the discharge events linked to that trade.
- **Q-S6-F17-1.** Which date stamps does MIS show, and which date does the 'Date range' filter use? Default: MIS shows a date stamp for each confirmation, approval and LC event, and the 'Date range' filter uses the date the TC email was received.
- **Q-S6-M01-1.** Should MIS include records not yet confirmed by a user? Default: Only records confirmed by a user are included in MIS. MIS shows an LC line once finance released it, once it is at the bank, or when it is CAD.

**Project terms**

- **Q-P-M18-1.** How is a follow-up email linked when the vessel name varies or two live trades share the vessel? Default: As for Q-S3-F01-2 and Q-S3-F01-1, the system links on its own only on an exact vessel name match with exactly one open trade, and otherwise the user picks the record from the unlinked list.
- **Q-P-M22-1.** Which reports make up the 10 to 12 MIS reports, and which run on a schedule? Default: As for Q-S6-A07-2, the reports the scope names are built, and none runs on a schedule until the admin sets one.
<!-- QUESTIONS:END -->

## 9. Conflicts between sources

<!-- CONFLICTS:START (generated by build_brd.py; do not edit by hand) -->
| Row | Conflict | Which source wins for the build |
|---|---|---|
| S1-W01 | The scope line says the broker sends the TC; D12 (Final) says the broker or the supplier sends it. | The build accepts both (D12 wins). |
| S1-W04 | The scope's current workflow compares the TC with the deal Excel, but no automation line replaces that comparison, and the process map puts deal capture out of the build. | The build follows the automation lines (user review only) until Q-S1-W04-1 is answered. Default for Q-S1-W04-1: The user's review of the extracted TC on the review screen is the check. |
| S1-D02 | The scope sample shows full names and dates ('Crude Degummed Soybean Oil', 'Aug 1-31 2025'); the real TC uses short forms ('CDSBO', "AUG '25") (PM section 6 Step 1). | The acceptance test allows either form until Q-S1-F02-1 and Q-S1-F05-1 are answered. Default for Q-S1-F02-1: The commodity is kept exactly as written in the document. On the review screen the user selects the matching commodity from the commodity master; the system may suggest one but does not choose it. Default for Q-S1-F05-1: The system proposes the first to the last day of that month and marks the dates as worked out, not read. |
| S1-F01 | The scope names this field 'Contract Reference' but notes it as 'Trade ID'; the real TC carries the broker's TC number, while the seller's contract number (sample 520/20431600) only arrives with the contract. | Default for Q-S1-F01-1: The 'Contract Reference' field holds the broker's TC number as written in the TC, and the system also gives every trade its own Trade ID. |
| S1-A01 | P-M29 names IMAP access as a prerequisite; D16 and D19 (Final) set Microsoft Graph with no IMAP. | D19 wins for the build. |
| S1-A02 | S1-A02 says the terms come from the email body 'or' the PDF; the real TC carries them in both (PM section 6 Step 1). | Which one wins on a disagreement is not in any source: Q2. Default for Q2: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check. |
| S1-A03 | P-X23 lists image-based (scanned) extraction as out of scope; D17 (Final) puts extraction from scanned documents with Azure AI Document Intelligence in scope for the 9 June build. | D17 wins for the build. |
| S1-A04 | P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. | D20 wins for the build. |
| S1-X02 | P-X20 excludes all outbound email; D17 (Final) brings back outbound email for RFQ emails to banks and the LC pack email only. | Neither covers messages to the broker, so this exclusion stands for Step 1. |
| S2-O01 | S2-O01 says 'Generate the legal contract'; S2-X02 excludes contract drafting automation and the seller prepares the contract (S2-W01). | The exclusion wins for the build: the system records and checks the seller's contract and does not generate one. |
| S2-D01 | P-X23 lists image-based (scanned) extraction as out of scope; D17 (Final) puts extraction from scanned documents with Azure AI Document Intelligence in scope for the 9 June build. | D17 wins for the build. |
| S2-A01 | S2-A01 names only the mailbox; D12 and D13 (Final) add manual upload by the user, also when there is no TC. | Both routes are built. |
| S2-A03 | P-X23 lists image-based (scanned) extraction as out of scope; D17 (Final) puts extraction from scanned documents with Azure AI Document Intelligence in scope for the 9 June build. | D17 wins for the build. |
| S2-A04 | The 9 June scope automation lines for Step 2 do not name the TC comparison; the proposal Step 2 and Emami's v10 deck do (PM R4). P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. | Nothing excludes it, so the build includes it. D20 wins for the build. |
| S2-X02 | S2-O01 says 'Generate the legal contract'; this exclusion removes contract drafting. | The exclusion wins for the build. |
| S2-M02 | The sample contract is scanned with no text layer. P-X23 excludes scanned extraction; D17 (Final) puts it in scope. | D17 wins, so 'readable' includes scanned PDFs that OCR can read. |
| S3-O01 | Emami's v10 deck states vessel age and demurrage rules that the 9 June scope does not (PM section 6 Step 3). The 9 June scope is the build basis (D21); the v10 rules are not built unless Emami confirms them under Q7. | Default for Q7: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class. |
| S3-F01 | S3-M02 and P-M18 assume the vessel name appears consistently; the sample emails write it in different forms (PM section 6 Step 3). No source settles how variants are matched: Q-S3-F01-2. | Default for Q-S3-F01-2: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user. |
| S3-A02 | D12 (Final) says vessel particulars from the Q88 or nomination are entered by hand; scope line S3-A02 says the system extracts them. D21 (Final) makes the 9 June full scope the build basis, which points to extraction, but this row does not settle it: Q-S3-A02-1. Also, S3-A02 says 'Q88 PDF' while the sample Q88 is a Word file (PM section 6 Step 3): Q-S3-A02-2. | Default for Q-S3-A02-1: The system fills the vessel fields from the nomination and the Q88 as a proposal, and the user confirms or edits every field by hand before Step 3 can be approved. Default for Q-S3-A02-2: The system accepts the Q88 as a Word file, a digital PDF or a scanned PDF (scanned files are read under D17). |
| S3-A03 | P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. | D20 wins for the build. |
| S3-A04 | Emami's v10 deck adds vessel age (over 30 years rejected, 20 to 30 flagged) and a demurrage risk ratio of 1.25 that the 9 June scope does not state; earlier vendor testing added last-cargo compatibility (PM section 6 Step 3, section 9 Q7). | The 9 June scope (D21) wins for the build; the extra rules are not built unless Emami confirms them under Q7. Default for Q7: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class. |
| S3-A07 | P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. | D20 wins for the build. |
| S3-M02 | S3-M02 and P-M18 assume the vessel name appears consistently; the sample follow-up emails write it in different forms (PM section 6 Step 3). The assumption is at risk; no source settles matching. | Default for Q-S3-F01-2: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user. |
| S4-O01 | The objective S4-O01 says this step "generates funding codes"; field S4-F03 says the funding code is bank-issued. | For the build, S4-F03 wins: the system captures the funding code from the bank and never creates one. |
| S4-W01 | The scope says the approved contract and vessel are passed on before financing starts. Decision D33 (Final, meeting of 18 December 2026) changed this. | D33 wins for the build. |
| S4-W02 | The scope says Treasury splits each contract across banks inside the system. Decision D31 (Final, meeting of 18 December 2026) changed this. | D31 wins for the build. |
| S4-W03 | Proposal exclusion P-X20 lists outbound email as out of scope. Decision D17 (Final) puts outbound RFQ email in the build, sent through Microsoft Graph from the shared mailbox. The scope says an RFQ email goes to each nominated bank. Decision D34 (Final, meeting of 18 December 2026) changed this. Finance sends the request from the system after seeing it (D35). | D17 wins for the build. D34 wins for the build. |
| S4-D01 | The scope says the Treasury Allocation Sheet is replaced by entry in the system. Decision D31 (Final, meeting of 18 December 2026) changed this. | D31 wins for the build. |
| S4-D02 | Proposal exclusion P-X23 lists image-based (scanned) extraction as out of scope, and assumption P-M29 names IMAP access. Decision D17 (Final) puts scanned-document extraction in the build, and D16 and D19 (Final) read the mailbox through Microsoft Graph with no IMAP. | The decisions win for the build. |
| S4-F03 | The objective S4-O01 says this step "generates funding codes"; field S4-F03 says the funding code is bank-issued. | For the build, S4-F03 wins: the system captures the funding code from the bank and never creates one. |
| S4-A01 | The scope says the approval of the vessel creates a Financing Request. Decision D31 (Final, meeting of 18 December 2026) changed this. | D31 wins for the build. |
| S4-A02 | The scope says a Treasury user enters the allocation in the UI. Decision D31 (Final, meeting of 18 December 2026) changed this. | D31 wins for the build. |
| S4-A03 | Proposal exclusion P-X20 lists outbound email as out of scope. Decision D17 (Final) puts outbound RFQ email in the build, sent through Microsoft Graph from the shared mailbox. The scope says the system sends RFQ emails to the nominated banks. Decision D34 (Final, meeting of 18 December 2026) changed this. Finance sends the request from the system after seeing it (D35). | D17 wins for the build. D34 wins for the build. |
| S4-A04 | Proposal exclusion P-X23 lists image-based (scanned) extraction as out of scope, and assumption P-M29 names IMAP access. Decision D17 (Final) puts scanned-document extraction in the build, and D16 and D19 (Final) read the mailbox through Microsoft Graph with no IMAP. | The decisions win for the build. |
| S4-M01 | Proposal exclusion P-X12 says there is no master data maintenance UI and the client keeps the masters in its source system. Decisions D19 (Django admin for master data), D20 (fresh admin screens) and D13 (admin enters supplier clauses in the Supplier Master) are Final and put master maintenance screens in the build. | The decisions win. |
| S4-M04 | The scope says there is one financing request for each contract and vessel. Decision D31 (Final, meeting of 18 December 2026) changed this. | D31 wins for the build. |
| S5-O01 | The scope excludes automated bank dispatch (S5-X04) and the proposal says LC submission to the bank is manual and outbound email is excluded (P-M28, P-X20), but decision D17 (Final) puts the LC pack email to the bank in scope, sent through Microsoft Graph from the shared mailbox. | D17 wins for the build. |
| S5-W04 | The proposal excludes image-based (scanned) extraction (P-X23), but decision D17 (Final) puts extraction from scanned documents in scope through Azure AI Document Intelligence. | D17 wins for the build; this matters because the sample contract is a scanned PDF. |
| S5-W06 | The 9 June proposal Step 5 page says the user selects the issuing bank and the template follows, but the scope says the system splits LC creation per Treasury bank allocation (S5-A03, S5-F07). | The scope wins for the build (D21: the build follows the 9 June full scope). |
| S5-W12 | The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. | The decisions win for the build. |
| S5-D10 | The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. | The decisions win for the build. |
| S5-F07 | The 9 June proposal Step 5 page says the user selects the issuing bank and the template follows, but the scope says the system splits LC creation per Treasury bank allocation (S5-A03, S5-F07). | The scope wins for the build (D21: the build follows the 9 June full scope). |
| S5-F09 | The sample contract says the LC amount is to include the 2% tolerance (PM section 6 Step 2), while rule R11 and the sample SWIFT draft put quantity x price in 32B and the tolerance in 39A. | The build follows R11 and the sample draft until Emami answers Q-S5-F09-1. Default for Q-S5-F09-1: Yes. The LC amount in 32B is the tranche quantity x the contract price, and the tolerance is shown only in 39A, as in rule R11 and the sample SWIFT draft. |
| S5-F22 | The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. | The decisions win for the build. |
| S5-A01 | The scope says LC creation needs an approved Treasury allocation. Decision D33 (Final, meeting of 18 December 2026) changed this. | D33 wins for the build. |
| S5-A02 | The scope says the user selects 'Create LC' for a contract. Decision D31 (Final, meeting of 18 December 2026) changed this. | D31 wins for the build. |
| S5-A03 | The 9 June proposal Step 5 page says the user selects the issuing bank and the template follows, but the scope says the system splits LC creation per Treasury bank allocation (S5-A03, S5-F07). The scope says LC creation is split by the Treasury allocation. Decision D31 (Final, meeting of 18 December 2026) changed this. | The scope wins for the build (D21: the build follows the 9 June full scope). D31 wins for the build. |
| S5-A09 | The scope excludes automated bank dispatch (S5-X04) and the proposal says LC submission to the bank is manual and outbound email is excluded (P-M28, P-X20), but decision D17 (Final) puts the LC pack email to the bank in scope, sent through Microsoft Graph from the shared mailbox. | D17 wins for the build. |
| S5-X03 | The scope excludes SWIFT generation (S5-X03, P-X04), while the real bank pack includes a SWIFT-format LC draft (Annexure I) that the build fills as a document (PM section 6 Step 5). | Read together, the build fills Annexure I as a Word or PDF document and does not create or send a SWIFT message; Emami to confirm (Q-S5-X03-1). Default for Q-S5-X03-1: Yes. The SWIFT-format LC draft (Annexure I) is filled as a Word and PDF document in the pack. |
| S5-X04 | The scope excludes automated bank dispatch (S5-X04) and the proposal says LC submission to the bank is manual and outbound email is excluded (P-M28, P-X20), but decision D17 (Final) puts the LC pack email to the bank in scope, sent through Microsoft Graph from the shared mailbox. The download for manual submission named in the scope stays as well. The scope says the pack is submitted by download or by hand, and D17 added an email to the bank. Decision D36 (Final, meeting of 18 December 2026) changed this. | D17 wins for the build. D36 wins for the build. |
| S5-M01 | The scope and proposal call these POC assumptions (S5-M01, P-M01), but decisions D21 and D22 (Final) make this a live production build on the 9 June full scope. | The decisions win for the build; the numbers stay as stated until Emami answers Q-S5-M01-1. Default for Q-S5-M01-1: The counts are design volumes, not limits: the masters accept more without a code change. |
| S5-M05 | The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. | The decisions win for the build. |
| S5-M06 | The scope says Treasury finalizes the allocation before LC creation. Decision D34 (Final, meeting of 18 December 2026) changed this. | D34 wins for the build. |
| S6-M02 | Proposal exclusion P-X12 says there is no master data maintenance UI and the client keeps the masters in its source system. Decisions D13 (admin enters supplier clauses in the Supplier Master), D19 (Django admin for master data) and D20 (fresh admin screens) are Final and put master maintenance in the build. | The decisions win. |
| P-M01 | Row P-M01 names the 9 June 2026 scope file as the scope for development. Row P-M33 (and the footnote on proposal pages 3 to 8) names the older 27 March 2026 scope file as the only tasks eligible for development. The proposal text should be corrected by the owner. | D20 and D21 fix the build basis as the 9 June 6-step scope, so the 9 June file wins for the build. The proposal is also titled a POC proposal, while D22 builds production code for the live application; D22 wins for the build. |
| P-M06 | The proposal says to refer to the appendix screenshots for the web interface. D20 says the 9 June prototype screens are not approved and fresh production designs are made. | D20 wins for the build. |
| P-M07 | The proposal says the prototype design is deemed final and will be applied to production. D20 and D22 say the prototype is not approved and the screens are freshly designed and built as production code. | D20 and D22 win for the build. |
| P-M08 | The proposal says only brand guidelines will change. D20 makes fresh production designs for all user and admin screens. Which brand guidelines (Emami logo, fonts, colours) the fresh designs use is not stated in the sources. | D20 wins for the build. |
| P-M14 | The proposal says the client pre-configures the Bank Master and (P-X12) that no master data maintenance UI is built. D19 puts Django admin for master data in the build and D20 adds fresh admin screens. | D19 and D20 win for the build: the admin screens maintain the Bank Master; Emami still provides the data (D12). |
| P-M15 | The proposal says the client pre-configures the Supplier Master and (P-X12) that no master data maintenance UI is built. D13 says the admin enters supplier details in the Supplier Master; D19 puts Django admin for master data in the build and D20 adds fresh admin screens. | The decisions win for the build. |
| P-M16 | The scope says Treasury approves a bank-wise allocation in the UI. Decision D34 (Final, meeting of 18 December 2026) changed this. | D34 wins for the build. |
| P-M20 | The scope says there is one financing request for each contract and vessel. Decision D31 (Final, meeting of 18 December 2026) changed this. | D31 wins for the build. |
| P-M25 | The proposal names "Open AI" (and page 11 shows "IMAP + Rules + Haiku"; page 19 prices Azure Logic Apps and Azure Functions). D19 fixes Azure OpenAI only, no Anthropic model, no Logic Apps and no Azure Functions. | D19 wins for the build; the token cost falls on Emami's Azure subscription. |
| P-M27 | The proposal line carries an unfinished edit: it still shows the old text "Workflow stops at LC generation" with an instruction to change it to "Workflow ends at MIS reporting", so the sent text states the boundary in two ways. The owner should correct the proposal text. | D21 (all 6 steps, including MIS) supports "ends at MIS reporting" and wins for the build. |
| P-M28 | The proposal says LC submission to the bank is done by hand, and scope row S5-X04 excludes automated bank dispatch. D17 puts the LC pack email to the bank in scope for the 9 June build. Changes after bank feedback stay manual. D17 applies to the 9 June option only; the 26 Oct limited option keeps sending mail out of scope (D04). | D17 wins for the build. |
| P-M29 | The proposal lists IMAP access and an Open AI licence as prerequisites. D16 and D19 replace IMAP with Microsoft Graph and fix Azure OpenAI only in Emami's Azure. | D16 and D19 win for the build. |
| P-M30 | The proposal names only Document Intelligence, LC Generation, Vessel Compliance and Trade Workflow and says no integrations. D21 also puts Step 4 Financing Quotation and Step 6 MIS in the build, and D16, D17 and D19 put Microsoft Graph (read and send) and Microsoft Entra ID sign-in in the build. | The decisions win for the build. |
| P-M33 | This line names the older "Scope of work 27 March 2026.xlsx" as the only tasks eligible for development, while P-M01 names the 9 June 2026 file. The owner should correct the proposal text. | D20 and D21 fix the 9 June 6-step scope as the build basis, so the 9 June file wins for the build. |
| P-M36 | The proposal provides hosting "for the POC duration". D22 builds production code for the live application on Emami's Azure (D16). | D16 and D22 win for the build; who runs the live hosting after the POC duration is open (Q-P-M36-1). Default for Q-P-M36-1: No change to the build. The owner decides the commercial treatment. |
| P-M38 | The proposal says no new documentation will be provided (and P-X18 excludes business requirements, functional documentation and test plans), while this BRD and the process map are being written. | Not resolved here: for the owner to decide (Q-P-X18-1). Default for Q-P-X18-1: No change to the build. The owner decides the commercial treatment. |
| P-X01 | The proposal excludes UI/UX custom design. D20 and D22 put fresh production designs for user and admin screens in the build. Vernacular languages stay excluded. | D20 and D22 win for the build. |
| P-X02 | The proposal excludes custom UI, an admin panel and integration with any system. D20 and D22 put fresh user and admin screens in the build, D19 puts Django admin for master data in the build, and D16, D17 and D19 put Microsoft Graph and Microsoft Entra ID in the build. | The decisions win for the build. |
| P-X12 | The proposal excludes a master data maintenance UI (client maintains masters in the source system). D13 has the admin enter supplier details in the Supplier Master, D19 puts Django admin for master data in the build, and D20 adds fresh admin screens. | The decisions win for the build. |
| P-X16 | Final decisions add items the proposal excludes or does not call out (D17 outbound email and scanned extraction, D19 admin for master data, D20 and D22 fresh user and admin screens). | The decisions win for the build. |
| P-X18 | The proposal excludes business requirements, functional documentation and test plans (and P-M38 says no new documentation), while this BRD and the process map are being written. | Not resolved here: for the owner to decide (Q-P-X18-1). Default for Q-P-X18-1: No change to the build. The owner decides the commercial treatment. |
| P-X19 | The proposal excludes "any other integration". D16, D17 and D19 put Microsoft Graph (mail read and send) and Microsoft Entra ID sign-in in the build. | The decisions win for those two; all other integrations stay excluded. |
| P-X20 | The proposal excludes outbound email sending, and scope row S5-X04 excludes automated bank dispatch, yet scope row S4-A03 already has the system send RFQ emails. D17 puts RFQ emails and the LC pack email in scope for the 9 June build. D17 applies to the 9 June option only; the 26 Oct limited option keeps sending mail out (D04). | D17 wins for the build. |
| P-X23 | The proposal excludes image-based (scanned) data extraction, and scope row S2-M02 assumes readable PDFs. D17 puts scanned extraction with Azure AI Document Intelligence in scope for the 9 June build. | D17 wins for the build. |
<!-- CONFLICTS:END -->

## 10. Timeline and dependencies

- The proposal sets an 8-week build (P-M40). Development starts when Emami provides the prerequisites
  (P-M30): mailbox access, sample documents, supplier master data, LC templates and the AI licence.
- Dependencies on Emami today: the shared trade mailbox in Microsoft 365 with Graph access (D16, D17);
  an Azure OpenAI deployment (D19); Bank Master with RFQ templates and the 10 to 12 document templates
  per bank (P-M15); Supplier Master with standard clauses (P-M16, D13). The build does not wait for
  answers to the open questions: it follows the defaults in section 8, and an answer that differs from a
  default changes the BRD row and the build.
