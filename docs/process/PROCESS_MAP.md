# Trade to LC: process map

**Owner:** Emami Trade team, with Treasury | **Last updated:** 18 Dec 2026 (Steps 4 and 5 changed after the meeting with Emami and the owner's answers, decisions D30 to D36 and D40 to D43) | **Review:** at every scope change
**Status:** working document for the build. It is drawn from Emami's own documents (listed in section 11).
It has not yet been played back to Emami. Every rule in it names its source. Where no source says how
something works, the point is listed as an open question in section 9 and is not guessed.

---

## 1. Purpose

Emami Agrotech imports edible oil (for example crude degummed soybean oil) in bulk by sea. Each
purchase is paid by a Letter of Credit (LC) opened by an Indian bank. Between the deal and the LC,
four outside parties send documents by email: the broker, the seller, the ship owner (through the
seller) and the banks. Today the Trade and Treasury teams read each document by hand, copy the data
into Excel sheets and Word templates, and chase each other by email.

This map shows how the work really runs, step by step: who sends what, what Emami checks, what goes
wrong, and what each party does next. The build (sections 6 and 8) must follow this flow. It must not
invent a flow of its own.

## 2. Scope

| Part | In the 9 June build? |
|---|---|
| Step 1 Trade Confirmation receipt | Yes |
| Step 2 Sales Contract finalization (with comparison to the Trade Confirmation) | Yes |
| Step 3 Vessel nomination, compliance checklist and discharge tracking | Yes |
| Step 4 Financing quotation (finance's LC plan read from Excel, funding quote in three parts, go-ahead per LC line) | Yes |
| Step 5 LC application preparation (one LC pack per bank tranche) | Yes |
| Step 6 MIS reporting and Excel export | Yes |
| Step 0 Deal making and deal capture (phone, chat, deal Excel, SAP contract) | No. SAP is not integrated. |
| After the LC application: LC issue, MT740 and MT799, amendments, shipping documents, Shipping Guarantee, discrepancies, payment and interest, Bill of Entry, debit notes | No. Mapped in section 7 so the build leaves room for it, and so the team can see where the build stops. |

The 9 June scope says the build ends at LC preparation and MIS. Emami's own process note ("Import
Contract and LC Process Flow") lists twelve documents it prepares across the whole import cycle. Only
the first one, LC opening, is in this build.

## 3. Parties

| Party | Who they are | What they send or do |
|---|---|---|
| Broker | Trading intermediary between seller and Emami (sample: a Singapore broker) | Sends the Trade Confirmation. Forwards the seller's contract and vessel nomination. Chases Emami for the LC. |
| Seller (supplier, beneficiary) | The exporter (sample: ADM International SARL, Switzerland) | Issues the Sales Contract. Nominates the vessel. Names the bank that must advise and confirm the LC. Ships the oil and presents the shipping documents. |
| Ship owner or operator | Owns or runs the tanker | Provides the Q88 questionnaire (through the seller). Sends ETA, NOR and discharge updates through agents. |
| Emami Trade team (Operations) | Buys the oil and runs the trade file | Receives every email in the trade mailbox. Checks the documents. Prepares the LC pack. |
| Emami Treasury | Funds the purchase | Plans which bank opens which LC, in its own Excel. Gets the quotes from the banks. Gives the go-ahead for each LC. |
| Emami Finance team | Receives the contract for LC preparation (scope Step 2, line 8) | Takes part in LC preparation and approval. The exact split with the Trade team is an open question (section 9). |
| Approval authority | Signs off the LC pack before it goes to the bank (scope Step 5, line 17) | Approves or returns the LC draft. Who this is, is an open question (section 9). |
| Issuing bank | Indian bank that opens the LC (sample: a public sector bank, Kolkata branch) | Receives the LC application pack. Issues the LC. |
| Advising and confirming bank | Bank in the seller's country, nominated by the seller (sample: a Zurich bank) | Advises and confirms the LC to the seller. Negotiates the documents. |
| Reimbursing bank | Bank that pays the negotiating bank and funds Emami for the usance period (sample: an Indian bank's London branch) | Gives the confirmation and interim funding quote. Pays on the reimbursement claim. |
| Surveyor | Independent inspector at the load port (sample: Control Union) | Issues the weight and quality certificates. |

## 4. RACI

R = does the work. A = owns the outcome. C = asked before. I = told after.

| Step | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| 1 Trade Confirmation | Trade team | Trade team | Broker (on a mismatch) | Internal stakeholders (scope Step 1, line 7) |
| 2 Sales Contract | Trade team | Trade team | Seller, through the broker (on a mismatch) | Finance team (scope Step 2, line 8) |
| 3 Vessel nomination and compliance | Trade team | Trade team | Seller (on a failed check or a substitute vessel) | Treasury (Step 4 does not wait for it) |
| 4 Financing quotation | Treasury | Treasury | Banks (quotes) | Trade team (scope Step 4, line 7) |
| 5 LC application | Trade team (with Finance) | Approval authority | Treasury (funding codes and costs) | Issuing bank (gets the signed papers by hand) |
| 6 MIS reporting | Analyst | Management | Trade, Treasury | Management |

## 5. Process flow

```mermaid
flowchart TD
    D[Deal agreed by phone or chat. Out of scope] --> TC
    TC[1. Broker emails Trade Confirmation<br/>terms in email body + PDF] --> TCchk{Matches the deal?}
    TCchk -- yes --> TCok[Trade confirmed]
    TCchk -- no --> TCfix[Ask broker for a corrected TC]
    TCfix --> TC
    TCok --> SC[2. Seller contract arrives through broker<br/>scanned PDF, signed, to countersign]
    SC --> SCchk{Contract terms match the TC?}
    SCchk -- yes --> SCok[Contract approved]
    SCchk -- variance --> SCdec{Variance acceptable?}
    SCdec -- accept with reason --> SCok
    SCdec -- no --> SCfix[Ask seller for a revised contract]
    SCfix --> SC
    VN[3. Seller nominates vessel through broker<br/>email + Q88. Can arrive BEFORE the signed contract] --> VNchk{Vessel passes the checklist?}
    SCok --> VNchk
    VNchk -- yes --> VNok[Vessel accepted]
    VNchk -- no --> VNsub[Ask for a substitute vessel]
    VNsub --> VN
    PLAN[4. Finance emails its LC plan as Excel<br/>one line per LC, can come at ANY time] --> LINE[System reads each version<br/>and links the lines to trades]
    LINE --> RFQ[System asks finance for the quote]
    RFQ --> Q[Finance emails the quote<br/>confirmation, interim, RA funding]
    Q --> FINok[Finance gives the go-ahead for the line]
    SCok --> LC
    VNok --> LC
    FINok --> LC[5. One LC pack per LC line<br/>application, SWIFT draft, declarations, letters]
    LC --> LCok{Approval authority}
    LCok -- approve --> BANK[Printed, signed and given to the bank by hand<br/>the recorded date locks the line]
    LCok -- return --> LC
    BANK --> AFTER[After the LC application. Out of scope:<br/>LC issue, amendments, shipping documents,<br/>discrepancies, payment, Bill of Entry]
    VNok --> TL[Follow-up emails: ETA, ETD, NOR,<br/>discharge quantity, port changes]
    TL --> TLlink[Linked to the vessel record by vessel name]
    TCok & SCok & VNok & FINok & LC --> MIS[6. MIS and Excel export]
```

**Order is not fixed.** In the sample trade, the broker emailed the Trade Confirmation on 14 Aug at
17:28, the vessel nomination on 14 Aug at 19:10, and the signed contract only on 18 Aug. The vessel
was already loading when nominated, and the broker chased Emami the next morning for the LC. So a
nomination can arrive before the contract, and the LC is urgent from the moment the vessel is named.

## 6. Detailed steps (in the 9 June build)

### Step 1: Trade Confirmation receipt

- **Who:** the broker sends it. The Trade team checks it.
- **Trigger:** a deal is agreed. The TC comes the same day (sample: deal and TC both 14 Aug 2025).
- **Document:** an email to five Emami addresses. The key terms are typed in the email body (seller,
  buyer, product, origin, price, basis, quantity, port, period, payment, broker). The same terms are in
  an attached PDF. The subject carries the broker's TC number (sample: `SI25-ADM-EAL-AUG-208`), the
  seller, the product and the shipment month.
- **What Emami checks today:** the TC against the deal Excel kept by the Trade team (scope Step 1, line 4).
  On a mismatch, the user updates the Excel (line 5).
- **Output:** trade marked Confirmed; contract drafting starts (lines 8 and 9).
- **What the build does:** reads the mailbox, takes the terms from the body or the PDF, shows them for
  review, and on confirmation moves the trade to the Contract stage (scope Step 1, automation lines 1 to 7).
- **Exceptions seen or likely:**
  - Terms are in the body and in the PDF, and may differ from each other.
  - Short forms: "CDSBO" for crude degummed soybean oil, "Argie origin", "AUG '25", "CNF".
  - The broker sends the same TC again (reminder or forward). Earlier vendor testing found five
    identical TC rows created from one TC.
  - The broker sends a revised TC. How a revision is told apart from a duplicate is an open question.

### Step 2: Sales Contract finalization

- **Who:** the seller prepares it. The broker forwards it. The Trade team reads it and sends it to Finance.
- **Trigger:** the deal is confirmed. In the sample, the contract is dated the same day as the TC but
  reached Emami four days later, signed, with a request to countersign and return it.
- **Document:** a 12-page scanned PDF with no text layer. It needs OCR. Its email subject starts with
  the seller's contract number (sample: `520/20431600`) and then repeats the TC subject. This is the
  link between the two documents.
- **What the contract holds (sample, clause by clause):** commodity; origin ("any origin except
  Paraguay"); quantity 5,000 MT; tolerance 2% more or less at seller's option; price USD 1,174 per MT;
  parity CNF one safe port Kandla; shipment period 1 to 31 Aug 2025; extension of the shipment period
  for load-port delays, with the LC extended the same way; quality FOSFA 51; weight and quality final at
  load port by independent surveyor; insurance by the buyer; payment by irrevocable, confirmed LC at
  sight, advised and confirmed by a bank the seller nominates; LC deadline; LC expiry at least 60 days
  after the last shipment day, in the advising bank's country; LC amount to include the 2% tolerance;
  part shipment and third-party documents allowed; charges split; seller's remedies if the LC is late;
  shipping documents the seller must give; discharge rate and demurrage; arbitration.
- **What Emami checks today:** reads all terms, notes key fields by hand, stores the PDF in a folder,
  forwards it to Finance (scope Step 2, lines 3 to 8).
- **Output:** the contract data that LC preparation uses (line 9).
- **What the build does:** reads the mailbox or takes a manual upload, stores the file securely,
  extracts the terms, shows them for review, compares them with the TC, and on confirmation marks the
  contract as the source for later steps (scope Step 2, automation lines 1 to 5; proposal Step 2).
- **Exceptions seen or likely:**
  - **Real variances between the sample TC and contract:** TC origin "Argie origin" against contract
    "any origin except Paraguay"; TC period "AUG '25" against "01 Aug 2025 - 31 Aug 2025"; TC basis "CNF"
    against parity "CNF 1 safe port, 1 safe berth Kandla". Some are the same meaning in other words;
    the origin one is a real difference in what the seller may ship. The comparison must show these to
    the user, who decides.
  - No TC exists for a contract (decision D12/D13: the contract can be uploaded by hand).
  - A revised contract replaces an earlier one.
  - The contract arrives after the vessel nomination.
  - Countersigning and returning the contract stays manual (not in scope).

### Step 3: Vessel nomination, compliance checklist and discharge tracking

- **Who:** the seller fixes the vessel and nominates it through the broker. The Trade team checks it.
- **Trigger:** the seller has fixed a ship. In the sample, the nomination came while the vessel was
  already loading.
- **Document:** an email naming the vessel ("MT DALMACIJA obn or sub", meaning the named vessel or a
  substitute), the contract reference ("Ref Ctr 20431600"), quantity, load ports, destination,
  demurrage rate, surveyor, and a request for "documentary instructions and LC draft". The Q88
  (INTERTANKO standard tanker questionnaire, version 6, as a Word file) is attached. The Q88 holds,
  among much else: IMO number and name (section 1.2), build date and yard (1.4), flag (1.5), P&I club
  (1.14) with its pollution cover expiry date (1.15), hull and machinery insurer (1.16), class society,
  deadweight, tank capacity and last cargoes.
- **What Emami checks today:** vessel details, capacity and insurance, by hand (scope Step 3, lines 4 to 6).
  Then the vessel is accepted (line 7).
- **Output:** vessel accepted. Then, over the voyage, follow-up emails with ETA and ETD, port changes,
  discharge details and discharge quantities, which the user links to the vessel by hand (lines 8 and 9).
- **What the build does:** reads the nomination and the Q88, shows the trade, the vessel and a
  compliance checklist, flags mismatched and expired items, lets the user approve, then links every
  follow-up email to the vessel by vessel name and shows one timeline (scope Step 3, automation lines 1 to 7).
- **Exceptions seen or likely:**
  - Nomination arrives before the contract is in the system.
  - "obn or sub": the seller may later substitute another vessel. The substitute is a new nomination.
  - The vessel is already loading, so the LC is already urgent.
  - Insurance expires during the voyage (the sample P&I cover runs to 20 Feb 2026).
  - Follow-up emails write the vessel name differently ("MT DALMACIJA", "Dalmacija", "VSL").
  - Two live trades on the same vessel (co-loading): the vessel name alone cannot pick the trade.
  - Rules not stated in the 9 June scope but stated in Emami's own process deck (v10): vessels over 30
    years rejected, 20 to 30 years flagged for extra charges and special approval, demurrage risk ratio
    1.25. Whether these are in the build is an open question.

### Step 4: Financing quotation (LC plan, funding quote, go-ahead)

Changed by the meeting with Emami on 18 December 2026 (decisions D31 to D35) and by the owner's answers of the
same day (D40 to D43). The scope of 9 June had Treasury enter a bank split in the system.

- **Who:** finance (the Treasury and Finance roles), with the banks.
- **Trigger:** none. Finance works on its plan at any time; Step 4 does not wait for Steps 1 to 3 (D33).
- **Documents:** finance's LC plan (Excel); the quote email of finance; the bank's confirmation cost
  statement. The sample quote email is titled "Confirmation & Interim funding Quote", and the sample LC uses
  a London reimbursing bank with 180 days usance.
- **What Emami does today:** finance keeps the plan in its own Excel: LC date, LC bank, supplier, vessel,
  quantity, value and payment type. It keeps the limits of the banks itself, and they are not part of this
  system (D40). Finance gets the quotes from the banks and emails the Trade team the final one.
- **What the build does:**
  1. Reads every new version of the plan by itself, as one list that is not tied to one trade. It applies
     what changed and asks a person when a person set the value before, when a value was not read clearly, or
     when a line is missing in the new version.
  2. Offers free lines on the trades of their supplier. The lines of a trade must total the contract quantity
     within its tolerance.
  3. Writes the quote request to a bank for one or more lines. Finance sees the email and sends it; nothing
     goes to a bank by itself (D35). The replies are shown side by side.
  4. Reads the final quote email of finance: confirmation, interim funding and RA funding, each possibly from
     a different bank. One email can be for several LCs (D43). The email of a user with the go-ahead right is
     the go-ahead itself, when every value is clear and fits the line (D41).
  5. Lets finance check a quote and give the go-ahead on the screen, or take it back.
  6. Moves an approved quote to another trade until the application is given to the bank. The user sees what is
     different there and confirms it (D42).
- **A line can change until the application is given to the bank (D32):** supplier, trade, bank, quantity, rate,
  currency, date and payment. A change removes what no longer fits: the go-ahead, the typed declarations or the LC
  documents. When it breaks a completed Step 4, the step opens again. Every change is in the history.
- **Exceptions seen or likely:**
  - The columns of the Excel change: the version waits until finance says which column is which.
  - A quote ends before the LC date: the go-ahead is refused until there is a new last day.
  - A quote email does not name its line and fits none or several: it waits in the mailbox for a user.
  - A value in the email does not fit the line: it is shown, and finance checks it before the go-ahead.
- **To show Emami in the workshop (D35):** finance said in the meeting that it asks the banks itself. An
  administrator can switch the request to the banks off; then the system asks finance by email for the quote.

### Step 5: LC application preparation

- **Who:** the Trade team (with Finance) prepares; the approval authority signs off.
- **Trigger:** none for the draft. The final documents need the approved contract, the approved vessel, the right
  total of the LC lines and the go-ahead of finance for the line.
- **Documents (sample pack for one bank, from the real files):** the bank's own LC application form;
  the SWIFT LC draft (Annexure I); the FEMA declaration; the OGL declaration; the declaration for marine
  insurance; the marine insurance open cover policy copy; a self-certified copy of the sales contract;
  the LC undertaking; the covering letter; stamp paper. The covering letter lists the enclosures. The
  scope says 10 to 12 documents per bank, varying by bank.
- **How the SWIFT draft is filled (sample):** form of credit 40A irrevocable; expiry and place 31D;
  applicant 50 (Emami); beneficiary 59 (from the contract); amount 32B as quantity x price for the
  tranche, with the amount also in words; tolerance 39A "plus or minus 2 percent" (from the contract);
  available with 41A (the seller's nominated bank, by negotiation); draft at 42C (180 days, from the
  financing terms); drawee 42A (issuing bank); partial shipment 43P and transshipment 43T; load port
  44E and discharge port 44F (from the contract); latest shipment date 44C; goods 45A; documents
  required 46A; additional conditions 47A; charges 71B; presentation period 48; confirmation 49;
  reimbursing bank 53D (from financing); instructions 78; advise through 57D; sender to receiver 72.
- **What Emami does today:** 17 manual steps (scope Step 5, lines 1 to 17), from reading the contract to
  forwarding the draft for approval.
- **What the build does:** keeps one draft for each LC line, pulls contract,
  vessel, funding code, confirmation cost, supplier clauses and the bank's templates, fills the full
  document set, lets the user review and edit exceptional fields, and sends it into the approval
  workflow (scope Step 5, automation lines 1 to 9). A person checks the Word documents,
  prints them, gets them signed and gives them to the bank; the recorded date locks the line (D36). An email
  with the pack is an optional copy (D17).
- **Exceptions seen or likely:**
  - **The sample LC draft differs from the contract on two points:** partial shipment "NOT ALLOWED"
    where the contract says part shipment should be allowed, and expiry 30 Sep 2025 where the contract
    asks for at least 60 days after 31 Aug 2025. Differences like these lead to seller objections and
    LC amendments. Whether the build should check the draft against the contract's LC clauses is an
    open question.
  - The approval authority returns the draft for changes.
  - The bank's form or template changes.
  - Amount in words must match the amount in figures.

### Step 6: MIS reporting and Excel export

- **Who:** an analyst prepares; management reviews.
- **Today:** each team keeps its own Excel; an analyst merges them by hand; supplier-wise and bank-wise
  comparisons are manual; no standard LC lifecycle view (scope Step 6, lines 1 to 5). The real tracker
  ("LC details file") has 85 columns across twelve groups: Trade Conf, Contracts, Nomination / Vessel
  information, Letter of Credit, Finance Quote, LC amendment, Bill of Lading, Commercial Invoice, Docs
  Lodgement, Shipping Guarantee, Bill of Entry, Interest Advice.
- **What the build does:** a dashboard with filters, one consolidated view across Steps 1 to 5,
  supplier-wise and bank-wise statistics and comparisons, one-click Excel export, on-demand and
  scheduled reports (scope Step 6, automation lines 1 to 7).
- **Gap:** MIS lists LC Number and LC Status, but the LC number is given by the bank after this
  build's last step. How the LC number gets into the system is an open question.

## 7. After the LC application (not in the build)

Section filled from the import documents in "Import docs" (see 7.1). These steps stay manual. They are
shown so the team can see where the build stops, and so the data model leaves room for them later.

### 7.1 The sequence, from the sample trade

The sample trade below is one real LC (5,000 MT, one seller, one vessel). Three events come from other
trades in the same folder; they are marked.

| # | Event | Who | Document | What Emami checks or decides | Exception it shows |
|---|---|---|---|---|---|
| A1 | Confirmation and funding quotes taken | Emami Finance asks the seller's nominated bank for a confirmation quote, and a reimbursing bank (London) for a funding quote, per deal | Quote email; bank offer letter | Confirmation rate (per year, with a minimum), funding spread over SOFR, handling charge per claim. Emami negotiated the handling charge down. | Bank conditions: the LC must route reimbursement through MT740 and MT799; the issuing bank must give certifications. |
| A2 | LC issued | Issuing bank | SWIFT LC; MT740 to the reimbursing bank | LC matches the application | The first LC was opened for 1,000 MT only. |
| A3 | Seller declares shipment; broker chases the LC | Seller, broker | Shipment declaration email | Bill of Lading date against the LC | The Bill of Lading was dated before the LC was issued. The vessel had finished loading. |
| A4 | LC enhancement and amendment | Emami requests; issuing bank amends | Amendment request letters; amendment SWIFTs | Amount and quantity; certification clauses | Amendment 1 raised the LC to the full 5,000 MT. Amendment 2 removed an invoice certification the seller refused to give. |
| A5 | Copy shipping documents chased and received | Seller, through broker | Invoice, split Bills of Lading, certificate of origin, surveyor certificates, freight and other certificates | A checklist of about nine documents, chased over two weeks | The invoice came last. One certificate stayed pending. |
| A6 | Shipping Guarantee when documents are late (other trade) | Emami applies; LC bank issues | Shipping Guarantee application, indemnity, corporate LOI | LC expiry date, demurrage exposure | Emami warned the broker that the LC would expire and that it would not pay demurrage. |
| A7 | Seller presents documents; confirming bank negotiates | Confirming bank | MT754 and MT799 | Claim breakdown: principal, confirmation charge, interim interest, deferred interest | The confirmation charge came in two slabs because of the enhancement. |
| A8 | Discrepancy (other trade) | Negotiating bank raises; Emami accepts; issuing bank tells the negotiating bank | MT750; acceptance on stamp paper; MT799 | Whether to accept the discrepancy | The credit was overdrawn by a small amount and quantity. A discrepancy fee was charged. |
| A9 | Lodgement | Issuing bank to Emami | Lodgement memo | Bill amount, due date, tenor | Documents are released against acceptance; Bill of Entry evidence must follow. |
| A10 | Acceptance and trust receipt | Emami to issuing bank | Acceptance, trust receipt, request to send MT740 and MT799 | Maturity date and amount | Emami accepted "irrespective of any discrepancy". |
| A11 | Charges paid and funding advised | Emami pays the confirming bank's charges; the reimbursing bank funds and advises interest and due date | Remittance request; MT799 or MT202 advice; Emami's interest calculation sheet | Interest and charges against the quote | Emami keeps its own interest reconciliation in Excel. |
| A12 | Bill of Entry | Customs broker files | Warehouse Bill of Entry, then ex-bond Bills of Entry in tranches | Quantity, invoice value, duty | Duty is paid per ex-bond tranche. |
| A13 | Maturity payment (other LC) | Emami to issuing bank | Payment request using forward contracts | Forward contracts booked against the LC | FX cover is tracked in a separate Forex Statement. |
| A14 | Outturn shortage and debit note (other trade) | Terminal and surveyor; Emami to seller | Shore outturn statement; debit note | Bill of Lading quantity against outturn quantity | A shortage of about 12.6 MT was billed to the seller. |
| A15 | Buyer's credit (other trade) | Emami to a bank | Standby LC application | Not shown | Where it fits in the sequence is not shown. |

### 7.2 What this means for the build

- **The first LC may not be the final LC.** The sample LC was opened for one tranche and then enhanced
  to the full quantity. The build's LC record must allow later amendment data, even though amendments
  are not built now.
- **Timing pressure is real.** The vessel was loading before the LC opened, and the Bill of Lading was
  dated before the LC. The process map shows the build should make the LC deadline visible; whether to
  compute it is open question Q16.
- **The seller's nominated bank and the reimbursing bank are part of the financing quote.** The scope's
  "funding code, confirmation cost, tenor, margin, reference rate" match what the real quotes carry
  (confirmation rate, SOFR plus spread, tenor). Handling charges and minimum charges also appear in the
  real quotes but are not scope fields.
- **Emami's two trackers (LC details file, vessel tracker) already hold the lifecycle columns.** The
  vessel tracker has "LC Opening Deadline", "Actual LC opening Date" and "LC opening terms (as per
  contract)". These confirm the deadline matters to the team.


## 8. Rules found in Emami's documents

Each rule here has a source. These feed the BRD. A rule the build needs but which has no source is in
section 9 instead.

| # | Rule | Source |
|---|---|---|
| R1 | The trade mailbox is the single entry point for TC, contract, nomination, follow-up and bank quote emails. | Scope Steps 1, 2, 3, 4 automation line 1; proposal assumption "single recipient mailbox" |
| R2 | A contract can be uploaded by hand when it does not come by email or there is no TC. | Decisions D12, D13 |
| R3 | The user confirms every extracted record before it is used downstream. | Scope Step 1 line 4, Step 2 line 5, Step 3 line 5; v10 "Human-in-Command" |
| R4 | TC and contract are compared on quantity, price, shipment period, payment terms, quality and origin; differences are flagged for manual review with their nature and size. | v10 "Reconciliation parameters"; proposal Step 2 "matched with trade confirmation" |
| R5 | Vessel name is the unique key that links follow-up emails to the vessel record. | Scope Step 3 field 1 and automation line 6 |
| R6 | Compliance checklist flags mismatched and expired items; the user approves the vessel. | Scope Step 3 automation lines 4 and 5 |
| R7 | Each line of finance's LC plan is one LC. Finance works on it at any time, also before Steps 1 to 3 are done. | Decisions D31, D33 (they replace scope Step 4 assumption 4 and automation line 1) |
| R8 | The LC lines of a contract together are within the contract quantity plus or minus its tolerance. | Scope Step 4 field "Allocated Quantity" and automation line 2 |
| R9 | Finance gives the go-ahead for each LC line before its final LC documents are made. | Decision D34; scope Step 4 automation line 6; Step 5 assumption; proposal assumption |
| R10 | One LC draft for each LC line. | Decision D31; scope Step 5 automation line 3 |
| R11 | LC amount per tranche is calculated (quantity x price); currency USD; tolerance carried from the contract. | Scope Step 5 fields; sample SWIFT draft 32B and 39A |
| R12 | Funding code and confirmation cost come from the quote that has the go-ahead of finance; supplier clauses come from the Supplier Master; SWIFT code from the Bank Master. | Scope Step 5 field sources |
| R13 | FEMA declaration, OGL status and insurance value are required on every LC. | Scope Step 5 fields, marked Required |
| R14 | The user edits only exceptional fields and submits the LC for approval. | Scope Step 5 automation lines 7 to 9 |
| R15 | Confirmation cost currency is the same as the LC currency; no multi-currency LC. | Proposal assumption and exclusion |
| R16 | MIS uses the system's own data only; Excel export only, no PDF reports; up to 10 to 12 reports. | Scope Step 6 assumptions; proposal assumption |
| R17 | Every action is in the audit trail. | Scope Step 4 automation line 8; proposal "Full audit trail" |

## 9. Open questions found while mapping

These are not guessed in the build. Each one becomes an open question row in the BRD.

| # | Question | Why it matters |
|---|---|---|
| Q1 | When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one? | The build must not create two trades, and must not lose a revision. |
| Q2 | When the TC body and the TC PDF disagree, which one wins? | Both carry the terms. |
| Q3 | What links a contract to its TC when the contract number is not in the TC? Is the email thread (subject) enough? | The sample links them only by the repeated subject line. |
| Q4 | Which TC and contract differences block approval, and which only need a reason? Is there a tolerance for price or quantity differences? | Today the code guesses this. |
| Q5 | When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given? | Same. |
| Q6 | A nomination may arrive before the contract. Should it wait and link when the contract arrives? | The sample shows this order. |
| Q7 | Which compliance checks are in the build? The 9 June scope names IMO, capacity, insurance, class. The v10 deck adds age (over 30 rejected, 20 to 30 flagged) and a demurrage ratio of 1.25. Earlier vendor testing added last-cargo compatibility. | Limits must come from Emami. |
| Q8 | Which class societies are approved? Against which date is insurance "expired" judged (today, ETA, end of discharge)? | Needed for the checklist. |
| Q9 | Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance? | Rule R8. |
| Q10 | Who is the approval authority for the LC pack, and is it one level or more? | Step 5 workflow. |
| Q11 | Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)? | The sample draft differs on two points. |
| Q12 | How does the LC number reach the system after the bank issues the LC (typed by the user, or read from a bank email)? | MIS needs LC Number and LC Status. |
| Q13 | Which statuses does "LC Status" have after submission (submitted, approved, sent, issued, amended)? | MIS and the LC register. |
| Q14 | Who does what between the Trade team and the Finance team in Step 5? | Roles and access. |
| Q15 | Which "on-time vs delayed" measure does supplier statistics use (shipment date against shipment period, or discharge against ETA)? | Scope Step 6 automation line 3. |
| Q16 | Should the build show an LC opening deadline per trade (the contract ties it to the seller's shipment advice and the vessel's ETA at the load port; Emami's vessel tracker has an "LC Opening Deadline" column)? | The broker chases the LC from the day of nomination. |
| Q17 | Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not? | Quote comparison. |

## 10. Metrics

Emami has not set targets. The build records these numbers so targets can be set later.

| Metric | How it is measured |
|---|---|
| Time from TC email to trade confirmed | Email received time to confirmation time in the audit trail |
| Time from vessel approval to LC pack approved | Audit trail timestamps |
| Share of extracted fields the user had to edit | Edited fields / extracted fields, per document type and supplier |
| TC and contract variances found per trade | Comparison lines with an outcome other than match |
| Emails not linked to any record | Mailbox items left unlinked after processing |

## 11. Source documents

All in Emami's folders. Client files stay out of git.

| Document | What it showed |
|---|---|
| 9 June scope of work (6 steps) | Scope lines, fields, automation lines, exclusions, assumptions |
| 9 June proposal | Assumptions, exclusions, data flow |
| Decisions register D12, D13, D17, D19 to D22 | Sources of data, outbound email and OCR in scope, build basis |
| "Trade-to-LC Process Flow with Automation Expectations v.10" (Emami) | Reconciliation parameters, vessel age and demurrage rules, human-in-command principle |
| "Import Contract and LC Process Flow" (Emami) | Documents received, twelve documents prepared, comparison as a parallel activity |
| Sample TC email and PDF (broker, 14 Aug 2025) | TC fields and email shape |
| Sample sales contract (seller, 12 pages, scanned) | Contract clauses |
| Sample vessel nomination email and Q88 | Nomination fields, Q88 sections, urgency |
| Sample LC pack (SWIFT draft, covering letter, undertaking, declarations, application form) | LC fields and document set |
| Import documents after the LC (quotes, LC and amendments, shipping documents, lodgement, acceptance, interest, Bill of Entry, Shipping Guarantee, discrepancy, debit note) | Section 7 |
| Vessel tracker and Forex Statement (Excel) | Columns Emami tracks per shipment and per LC |
| "LC details file" (Excel, 85 columns) | The lifecycle Emami tracks today |
| Earlier vendor test report (23 Apr 2026) | Failures seen before: duplicates, unlinked records, wrong vessel data |
