# BRD lines (generated from docs/brd/rows; do not edit by hand)

## Step 1: Trade Confirmation Receipt

### S1-O01 | Business objective | Objective | in build: Yes P0
> Formally confirm trade terms agreed between Buyer, Seller, and Broker. Converts informal deal into formal trade commitment ensuring all parties agree on price and quantity.

- **Requirement:** The system shall turn each Trade Confirmation (TC) that reaches the trade mailbox into one trade record whose terms, including price and quantity, a Trade team user has checked and confirmed. Only then does the trade go on to the contract stage.
- **Business rules:**
  - The trade mailbox is the single entry point for TC emails. (PM R1)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - On confirmation the trade moves to the Contract stage. (S1-A05)
  - The Trade team is responsible and accountable for Step 1; the broker is consulted on a mismatch. (PM section 4)
- **Exceptions:**
  - The deal itself is agreed by phone or chat and kept in the deal Excel. - Deal capture (Step 0) is not in the build; the build starts at the TC email (PM section 2).
- **Acceptance criteria:**
  - Given a TC email from the broker in the trade mailbox, when a Trade team user reviews and confirms the extracted terms, then the system holds one trade record with those terms and the trade is in the Contract stage.
  - Given a TC whose terms the user has not yet confirmed, when a later step lists trades to work on, then that trade is not offered to the later step.
- **Exclusions:**
  - Deal capture by phone, chat, deal Excel or SAP contract (PM section 2)
  - Broker-side validation (S1-X01)
  - External messaging automation (S1-X02)
- **Assumptions:**
  - Trade confirmation format remains readable (S1-M01)
  - Required fields exist in document (S1-M02)

### S1-W01 | Current workflow | Manual step replaced | in build: Yes P0
> Broker sends Trade Confirmation via email

- **Requirement:** The system shall pick up every Trade Confirmation email that arrives in the shared trade mailbox, from the broker or from the supplier, so that no user has to watch the mailbox for it.
- **Business rules:**
  - The TC comes from the broker or the supplier to the shared trade mailbox. (D12)
  - The trade mailbox is the single entry point for TC emails. (PM R1)
  - A single recipient mailbox is a prerequisite for reading incoming mails. (P-M13)
  - The mailbox is read through Microsoft Graph. (D16)
- **Exceptions:**
  - The broker sends the same TC again as a reminder or forward. - Open question Q1
  - The broker sends a revised TC. - Open question Q1
  - The TC is sent only to personal addresses and not to the shared trade mailbox. - The build reads only the configured shared mailbox (P-M13, PM R1); such a TC is not picked up.
- **Acceptance criteria:**
  - Given the broker sends a TC email to the shared trade mailbox, when the system next reads the mailbox, then the email is listed as a Trade Confirmation for review.
  - Given the supplier, not the broker, sends a TC to the shared trade mailbox, when the system reads it, then it is handled in the same way as a TC from the broker.
  - Given the broker sends a TC with a TC number already in the system, when the system reads it, then the system does not create a second trade on its own while Q1 is open.
- **Exclusions:**
  - External messaging automation (S1-X02)
- **Assumptions:**
  - A single recipient mailbox is a prerequisite (P-M13)
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
- **Open questions:**
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?
- **Conflicts:** The scope line says the broker sends the TC; D12 (Final) says the broker or the supplier sends it. The build accepts both (D12 wins).

### S1-W02 | Current workflow | Manual step replaced | in build: Yes P0
> Trade team downloads the confirmation document

- **Requirement:** The system shall take the TC PDF attachment from the email itself and keep it with the trade record, so that the Trade team no longer downloads it by hand.
- **Business rules:**
  - The system downloads the PDF attachment of the TC email. (S1-A02)
  - Files are kept in Blob Storage in Emami's own Azure subscription. (D19)
- **Exceptions:**
  - The TC email has no PDF attachment and the terms are only in the email body. - The system extracts the terms from the email body (S1-A02).
  - The same TC PDF arrives again on a reminder email. - Open question Q1
- **Acceptance criteria:**
  - Given a TC email with a PDF attachment, when the system processes it, then the PDF is stored and a user can open it from the trade record without going to the mailbox.
  - Given a TC email with no attachment, when the system processes it, then the terms are taken from the email body and no download step is needed.
- **Assumptions:**
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
- **Open questions:**
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?

### S1-W03 | Current workflow | Manual step replaced | in build: Yes P0
> User opens the trade confirmation manually

- **Requirement:** The system shall read the TC itself and show the extracted terms on a review screen, so that the user does not have to open and read the document. The stored TC stays available to open when the user wants to check it.
- **Business rules:**
  - The system extracts the trade details from the email body or the PDF attachment. (S1-A02)
  - OCR extracts the trade fields from scanned documents. (S1-A03)
  - The user gets a view of the extracted details to confirm. (S1-A04)
- **Exceptions:**
  - The terms in the email body and in the PDF differ. - Open question Q2
  - The TC uses short forms such as 'CDSBO', 'Argie origin', "AUG '25" and 'CNF'. - Shown to the user for review and correction before confirmation (PM R3).
- **Acceptance criteria:**
  - Given a processed TC, when the user opens it in the system, then the extracted terms are on the review screen and the user does not need to open the PDF to read them.
  - Given the extracted value of a field looks wrong to the user, when the user opens the stored TC from the review screen, then the original document is shown.
- **Assumptions:**
  - Default for Q2: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check.
- **Open questions:**
  - Q2: When the TC body and the TC PDF disagree, which one wins?

### S1-W04 | Current workflow | Manual step replaced | in build: Yes P0
> User compares confirmation with previously captured deal Excel

- **Requirement:** The system shall show the extracted TC terms to a Trade team user, who checks them against the agreed deal before confirming. The deal Excel is not read by the system, because deal capture is out of scope.
- **Business rules:**
  - Step 0, deal making and deal capture (phone, chat, deal Excel, SAP contract), is not in the build. SAP is not integrated. (PM section 2)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - Today the TC is checked against the deal Excel kept by the Trade team. (PM section 6 Step 1)
- **Exceptions:**
  - The TC does not match the deal. - The user asks the broker for a corrected TC outside the system (PM section 5); messaging to the broker is not automated (S1-X02).
- **Acceptance criteria:**
  - Given a processed TC, when the user opens the review screen, then all extracted terms are shown together so the user can check them against the deal.
  - Given the user finds that the TC does not match the deal, when the user does not confirm it, then the trade stays unconfirmed and does not reach the Contract stage.
- **Exclusions:**
  - Deal capture and SAP integration (PM section 2, P-X19)
- **Assumptions:**
  - Default for Q-S1-W04-1: The user's review of the extracted TC on the review screen is the check. The deal Excel is not imported or shown, because it is not an input to the 9 June scope.
- **Open questions:**
  - Q-S1-W04-1: Today the user checks the TC against the deal Excel kept by the Trade team. The deal Excel is not an input to the build. Is the user's review of the extracted TC enough, or should the build import or show the deal data for this check?
- **Conflicts:** The scope's current workflow compares the TC with the deal Excel, but no automation line replaces that comparison, and the process map puts deal capture out of the build. The build follows the automation lines (user review only) until Q-S1-W04-1 is answered.

### S1-W05 | Current workflow | Manual step replaced | in build: Yes P0
> If mismatch found: User manually updates Excel

- **Requirement:** When an extracted TC value is wrong, the system shall let the user correct it on the review screen before confirming, and shall record the original value, the new value, the user and the time. The trade Excel is no longer updated by hand.
- **Business rules:**
  - Every action is in the audit trail. (PM R17)
  - The share of extracted fields the user had to edit is measured per document type and supplier. (PM section 10)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Exceptions:**
  - The value is wrong in the TC itself, not only in the extraction. - The user asks the broker for a corrected TC outside the system (PM section 5); the corrected TC is then handled under open question Q1.
  - The email body and the PDF give different values. - Open question Q2
- **Acceptance criteria:**
  - Given an extracted quantity that the user changes on the review screen, when the user saves, then the new value is shown and the audit trail holds the old value, the new value, the user and the time.
  - Given a TC with edited fields, when the edit share is reported, then the edited fields are counted against the extracted fields for that supplier.
- **Assumptions:**
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
  - Default for Q2: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check.
- **Open questions:**
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?
  - Q2: When the TC body and the TC PDF disagree, which one wins?

### S1-W06 | Current workflow | Manual step replaced | in build: Yes P0
> User saves updated trade Excel file

- **Requirement:** The system shall save the confirmed trade in its own database, so that no separate trade Excel file has to be saved. Users who need a spreadsheet use the Excel export.
- **Business rules:**
  - On confirmation the trade moves to the Contract stage in the system. (S1-A05)
  - Excel export of any view, full or filtered, with one click. (S6-A06)
  - MIS data is sourced from the application's own database. (P-M22)
- **Acceptance criteria:**
  - Given a confirmed trade, when any signed-in user opens the trade list, then the trade and its confirmed terms are shown without any Excel file.
  - Given the trade list, when the user exports it, then the export is an Excel file holding the confirmed trade.
- **Exclusions:**
  - PDF report generation in MIS (P-X10)

### S1-W07 | Current workflow | Manual step replaced | in build: Yes P0
> User forwards confirmation to internal stakeholders

- **Requirement:** The system shall make the confirmed trade visible to signed-in users, in place of forwarding the TC by email. Whether internal stakeholders also need a notification is an open question.
- **Business rules:**
  - Internal stakeholders are informed after Step 1. (PM section 4)
  - Sign-in is through Microsoft Entra ID. (D16)
  - Outbound email from the system goes to finance for quotes, and to a bank only when a user of finance sends it. (D17)
- **Exceptions:**
  - A stakeholder has no user account in the system. - Open question Q-S1-W07-1
- **Acceptance criteria:**
  - Given a trade confirmed by a Trade team user, when another signed-in user opens the trade list, then that user sees the confirmed trade and its terms.
  - Given a trade is confirmed, then the system sends no email about it to any internal or external address.
- **Exclusions:**
  - External messaging automation (S1-X02)
- **Assumptions:**
  - Default for Q-S1-W07-1: No notification is sent. Internal users see the confirmed trade in the system, according to their role.
- **Open questions:**
  - Q-S1-W07-1: Who are the internal stakeholders who receive the TC today, and is it enough that they can see the confirmed trade in the system, or do they need a notification?

### S1-W08 | Current workflow | Manual step replaced | in build: Yes P0
> Trade marked as Confirmed

- **Requirement:** When a Trade team user confirms the reviewed TC, the system shall mark the trade as Confirmed and record who confirmed it and when.
- **Business rules:**
  - The trade is marked as Confirmed. (S1-W08)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - Every action is in the audit trail. (PM R17)
  - The time from TC email to trade confirmed is measured from the email received time to the confirmation time in the audit trail. (PM section 10)
- **Exceptions:**
  - A second TC with the same TC number arrives after the trade is Confirmed. - Open question Q1
- **Acceptance criteria:**
  - Given a reviewed TC, when the user confirms it, then the trade shows as Confirmed and the audit trail holds the user and the time.
  - Given a TC that the user has not confirmed, when the trade list is shown, then the trade is not shown as Confirmed.
  - Given a confirmed trade, when the metric is reported, then the time from email received to confirmation can be read from the audit trail.
- **Assumptions:**
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
- **Open questions:**
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?

### S1-W09 | Current workflow | Manual step replaced | in build: Yes P0
> Contract drafting initiated

- **Requirement:** After confirmation, the system shall move the trade to the Contract stage, where it waits for the seller's contract by email or by manual upload. The system does not draft the contract.
- **Business rules:**
  - The trade moves to the Contract stage. (S1-A05)
  - The seller prepares the contract and the broker forwards it. (PM section 6 Step 2)
  - Contract drafting automation is excluded. (S2-X02)
  - A contract can be uploaded by hand when it does not come by email. (PM R2)
- **Exceptions:**
  - The contract arrives days after the TC (sample: four days later). - The trade stays in the Contract stage until its contract is confirmed (S1-A05, S2-A05).
- **Acceptance criteria:**
  - Given a confirmed trade, when the user opens the Contract stage, then the trade is listed there until a contract is confirmed for it.
  - Given a trade that is not confirmed, when the user opens the Contract stage, then the trade is not listed there.
- **Exclusions:**
  - Contract drafting automation (S2-X02)

### S1-D01 | Documents used | Document | in build: Yes P0
> Trade Confirmation Document (Broker-issued) in PDF format.

- **Requirement:** The system shall read the broker-issued Trade Confirmation, both the PDF attachment and the terms typed in the email body, as the source document of Step 1.
- **Business rules:**
  - The TC comes from the broker or the supplier to the shared trade mailbox. (D12)
  - The system extracts the trade details from the email body or the PDF attachment. (S1-A02)
  - Digital PDFs are read with pdfplumber; scanned files with Azure AI Document Intelligence. (D19)
- **Exceptions:**
  - The terms in the email body and in the PDF differ. - Open question Q2
  - The TC PDF is scanned and has no text layer. - Read through OCR (S1-A03, D17).
- **Acceptance criteria:**
  - Given a TC email whose PDF holds the terms, when the system processes it, then the terms come from the PDF.
  - Given a TC whose PDF is scanned, when the system processes it, then the terms are read through OCR and shown for review.
- **Assumptions:**
  - Trade confirmation format remains readable (S1-M01)
  - Default for Q2: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check.
- **Open questions:**
  - Q2: When the TC body and the TC PDF disagree, which one wins?

### S1-D02 | Documents used | Document | in build: Yes P0
> Sample: Seller: ADM International SARL | Buyer: Emami Agrotech Ltd | Commodity: Crude Degummed Soybean Oil | Qty: 5000 MT | Price: USD 1174 PMT | Shipment: Aug 1-31 2025

- **Requirement:** The system shall extract the sample ADM TC to the values given in the scope sample. This sample is an acceptance test for Step 1 extraction.
- **Business rules:**
  - Sample values: seller ADM International SARL, buyer Emami Agrotech Ltd, commodity Crude Degummed Soybean Oil, quantity 5000 MT, price USD 1174 PMT, shipment 1 to 31 Aug 2025. (S1-D02)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Exceptions:**
  - The real TC writes some terms in short form ('CDSBO', "AUG '25"). - Shown to the user for review and correction before confirmation (PM R3); open questions Q-S1-F02-1 and Q-S1-F05-1.
- **Acceptance criteria:**
  - Given the sample ADM TC of 14 Aug 2025, when the system processes it, then the review screen shows seller ADM International SARL, buyer Emami Agrotech Ltd, quantity 5000 MT and price USD 1174 per MT.
  - Given the sample ADM TC, when the system processes it, then the commodity and the shipment window are shown, as written or in full form, for the user to confirm against Crude Degummed Soybean Oil and 1 to 31 Aug 2025.
- **Assumptions:**
  - Default for Q-S1-F02-1: The commodity is kept exactly as written in the document. On the review screen the user selects the matching commodity from the commodity master; the system may suggest one but does not choose it. If no match exists, the admin adds it to the master.
  - Default for Q-S1-F05-1: The system proposes the first to the last day of that month and marks the dates as worked out, not read. The user confirms or edits them on the review screen.
- **Open questions:**
  - Q-S1-F02-1: Should short forms of the commodity (sample 'CDSBO') be stored as written, or mapped to a standard commodity name? If mapped, which list gives the standard names?
  - Q-S1-F05-1: When the TC gives the shipment window as a month only (sample "AUG '25"), should the system read it as the first to the last day of that month?
- **Conflicts:** The scope sample shows full names and dates ('Crude Degummed Soybean Oil', 'Aug 1-31 2025'); the real TC uses short forms ('CDSBO', "AUG '25") (PM section 6 Step 1). The acceptance test allows either form until Q-S1-F02-1 and Q-S1-F05-1 are answered.

### S1-F01 | Key field | Field | in build: Yes P0
> Contract Reference [Trade ID]

- **Requirement:** The system shall capture the TC's reference (the scope's 'Contract Reference', noted as Trade ID) and show it for review. It is the reference used to find the trade later.
- **Business rules:**
  - The subject of the TC email carries the broker's TC number. (PM section 6 Step 1)
  - The contract email subject starts with the seller's contract number and then repeats the TC subject; this is the link between the two documents. (PM section 6 Step 2)
  - Trade ID and Contract Reference are separate MIS fields. (S6-F01)
- **Exceptions:**
  - The broker sends the same TC number again. - Open question Q1
  - The contract number is not in the TC. - Open question Q3
- **Acceptance criteria:**
  - Given a TC email whose subject carries the broker's TC number, when the system processes it, then that number is captured and shown on the review screen.
  - Given the TC number is not found in the email or the PDF, when the review screen opens, then the field is shown as not found and is not filled with a guessed value.
- **Assumptions:**
  - Default for Q-S1-F01-1: The 'Contract Reference' field holds the broker's TC number as written in the TC, and the system also gives every trade its own Trade ID. A missing or repeated TC number therefore never breaks a record. The seller's contract number is the common key of all documents, and the same number with or without the seller's prefix is one number (decision D30). All numbers are shown on every screen and report.
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
  - Default for Q3: A contract is linked by its contract number, else by the TC number found in the email subject or body, else a user links it by hand from an 'unlinked' list.
- **Open questions:**
  - Q-S1-F01-1: The TC key field is 'Contract Reference' with the note 'Trade ID'. Is this the broker's TC number from the email subject (sample SI25-ADM-EAL-AUG-208), and is the system's Trade ID that number or a number the system gives?
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?
  - Q3: What links a contract to its TC when the contract number is not in the TC? Is the email thread (subject) enough?
- **Conflicts:** The scope names this field 'Contract Reference' but notes it as 'Trade ID'; the real TC carries the broker's TC number, while the seller's contract number (sample 520/20431600) only arrives with the contract. Raised as Q-S1-F01-1.

### S1-F02 | Key field | Field | in build: Yes P0
> Commodity [Product]

- **Requirement:** The system shall capture the commodity (product) from the TC and show it for review.
- **Business rules:**
  - Commodity is a TC key field (Product). (S1-F02)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Exceptions:**
  - The TC writes the commodity in short form (sample 'CDSBO' for crude degummed soybean oil). - Shown to the user for review and correction before confirmation (PM R3); open question Q-S1-F02-1.
- **Acceptance criteria:**
  - Given the sample TC, when the system processes it, then the commodity is shown on the review screen as 'CDSBO' or as Crude Degummed Soybean Oil.
  - Given the user corrects the commodity, when the user confirms the trade, then the corrected commodity is stored and the change is in the audit trail.
  - Given a trade that started from a contract with no TC, when the user reviews the contract in Step 2, then the user chooses the commodity from the commodity master there, and the contract cannot be approved without it.
- **Assumptions:**
  - Default for Q-S1-F02-1: The commodity is kept exactly as written in the document. On the review screen the user selects the matching commodity from the commodity master; the system may suggest one but does not choose it. If no match exists, the admin adds it to the master.
- **Open questions:**
  - Q-S1-F02-1: Should short forms of the commodity (sample 'CDSBO') be stored as written, or mapped to a standard commodity name? If mapped, which list gives the standard names?

### S1-F03 | Key field | Field | in build: Yes P0
> Quantity [MT]

- **Requirement:** The system shall capture the quantity in MT from the TC and show it for review. It is one of the terms compared with the Sales Contract.
- **Business rules:**
  - Quantity is captured in MT. (S1-F03)
  - TC and contract are compared on quantity, among other terms. (PM R4)
- **Exceptions:**
  - The quantity in the email body and in the PDF differ. - Open question Q2
  - The contract quantity has a tolerance (sample 2% more or less) that the TC may not state. - Open question Q4
- **Acceptance criteria:**
  - Given the sample TC, when the system processes it, then the quantity shown is 5000 MT.
  - Given the quantity in the email body differs from the quantity in the PDF, when the TC is processed, then the system does not confirm either value without the user while Q2 is open.
- **Assumptions:**
  - Default for Q2: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check.
  - Default for Q4: No difference blocks on its own, but Step 2 cannot be approved until a user has accepted (with a reason) or rejected every difference. There is no numeric tolerance.
- **Open questions:**
  - Q2: When the TC body and the TC PDF disagree, which one wins?
  - Q4: Which TC and contract differences block approval, and which only need a reason? Is there a tolerance for price or quantity differences?

### S1-F04 | Key field | Field | in build: Yes P0
> Price [USD/MT]

- **Requirement:** The system shall capture the price in USD per MT from the TC and show it for review. It is one of the terms compared with the Sales Contract.
- **Business rules:**
  - Price is captured as USD/MT. (S1-F04)
  - TC and contract are compared on price, among other terms. (PM R4)
  - Multi-currency LC or financing computations are excluded. (P-X11)
- **Exceptions:**
  - The TC states the price with a basis (sample 'CNF') that is not a scope field. - Open question Q-S1-F04-1
- **Acceptance criteria:**
  - Given the sample TC, when the system processes it, then the price shown is USD 1174 per MT.
  - Given the price is not found in the TC, when the review screen opens, then the price field is shown as not found and is not filled with a guessed value.
- **Exclusions:**
  - Multi-currency LC or multi-currency financing computations (P-X11)
- **Assumptions:**
  - Default for Q-S1-F04-1: No. The price basis is not a TC field in the scope, so it is not captured in Step 1. The contract's parity is captured in Step 2.
- **Open questions:**
  - Q-S1-F04-1: Should the price basis written in the TC (sample 'CNF') be captured with the price? It is not a scope field, but the contract states it as its parity.

### S1-F05 | Key field | Field | in build: Yes P0
> Shipment Window [Dates]

- **Requirement:** The system shall capture the shipment window as dates from the TC and show it for review. It is one of the terms compared with the Sales Contract.
- **Business rules:**
  - Shipment window is captured as dates. (S1-F05)
  - TC and contract are compared on shipment period, among other terms. (PM R4)
  - TC period "AUG '25" and contract period '01 Aug 2025 - 31 Aug 2025' are the same meaning in other words. (PM section 6 Step 2)
- **Exceptions:**
  - The TC gives a month only (sample "AUG '25"). - Open question Q-S1-F05-1
- **Acceptance criteria:**
  - Given the sample TC, when the system processes it, then the shipment window is shown for the user to confirm against 1 to 31 Aug 2025.
  - Given a TC that gives a month only, when the review screen opens, then the user can see and correct the start and end dates before confirming.
- **Assumptions:**
  - Default for Q-S1-F05-1: The system proposes the first to the last day of that month and marks the dates as worked out, not read. The user confirms or edits them on the review screen.
- **Open questions:**
  - Q-S1-F05-1: When the TC gives the shipment window as a month only (sample "AUG '25"), should the system read it as the first to the last day of that month?

### S1-F06 | Key field | Field | in build: Yes P0
> Payment Terms [LC]

- **Requirement:** The system shall capture the payment terms (LC) from the TC and show them for review. They are one of the terms compared with the Sales Contract.
- **Business rules:**
  - Payment terms are captured; the note is 'LC'. (S1-F06)
  - TC and contract are compared on payment terms, among other terms. (PM R4)
- **Exceptions:**
  - The contract states the payment terms in more detail than the TC (sample contract: irrevocable, confirmed LC at sight). - Shown to the user in the TC and contract comparison, who decides (PM section 6 Step 2); which differences block approval is open question Q4.
- **Acceptance criteria:**
  - Given the sample TC, when the system processes it, then the payment terms from the TC are shown on the review screen.
  - Given payment terms are not found in the TC, when the review screen opens, then the field is shown as not found.
- **Assumptions:**
  - Default for Q4: No difference blocks on its own, but Step 2 cannot be approved until a user has accepted (with a reason) or rejected every difference. There is no numeric tolerance.
- **Open questions:**
  - Q4: Which TC and contract differences block approval, and which only need a reason? Is there a tolerance for price or quantity differences?

### S1-F07 | Key field | Field | in build: Yes P0
> Origin [Country]

- **Requirement:** The system shall capture the origin from the TC and show it for review. It is one of the terms compared with the Sales Contract.
- **Business rules:**
  - Origin is captured; the note is 'Country'. (S1-F07)
  - TC and contract are compared on origin, among other terms. (PM R4)
  - TC origin 'Argie origin' against contract 'any origin except Paraguay' is a real difference in what the seller may ship. (PM section 6 Step 2)
- **Exceptions:**
  - The TC writes the origin in short form (sample 'Argie origin'). - Shown to the user for review and correction before confirmation (PM R3).
  - The origin is a rule, not one country (sample contract: 'any origin except Paraguay'). - Open question Q-S1-F07-1
- **Acceptance criteria:**
  - Given the sample TC, when the system processes it, then the origin shows 'Argie origin' or Argentina for the user to confirm.
  - Given the sample TC and the sample contract, when the comparison runs, then the origin is shown to the user as a difference.
- **Assumptions:**
  - Default for Q-S1-F07-1: The origin is stored as written, as text (for example 'any origin except Paraguay'). It is not forced into one country. The user checks it on the review screen.
  - Default for Q4: No difference blocks on its own, but Step 2 cannot be approved until a user has accepted (with a reason) or rejected every difference. There is no numeric tolerance.
- **Open questions:**
  - Q-S1-F07-1: The origin field is a country, but the sample TC says 'Argie origin' and the sample contract says 'any origin except Paraguay'. How should an origin that is a rule, not one country, be captured?
  - Q4: Which TC and contract differences block approval, and which only need a reason? Is there a tolerance for price or quantity differences?

### S1-F08 | Key field | Field | in build: Yes P0
> Destination [Port]

- **Requirement:** The system shall capture the destination port from the TC and show it for review.
- **Business rules:**
  - Destination is captured; the note is 'Port'. (S1-F08)
- **Exceptions:**
  - The contract writes the port with more words (sample 'CNF 1 safe port, 1 safe berth Kandla'). - Shown to the user, who decides (PM section 6 Step 2).
- **Acceptance criteria:**
  - Given the sample TC, when the system processes it, then the destination shows Kandla.
  - Given no destination port is found in the TC, when the review screen opens, then the field is shown as not found.

### S1-A01 | Expected automation | Requirement | in build: Yes P0
> System must read the incoming emails of trade confirmation.

- **Requirement:** The system shall read the shared trade mailbox through Microsoft Graph and identify which incoming emails are Trade Confirmations. Each email shall be processed once, so that one TC email gives one TC record.
- **Business rules:**
  - The trade mailbox is the single entry point for TC, contract, nomination, follow-up and bank quote emails. (PM R1)
  - Mail is read through Microsoft Graph on the shared trade mailbox; no IMAP. (D19)
  - A small Azure OpenAI model classifies the email. (D19)
  - Suppliers use different terms for documents; mails can be tagged with standard terms to help the system identify them. (P-M11)
  - Earlier vendor testing created five identical TC rows from one TC; this must not happen. (Earlier vendor test report (23 Apr 2026))
- **Exceptions:**
  - The broker sends the same TC number again as a new email. - Open question Q1
  - The email is a contract, nomination, follow-up or bank quote, not a TC. - Handled by the step for that email type (PM R1; S2-A01, S3-A01, S4-A04).
  - The email cannot be identified as any known type. - Open question Q-S1-A01-1
- **Acceptance criteria:**
  - Given a TC email arrives in the shared trade mailbox, when the system reads the mailbox, then the email is identified as a Trade Confirmation and listed for review.
  - Given a contract email arrives in the mailbox, when the system reads it, then it is not listed as a Trade Confirmation.
  - Given the system reads the same TC email a second time, when processing ends, then there is still only one TC record for that email.
  - Given a TC that was rejected, when the same TC arrives again, then no second trade is made and the TC waits for a user to accept or reject it.
- **Assumptions:**
  - A single recipient mailbox is a prerequisite (P-M13)
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
  - Default for Q-S1-A01-1: It goes to an 'unclassified' list. A user sets its type or marks it as not relevant. The system never deletes it.
- **Open questions:**
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?
  - Q-S1-A01-1: When an email in the trade mailbox cannot be identified as a TC, contract, nomination, follow-up or bank quote, what should happen to it?
- **Conflicts:** P-M29 names IMAP access as a prerequisite; D16 and D19 (Final) set Microsoft Graph with no IMAP. D19 wins for the build.

### S1-A02 | Expected automation | Requirement | in build: Yes P0
> System extract the trade details from email body or System download the PDF attachment.

- **Requirement:** The system shall extract the TC terms from the email body and from the PDF attachment, and store the PDF with the trade record.
- **Business rules:**
  - The system extracts the trade details from the email body or downloads the PDF attachment. (S1-A02)
  - Extraction uses Azure OpenAI GPT-4o with JSON-schema output; digital PDFs are read with pdfplumber. (D19)
  - The key terms are in the email body and the same terms are in the attached PDF. (PM section 6 Step 1)
- **Exceptions:**
  - The terms in the email body and in the PDF disagree. - Open question Q2
  - The email has no attachment. - The terms are extracted from the email body (S1-A02).
  - Short forms such as 'CDSBO' or "AUG '25". - Shown to the user for review and correction before confirmation (PM R3).
- **Acceptance criteria:**
  - Given a TC with the same terms in the email body and the PDF, when the system extracts it, then one value per field is shown on the review screen.
  - Given a TC with terms only in the email body, when the system extracts it, then the fields are filled from the body.
  - Given a TC whose body and PDF give different values for a field, when the system extracts it, then both values are shown to the user and neither is confirmed on its own while Q2 is open.
- **Assumptions:**
  - Default for Q2: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check.
- **Open questions:**
  - Q2: When the TC body and the TC PDF disagree, which one wins?
- **Conflicts:** S1-A02 says the terms come from the email body 'or' the PDF; the real TC carries them in both (PM section 6 Step 1). Which one wins on a disagreement is not in any source: Q2.

### S1-A03 | Expected automation | Requirement | in build: Yes P0
> OCR extracts trade fields

- **Requirement:** The system shall read scanned or image TC documents with OCR (Azure AI Document Intelligence) so that the trade fields can be extracted from them. Digital PDFs are read directly.
- **Business rules:**
  - OCR extracts trade fields. (S1-A03)
  - Extraction from scanned documents uses Azure AI Document Intelligence. (D17)
  - Digital PDFs are read with pdfplumber. (D19)
- **Exceptions:**
  - OCR cannot read a field. - The field is shown to the user as not found (PM R3); whether the user may type it in is open question Q-S1-M01-1.
- **Acceptance criteria:**
  - Given a scanned TC PDF with no text layer, when the system processes it, then the trade fields are extracted and shown for review.
  - Given a digital TC PDF, when the system processes it, then the text is read directly without OCR.
  - Given OCR cannot read the price, when the review screen opens, then the price field is shown as not found and is not filled with a guessed value.
- **Exclusions:**
  - Any accuracy impact caused by third-party OCR or AI APIs is outside the Iksula guarantee (P-X17)
- **Assumptions:**
  - Trade confirmation format remains readable (S1-M01)
  - Default for Q-S1-M01-1: Yes. The user types the terms by hand on the review screen, and the record shows that the values were entered by hand.
- **Open questions:**
  - Q-S1-M01-1: When a TC cannot be read at all, may the user type the terms in by hand on the review screen, as D12 and D13 allow for contracts?
- **Conflicts:** P-X23 lists image-based (scanned) extraction as out of scope; D17 (Final) puts extraction from scanned documents with Azure AI Document Intelligence in scope for the 9 June build. D17 wins for the build.

### S1-A04 | Expected automation | Requirement | in build: Yes P0
> Provide user a view to see the extract details and confirm.

- **Requirement:** The system shall show the extracted TC fields on a review screen where a Trade team user can check them, correct them and confirm the trade.
- **Business rules:**
  - Provide the user a view to see the extracted details and confirm. (S1-A04)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - The share of extracted fields the user had to edit is measured per document type and supplier. (PM section 10)
  - Every action is in the audit trail. (PM R17)
  - Fresh production screen designs are made for the user screens. (D20)
- **Exceptions:**
  - The broker sends the same or a revised TC. - Open question Q1
  - The email body and the PDF disagree. - Open question Q2
  - The TC does not match the deal. - The user asks the broker for a corrected TC outside the system (PM section 5).
  - A field the client needs is missing from the TC. - Open question Q-S1-M02-1
- **Acceptance criteria:**
  - Given an extracted TC, when the user opens the review screen, then every TC key field is shown with its extracted value.
  - Given the user corrects a field and confirms, when the trade is saved, then the corrected value is stored and the audit trail shows the old value, the new value, the user and the time.
  - Given a field is not found in the TC, when the user tries to confirm, then the system does not fill it with a guessed value; whether confirmation is then allowed follows the answer to Q-S1-M02-1.
- **Exclusions:**
  - External messaging automation (S1-X02)
- **Assumptions:**
  - QA for accuracy of extracted data is done by the client (P-M26)
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
  - Default for Q2: The values in the TC PDF are used, and every value where the email body differs from the PDF is flagged for the user to check.
  - Default for Q-S1-M02-1: All seven TC fields in the scope (Contract Reference, Commodity, Quantity, Price, Shipment Window, Payment Terms and Origin) are required before a trade can be confirmed. A missing field is flagged on the review screen, and the user must enter it by hand.
- **Open questions:**
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?
  - Q2: When the TC body and the TC PDF disagree, which one wins?
  - Q-S1-M02-1: Which TC fields must be present before a trade can be confirmed, and what should the system do when one of them is missing from the document?
- **Conflicts:** P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. D20 wins for the build.

### S1-A05 | Expected automation | Requirement | in build: Yes P0
> Trade moves to Contract stage

- **Requirement:** On the user's confirmation, the system shall mark the trade as Confirmed and move it to the Contract stage, where it waits for its Sales Contract.
- **Business rules:**
  - Trade moves to Contract stage. (S1-A05)
  - Trade marked as Confirmed. (S1-W08)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - Every action is in the audit trail. (PM R17)
- **Exceptions:**
  - A revised TC arrives after the trade is Confirmed. - Open question Q1
  - A contract arrives for which there is no TC. - The contract can be uploaded and handled by hand (D12, D13).
- **Acceptance criteria:**
  - Given a reviewed TC, when the user confirms it, then the trade is Confirmed, is in the Contract stage and the audit trail records the user and the time.
  - Given a TC that is not confirmed, when the user opens the Contract stage, then the trade is not there.
  - Given a trade in the Contract stage, when its contract arrives, then the contract can be linked to this trade (S2-A01).
- **Assumptions:**
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
  - Default for Q3: A contract is linked by its contract number, else by the TC number found in the email subject or body, else a user links it by hand from an 'unlinked' list.
- **Open questions:**
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?
  - Q3: What links a contract to its TC when the contract number is not in the TC? Is the email thread (subject) enough?

### S1-X01 | Exclusion | Exclusion | in build: No P2
> Broker-side validation

- **Requirement:** The system shall not validate the TC on the broker's side or check it against the broker's systems. Emami's own review of the TC (S1-A04) stays in scope.
- **Business rules:**
  - Broker-side validation is excluded. (S1-X01)
  - SAP, CTRM, bank API, WhatsApp Business API and any other integration are excluded. (P-X19)
- **Acceptance criteria:**
  - Given a TC is processed, then the system offers no function that sends the TC to the broker for validation or reads data from the broker's systems.
- **Exclusions:**
  - Broker-side validation (S1-X01)
  - Any other system integration (P-X19)

### S1-X02 | Exclusion | Exclusion | in build: No P2
> External messaging automation

- **Requirement:** The system shall not send automatic messages to the broker or any other outside party in Step 1, for example to ask for a corrected TC. The user writes such messages from their own mail.
- **Business rules:**
  - External messaging automation is excluded. (S1-X02)
  - Outbound email from the system goes to finance for quotes, and to a bank only when a user of finance sends it. (D17)
  - WhatsApp Business API integration is excluded. (P-X19)
- **Exceptions:**
  - The TC does not match the deal. - The user asks the broker for a corrected TC outside the system (PM section 5).
- **Acceptance criteria:**
  - Given a TC with a mismatch, then the system offers no automatic email, chat or WhatsApp message to the broker or the seller.
- **Exclusions:**
  - External messaging automation (S1-X02)
  - Outbound email sending functionality (P-X20), except as D17 brings back
  - WhatsApp Business API (P-X19)
- **Conflicts:** P-X20 excludes all outbound email; D17 (Final) brings back outbound email for RFQ emails to banks and the LC pack email only. Neither covers messages to the broker, so this exclusion stands for Step 1.

### S1-M01 | Assumption | Assumption | in build: Yes 
> Trade confirmation format remains readable

- **Requirement:** The build relies on TC emails and PDFs staying readable in the shape seen in the samples. What the system does when a TC cannot be read is not stated in any source: Q-S1-M01-1.
- **Business rules:**
  - Trade confirmation format remains readable. (S1-M01)
  - QA for accuracy of extracted data is done by the client. (P-M26)
  - The share of extracted fields the user had to edit is measured per document type and supplier. (PM section 10)
- **Exceptions:**
  - A TC arrives in a format the extraction cannot read. - Open question Q-S1-M01-1
- **Acceptance criteria:**
  - Given the TCs processed during UAT and live use, when the share of edited fields is reported per supplier, then the team can see whether the TC format stayed readable for each broker and supplier.
  - Given a TC whose fields could not be read, when the user opens it, then the trade is not confirmed until a user has reviewed it (PM R3).
- **Exclusions:**
  - Accuracy impact caused by third-party OCR or AI APIs is outside the Iksula guarantee (P-X17)
- **Assumptions:**
  - Trade confirmation format remains readable (S1-M01)
  - QA for accuracy of extracted data is done by the client (P-M26)
  - Default for Q-S1-M01-1: Yes. The user types the terms by hand on the review screen, and the record shows that the values were entered by hand.
- **Open questions:**
  - Q-S1-M01-1: When a TC cannot be read at all, may the user type the terms in by hand on the review screen, as D12 and D13 allow for contracts?

### S1-M02 | Assumption | Assumption | in build: Yes 
> Required fields exist in document

- **Requirement:** The build relies on the TC holding the fields the trade needs. Which fields are mandatory, and what the system does when one is missing, is not stated in any source: Q-S1-M02-1.
- **Business rules:**
  - Required fields exist in document. (S1-M02)
  - The TC key fields are Contract Reference, Commodity, Quantity, Price, Shipment Window, Payment Terms, Origin and Destination. (S1-F01)
- **Exceptions:**
  - A TC does not carry one of the key fields. - Open question Q-S1-M02-1
- **Acceptance criteria:**
  - Given the TCs processed during UAT, when each is reviewed, then every field the client marks mandatory is either found or shown as missing, and the number of TCs with a missing field can be counted.
- **Assumptions:**
  - Required fields exist in document (S1-M02)
  - Default for Q-S1-M02-1: All seven TC fields in the scope (Contract Reference, Commodity, Quantity, Price, Shipment Window, Payment Terms and Origin) are required before a trade can be confirmed. A missing field is flagged on the review screen, and the user must enter it by hand.
- **Open questions:**
  - Q-S1-M02-1: Which TC fields must be present before a trade can be confirmed, and what should the system do when one of them is missing from the document?

## Step 2: Sales Contract Finalization

### S2-O01 | Business objective | Objective | in build: Yes P0
> Generate the legal contract governing the trade. Defines commercial obligations, payment method, shipping requirements, legal terms, and quantity tolerance. The legal backbone of trade execution.

- **Requirement:** The system shall hold one confirmed record of each Sales Contract's terms (commercial obligations, payment method, shipping requirements, legal terms and quantity tolerance), checked by a user against the TC, as the source for the vessel, financing and LC steps.
- **Business rules:**
  - Once confirmed by the user, the contract information is marked as confirmed and is available for further processing. (S2-A05)
  - TC and contract are compared on quantity, price, shipment period, payment terms, quality and origin; differences are flagged for manual review with their nature and size. (PM R4)
  - A contract can be uploaded by hand when it does not come by email or there is no TC. (PM R2)
  - The seller prepares the contract; contract drafting automation is excluded. (S2-X02)
- **Exceptions:**
  - Countersigning and returning the contract to the seller. - Stays manual and outside the build (PM section 6 Step 2).
  - A revised contract replaces an earlier one. - Open question Q5
- **Acceptance criteria:**
  - Given a seller's contract for a confirmed trade, when the user reviews the extracted terms and the TC comparison and confirms, then one confirmed contract record exists and later steps can use it.
  - Given a contract with no TC, when the user uploads it by hand and confirms it, then a confirmed contract record exists without a TC comparison.
- **Exclusions:**
  - Contract negotiation automation (S2-X01)
  - Contract drafting automation (S2-X02)
  - Digital signature handling (P-X22)
- **Assumptions:**
  - Contracts contain recognizable clauses (S2-M01)
  - Documents are readable PDFs (S2-M02)
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?
- **Conflicts:** S2-O01 says 'Generate the legal contract'; S2-X02 excludes contract drafting automation and the seller prepares the contract (S2-W01). The exclusion wins for the build: the system records and checks the seller's contract and does not generate one.

### S2-W01 | Current workflow | Manual step replaced | in build: No 
> Seller prepares contract

- **Requirement:** The system shall not prepare the contract. The seller prepares it, and the system starts work when the contract reaches Emami by email or manual upload (S2-A01).
- **Business rules:**
  - The seller prepares the contract; the broker forwards it. (PM section 6 Step 2)
  - Contract drafting automation is excluded. (S2-X02)
- **Acceptance criteria:**
  - Given a confirmed trade, then the system offers no function to draft or prepare a sales contract.
- **Exclusions:**
  - Contract drafting automation (S2-X02)

### S2-W02 | Current workflow | Manual step replaced | in build: Yes P0
> Contract sent via email

- **Requirement:** The system shall pick up the contract email from the shared trade mailbox and link it to its trade. When the contract does not come by email, the user uploads it by hand.
- **Business rules:**
  - The system reads the defined email box for contract-related emails. (S2-A01)
  - The Sales Contract comes from the supplier (seller) to the mailbox, or is uploaded by hand when there is no TC. (D12)
  - The Sales Contract can also be uploaded manually by the user. (D13)
  - The contract email subject starts with the seller's contract number and then repeats the TC subject; this is the link between the two documents. (PM section 6 Step 2)
- **Exceptions:**
  - The contract email does not carry the TC subject or TC number. - Open question Q3
  - No TC exists for the contract. - The contract is uploaded by hand (D12, D13).
- **Acceptance criteria:**
  - Given the sample contract email whose subject starts with 520/20431600 and repeats the TC subject, when the system reads it, then the contract is listed against the trade with TC number SI25-ADM-EAL-AUG-208 for the user to check.
  - Given a contract that did not come by email, when the user uploads the file by hand, then it is handled in the same way as an emailed contract.
- **Assumptions:**
  - All contract emails come to the shared trade mailbox (PM R1)
  - Default for Q3: A contract is linked by its contract number, else by the TC number found in the email subject or body, else a user links it by hand from an 'unlinked' list.
- **Open questions:**
  - Q3: What links a contract to its TC when the contract number is not in the TC? Is the email thread (subject) enough?

### S2-W03 | Current workflow | Manual step replaced | in build: Yes P0
> User downloads contract PDF

- **Requirement:** The system shall take the contract file from the email, or from the manual upload, and store it in secure storage linked to the contract record, so that no user downloads it by hand.
- **Business rules:**
  - Download the contract attachment and store it at a secure location. (S2-A02)
  - Files are kept in Blob Storage in Emami's own Azure subscription. (D19)
- **Exceptions:**
  - The contract arrives as a revised file for a contract already stored. - Open question Q5
- **Acceptance criteria:**
  - Given a contract email with a PDF attachment, when the system processes it, then the PDF is stored and a signed-in user can open it from the contract record.
  - Given a contract uploaded by hand, when the upload ends, then the file is stored and linked in the same way.
- **Assumptions:**
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?

### S2-W04 | Current workflow | Manual step replaced | in build: Yes P0
> User manually opens contract

- **Requirement:** The system shall read the stored contract and show its extracted terms on a review screen, so that the user does not open the PDF to work with it. The file stays available to open when the user wants to check a clause.
- **Business rules:**
  - Extract the details of the PDF and store them in backend storage. (S2-A03)
  - Provide a UI screen for the user to see the extracted details and review. (S2-A04)
- **Exceptions:**
  - The contract is a scanned PDF with no text layer. - Read through OCR (D17, S2-A03).
- **Acceptance criteria:**
  - Given a processed contract, when the user opens it in the system, then the extracted terms are shown and the user does not need to open the PDF.
  - Given the user wants to check a clause, when the user opens the stored file from the review screen, then the original contract is shown.

### S2-W05 | Current workflow | Manual step replaced | in build: Yes P0
> User reads all contract terms

- **Requirement:** The system shall extract the contract terms clause by clause, so that the user reviews the extracted terms instead of reading the whole contract.
- **Business rules:**
  - Extract the details of the PDF and store them in backend storage. (S2-A03)
  - The sample contract holds clauses on commodity, origin, quantity and tolerance, price, parity, shipment period and its extension, quality, weight and quality at load port, insurance, payment by LC, LC deadline, LC expiry, LC amount, part shipment, charges, seller's remedies, shipping documents, discharge rate and demurrage, and arbitration. (PM section 6 Step 2)
- **Exceptions:**
  - A clause is worded in a way the extraction does not recognise. - Open question Q-S2-M01-1
- **Acceptance criteria:**
  - Given the sample contract, when the system extracts it, then the review screen shows the scope key fields (commodity, shipment window, LC terms, arbitration and tolerance) with their extracted values.
  - Given a clause the system could not extract, when the review screen opens, then that clause is shown as not found and is not filled with a guessed value.
- **Assumptions:**
  - Contracts contain recognizable clauses (S2-M01)
  - Default for Q-S2-F03-1: The contract values that Step 5 takes 'From Contract' are separate fields, and every other LC clause is kept as clause text. The separate fields are: latest shipment date, LC expiry rule and place of expiry, load port, parity, partial shipment and transshipment. Other clauses (for example LC deadline, confirmation, third-party documents and charges) can be read on the review screen.
  - Default for Q-S2-M01-1: Yes. The user types the term by hand on the review screen before confirming the contract, and the record shows that the value was entered by hand.
- **Open questions:**
  - Q-S2-F03-1: Which LC clauses of the contract must be captured as separate fields for later steps (for example LC deadline, expiry rule, place of expiry, confirmation, part shipment, third-party documents, charges), and which may be kept as clause text only?
  - Q-S2-M01-1: When a contract clause is not recognised by the extraction, may the user type the term in by hand on the review screen before confirming the contract?

### S2-W06 | Current workflow | Manual step replaced | in build: Yes P0
> Key fields manually noted

- **Requirement:** The system shall store the extracted contract fields in its database, so that key fields are no longer noted by hand.
- **Business rules:**
  - Extract the details of the PDF and store them in backend storage. (S2-A03)
  - Every action is in the audit trail. (PM R17)
- **Acceptance criteria:**
  - Given a processed contract, when the user opens the contract record, then the extracted key fields are shown from the database.
  - Given the user corrects an extracted field, when the user saves, then the corrected value is stored and the audit trail shows the old value, the new value, the user and the time.

### S2-W07 | Current workflow | Manual step replaced | in build: Yes P0
> Contract stored in folder

- **Requirement:** The system shall keep the contract file in secure storage, linked to its contract and trade, in place of saving it in a folder.
- **Business rules:**
  - Download the contract attachment and store it at a secure location. (S2-A02)
  - Files are kept in Blob Storage in Emami's own Azure subscription; secrets in Key Vault. (D19)
  - Sign-in is through Microsoft Entra ID. (D16)
- **Acceptance criteria:**
  - Given a stored contract, when a signed-in user opens the trade, then the contract file can be opened from it.
  - Given a person who is not signed in, when they try to open the contract file, then access is refused.

### S2-W08 | Current workflow | Manual step replaced | in build: Yes P0
> Contract forwarded to finance team

- **Requirement:** The system shall make the confirmed contract and its file available in the system to Finance team users, in place of forwarding it by email. What Finance does with it is open (Q14).
- **Business rules:**
  - The Finance team is informed after Step 2. (PM section 4)
  - The confirmed contract is available for further processing. (S2-A05)
  - Outbound email from the system goes to finance for quotes, and to a bank only when a user of finance sends it. (D17)
- **Exceptions:**
  - The split of work between the Trade team and the Finance team is not stated. - Open question Q14
- **Acceptance criteria:**
  - Given a confirmed contract, when a Finance team user signs in, then the user can open the contract record and its file.
  - Given a contract that is not yet confirmed, when a Finance team user looks for contracts to use, then it is not offered as confirmed.
- **Assumptions:**
  - Default for Q14: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
- **Open questions:**
  - Q14: Who does what between the Trade team and the Finance team in Step 5?

### S2-W09 | Current workflow | Manual step replaced | in build: Yes P0
> LC preparation begins using contract data

- **Requirement:** The system shall use the confirmed contract record as the data source for LC preparation, so that LC preparation no longer starts from hand-noted data.
- **Business rules:**
  - Once confirmed, the contract information is available for further processing. (S2-A05)
  - Step 5 takes contract number, commodity, price, beneficiary name and address, shipment date, expiry date, tolerance, load port, discharge port and shipment terms 'From Contract'. (S5-F01)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The contract is revised after LC preparation has started. - Open question Q5
- **Acceptance criteria:**
  - Given a confirmed contract and an LC line with the go-ahead, when the user makes its LC documents, then they are filled from the confirmed contract values.
  - Given a contract that is not confirmed, when the user looks for contracts to create an LC from, then it is not offered.
- **Assumptions:**
  - Contract data is available (S5-M07)
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?

### S2-D01 | Documents used | Document | in build: Yes P0
> Sales Contract PDF

- **Requirement:** The system shall read the seller's Sales Contract PDF, including scanned PDFs with no text layer, as the source document of Step 2.
- **Business rules:**
  - The Sales Contract comes from the seller to the mailbox, or is uploaded by hand. (D12)
  - Extraction from scanned documents uses Azure AI Document Intelligence. (D17)
  - The contract needs OCR when it has no text layer. (PM section 6 Step 2)
- **Exceptions:**
  - The contract is a scanned PDF. - Read through OCR (D17).
  - A revised contract arrives for the same trade. - Open question Q5
- **Acceptance criteria:**
  - Given the sample 12-page scanned contract, when the system processes it, then the text is read through OCR and the terms are shown for review.
  - Given a digital contract PDF, when the system processes it, then the text is read directly without OCR.
- **Assumptions:**
  - Documents are readable PDFs (S2-M02)
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?
- **Conflicts:** P-X23 lists image-based (scanned) extraction as out of scope; D17 (Final) puts extraction from scanned documents with Azure AI Document Intelligence in scope for the 9 June build. D17 wins for the build.

### S2-D02 | Documents used | Document | in build: Yes P0
> Sample: Qty: 5000 MT +/-2% | Payment: Irrevocable LC | Port: Kandla | Shipment: Aug Window

- **Requirement:** The system shall extract the sample contract to the values given in the scope sample. This sample is an acceptance test for Step 2 extraction.
- **Business rules:**
  - Sample values: quantity 5000 MT plus or minus 2%, payment irrevocable LC, port Kandla, shipment in the August window. (S2-D02)
  - Sample contract detail: tolerance 2% more or less at seller's option; payment by irrevocable, confirmed LC at sight; parity CNF one safe port Kandla; shipment 1 to 31 Aug 2025. (PM section 6 Step 2)
- **Acceptance criteria:**
  - Given the sample ADM contract, when the system processes it, then the review screen shows quantity 5,000 MT, tolerance 2% more or less at seller's option, payment by irrevocable LC, port Kandla and shipment 1 to 31 Aug 2025.
  - Given the sample contract and the sample TC, when the comparison runs, then the origin difference ('Argie origin' against 'any origin except Paraguay') is shown to the user.

### S2-F01 | Key field | Field | in build: Yes P0
> Trade [Commodity]

- **Requirement:** The system shall capture the trade terms of the contract (the scope's 'Trade' group, noted as Commodity), including the commodity, origin and quality clauses, and show them for review.
- **Business rules:**
  - The 'Trade' key field is noted as Commodity. (S2-F01)
  - TC and contract are compared on quality and origin, among other terms. (PM R4)
  - Commodity is taken 'From Contract' for the LC. (S5-F02)
- **Exceptions:**
  - The contract origin is a rule, not one country (sample 'any origin except Paraguay'). - Shown to the user as a difference from the TC origin, and the user decides (PM section 6 Step 2); open question Q-S1-F07-1.
- **Acceptance criteria:**
  - Given the sample contract, when the system extracts it, then the commodity, the origin 'any origin except Paraguay' and the quality FOSFA 51 are shown for review.
  - Given the contract commodity differs from the TC commodity, when the comparison runs, then whether it is shown as a difference follows the answer to Q-S2-F01-1.
- **Assumptions:**
  - Default for Q-S2-F01-1: No. The comparison covers the six terms of rule R4 only: quantity, price, shipment period, payment terms, quality and origin. The user still sees the other values on both records.
- **Open questions:**
  - Q-S2-F01-1: Should the TC and contract comparison also cover commodity, price basis and destination port? The listed comparison terms (PM R4) are quantity, price, shipment period, payment terms, quality and origin.

### S2-F02 | Key field | Field | in build: Yes P0
> Logistics [Shipment window]

- **Requirement:** The system shall capture the logistics terms of the contract (the scope's 'Logistics' group, noted as Shipment window), including the shipment period, parity and ports, and show them for review.
- **Business rules:**
  - The 'Logistics' key field is noted as Shipment window. (S2-F02)
  - TC and contract are compared on shipment period, among other terms. (PM R4)
  - Shipment date, load port, discharge port and shipment terms are taken 'From Contract' for the LC. (S5-F11)
- **Exceptions:**
  - The contract allows the shipment period to be extended for load-port delays, with the LC extended the same way. - The clause is captured for review; LC amendments are outside the build (PM section 2).
  - The TC states a month and the contract states dates (sample "AUG '25" against 01 Aug 2025 - 31 Aug 2025). - Same meaning in other words; shown to the user, who decides (PM section 6 Step 2).
- **Acceptance criteria:**
  - Given the sample contract, when the system extracts it, then the shipment period 1 to 31 Aug 2025 and the parity CNF one safe port Kandla are shown for review.
  - Given the contract shipment period differs from the TC shipment window, when the comparison runs, then the difference is shown to the user with its nature.
- **Assumptions:**
  - Default for Q4: No difference blocks on its own, but Step 2 cannot be approved until a user has accepted (with a reason) or rejected every difference. There is no numeric tolerance.
- **Open questions:**
  - Q4: Which TC and contract differences block approval, and which only need a reason? Is there a tolerance for price or quantity differences?

### S2-F03 | Key field | Field | in build: Yes P0
> Finance [LC terms]

- **Requirement:** The system shall capture the finance terms of the contract (the scope's 'Finance' group, noted as LC terms) and show them for review, so that LC preparation can use them.
- **Business rules:**
  - The 'Finance' key field is noted as LC terms. (S2-F03)
  - TC and contract are compared on payment terms, among other terms. (PM R4)
  - Expiry date and tolerance are taken 'From Contract' for the LC. (S5-F12)
  - The sample contract asks for an irrevocable, confirmed LC at sight, advised and confirmed by a bank the seller nominates, with an LC deadline, expiry at least 60 days after the last shipment day in the advising bank's country, and an LC amount that includes the 2% tolerance. (PM section 6 Step 2)
- **Exceptions:**
  - The LC draft later differs from the contract's LC terms (sample: partial shipment 'NOT ALLOWED' and expiry 30 Sep 2025). - Open question Q11
  - The contract ties the LC deadline to the seller's shipment advice and the vessel's ETA at the load port. - Open question Q16
- **Acceptance criteria:**
  - Given the sample contract, when the system extracts it, then the payment terms, the LC expiry clause and the statement that the LC amount includes the 2% tolerance are shown for review.
  - Given an LC clause the system could not extract, when the review screen opens, then it is shown as not found.
- **Assumptions:**
  - Default for Q-S2-F03-1: The contract values that Step 5 takes 'From Contract' are separate fields, and every other LC clause is kept as clause text. The separate fields are: latest shipment date, LC expiry rule and place of expiry, load port, parity, partial shipment and transshipment. Other clauses (for example LC deadline, confirmation, third-party documents and charges) can be read on the review screen.
  - Default for Q11: Not built. The system does not check the LC draft against the contract's LC terms; the preparer and the approver check them.
  - Default for Q16: Not built. No LC opening deadline is shown.
- **Open questions:**
  - Q-S2-F03-1: Which LC clauses of the contract must be captured as separate fields for later steps (for example LC deadline, expiry rule, place of expiry, confirmation, part shipment, third-party documents, charges), and which may be kept as clause text only?
  - Q11: Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)?
  - Q16: Should the build show an LC opening deadline per trade (the contract ties it to the seller's shipment advice and the vessel's ETA at the load port; Emami's vessel tracker has an "LC Opening Deadline" column)?

### S2-F04 | Key field | Field | in build: Yes P0
> Legal [Arbitration]

- **Requirement:** The system shall capture the legal terms of the contract (the scope's 'Legal' group, noted as Arbitration) and show them for review.
- **Business rules:**
  - The 'Legal' key field is noted as Arbitration. (S2-F04)
- **Exceptions:**
  - The arbitration clause is not found. - Shown to the user as not found for review (PM R3).
- **Acceptance criteria:**
  - Given the sample contract, when the system extracts it, then the arbitration clause is shown for review.
  - Given a contract with no arbitration clause found, when the review screen opens, then the field is shown as not found and is not filled with a guessed value.

### S2-F05 | Key field | Field | in build: Yes P0
> Quantity [Tolerance +/-%]

- **Requirement:** The system shall capture the contract quantity and its tolerance in percent (the scope's 'Quantity' group, noted as Tolerance plus or minus percent) and show them for review.
- **Business rules:**
  - The 'Quantity' key field is noted as Tolerance plus or minus percent. (S2-F05)
  - TC and contract are compared on quantity, among other terms. (PM R4)
  - Tolerance is taken 'From Contract' for the LC. (S5-F13)
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
- **Exceptions:**
  - The bank split and the contract tolerance. - Open question Q9
  - The TC quantity and the contract quantity differ. - Open question Q4
- **Acceptance criteria:**
  - Given the sample contract, when the system extracts it, then the quantity shows 5,000 MT and the tolerance shows 2% more or less at seller's option.
  - Given the contract quantity differs from the TC quantity, when the comparison runs, then the difference and its size are shown to the user.
- **Assumptions:**
  - Default for Q4: No difference blocks on its own, but Step 2 cannot be approved until a user has accepted (with a reason) or rejected every difference. There is no numeric tolerance.
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
- **Open questions:**
  - Q4: Which TC and contract differences block approval, and which only need a reason? Is there a tolerance for price or quantity differences?
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?

### S2-A01 | Expected automation | Requirement | in build: Yes P0
> System read the defined email box for getting contract related emails.

- **Requirement:** The system shall read the shared trade mailbox for contract emails and also let the user upload a contract by hand. It shall propose the trade each contract belongs to, for the user to check.
- **Business rules:**
  - The system reads the defined email box for contract-related emails. (S2-A01)
  - A contract can be uploaded by hand when it does not come by email or there is no TC. (PM R2)
  - The trade mailbox is the single entry point. (PM R1)
  - The contract email subject starts with the seller's contract number and then repeats the TC subject; this is the link between the two documents. (PM section 6 Step 2)
  - Mail is read through Microsoft Graph; no IMAP. (D19)
- **Exceptions:**
  - The contract does not carry the TC number or subject. - Open question Q3
  - No TC exists for the contract. - The user uploads the contract by hand (D12, D13).
  - A revised contract arrives for the same trade. - Open question Q5
  - The contract arrives after the vessel nomination. - Open question Q6
- **Acceptance criteria:**
  - Given the sample contract email whose subject repeats the TC subject, when the system reads it, then the contract is identified and proposed against the trade with TC number SI25-ADM-EAL-AUG-208.
  - Given a contract with no matching TC, when the user uploads it by hand, then the contract record is created without a TC link.
  - Given a contract email whose subject matches no trade, when the system reads it, then the system does not link it to a trade on its own while Q3 is open.
- **Assumptions:**
  - All contract emails come to the shared trade mailbox (PM R1)
  - Default for Q3: A contract is linked by its contract number, else by the TC number found in the email subject or body, else a user links it by hand from an 'unlinked' list.
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q3: What links a contract to its TC when the contract number is not in the TC? Is the email thread (subject) enough?
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?
- **Conflicts:** S2-A01 names only the mailbox; D12 and D13 (Final) add manual upload by the user, also when there is no TC. Both routes are built.

### S2-A02 | Expected automation | Requirement | in build: Yes P0
> Download the contract attachment and store at secure location

- **Requirement:** The system shall store each contract file, from email or manual upload, in secure storage in Emami's Azure subscription, linked to its contract record.
- **Business rules:**
  - Download the contract attachment and store it at a secure location. (S2-A02)
  - All services run in Emami's Azure: Blob Storage for files, Key Vault for secrets. (D19)
  - Sign-in is through Microsoft Entra ID. (D16)
- **Exceptions:**
  - A revised file arrives for a stored contract. - Open question Q5
- **Acceptance criteria:**
  - Given a contract email with a PDF, when the system processes it, then the file is in secure storage and a signed-in user can open it from the contract record.
  - Given a person who is not signed in, when they try to open the stored contract, then access is refused.
- **Assumptions:**
  - Hosting server and database are provided by the client (P-M24)
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?

### S2-A03 | Expected automation | Requirement | in build: Yes P0
> Extract the details of PDF and store the details in backend storage.

- **Requirement:** The system shall extract the contract terms from the stored file, through OCR when the file is scanned, and save them in the database. The terms shall include every field that Step 5 takes 'From Contract'.
- **Business rules:**
  - Extract the details of the PDF and store them in backend storage. (S2-A03)
  - Extraction from scanned documents uses Azure AI Document Intelligence. (D17)
  - Extraction uses Azure OpenAI GPT-4o with JSON-schema output. (D19)
  - Step 5 takes contract number, commodity, price, beneficiary name, beneficiary address, shipment date, expiry date, tolerance, load port, discharge port and shipment terms 'From Contract'. (S5-F01)
- **Exceptions:**
  - A field is not found in the contract. - Shown to the user as not found on the review screen (PM R3); open question Q-S2-M01-1.
  - The contract number appears in the email subject and in the document. - Open question Q3
- **Acceptance criteria:**
  - Given the sample scanned contract, when the system extracts it, then the scope key fields and the Step 5 contract fields are saved and shown for review.
  - Given the beneficiary address is not found, when the review screen opens, then the field is shown as not found and is not filled with a guessed value.
- **Exclusions:**
  - Accuracy impact caused by third-party OCR or AI APIs is outside the Iksula guarantee (P-X17)
- **Assumptions:**
  - Contracts contain recognizable clauses (S2-M01)
  - Documents are readable PDFs (S2-M02)
  - Default for Q-S2-F03-1: The contract values that Step 5 takes 'From Contract' are separate fields, and every other LC clause is kept as clause text. The separate fields are: latest shipment date, LC expiry rule and place of expiry, load port, parity, partial shipment and transshipment. Other clauses (for example LC deadline, confirmation, third-party documents and charges) can be read on the review screen.
  - Default for Q-S2-M01-1: Yes. The user types the term by hand on the review screen before confirming the contract, and the record shows that the value was entered by hand.
- **Open questions:**
  - Q-S2-F03-1: Which LC clauses of the contract must be captured as separate fields for later steps (for example LC deadline, expiry rule, place of expiry, confirmation, part shipment, third-party documents, charges), and which may be kept as clause text only?
  - Q-S2-M01-1: When a contract clause is not recognised by the extraction, may the user type the term in by hand on the review screen before confirming the contract?
- **Conflicts:** P-X23 lists image-based (scanned) extraction as out of scope; D17 (Final) puts extraction from scanned documents with Azure AI Document Intelligence in scope for the 9 June build. D17 wins for the build.

### S2-A04 | Expected automation | Requirement | in build: Yes P0
> Provide UI screen for user to see the extracted details and review.

- **Requirement:** The system shall show the extracted contract terms on a review screen next to the TC terms, flag each difference with its nature and size, and let the user record a decision and reason for each difference.
- **Business rules:**
  - Provide a UI screen for the user to see the extracted details and review. (S2-A04)
  - TC and contract are compared on quantity, price, shipment period, payment terms, quality and origin; differences are flagged for manual review with their nature and size. (PM R4)
  - A variance may be accepted with a reason, or the user asks the seller for a revised contract. (PM section 5)
  - The comparison must show the differences to the user, who decides. (PM section 6 Step 2)
  - Fresh production screen designs are made for the user screens. (D20)
- **Exceptions:**
  - Real variances in the sample: origin, period wording and basis wording. - Shown to the user, who decides (PM section 6 Step 2).
  - A variance the user does not accept. - The user asks the seller for a revised contract outside the system (PM section 5); the revised contract is open question Q5.
  - The contract has no TC. - No comparison is possible; the user reviews the contract on its own (D12, D13).
- **Acceptance criteria:**
  - Given the sample TC and the sample contract, when the review screen opens, then the origin is flagged as a difference and quantity and price are shown as matching.
  - Given a flagged difference, when the user accepts it, then the system records the decision, the reason, the user and the time.
  - Given a flagged difference, when the user tries to confirm the contract, then whether the difference blocks confirmation follows the answer to Q4; until then no difference is treated as within a tolerance.
- **Exclusions:**
  - Contract negotiation automation (S2-X01)
- **Assumptions:**
  - Default for Q4: No difference blocks on its own, but Step 2 cannot be approved until a user has accepted (with a reason) or rejected every difference. There is no numeric tolerance.
  - Default for Q3: A contract is linked by its contract number, else by the TC number found in the email subject or body, else a user links it by hand from an 'unlinked' list.
  - Default for Q-S2-F01-1: No. The comparison covers the six terms of rule R4 only: quantity, price, shipment period, payment terms, quality and origin. The user still sees the other values on both records.
- **Open questions:**
  - Q4: Which TC and contract differences block approval, and which only need a reason? Is there a tolerance for price or quantity differences?
  - Q3: What links a contract to its TC when the contract number is not in the TC? Is the email thread (subject) enough?
  - Q-S2-F01-1: Should the TC and contract comparison also cover commodity, price basis and destination port? The listed comparison terms (PM R4) are quantity, price, shipment period, payment terms, quality and origin.
- **Conflicts:** The 9 June scope automation lines for Step 2 do not name the TC comparison; the proposal Step 2 and Emami's v10 deck do (PM R4). Nothing excludes it, so the build includes it. P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. D20 wins for the build.

### S2-A05 | Expected automation | Requirement | in build: Yes P0
> Once confirmed by user then information is marked as confirmed in database and available for use for further processing.

- **Requirement:** On the user's confirmation, the system shall mark the contract as confirmed and make it the source for the vessel, financing and LC steps.
- **Business rules:**
  - Once confirmed by the user, the information is marked as confirmed in the database and is available for further processing. (S2-A05)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - Every action is in the audit trail. (PM R17)
- **Exceptions:**
  - A revised or replacement contract arrives after confirmation. - Open question Q5
  - The vessel nomination arrived before the contract. - Open question Q6
  - Countersigning and returning the contract. - Stays manual (PM section 6 Step 2).
- **Acceptance criteria:**
  - Given a reviewed contract, when the user confirms it, then the contract shows as confirmed and the audit trail records the user and the time.
  - Given a contract that is not confirmed, when a user asks for the final LC documents of its trade, then the system refuses and names Step 2.
  - Given a confirmed contract, when a revised contract for the same trade arrives, then the system does not replace the confirmed contract on its own while Q5 is open.
  - Given a revised contract from another seller, when it is approved, then the supplier link and the terms of the earlier contract are not kept, and a term that only the TC gives comes from the TC.
- **Exclusions:**
  - Digital signature handling (P-X22)
- **Assumptions:**
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?

### S2-X01 | Exclusion | Exclusion | in build: No P2
> Contract negotiation automation

- **Requirement:** The system shall not negotiate contract terms with the seller, for example by proposing changes or sending revision requests.
- **Business rules:**
  - Contract negotiation automation is excluded. (S2-X01)
  - Outbound email from the system goes to finance for quotes, and to a bank only when a user of finance sends it. (D17)
- **Exceptions:**
  - A variance the user does not accept. - The user asks the seller for a revised contract outside the system (PM section 5).
- **Acceptance criteria:**
  - Given a contract with a flagged variance, then the system offers no function to propose terms to the seller or to send a revision request.
- **Exclusions:**
  - Contract negotiation automation (S2-X01)
  - Outbound email sending functionality (P-X20), except as D17 brings back

### S2-X02 | Exclusion | Exclusion | in build: No P2
> Contract drafting automation

- **Requirement:** The system shall not draft or generate a sales contract, and shall not countersign one.
- **Business rules:**
  - Contract drafting automation is excluded. (S2-X02)
  - Countersigning and returning the contract stays manual. (PM section 6 Step 2)
  - Digital signature handling is excluded. (P-X22)
- **Acceptance criteria:**
  - Given a confirmed trade, then the system offers no function to draft, generate or countersign a sales contract.
- **Exclusions:**
  - Contract drafting automation (S2-X02)
  - Digital signature handling (P-X22)
- **Conflicts:** S2-O01 says 'Generate the legal contract'; this exclusion removes contract drafting. The exclusion wins for the build.

### S2-M01 | Assumption | Assumption | in build: Yes 
> Contracts contain recognizable clauses

- **Requirement:** The build relies on contracts holding clauses the extraction can recognise. What the system does when a clause is not recognised is not stated in any source: Q-S2-M01-1.
- **Business rules:**
  - Contracts contain recognizable clauses. (S2-M01)
  - Supplier standard clauses and terms are entered by the admin in the Supplier Master. (D13)
  - The share of extracted fields the user had to edit is measured per document type and supplier. (PM section 10)
- **Exceptions:**
  - A supplier uses clause wording the extraction does not recognise. - Open question Q-S2-M01-1
- **Acceptance criteria:**
  - Given the contracts processed during UAT, when the share of edited fields is reported per supplier, then the team can see for which suppliers the clauses were recognised.
- **Exclusions:**
  - Accuracy impact caused by third-party OCR or AI APIs is outside the Iksula guarantee (P-X17)
- **Assumptions:**
  - Contracts contain recognizable clauses (S2-M01)
  - QA for accuracy of extracted data is done by the client (P-M26)
  - Default for Q-S2-M01-1: Yes. The user types the term by hand on the review screen before confirming the contract, and the record shows that the value was entered by hand.
- **Open questions:**
  - Q-S2-M01-1: When a contract clause is not recognised by the extraction, may the user type the term in by hand on the review screen before confirming the contract?

### S2-M02 | Assumption | Assumption | in build: Yes 
> Documents are readable PDFs

- **Requirement:** The build relies on contract PDFs being readable, either as digital text or through OCR of a scanned file. A contract that OCR cannot read is handled under Q-S2-M01-1.
- **Business rules:**
  - Documents are readable PDFs. (S2-M02)
  - Extraction from scanned documents uses Azure AI Document Intelligence. (D17)
- **Exceptions:**
  - The contract is a scanned PDF with no text layer. - Read through OCR (D17).
- **Acceptance criteria:**
  - Given the sample scanned contract, when it is processed during UAT, then the text is read through OCR and the key fields are extracted, which shows that 'readable' holds for scanned contracts.
- **Assumptions:**
  - Documents are readable PDFs (S2-M02)
  - Default for Q-S2-M01-1: Yes. The user types the term by hand on the review screen before confirming the contract, and the record shows that the value was entered by hand.
- **Open questions:**
  - Q-S2-M01-1: When a contract clause is not recognised by the extraction, may the user type the term in by hand on the review screen before confirming the contract?
- **Conflicts:** The sample contract is scanned with no text layer. P-X23 excludes scanned extraction; D17 (Final) puts it in scope. D17 wins, so 'readable' includes scanned PDFs that OCR can read.

## Step 3: Vessel Nomination, Compliance Checklist & Discharge Communication Tracking

### S3-O01 | Business objective | Objective | in build: Yes P0
> Confirm which vessel will carry cargo. Ensures logistics readiness, compliance, and shipment feasibility.

- **Requirement:** The system shall record which vessel will carry the cargo of each contract, check it against a compliance checklist, record the user's approval, and keep every follow-up email of the voyage on one vessel timeline.
- **Business rules:**
  - The compliance checklist flags mismatched and expired items; the user approves the vessel. (PM R6)
  - Vessel name is the unique key that links follow-up emails to the vessel record. (PM R5)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The vessel is already loading when it is nominated, so the LC is already urgent. - Open question Q16
  - The seller substitutes another vessel ('obn or sub'). - The substitute is a new nomination (PM section 6 Step 3).
- **Acceptance criteria:**
  - Given a nomination email with a Q88 for a confirmed contract, when the user reviews the checklist and approves the vessel, then the vessel is approved for that contract and can be named on its LC lines.
  - Given a vessel that the user does not approve, when the user records that, then the final LC documents of the trade cannot be made with it.
- **Exclusions:**
  - External vessel tracking API (S3-X01)
  - AIS or live position tracking (S3-X02)
  - Port authority integration (S3-X03)
- **Assumptions:**
  - Vessel documents are standardized Q88 format (S3-M01)
  - Vessel name appears consistently in follow-up emails (S3-M02)
  - All discharge communications come to the configured mailbox (S3-M03)
  - Default for Q7: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class. Vessel age and demurrage limits exist as admin settings that start empty; while a setting is empty, its line shows 'check by hand'.
  - Default for Q16: Not built. No LC opening deadline is shown.
- **Open questions:**
  - Q7: Which compliance checks are in the build? The 9 June scope names IMO, capacity, insurance, class. The v10 deck adds age (over 30 rejected, 20 to 30 flagged) and a demurrage ratio of 1.25. Earlier vendor testing added last-cargo compatibility.
  - Q16: Should the build show an LC opening deadline per trade (the contract ties it to the seller's shipment advice and the vessel's ETA at the load port; Emami's vessel tracker has an "LC Opening Deadline" column)?
- **Conflicts:** Emami's v10 deck states vessel age and demurrage rules that the 9 June scope does not (PM section 6 Step 3). The 9 June scope is the build basis (D21); the v10 rules are not built unless Emami confirms them under Q7.

### S3-W01 | Current workflow | Manual step replaced | in build: Yes P0
> Seller sends vessel nomination email

- **Requirement:** The system shall pick up each vessel nomination email from the shared trade mailbox, whether the seller sends it or the broker forwards it.
- **Business rules:**
  - The trade mailbox is the single entry point for nomination emails. (PM R1)
  - The seller fixes the vessel and nominates it through the broker. (PM section 6 Step 3)
  - The system reads the defined email box for vessel nomination and related emails. (S3-A01)
- **Exceptions:**
  - The nomination arrives before the contract is in the system. - Open question Q6
  - A substitute vessel is nominated later. - The substitute is a new nomination (PM section 6 Step 3).
- **Acceptance criteria:**
  - Given a nomination email in the shared trade mailbox, when the system reads it, then it is identified as a vessel nomination and listed for review.
  - Given a nomination for a contract not yet in the system, when the system reads it, then the system does not link it to another contract on its own while Q6 is open.
- **Assumptions:**
  - All discharge communications come to the configured mailbox (S3-M03)
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?

### S3-W02 | Current workflow | Manual step replaced | in build: Yes P0
> Vessel Q88 document received

- **Requirement:** The system shall find the Q88 attached to the nomination email and treat it as the vessel's particulars document.
- **Business rules:**
  - Extract details from email body and attachments (Q88). (S3-A02)
  - The Q88 is the INTERTANKO standard tanker questionnaire, version 6, attached as a Word file in the sample. (PM section 6 Step 3)
- **Exceptions:**
  - The nomination email has no Q88 attached. - Open question Q-S3-M01-1
  - The Q88 arrives in another file format. - Open question Q-S3-A02-2
- **Acceptance criteria:**
  - Given the sample nomination email with its Q88 Word file, when the system processes it, then the Q88 is identified and linked to the nomination.
  - Given a nomination email without a Q88, when the system processes it, then the nomination is listed without vessel particulars and nothing is guessed in their place.
- **Assumptions:**
  - Vessel documents are standardized Q88 format (S3-M01)
  - Default for Q-S3-A02-2: The system accepts the Q88 as a Word file, a digital PDF or a scanned PDF (scanned files are read under D17). Any other file is stored, and the user enters the vessel fields by hand.
  - Default for Q-S3-M01-1: The system reads the document in the same way and marks every field it cannot find. The user fills or corrects those fields by hand before the vessel can be approved.
- **Open questions:**
  - Q-S3-A02-2: Does the Q88 always arrive as a Word file (as in the sample), or also as a digital or scanned PDF?
  - Q-S3-M01-1: When the vessel particulars do not come as a standard Q88 (for example another questionnaire version or a free-form particulars sheet), what should the system do?

### S3-W03 | Current workflow | Manual step replaced | in build: Yes P0
> User downloads Q88 file

- **Requirement:** The system shall take the Q88 from the email itself and keep it with the vessel record, so that the user does not download it by hand.
- **Business rules:**
  - Extract details from email body and attachments (Q88). (S3-A02)
  - Files are kept in Blob Storage in Emami's own Azure subscription. (D19)
- **Exceptions:**
  - Vessel particulars may have to be entered by hand. - Open question Q-S3-A02-1
- **Acceptance criteria:**
  - Given a nomination email with a Q88, when the system processes it, then a signed-in user can open the Q88 from the vessel record without going to the mailbox.
- **Assumptions:**
  - Default for Q-S3-A02-1: The system fills the vessel fields from the nomination and the Q88 as a proposal, and the user confirms or edits every field by hand before Step 3 can be approved. This meets D12 ('entered by hand') and scope line S3-A02.
- **Open questions:**
  - Q-S3-A02-1: D12 (Final) says vessel particulars from the Q88 or nomination are entered by hand, while scope line S3-A02 says the system extracts them from the email body and the Q88. Which applies to the 9 June build?

### S3-W04 | Current workflow | Manual step replaced | in build: Yes P0
> User manually reviews vessel details

- **Requirement:** The system shall show the trade, the nominated vessel's details and the compliance checklist on one screen, so that the user reviews them there instead of reading the Q88.
- **Business rules:**
  - UI shows trade, nominated vessel and compliance checklist. (S3-A03)
  - The system validates compliance rules and flags mismatch and expired items. (S3-A04)
- **Exceptions:**
  - The nomination is not yet linked to a trade. - Open question Q6
- **Acceptance criteria:**
  - Given a processed nomination linked to a trade, when the user opens it, then the trade, the vessel details and the checklist are shown together.
  - Given a nomination not linked to any trade, when the user opens it, then the screen shows that no trade is linked.
- **Assumptions:**
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?

### S3-W05 | Current workflow | Manual step replaced | in build: Yes P0
> Capacity verified manually

- **Requirement:** The system shall check the vessel's cargo capacity as part of the compliance checklist, so that capacity is no longer verified by hand. How the check compares capacity is open.
- **Business rules:**
  - Capacity is verified today by hand. (S3-W05)
  - Cargo Capacity is a key field, in MT or cubic metres. (S3-F04)
  - The compliance checklist flags mismatched items. (PM R6)
- **Exceptions:**
  - Capacity in the Q88 is in cubic metres and the contract quantity is in MT. - Open question Q-S3-F04-1
- **Acceptance criteria:**
  - Given the sample Q88, when the checklist runs, then the capacity 53,109 m3 is shown in the capacity line of the checklist.
  - Given Q-S3-F04-1 is not answered, when the checklist runs, then the capacity line shows the value for the user and does not pass or fail it on an assumed rule.
- **Assumptions:**
  - Default for Q-S3-F04-1: The capacity check compares only figures in the same unit, and shows 'check by hand' when the Q88 gives cubic metres only. The system does not convert between cubic metres and MT, because no source gives a density. A cargo capacity in MT is compared with the contract quantity plus its tolerance; otherwise both figures are shown and the user decides.
  - Default for Q7: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class. Vessel age and demurrage limits exist as admin settings that start empty; while a setting is empty, its line shows 'check by hand'.
- **Open questions:**
  - Q-S3-F04-1: The Q88 gives tank capacity in cubic metres and the contract gives quantity in MT. What should the capacity check compare, and how are the two units brought together?
  - Q7: Which compliance checks are in the build? The 9 June scope names IMO, capacity, insurance, class. The v10 deck adds age (over 30 rejected, 20 to 30 flagged) and a demurrage ratio of 1.25. Earlier vendor testing added last-cargo compatibility.

### S3-W06 | Current workflow | Manual step replaced | in build: Yes P0
> Insurance verified manually

- **Requirement:** The system shall check the vessel's insurance as part of the compliance checklist and flag expired cover, so that insurance is no longer verified by hand.
- **Business rules:**
  - Insurance is verified today by hand. (S3-W06)
  - Insurance Status is Valid or Expired. (S3-F03)
  - The compliance checklist flags expired items. (PM R6)
- **Exceptions:**
  - Insurance expires during the voyage (sample P&I cover runs to 20 Feb 2026). - Open question Q8
  - More than one insurance is listed in the Q88. - Open question Q-S3-F03-1
- **Acceptance criteria:**
  - Given a Q88 whose insurance expiry date is before the date used for the check, when the checklist runs, then the insurance line shows Expired; the date used follows Q8.
  - Given the sample Q88, when the checklist runs, then the P&I club and its pollution cover expiry date 20 Feb 2026 are shown.
- **Assumptions:**
  - Default for Q8: Approved class societies are an admin list that starts empty (empty means 'check by hand'), and insurance counts as expired when its expiry date is before the vessel ETA, or before today when there is no ETA.
  - Default for Q-S3-F03-1: Both the P&I club cover and the hull and machinery insurance are checked, and the insurance line is flagged if either is expired (by the Q8 rule) or missing.
- **Open questions:**
  - Q8: Which class societies are approved? Against which date is insurance "expired" judged (today, ETA, end of discharge)?
  - Q-S3-F03-1: Which insurance decides the Insurance Status: the P&I club cover (Q88 sections 1.14 and 1.15), the hull and machinery insurance (Q88 section 1.16), or both?

### S3-W07 | Current workflow | Manual step replaced | in build: Yes P0
> Vessel accepted

- **Requirement:** The system shall let the user approve the vessel, or record that it is not accepted, and shall record the decision in the audit trail. Approval starts the financing step.
- **Business rules:**
  - User approves vessel. (S3-A05)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
  - If the vessel fails the checklist, the Trade team asks for a substitute vessel. (PM section 5)
  - Every action is in the audit trail. (PM R17)
- **Exceptions:**
  - The vessel fails a check. - The user asks the seller for a substitute vessel outside the system (PM section 5); the substitute is a new nomination (PM section 6 Step 3).
  - The user wants to approve a vessel with flagged items. - Open question Q-S3-A05-1
- **Acceptance criteria:**
  - Given a vessel whose checklist has no flagged items, when the user approves it, then the vessel is approved and the audit trail records the user and the time.
  - Given a vessel that the user does not accept, when the user records that, then the final LC documents of the trade cannot be made with it.
- **Assumptions:**
  - Default for Q-S3-A05-1: A user may approve a vessel with flagged or 'check by hand' lines, but only after giving a reason for each such line. The reasons are kept in the audit trail. No second approval is needed.
- **Open questions:**
  - Q-S3-A05-1: May a user approve a vessel that has flagged (mismatched or expired) items? If so, must the user give a reason, and is any other approval needed?

### S3-W08 | Current workflow | Manual step replaced | in build: Yes P0
> Subsequent emails arrive over the shipment cycle with discharge details, discharge quantities, ETA/ETD updates, port changes - currently tracked manually in mailboxes

- **Requirement:** The system shall read the follow-up emails of the shipment cycle (discharge details, discharge quantities, ETA and ETD updates, port changes) and link them to the vessel record, in place of tracking them by hand in mailboxes.
- **Business rules:**
  - The system auto-monitors the mailbox for follow-up emails and links them to the vessel record by vessel name. (S3-A06)
  - The UI shows a consolidated vessel timeline. (S3-A07)
  - All discharge-related communications come to the same configured mailbox as nominations. (P-M19)
- **Exceptions:**
  - A follow-up email reports a port change. - Open question Q-S3-A06-2
  - A follow-up email writes the vessel name differently. - Open question Q-S3-F01-2
- **Acceptance criteria:**
  - Given a follow-up email with an ETA update that names an approved vessel, when the system reads it, then the update is linked to that vessel and shown on its timeline.
  - Given a follow-up email with a discharge quantity, when the system reads it, then the quantity is recorded as a discharge event of the vessel.
- **Assumptions:**
  - All discharge communications come to the configured mailbox (S3-M03)
  - Default for Q-S3-A06-2: The change is shown on the vessel timeline and flagged. The discharge port on the vessel record changes only when a user accepts the change, and the earlier value is kept in the history.
  - Default for Q-S3-F01-2: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user. So 'MT DALMACIJA' matches 'Dalmacija', but 'VSL' alone is not matched and a user links that email by hand.
- **Open questions:**
  - Q-S3-A06-2: When a follow-up email reports a port change, should the system update the discharge port on the vessel record, or only show the change on the timeline for the user?
  - Q-S3-F01-2: How should a follow-up email be linked when it writes the vessel name in a different form (sample: 'MT DALMACIJA', 'Dalmacija') or calls it only 'VSL'?

### S3-W09 | Current workflow | Manual step replaced | in build: Yes P0
> User manually links each follow-up email to the original vessel record

- **Requirement:** The system shall link each follow-up email to the original vessel record by vessel name, so that the user no longer links them by hand.
- **Business rules:**
  - Vessel name is the unique key that links follow-up emails to the vessel record. (PM R5)
  - Emails not linked to any record are measured as mailbox items left unlinked after processing. (PM section 10)
- **Exceptions:**
  - The vessel name alone cannot pick the trade (two live trades on the same vessel). - Open question Q-S3-F01-1
  - The email cannot be linked by name. - Open question Q-S3-A06-1
- **Acceptance criteria:**
  - Given a follow-up email naming an approved vessel exactly as on its record, when the system reads it, then the email is linked to that vessel record without a user action.
  - Given a follow-up email that matches no vessel, when processing ends, then it is counted as unlinked and is not linked to a vessel on a guess.
- **Assumptions:**
  - Vessel name appears consistently in follow-up emails (S3-M02)
  - Default for Q-S3-F01-1: The system links on its own only when exactly one open trade has that vessel; otherwise the user picks the trade from the unlinked list, where the candidate trades are shown. A voyage that a user has closed is never a candidate.
  - Default for Q-S3-A06-1: It goes to the 'unlinked' list, where a user links it to a vessel and trade by hand or marks it as not relevant. Nothing is deleted.
- **Open questions:**
  - Q-S3-F01-1: When two live trades use the same vessel (co-loading), or the same vessel is used again on a later voyage, how should a follow-up email that names only the vessel be linked to the right trade?
  - Q-S3-A06-1: When a follow-up email cannot be linked to a vessel by its name, what should happen to it (for example a list of unlinked emails for a user to link by hand)?

### S3-D01 | Documents used | Document | in build: Yes P0
> Vessel Nomination (Q88)

- **Requirement:** The system shall read the vessel nomination email and its Q88 as the source documents of Step 3.
- **Business rules:**
  - Vessel particulars come from the Q88 or nomination. (D12)
  - Extract details from email body and attachments (Q88). (S3-A02)
  - The Q88 holds IMO number and name (1.2), build date and yard (1.4), flag (1.5), P&I club (1.14), pollution cover expiry (1.15), hull and machinery insurer (1.16), class society, deadweight, tank capacity and last cargoes. (PM section 6 Step 3)
- **Exceptions:**
  - The nomination says 'obn or sub' and the seller later substitutes another vessel. - The substitute is a new nomination (PM section 6 Step 3).
  - The nomination arrives before the contract. - Open question Q6
- **Acceptance criteria:**
  - Given the sample nomination email and Q88, when the system processes them, then the vessel name, IMO number, capacity, insurance and class society are taken from the Q88 and the contract reference from the email.
  - Given a substitute vessel nomination, when the system processes it, then it is handled as a new nomination and does not overwrite the first vessel's record.
- **Assumptions:**
  - Vessel documents are standardized Q88 format (S3-M01)
  - Default for Q-S3-A02-1: The system fills the vessel fields from the nomination and the Q88 as a proposal, and the user confirms or edits every field by hand before Step 3 can be approved. This meets D12 ('entered by hand') and scope line S3-A02.
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q-S3-A02-1: D12 (Final) says vessel particulars from the Q88 or nomination are entered by hand, while scope line S3-A02 says the system extracts them from the email body and the Q88. Which applies to the 9 June build?
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?

### S3-D02 | Documents used | Document | in build: Yes P0
> Sample: Vessel: DALMACIJA | IMO: 9528134 | Capacity: 53,109 m3 | Classification: Bureau Veritas

- **Requirement:** The system shall extract the sample Q88 to the values given in the scope sample. This sample is an acceptance test for Step 3 extraction.
- **Business rules:**
  - Sample values: vessel DALMACIJA, IMO 9528134, capacity 53,109 m3, classification Bureau Veritas. (S3-D02)
- **Acceptance criteria:**
  - Given the sample DALMACIJA Q88, when the system processes it, then the vessel details show vessel name DALMACIJA, IMO number 9528134, capacity 53,109 m3 and class society Bureau Veritas.
  - Given a Q88 whose capacity cannot be read, when the system processes it, then the capacity is shown as not found and is not filled with a guessed value.
- **Assumptions:**
  - Default for Q-S3-F01-2: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user. So 'MT DALMACIJA' matches 'Dalmacija', but 'VSL' alone is not matched and a user links that email by hand.
- **Open questions:**
  - Q-S3-F01-2: How should a follow-up email be linked when it writes the vessel name in a different form (sample: 'MT DALMACIJA', 'Dalmacija') or calls it only 'VSL'?

### S3-F01 | Key field | Field | in build: Yes P0
> Vessel Name (Unique Identifier) [Primary key for linking all related communications]

- **Requirement:** The system shall capture the vessel name as the unique identifier used to link every related communication to the vessel record.
- **Business rules:**
  - Vessel Name is the primary key for linking all related communications. (S3-F01)
  - Vessel name is the unique key that links follow-up emails to the vessel record. (PM R5)
- **Exceptions:**
  - Follow-up emails write the name differently ('MT DALMACIJA', 'Dalmacija', 'VSL'). - Open question Q-S3-F01-2
  - Two live trades on the same vessel (co-loading). - Open question Q-S3-F01-1
  - A substitute vessel is nominated ('obn or sub'). - The substitute is a new nomination (PM section 6 Step 3).
- **Acceptance criteria:**
  - Given the sample Q88, when the system processes it, then the vessel name DALMACIJA is captured on the vessel record.
  - Given two live trades on the same vessel, when a follow-up email names only the vessel, then the system does not pick one of the trades on its own while Q-S3-F01-1 is open.
- **Assumptions:**
  - Vessel name appears consistently in follow-up emails (S3-M02)
  - Default for Q-S3-F01-1: The system links on its own only when exactly one open trade has that vessel; otherwise the user picks the trade from the unlinked list, where the candidate trades are shown. A voyage that a user has closed is never a candidate.
  - Default for Q-S3-F01-2: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user. So 'MT DALMACIJA' matches 'Dalmacija', but 'VSL' alone is not matched and a user links that email by hand.
- **Open questions:**
  - Q-S3-F01-1: When two live trades use the same vessel (co-loading), or the same vessel is used again on a later voyage, how should a follow-up email that names only the vessel be linked to the right trade?
  - Q-S3-F01-2: How should a follow-up email be linked when it writes the vessel name in a different form (sample: 'MT DALMACIJA', 'Dalmacija') or calls it only 'VSL'?
- **Conflicts:** S3-M02 and P-M18 assume the vessel name appears consistently; the sample emails write it in different forms (PM section 6 Step 3). No source settles how variants are matched: Q-S3-F01-2.

### S3-F02 | Key field | Field | in build: Yes P0
> IMO Number [Vessel registry]

- **Requirement:** The system shall capture the vessel's IMO number from the Q88 (vessel registry) and show it on the compliance checklist.
- **Business rules:**
  - IMO Number is a key field (vessel registry). (S3-F02)
  - The Q88 gives IMO number and name in section 1.2. (PM section 6 Step 3)
  - The 9 June scope names IMO among the compliance items. (PM section 9 Q7)
- **Exceptions:**
  - The IMO number in the nomination email and in the Q88 differ. - Open question Q-S3-A04-1
- **Acceptance criteria:**
  - Given the sample Q88, when the system processes it, then the IMO number 9528134 is shown on the checklist.
  - Given a Q88 with no IMO number found, when the checklist runs, then the IMO line is flagged as not found.
- **Assumptions:**
  - Default for Q7: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class. Vessel age and demurrage limits exist as admin settings that start empty; while a setting is empty, its line shows 'check by hand'.
  - Default for Q-S3-A04-1: The check compares both the nomination email against the Q88 (vessel name and IMO number) and the vessel against the contract (quantity against capacity, and discharge port). Each difference is flagged for the user; none is corrected by the system.
- **Open questions:**
  - Q7: Which compliance checks are in the build? The 9 June scope names IMO, capacity, insurance, class. The v10 deck adds age (over 30 rejected, 20 to 30 flagged) and a demurrage ratio of 1.25. Earlier vendor testing added last-cargo compatibility.
  - Q-S3-A04-1: Which values does the 'mismatch' check compare: the nomination email against the Q88 (for example vessel name and IMO number), the vessel against the contract (for example quantity and ports), or both?

### S3-F03 | Key field | Field | in build: Yes P0
> Insurance Status [Valid / Expired]

- **Requirement:** The system shall capture the vessel's insurance details from the Q88 and set the Insurance Status to Valid or Expired.
- **Business rules:**
  - Insurance Status is Valid or Expired. (S3-F03)
  - The compliance checklist flags expired items. (PM R6)
  - The Q88 gives the P&I club (1.14) with its pollution cover expiry date (1.15) and the hull and machinery insurer (1.16). (PM section 6 Step 3)
- **Exceptions:**
  - The cover expires during the voyage. - Open question Q8
  - Several insurances are listed. - Open question Q-S3-F03-1
- **Acceptance criteria:**
  - Given the sample Q88, when the system processes it, then the P&I cover expiry date 20 Feb 2026 is captured and the status is set against the date that Q8 defines.
  - Given an insurance expiry date before the date that Q8 defines, when the checklist runs, then the Insurance Status is Expired and the line is flagged.
- **Assumptions:**
  - Default for Q8: Approved class societies are an admin list that starts empty (empty means 'check by hand'), and insurance counts as expired when its expiry date is before the vessel ETA, or before today when there is no ETA.
  - Default for Q-S3-F03-1: Both the P&I club cover and the hull and machinery insurance are checked, and the insurance line is flagged if either is expired (by the Q8 rule) or missing.
- **Open questions:**
  - Q8: Which class societies are approved? Against which date is insurance "expired" judged (today, ETA, end of discharge)?
  - Q-S3-F03-1: Which insurance decides the Insurance Status: the P&I club cover (Q88 sections 1.14 and 1.15), the hull and machinery insurance (Q88 section 1.16), or both?

### S3-F04 | Key field | Field | in build: Yes P0
> Cargo Capacity [MT / m3]

- **Requirement:** The system shall capture the vessel's cargo capacity (MT or cubic metres) from the Q88 and show it on the compliance checklist.
- **Business rules:**
  - Cargo Capacity is captured in MT or cubic metres. (S3-F04)
  - The 9 June scope names capacity among the compliance items. (PM section 9 Q7)
  - Capacity is verified today by hand. (S3-W05)
- **Exceptions:**
  - The Q88 gives capacity in cubic metres and the contract quantity is in MT. - Open question Q-S3-F04-1
- **Acceptance criteria:**
  - Given the sample Q88, when the system processes it, then the capacity 53,109 m3 is captured with its unit.
  - Given a Q88 whose capacity is not found, when the checklist runs, then the capacity line is flagged as not found.
- **Assumptions:**
  - Default for Q-S3-F04-1: The capacity check compares only figures in the same unit, and shows 'check by hand' when the Q88 gives cubic metres only. The system does not convert between cubic metres and MT, because no source gives a density. A cargo capacity in MT is compared with the contract quantity plus its tolerance; otherwise both figures are shown and the user decides.
  - Default for Q7: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class. Vessel age and demurrage limits exist as admin settings that start empty; while a setting is empty, its line shows 'check by hand'.
- **Open questions:**
  - Q-S3-F04-1: The Q88 gives tank capacity in cubic metres and the contract gives quantity in MT. What should the capacity check compare, and how are the two units brought together?
  - Q7: Which compliance checks are in the build? The 9 June scope names IMO, capacity, insurance, class. The v10 deck adds age (over 30 rejected, 20 to 30 flagged) and a demurrage ratio of 1.25. Earlier vendor testing added last-cargo compatibility.

### S3-F05 | Key field | Field | in build: Yes P0
> Classification Society [Society name]

- **Requirement:** The system shall capture the vessel's classification society from the Q88 and show it on the compliance checklist.
- **Business rules:**
  - Classification Society is captured as the society name. (S3-F05)
  - The 9 June scope names class among the compliance items. (PM section 9 Q7)
- **Exceptions:**
  - The class society is not on an approved list. - Open question Q8
- **Acceptance criteria:**
  - Given the sample Q88, when the system processes it, then the class society Bureau Veritas is shown on the checklist.
  - Given Q8 is not answered, when the checklist runs, then the class line shows the society name and is not passed or failed against an assumed list.
- **Assumptions:**
  - Default for Q8: Approved class societies are an admin list that starts empty (empty means 'check by hand'), and insurance counts as expired when its expiry date is before the vessel ETA, or before today when there is no ETA.
- **Open questions:**
  - Q8: Which class societies are approved? Against which date is insurance "expired" judged (today, ETA, end of discharge)?

### S3-F06 | Key field | Field | in build: Yes P0
> Discharge Port [Port code]

- **Requirement:** The system shall capture the discharge port for the vessel from the nomination and keep it on the vessel record.
- **Business rules:**
  - Discharge Port is captured as a port code. (S3-F06)
  - Discharge port is taken 'From Contract' for the LC. (S5-F15)
- **Exceptions:**
  - A follow-up email reports a port change. - Open question Q-S3-A06-2
  - The document gives a port name, not a code. - Open question Q-S3-F06-1
- **Acceptance criteria:**
  - Given the sample nomination, when the system processes it, then the destination Kandla is captured as the discharge port.
  - Given a follow-up email with a port change, when the system reads it, then the change is shown on the vessel timeline.
- **Assumptions:**
  - Default for Q-S3-F06-1: The port is stored as written in the document. The user selects the matching port from the port master kept by the admin, and the port code is the one in that master. No outside port code list is loaded.
  - Default for Q-S3-A06-2: The change is shown on the vessel timeline and flagged. The discharge port on the vessel record changes only when a user accepts the change, and the earlier value is kept in the history.
- **Open questions:**
  - Q-S3-F06-1: The field note says 'Port code', but the samples give the port name ('Kandla'). Which port code list should be used?
  - Q-S3-A06-2: When a follow-up email reports a port change, should the system update the discharge port on the vessel record, or only show the change on the timeline for the user?

### S3-F07 | Key field | Field | in build: Yes P0
> Discharged Quantity (MT) [Per discharge event]

- **Requirement:** The system shall capture the discharged quantity in MT for each discharge event reported in follow-up emails and keep each event on the vessel record.
- **Business rules:**
  - Discharged Quantity is captured in MT per discharge event. (S3-F07)
  - Supplier-wise statistics include quantity discharged. (S6-A03)
- **Exceptions:**
  - One discharge email reports quantities for two trades on the same vessel. - Open question Q-S3-F01-1
  - The outturn shows a shortage against the Bill of Lading quantity. - Outturn and debit notes are after the LC application and not in the build (PM section 7.1 A14).
- **Acceptance criteria:**
  - Given two follow-up emails each reporting a discharge quantity for the vessel, when the system reads them, then two discharge events with their quantities are on the vessel record.
  - Given a discharge email that cannot be linked to a vessel, when processing ends, then its quantity is not added to any vessel.
- **Assumptions:**
  - All discharge communications come to the configured mailbox (S3-M03)
  - Default for Q-S3-F01-1: The system links on its own only when exactly one open trade has that vessel; otherwise the user picks the trade from the unlinked list, where the candidate trades are shown. A voyage that a user has closed is never a candidate.
  - Default for Q-S3-A06-1: It goes to the 'unlinked' list, where a user links it to a vessel and trade by hand or marks it as not relevant. Nothing is deleted.
- **Open questions:**
  - Q-S3-F01-1: When two live trades use the same vessel (co-loading), or the same vessel is used again on a later voyage, how should a follow-up email that names only the vessel be linked to the right trade?
  - Q-S3-A06-1: When a follow-up email cannot be linked to a vessel by its name, what should happen to it (for example a list of unlinked emails for a user to link by hand)?

### S3-F08 | Key field | Field | in build: Yes P0
> ETA / ETD Updates [Date / time stamps]

- **Requirement:** The system shall capture each ETA and ETD update from follow-up emails with its date and time, and keep every update on the vessel timeline.
- **Business rules:**
  - ETA and ETD updates are captured as date and time stamps. (S3-F08)
  - The UI shows a consolidated vessel timeline. (S3-A07)
- **Exceptions:**
  - Two emails give different ETAs. - Each update is kept with its email time on the timeline (S3-A07).
  - The ETA is used to judge on-time or delayed delivery. - Open question Q15
- **Acceptance criteria:**
  - Given two ETA updates for the same vessel, when the system reads them, then both are on the timeline with their dates and times.
  - Given an ETA update that cannot be linked to a vessel, when processing ends, then it is not added to any timeline.
- **Assumptions:**
  - Default for Q15: On time means the vessel ETD (or the first load date) is on or before the last day of the contract shipment period. Any later date counts as delayed.
  - Default for Q16: Not built. No LC opening deadline is shown.
- **Open questions:**
  - Q15: Which "on-time vs delayed" measure does supplier statistics use (shipment date against shipment period, or discharge against ETA)?
  - Q16: Should the build show an LC opening deadline per trade (the contract ties it to the seller's shipment advice and the vessel's ETA at the load port; Emami's vessel tracker has an "LC Opening Deadline" column)?

### S3-F09 | Key field | Field | in build: Yes P0
> Linked Trade ID / Contract Ref [Foreign keys]

- **Requirement:** The system shall link the vessel record to its trade and contract (Linked Trade ID and Contract Ref), so that the vessel, the LC lines and the LC point to the same contract.
- **Business rules:**
  - Linked Trade ID and Contract Ref are foreign keys. (S3-F09)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The nomination arrives before the contract. - Open question Q6
  - The nomination carries no contract reference. - Open question Q-S3-F09-1
- **Acceptance criteria:**
  - Given the sample nomination with 'Ref Ctr 20431600' and a contract 520/20431600 in the system, when the system processes it, then the link to that contract is proposed for the user to check.
  - Given a nomination with no contract in the system, when the system processes it, then the vessel record has no contract link and none is guessed.
- **Assumptions:**
  - Default for Q-S3-F09-1: The contract reference in the nomination email is the first key, then the TC number in the subject or body (as for Q3), and otherwise a user links the nomination by hand from the unlinked list.
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q-S3-F09-1: Is the contract reference in the nomination email (sample 'Ref Ctr 20431600') the key that links a nomination to its contract and trade, and what links it when the reference is missing?
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?

### S3-A01 | Expected automation | Requirement | in build: Yes P0
> System reads the defined email box for vessel nomination & related emails.

- **Requirement:** The system shall read the shared trade mailbox for vessel nominations and related follow-up emails and identify each as a nomination or a follow-up.
- **Business rules:**
  - The system reads the defined email box for vessel nomination and related emails. (S3-A01)
  - The trade mailbox is the single entry point. (PM R1)
  - Mail is read through Microsoft Graph; no IMAP. (D19)
- **Exceptions:**
  - The nomination arrives before the contract. - Open question Q6
  - A substitute vessel is nominated. - The substitute is a new nomination (PM section 6 Step 3).
  - The email cannot be identified. - Open question Q-S1-A01-1
- **Acceptance criteria:**
  - Given the sample nomination email, when the system reads the mailbox, then it is identified as a vessel nomination.
  - Given an ETA update email for an approved vessel, when the system reads it, then it is identified as a follow-up and not as a new nomination.
- **Assumptions:**
  - All discharge communications come to the configured mailbox (S3-M03)
  - A single recipient mailbox is a prerequisite (P-M13)
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?

### S3-A02 | Expected automation | Requirement | in build: Yes P0
> Extract details from email body and attachments (Q88 PDF).

- **Requirement:** The system shall extract the vessel details from the nomination email body and the attached Q88, and show them for the user to review.
- **Business rules:**
  - Extract details from email body and attachments (Q88 PDF). (S3-A02)
  - Vessel particulars come from the Q88 or nomination; D12 adds that they are entered by hand (see conflicts). (D12)
  - Extraction uses Azure OpenAI GPT-4o with JSON-schema output. (D19)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Exceptions:**
  - The Q88 is a Word file, not a PDF. - Open question Q-S3-A02-2
  - A Q88 field is not found. - Shown to the user as not found (PM R3).
- **Acceptance criteria:**
  - Given the sample nomination and Q88, when the system extracts them, then the vessel name, IMO number, capacity, insurance details, class society, discharge port and contract reference are shown for review.
  - Given a Q88 field that cannot be read, when the review screen opens, then the field is shown as not found and is not filled with a guessed value.
  - Given a file the system cannot read, or a scan while the reading service is down, when a user uploads it for a vessel, then the file is stored and the user enters the fields by hand; only programs and web pages are refused.
- **Assumptions:**
  - Vessel documents are standardized Q88 format (S3-M01)
  - Default for Q-S3-A02-1: The system fills the vessel fields from the nomination and the Q88 as a proposal, and the user confirms or edits every field by hand before Step 3 can be approved. This meets D12 ('entered by hand') and scope line S3-A02.
  - Default for Q-S3-A02-2: The system accepts the Q88 as a Word file, a digital PDF or a scanned PDF (scanned files are read under D17). Any other file is stored, and the user enters the vessel fields by hand.
- **Open questions:**
  - Q-S3-A02-1: D12 (Final) says vessel particulars from the Q88 or nomination are entered by hand, while scope line S3-A02 says the system extracts them from the email body and the Q88. Which applies to the 9 June build?
  - Q-S3-A02-2: Does the Q88 always arrive as a Word file (as in the sample), or also as a digital or scanned PDF?
- **Conflicts:** D12 (Final) says vessel particulars from the Q88 or nomination are entered by hand; scope line S3-A02 says the system extracts them. D21 (Final) makes the 9 June full scope the build basis, which points to extraction, but this row does not settle it: Q-S3-A02-1. Also, S3-A02 says 'Q88 PDF' while the sample Q88 is a Word file (PM section 6 Step 3): Q-S3-A02-2.

### S3-A03 | Expected automation | Requirement | in build: Yes P0
> UI shows trade, nominated vessel, and compliance checklist.

- **Requirement:** The system shall show on one screen the trade, the nominated vessel and its compliance checklist.
- **Business rules:**
  - UI shows trade, nominated vessel and compliance checklist. (S3-A03)
  - Fresh production screen designs are made for the user screens. (D20)
- **Exceptions:**
  - The vessel is not linked to a trade yet. - Open question Q6
  - The vessel is already loading, so the LC is urgent. - Open question Q16
- **Acceptance criteria:**
  - Given a nomination linked to a confirmed contract, when the user opens it, then the trade terms, the vessel details and each checklist line with its result are shown together.
  - Given a nomination with no linked trade, when the user opens it, then the screen shows that no trade is linked.
- **Assumptions:**
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
  - Default for Q16: Not built. No LC opening deadline is shown.
- **Open questions:**
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?
  - Q16: Should the build show an LC opening deadline per trade (the contract ties it to the seller's shipment advice and the vessel's ETA at the load port; Emami's vessel tracker has an "LC Opening Deadline" column)?
- **Conflicts:** P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. D20 wins for the build.

### S3-A04 | Expected automation | Requirement | in build: Yes P0
> System validates compliance rules and flags mismatch / expired items.

- **Requirement:** The system shall run the compliance checks the 9 June scope names (IMO number, capacity, insurance and class society) and flag mismatched and expired items. Limits and lists come only from Emami.
- **Business rules:**
  - The system validates compliance rules and flags mismatch and expired items. (S3-A04)
  - The compliance checklist flags mismatched and expired items; the user approves the vessel. (PM R6)
  - The 9 June scope names IMO, capacity, insurance and class as compliance items. (PM section 9 Q7)
- **Exceptions:**
  - Vessel age and demurrage rules from Emami's v10 deck. - Open question Q7
  - Which class societies are approved and against which date insurance is judged. - Open question Q8
  - What a 'mismatch' compares. - Open question Q-S3-A04-1
- **Acceptance criteria:**
  - Given a Q88 whose insurance has expired against the date that Q8 defines, when the checklist runs, then the insurance item is flagged as expired.
  - Given the administrator has not set a vessel-age limit, a demurrage limit or a list of approved class societies, when the checklist runs, then each of those lines shows 'check by hand' and needs a reason; no demurrage-ratio or last-cargo rule is applied.
  - Given a nomination whose values differ in a way Q-S3-A04-1 defines as a mismatch, when the checklist runs, then the item is flagged as a mismatch.
  - Given one ship nominated for two contracts, when the second nomination arrives, then the vessel record of the first contract does not change.
- **Assumptions:**
  - Default for Q7: Only the four checks in the 9 June scope are built: IMO number, capacity, insurance and class. Vessel age and demurrage limits exist as admin settings that start empty; while a setting is empty, its line shows 'check by hand'.
  - Default for Q8: Approved class societies are an admin list that starts empty (empty means 'check by hand'), and insurance counts as expired when its expiry date is before the vessel ETA, or before today when there is no ETA.
  - Default for Q-S3-A04-1: The check compares both the nomination email against the Q88 (vessel name and IMO number) and the vessel against the contract (quantity against capacity, and discharge port). Each difference is flagged for the user; none is corrected by the system.
  - Default for Q-S3-F03-1: Both the P&I club cover and the hull and machinery insurance are checked, and the insurance line is flagged if either is expired (by the Q8 rule) or missing.
  - Default for Q-S3-F04-1: The capacity check compares only figures in the same unit, and shows 'check by hand' when the Q88 gives cubic metres only. The system does not convert between cubic metres and MT, because no source gives a density. A cargo capacity in MT is compared with the contract quantity plus its tolerance; otherwise both figures are shown and the user decides.
- **Open questions:**
  - Q7: Which compliance checks are in the build? The 9 June scope names IMO, capacity, insurance, class. The v10 deck adds age (over 30 rejected, 20 to 30 flagged) and a demurrage ratio of 1.25. Earlier vendor testing added last-cargo compatibility.
  - Q8: Which class societies are approved? Against which date is insurance "expired" judged (today, ETA, end of discharge)?
  - Q-S3-A04-1: Which values does the 'mismatch' check compare: the nomination email against the Q88 (for example vessel name and IMO number), the vessel against the contract (for example quantity and ports), or both?
  - Q-S3-F03-1: Which insurance decides the Insurance Status: the P&I club cover (Q88 sections 1.14 and 1.15), the hull and machinery insurance (Q88 section 1.16), or both?
  - Q-S3-F04-1: The Q88 gives tank capacity in cubic metres and the contract gives quantity in MT. What should the capacity check compare, and how are the two units brought together?
- **Conflicts:** Emami's v10 deck adds vessel age (over 30 years rejected, 20 to 30 flagged) and a demurrage risk ratio of 1.25 that the 9 June scope does not state; earlier vendor testing added last-cargo compatibility (PM section 6 Step 3, section 9 Q7). The 9 June scope (D21) wins for the build; the extra rules are not built unless Emami confirms them under Q7.

### S3-A05 | Expected automation | Requirement | in build: Yes P0
> User approves vessel.

- **Requirement:** The system shall let the user approve the vessel, or record that it is not accepted, and record who decided and when. The final LC documents wait for this approval.
- **Business rules:**
  - User approves vessel. (S3-A05)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
  - Every action is in the audit trail. (PM R17)
  - The time from vessel approval to LC pack approved is measured from audit trail timestamps. (PM section 10)
- **Exceptions:**
  - The checklist has flagged items. - Open question Q-S3-A05-1
  - The vessel is rejected. - The user asks the seller for a substitute vessel outside the system (PM section 5).
- **Acceptance criteria:**
  - Given a vessel with a clean checklist, when the user approves it, then the vessel is approved and the audit trail records the user and the time.
  - Given a vessel that is not approved yet, when a user asks for the final LC documents, then the system refuses and names Step 3.
- **Assumptions:**
  - Default for Q-S3-A05-1: A user may approve a vessel with flagged or 'check by hand' lines, but only after giving a reason for each such line. The reasons are kept in the audit trail. No second approval is needed.
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q-S3-A05-1: May a user approve a vessel that has flagged (mismatched or expired) items? If so, must the user give a reason, and is any other approval needed?
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?

### S3-A06 | Expected automation | Requirement | in build: Yes P0
> System auto-monitors mailbox for follow-up emails and uses Vessel Name as the unique identifier to auto-link discharge details, quantities, ETA/ETD updates to the original vessel record.

- **Requirement:** The system shall watch the mailbox for follow-up emails and use the vessel name to link discharge details, discharge quantities, and ETA and ETD updates to the original vessel record.
- **Business rules:**
  - The system auto-monitors the mailbox for follow-up emails and uses Vessel Name as the unique identifier to auto-link them to the original vessel record. (S3-A06)
  - Vessel name is the unique key that links follow-up emails to the vessel record. (PM R5)
  - Emails not linked to any record are measured. (PM section 10)
- **Exceptions:**
  - The vessel name is written differently. - Open question Q-S3-F01-2
  - Two live trades on the same vessel. - Open question Q-S3-F01-1
  - No vessel matches the email. - Open question Q-S3-A06-1
  - The email reports a port change. - Open question Q-S3-A06-2
- **Acceptance criteria:**
  - Given a follow-up email naming an approved vessel exactly as on its record, when the system reads it, then the email and its extracted updates are linked to that vessel record.
  - Given a follow-up email naming a vessel with no record, when processing ends, then it is not linked and is counted as unlinked.
  - Given a follow-up email naming a vessel used by two live trades, when processing ends, then the system does not link it to one trade on its own while Q-S3-F01-1 is open.
- **Assumptions:**
  - Vessel name appears consistently in follow-up emails (S3-M02)
  - All discharge communications come to the configured mailbox (S3-M03)
  - Default for Q-S3-F01-1: The system links on its own only when exactly one open trade has that vessel; otherwise the user picks the trade from the unlinked list, where the candidate trades are shown. A voyage that a user has closed is never a candidate.
  - Default for Q-S3-F01-2: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user. So 'MT DALMACIJA' matches 'Dalmacija', but 'VSL' alone is not matched and a user links that email by hand.
  - Default for Q-S3-A06-1: It goes to the 'unlinked' list, where a user links it to a vessel and trade by hand or marks it as not relevant. Nothing is deleted.
  - Default for Q-S3-A06-2: The change is shown on the vessel timeline and flagged. The discharge port on the vessel record changes only when a user accepts the change, and the earlier value is kept in the history.
- **Open questions:**
  - Q-S3-F01-1: When two live trades use the same vessel (co-loading), or the same vessel is used again on a later voyage, how should a follow-up email that names only the vessel be linked to the right trade?
  - Q-S3-F01-2: How should a follow-up email be linked when it writes the vessel name in a different form (sample: 'MT DALMACIJA', 'Dalmacija') or calls it only 'VSL'?
  - Q-S3-A06-1: When a follow-up email cannot be linked to a vessel by its name, what should happen to it (for example a list of unlinked emails for a user to link by hand)?
  - Q-S3-A06-2: When a follow-up email reports a port change, should the system update the discharge port on the vessel record, or only show the change on the timeline for the user?

### S3-A07 | Expected automation | Requirement | in build: Yes P0
> UI shows consolidated vessel timeline (nomination to discharge events to completion).

- **Requirement:** The system shall show one timeline per vessel, from nomination through the discharge events to completion, built from the linked emails.
- **Business rules:**
  - UI shows consolidated vessel timeline (nomination, discharge events, completion). (S3-A07)
  - Fresh production screen designs are made for the user screens. (D20)
- **Exceptions:**
  - What marks completion. - Open question Q-S3-A07-1
  - ETA updates conflict. - Each update is kept with its date and time (S3-F08).
- **Acceptance criteria:**
  - Given a vessel with a nomination, two ETA updates and one discharge quantity, when the user opens the timeline, then all four events are shown in date order.
  - Given a vessel with no follow-up emails yet, when the user opens the timeline, then only the nomination is shown.
- **Assumptions:**
  - Default for Q-S3-A07-1: A user closes the voyage by hand; the system never marks a voyage complete on its own. The timeline shows the discharge events and their total to help the user decide.
  - Default for Q15: On time means the vessel ETD (or the first load date) is on or before the last day of the contract shipment period. Any later date counts as delayed.
- **Open questions:**
  - Q-S3-A07-1: What event marks 'completion' on the vessel timeline (for example the last discharge quantity, a final outturn, or the user closing the voyage)?
  - Q15: Which "on-time vs delayed" measure does supplier statistics use (shipment date against shipment period, or discharge against ETA)?
- **Conflicts:** P-M07 says the prototype design is the final design; D20 (Final) says the 9 June prototype screens are not approved and fresh production screens are designed. D20 wins for the build.

### S3-X01 | Exclusion | Exclusion | in build: No P2
> External vessel tracking API (deferred)

- **Requirement:** The system shall not call an external vessel tracking API. The scope marks it as deferred, so the vessel record should leave room for it later.
- **Business rules:**
  - External vessel tracking API is excluded (deferred). (S3-X01)
  - Third-party vessel API for live data is excluded. (P-X21)
- **Acceptance criteria:**
  - Given an approved vessel, then the system offers no data from an external vessel tracking service; ETA and discharge data come only from emails.
- **Exclusions:**
  - External vessel tracking API (S3-X01)
  - Third-party vessel API for live data (P-X21)

### S3-X02 | Exclusion | Exclusion | in build: No P2
> AIS / live position tracking

- **Requirement:** The system shall not show AIS or live vessel position data.
- **Business rules:**
  - AIS and live position tracking are excluded. (S3-X02)
  - AIS or live vessel position tracking is excluded. (P-X06)
- **Acceptance criteria:**
  - Given an approved vessel, then the system offers no map, AIS feed or live position for it.
- **Exclusions:**
  - AIS / live position tracking (S3-X02, P-X06)

### S3-X03 | Exclusion | Exclusion | in build: No P2
> Port authority integration

- **Requirement:** The system shall not integrate with any port authority system.
- **Business rules:**
  - Port authority integration is excluded. (S3-X03)
  - Port authority integration is excluded. (P-X06)
- **Acceptance criteria:**
  - Given a vessel's discharge port, then the system offers no data read from or sent to a port authority system.
- **Exclusions:**
  - Port authority integration (S3-X03, P-X06)

### S3-M01 | Assumption | Assumption | in build: Yes 
> Vessel documents are standardized Q88 format

- **Requirement:** The build relies on vessel particulars arriving as a standard Q88. What the system does when they do not is not stated in any source: Q-S3-M01-1.
- **Business rules:**
  - Vessel documents are standardized Q88 format. (S3-M01)
  - The sample Q88 is the INTERTANKO standard tanker questionnaire, version 6. (PM section 6 Step 3)
  - The share of extracted fields the user had to edit is measured per document type and supplier. (PM section 10)
- **Exceptions:**
  - The vessel document is not a standard Q88. - Open question Q-S3-M01-1
- **Acceptance criteria:**
  - Given the nominations processed during UAT, when the edit share for Q88 documents is reported per supplier, then the team can see whether the Q88 format held.
- **Assumptions:**
  - Vessel documents are standardized Q88 format (S3-M01)
  - Default for Q-S3-M01-1: The system reads the document in the same way and marks every field it cannot find. The user fills or corrects those fields by hand before the vessel can be approved.
  - Default for Q-S3-A02-2: The system accepts the Q88 as a Word file, a digital PDF or a scanned PDF (scanned files are read under D17). Any other file is stored, and the user enters the vessel fields by hand.
- **Open questions:**
  - Q-S3-M01-1: When the vessel particulars do not come as a standard Q88 (for example another questionnaire version or a free-form particulars sheet), what should the system do?
  - Q-S3-A02-2: Does the Q88 always arrive as a Word file (as in the sample), or also as a digital or scanned PDF?

### S3-M02 | Assumption | Assumption | in build: Yes 
> Vessel name appears consistently in subject/body of follow-up emails

- **Requirement:** The build relies on the vessel name appearing in the subject or body of follow-up emails, as the linking key. The samples show the name in different forms, so how variants are matched is open: Q-S3-F01-2.
- **Business rules:**
  - Vessel name appears consistently in subject or body of follow-up emails. (S3-M02)
  - Vessel name appears consistently and is used as the unique identifier for auto-linking. (P-M18)
  - Emails not linked to any record are measured. (PM section 10)
- **Exceptions:**
  - Follow-up emails write the name as 'MT DALMACIJA', 'Dalmacija' or 'VSL'. - Open question Q-S3-F01-2
- **Acceptance criteria:**
  - Given the follow-up emails processed during UAT, when the count of unlinked emails is reported, then the team can see whether the vessel name appeared consistently enough to link them.
- **Assumptions:**
  - Vessel name appears consistently in follow-up emails (S3-M02, P-M18)
  - Default for Q-S3-F01-2: A follow-up email links on its own only on an exact vessel name match, ignoring case, spaces and a leading 'MT' or 'MV'; every other form goes to the unlinked list for a user. So 'MT DALMACIJA' matches 'Dalmacija', but 'VSL' alone is not matched and a user links that email by hand.
- **Open questions:**
  - Q-S3-F01-2: How should a follow-up email be linked when it writes the vessel name in a different form (sample: 'MT DALMACIJA', 'Dalmacija') or calls it only 'VSL'?
- **Conflicts:** S3-M02 and P-M18 assume the vessel name appears consistently; the sample follow-up emails write it in different forms (PM section 6 Step 3). The assumption is at risk; no source settles matching.

### S3-M03 | Assumption | Assumption | in build: Yes 
> All discharge communications come to the configured mailbox

- **Requirement:** The build relies on all discharge communications reaching the configured trade mailbox. A discharge email sent elsewhere is not seen by the system; how to bring it in is open: Q-S3-M03-1.
- **Business rules:**
  - All discharge communications come to the configured mailbox. (S3-M03)
  - All discharge-related communications come to the same configured mailbox as nominations. (P-M19)
  - The trade mailbox is the single entry point. (PM R1)
- **Exceptions:**
  - A discharge email reaches a personal mailbox. - Open question Q-S3-M03-1
- **Acceptance criteria:**
  - Given a voyage handled during UAT, when its vessel timeline is compared with Emami's vessel tracker for that voyage, then every discharge update in the tracker is also on the timeline.
- **Assumptions:**
  - All discharge communications come to the configured mailbox (S3-M03, P-M19)
  - Default for Q-S3-M03-1: Yes. A user may forward it to the trade mailbox. The system keeps the forwarded email as it is and uses the original sender and date when it can read them from the forwarded content; otherwise it uses the forward date and flags the event. A user confirms the link.
- **Open questions:**
  - Q-S3-M03-1: When a discharge email reaches a personal mailbox instead of the trade mailbox, may the user forward it to the trade mailbox for linking, and should the system then use the original sender and date from the forwarded email?

## Step 4: Financing Quotation (Treasury Bank Allocation)

### S4-O01 | Business objective | Objective | in build: Yes P0
> Capture treasury team's bank-wise allocation decisions and obtain financing quotations from multiple banks BEFORE initiating LC application. Generates funding codes and confirmation cost data required by the LC step.

- **Requirement:** The system shall read finance's LC plan, link its lines to the trades, get the funding quote of each line by email, and hold the bank, quantity, rates and funding code for the LC step. No final LC document shall be made before finance gives the go-ahead.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - Step 4 is part of the build; its content was changed by decisions D31 to D35 and D40 to D43. (D21)
- **Exceptions:**
  - A bank declines or quotes only part of a line. - A user changes the line until it is given to the bank (S4-A06). Its go-ahead is removed (Q-S4-A06-2).
- **Acceptance criteria:**
  - Given finance emails its LC plan as Excel, when the email arrives, then every line of it is on the LC plan screen with its bank, quantity, value, LC date and payment type, and nobody typed it.
  - Given an LC line without the go-ahead of finance, when a user asks for its LC documents, then the system refuses and says that the go-ahead is missing.
- **Assumptions:**
  - Bank list and RFQ templates are pre-configured by the client (S4-M01, P-M14).
  - Default for Q-S4-A03-1: Finance asks the banks from the system: it chooses the LC lines, the bank and the parts, sees the email and sends it (decision D35). A quote has up to three parts (confirmation, interim funding and RA funding), each possibly from a different bank (decision D34). An administrator can switch this off; then the system asks the finance address for the quote, and finance gets it outside the system.
  - Default for Q-S4-F03-1: The funding code is recorded as finance or the bank writes it and is never created by the system. It is read from the quote email or typed, as free text with no fixed format. A line can get the go-ahead without one, because the three-part quote of 18 December 2026 does not name it.
  - Default for Q-S4-A06-2: Nothing is sent to a bank by itself. When the terms of a line change, its go-ahead is removed, the open requests to banks are closed, and finance can ask again for the new terms.
- **Open questions:**
  - Q-S4-A03-1: Which banks receive an RFQ? The scope sends one RFQ to each bank in Treasury's allocation. In the real sample, the confirmation quote came from the seller's nominated confirming bank and the funding quote from a London reimbursing bank (process map section 7, A1). Is the bank in the allocation the issuing bank, the confirming bank or the reimbursing bank, and does one allocation line need more than one quote?
  - Q-S4-F03-1: What is the funding code in Emami's process, which document carries it (the quote email, a separate Funding Code Confirmation, or another letter), and what does a real one look like? The scope shows only the example 'FC-XXXX'.
  - Q-S4-A06-2: When a bank declines or quotes for only part of its allocation, Treasury changes the split. Should the system then send a new RFQ to any bank whose quantity was added or changed?
- **Conflicts:** The objective S4-O01 says this step "generates funding codes"; field S4-F03 says the funding code is bank-issued. For the build, S4-F03 wins: the system captures the funding code from the bank and never creates one.

### S4-W01 | Current workflow | Manual step replaced | in build: Yes P0
> Trade team forwards approved contract & vessel nomination to Treasury team

- **Requirement:** Instead of the Trade team forwarding the approved contract and vessel nomination by email, the system shall show finance every trade with its LC lines at any time, also while Steps 1 to 3 are open.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The vessel nomination arrives, and is approved, before the contract is confirmed (sample: nomination 14 Aug, signed contract 18 Aug). - Open question Q-S4-A01-1
- **Acceptance criteria:**
  - Given a trade whose Step 1, 2 or 3 is still open, when finance opens it, then finance can link LC lines, record the quote and give the go-ahead.
  - Given the same trade, when a user asks for the final LC documents, then the system refuses and names the step that is still open.
- **Assumptions:**
  - Default for Q-S4-A01-1: No Financing Request is created. The financing of a trade is its LC lines, and finance works on them at any time, also while Steps 1 to 3 are open (decisions D31 and D33). Only the final LC documents wait for Steps 2 and 3.
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
- **Open questions:**
  - Q-S4-A01-1: The scope creates the Financing Request when the vessel is approved (S4-A01), but the current workflow sends the approved contract and vessel together (S4-W01), and a nomination can arrive before the contract. If the vessel is approved before the contract is confirmed, should the Financing Request be created at once, or only when both are approved?
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?
- **Conflicts:** The scope says the approved contract and vessel are passed on before financing starts. Decision D33 (Final, meeting of 18 December 2026) changed this. D33 wins for the build.

### S4-W02 | Current workflow | Manual step replaced | in build: Yes P0
> Treasury reviews and decides bank-wise quantity allocation (e.g., 3,000 / 4,000 / 3,000 MT split across three banks)

- **Requirement:** Finance shall still decide which bank opens which LC, in its own Excel plan. The system shall read the plan, link its lines to trades, and check that the lines of a trade are within the contract quantity plus or minus its tolerance.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - A line can change in every value until the application is given to the bank; then it is locked. Every change is in the history. (D32)
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
  - Banks are taken from the Bank Master pre-configured by the client. (P-M14)
- **Exceptions:**
  - The contract has a 2% more-or-less tolerance, so the split could be above or below the contract quantity. - Open question Q9
  - The contract is shipped on more than one vessel. - Open question Q-S4-A02-1
- **Acceptance criteria:**
  - Given the sample contract of 5,000 MT with 2% tolerance, when its LC lines total between 4,900 and 5,100 MT, then the trade screen shows the total as right.
  - Given the same contract, when its lines total less or more than that, then the trade screen names the total and the allowed range, and the final LC documents cannot be made.
- **Assumptions:**
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
  - Default for Q-S4-A02-1: Each LC line can name its own vessel. The LC lines of a contract together must be within the contract quantity plus or minus its tolerance, on whatever vessels they are (decision D31).
- **Open questions:**
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?
  - Q-S4-A02-1: When one contract is shipped on more than one vessel (the sample contract allows part shipment), must the bank split of each Financing Request total the full contract quantity, or only the quantity on that vessel?
- **Conflicts:** The scope says Treasury splits each contract across banks inside the system. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

### S4-W03 | Current workflow | Manual step replaced | in build: Yes P0
> Treasury manually drafts RFQ emails to each nominated bank

- **Requirement:** Instead of finance drafting each email by hand, the system shall ask the finance address once by email for the quote of a line as soon as its trade, vessel, bank and quantity are known. Finance gets the quote from the banks and emails it back.
- **Business rules:**
  - No email goes to a bank by itself: finance sees it and sends it. Asking banks is on from the start, and an administrator can switch it off. (D34, D35)
  - Outbound RFQ email is sent through Microsoft Graph Mail.Send from the shared mailbox. (D17)
  - The Bank Master holds the RFQ email templates and contact emails, pre-configured by the client. (P-M14)
- **Exceptions:**
  - The address of finance is not in the company settings. - Nothing is sent, and the trade screen says where to enter it.
- **Acceptance criteria:**
  - Given an LC line whose trade, vessel, bank and quantity are known, when the last of them is filled, then one email asks the finance address for the quote, names the line, bank, quantity and value, and is recorded in the audit trail.
  - Given the request was sent, when nothing in the line changes, then no second request is sent by itself.
- **Assumptions:**
  - Bank list and RFQ templates are pre-configured by the client (S4-M01, P-M14).
  - Default for Q-S4-W03-1: Only Treasury or Finance can send a request to a bank, after seeing the email (decision D35). While asking banks is switched off, the system asks the finance address once by email for the quote of a complete line (decision D34).
  - Default for Q-S4-A03-1: Finance asks the banks from the system: it chooses the LC lines, the bank and the parts, sees the email and sends it (decision D35). A quote has up to three parts (confirmation, interim funding and RA funding), each possibly from a different bank (decision D34). An administrator can switch this off; then the system asks the finance address for the quote, and finance gets it outside the system.
  - Default for Q-S4-M01-1: Each bank's contact address and its own RFQ text, if it has one, are kept in the Bank Master, beside one shared text. A new installation has a first wording for the shared text, which an administrator can change. No email can be sent to a bank without an address and a text, and the screen says what is missing.
- **Open questions:**
  - Q-S4-W03-1: The scope says Treasury drafts and sends the RFQs (S4-W03). In the real sample, Emami Finance asked the banks for the quotes (process map section 7, A1). In the build, who sends the RFQs and who may approve the quotes: Treasury, Finance, or both?
  - Q-S4-A03-1: Which banks receive an RFQ? The scope sends one RFQ to each bank in Treasury's allocation. In the real sample, the confirmation quote came from the seller's nominated confirming bank and the funding quote from a London reimbursing bank (process map section 7, A1). Is the bank in the allocation the issuing bank, the confirming bank or the reimbursing bank, and does one allocation line need more than one quote?
  - Q-S4-M01-1: Which RFQ email template and which contact addresses does each bank use, what does each template contain, and who in Emami keeps them up to date in the Bank Master?
- **Conflicts:** Proposal exclusion P-X20 lists outbound email as out of scope. Decision D17 (Final) puts outbound RFQ email in the build, sent through Microsoft Graph from the shared mailbox. D17 wins for the build. The scope says an RFQ email goes to each nominated bank. Decision D34 (Final, meeting of 18 December 2026) changed this. D34 wins for the build. Finance sends the request from the system after seeing it (D35).

### S4-W04 | Current workflow | Manual step replaced | in build: Yes P0
> Banks respond with financing quotations (funding code, confirmation cost %, tenor, margin)

- **Requirement:** The system shall read the quote email of finance from the trade mailbox and show the bank and rate of each of its three parts, the last valid day and the funding code on the LC line.
- **Business rules:**
  - The quote has up to three parts (confirmation, interim funding, RA funding), each possibly from a different bank. (D34)
  - The trade mailbox is the single entry point for bank quote emails. (PM R1)
  - Bank replies to RFQs arrive by email in a recognisable format. (P-M17)
- **Exceptions:**
  - A bank does not reply. - Open question Q-S4-A04-3
  - A bank replies after the quote validity date. - Open question Q-S4-F08-1
  - Quote terms come in a format the parser has not seen. - Treasury reviews and edits the values before approval (S4-A06). Hand entry of a whole quote is Open question Q-S4-A04-3.
- **Acceptance criteria:**
  - Given a quote email of finance that names an LC line, when it arrives in the trade mailbox, then the bank and rate of the confirmation, interim funding and RA funding are shown on that line with the last valid day.
  - Given a part whose bank or rate was not read clearly, when finance opens the line, then the part is marked to be checked, and no value is guessed.
- **Assumptions:**
  - Default for Q-S4-A04-1: The quote email of finance is matched by the LC line number in it, else by the contract number, else by the email thread of the request, else by LC bank, supplier, vessel, amount and quantity when exactly one line fits. A value in the email that does not fit the line must be checked by finance. Anything else waits in the mailbox for a user. A bank's reply is matched by the reference in the subject or the email thread, and only when it comes from that bank's own email domain.
  - Default for Q-S4-A04-3: Yes, finance may type or correct a quote, and the record shows that it was typed. No reminder is sent by itself. The Trade team can ask finance for the go-ahead by email.
  - Default for Q17: Not built as fields. The rate text of a quote part can hold such a charge as the bank wrote it.
  - Default for Q-S4-F08-1: Finance cannot give the go-ahead on a quote that has ended or that ends before the LC date. A new quote or a new last day must be recorded first. A quote without a last day has no end date (decision D43).
- **Open questions:**
  - Q-S4-A04-1: How should a bank's reply be matched to its Financing Request: by the reply thread to the RFQ email, by a reference in the subject, or in another way? A bank may have RFQs open for more than one trade at the same time.
  - Q-S4-A04-3: When a bank does not reply, replies outside the trade mailbox, or replies in a form the system cannot read, may Treasury enter the quote by hand? Should the system remind Treasury about banks that have not replied, and after how long?
  - Q17: Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not?
  - Q-S4-F08-1: What should happen when a quote's validity date has passed before Treasury approves it: may Treasury still approve it, or must a new quote be requested?

### S4-W05 | Current workflow | Manual step replaced | in build: Yes P0
> Treasury manually consolidates quotes in Excel for comparison

- **Requirement:** Instead of finance consolidating quotes in Excel, the system shall show the three parts of the quote of every LC line in one place, and, while banks are asked from the system, the replies of the banks side by side.
- **Business rules:**
  - No email goes to a bank by itself: finance sees it and sends it. Asking banks is on from the start, and an administrator can switch it off. (D34, D35)
- **Exceptions:**
  - A bank has not replied when Treasury opens the comparison. - Open question Q-S4-A04-3
- **Acceptance criteria:**
  - Given a line with a quote, when finance opens it, then bank and rate of each part, the last valid day and the funding code are shown together.
  - Given the option to ask banks is on and one of three banks has not replied, when finance opens the line, then that bank is listed as waiting beside the replies of the others.
- **Assumptions:**
  - Default for Q-S4-A05-1: No total is calculated, because no source gives the formula. When banks are asked from the system, their rates are shown side by side for each part, and finance chooses.
  - Default for Q17: Not built as fields. The rate text of a quote part can hold such a charge as the bank wrote it.
  - Default for Q-S4-A04-3: Yes, finance may type or correct a quote, and the record shows that it was typed. No reminder is sent by itself. The Trade team can ask finance for the go-ahead by email.
- **Open questions:**
  - Q-S4-A05-1: Should the quote comparison show a total financing cost per bank? If yes, which formula does Treasury use to combine confirmation cost, margin, reference rate and tenor?
  - Q17: Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not?
  - Q-S4-A04-3: When a bank does not reply, replies outside the trade mailbox, or replies in a form the system cannot read, may Treasury enter the quote by hand? Should the system remind Treasury about banks that have not replied, and after how long?

### S4-W06 | Current workflow | Manual step replaced | in build: Yes P0
> Treasury approves final allocation + funding codes

- **Requirement:** Finance shall give the go-ahead for each LC line in the system. The system shall record who gave it and when, and shall not make any final LC document before it.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - Every action is in the audit trail. (PM R17)
- **Exceptions:**
  - A bank declines or quotes for only part of a line. - A user changes the line (S4-A06); see Q-S4-A06-2.
- **Acceptance criteria:**
  - Given a line with bank, quantity, rate, LC date, payment type and a valid quote, when finance gives the go-ahead, then it is saved with the user and the time, and the line shows as ready.
  - Given a line whose quote has an unchecked value, has ended, or ends before the LC date, when finance tries to give the go-ahead, then the system refuses and says why.
  - Given Step 4 was completed, when a change of a line breaks the total or removes a go-ahead, then Step 4 is open again and the history says why.
- **Assumptions:**
  - Default for Q-S4-A06-1: One level: a user of Treasury or Finance gives the go-ahead for each LC line (decision D34). The final quote email of such a user is the go-ahead itself (decision D41). No second person is asked for.
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
  - Default for Q-S4-A06-2: Nothing is sent to a bank by itself. When the terms of a line change, its go-ahead is removed, the open requests to banks are closed, and finance can ask again for the new terms.
- **Open questions:**
  - Q-S4-A06-1: Is Treasury approval given by one person, or does a second person have to check it? Which Treasury users may enter the allocation, and which may approve it?
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?
  - Q-S4-A06-2: When a bank declines or quotes for only part of its allocation, Treasury changes the split. Should the system then send a new RFQ to any bank whose quantity was added or changed?

### S4-W07 | Current workflow | Manual step replaced | in build: Yes P0
> Approved allocation, funding codes and confirmation costs shared with Trade team via email

- **Requirement:** Instead of finance emailing the result to the Trade team, the system shall show on the trade which LC lines have the go-ahead. Rates and funding codes are shown only to users with the financing right.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - The Trade team is informed of the Step 4 result. (PM section 4)
- **Acceptance criteria:**
  - Given finance has given the go-ahead for a line, when a Trade team user opens the trade, then the line shows as ready, with no email from finance needed.
  - Given the same line, when a Trade team user opens it, its history or the LC plan, then no rate, funding code or cost statement is shown.
- **Assumptions:**
  - Default for Q-S4-W07-1: No email is sent. After the go-ahead the line shows as ready for the LC documents.
- **Open questions:**
  - Q-S4-W07-1: Should the system notify the Trade team when Treasury approves an allocation (today Treasury sends an email), and if so, how?

### S4-W08 | Current workflow | Manual step replaced | in build: Yes P0
> Trade team uses these inputs in LC Application Preparation

- **Requirement:** The system shall pass the bank, quantity, funding code and confirmation cost of each LC line into LC Application Preparation, where every line has its own LC draft.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Acceptance criteria:**
  - Given a trade with three LC lines, when the user opens Step 5, then there are three LC drafts, each with its own bank, quantity and amount.
  - Given a line without the go-ahead, when the user asks for its final documents, then the system refuses and names the reason.

### S4-D01 | Documents used | Document | in build: Yes P0
> Treasury Allocation Sheet (Excel)

- **Requirement:** The system shall read finance's own Excel sheet as it is. Finance tells the system once which column is which. A version that does not fit waits until a user says which column is which.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - A line can change in every value until the application is given to the bank; then it is locked. Every change is in the history. (D32)
  - Excel export of any view, full or filtered. (S6-A06)
- **Acceptance criteria:**
  - Given the columns were chosen once, when finance emails a new version with the same titles, then it is read without any help, and the new version replaces the old one.
  - Given a version whose titles changed, when it arrives, then nothing is changed, the version waits, and the screen names the titles that are missing.
  - Given the LC plan is shown, when a user exports the report to Excel, then the file holds the same banks and quantities as the screen.
  - Given a file whose titles repeat under different group names, when finance chooses the columns, then each title is shown with its group name and a first choice is filled in.
  - Given a file from a colleague outside finance, when it arrives by email, then it is kept and not used until finance puts it in use.
- **Assumptions:**
  - Default for Q-S4-D01-1: The LC plan screen shows the columns named in the meeting: LC date, LC bank, supplier, vessel, quantity, value and payment type. Finance tells the system once which column of its Excel is which, and a first choice is filled in. The reading is built and tested on the layout of Emami's 'LC details file' (decision D43).
- **Open questions:**
  - Q-S4-D01-1: Can Emami share a current Treasury Allocation Sheet, so the allocation screen holds the same columns Treasury uses today?
- **Conflicts:** The scope says the Treasury Allocation Sheet is replaced by entry in the system. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

### S4-D02 | Documents used | Document | in build: Yes P0
> Bank Quotation Emails

- **Requirement:** The system shall read quote emails from the trade mailbox, including quotes in attached files, and link each one to its LC line. An email from outside the company's domain is used only when a user links or uploads it.
- **Business rules:**
  - The trade mailbox is the single entry point for bank quote emails. (PM R1)
  - The quote has up to three parts (confirmation, interim funding, RA funding), each possibly from a different bank. (D34)
  - Scanned documents are extracted with Azure AI Document Intelligence. (D17)
  - Extraction uses Azure OpenAI with JSON-schema output; pdfplumber reads digital PDFs. (D19)
- **Exceptions:**
  - The quote is in an attached bank offer letter, not in the email body. - The system reads the attachment, including a scanned one (D17, D19).
  - Quote terms come in a format the parser has not seen. - Treasury reviews and edits before approval (S4-A06). Hand entry is Open question Q-S4-A04-3.
- **Acceptance criteria:**
  - Given a quote email of finance with the LC line number, when it arrives, then it is stored on that line.
  - Given one email with quotes for two LC lines, when it arrives, then each line gets its own quote, also when the lines are on two trades.
  - Given a quote email that names no line and fits more than one, when it arrives, then it is not stored on any line and waits in the mailbox.
  - Given a quote email from outside the company's domain, when it arrives, then it is not used until a user links it to a trade.
- **Assumptions:**
  - Default for Q-S4-A04-1: The quote email of finance is matched by the LC line number in it, else by the contract number, else by the email thread of the request, else by LC bank, supplier, vessel, amount and quantity when exactly one line fits. A value in the email that does not fit the line must be checked by finance. Anything else waits in the mailbox for a user. A bank's reply is matched by the reference in the subject or the email thread, and only when it comes from that bank's own email domain.
  - Default for Q-S4-A04-3: Yes, finance may type or correct a quote, and the record shows that it was typed. No reminder is sent by itself. The Trade team can ask finance for the go-ahead by email.
- **Open questions:**
  - Q-S4-A04-1: How should a bank's reply be matched to its Financing Request: by the reply thread to the RFQ email, by a reference in the subject, or in another way? A bank may have RFQs open for more than one trade at the same time.
  - Q-S4-A04-3: When a bank does not reply, replies outside the trade mailbox, or replies in a form the system cannot read, may Treasury enter the quote by hand? Should the system remind Treasury about banks that have not replied, and after how long?
- **Conflicts:** Proposal exclusion P-X23 lists image-based (scanned) extraction as out of scope, and assumption P-M29 names IMAP access. Decision D17 (Final) puts scanned-document extraction in the build, and D16 and D19 (Final) read the mailbox through Microsoft Graph with no IMAP. The decisions win for the build.

### S4-D03 | Documents used | Document | in build: Yes P0
> Funding Code Confirmation

- **Requirement:** The system shall capture the funding code and store it with the quote of the LC line.
- **Business rules:**
  - The funding code is a bank-issued code. (S4-F03)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Exceptions:**
  - The bank reply carries no funding code. - Treasury edits the value before approval (S4-A06). Which document carries the code is Open question Q-S4-F03-1.
- **Acceptance criteria:**
  - Given a quote email that states a funding code, when it is read, then the code is stored with the quote of the LC line exactly as it was written.
  - Given Treasury corrects a funding code before approval, when the change is saved, then the audit trail records the change with the user and the time.
- **Exclusions:**
  - Funding-code validation against bank statements is not done; the code is taken from the email only (P-X13).
- **Assumptions:**
  - Default for Q-S4-F03-1: The funding code is recorded as finance or the bank writes it and is never created by the system. It is read from the quote email or typed, as free text with no fixed format. A line can get the go-ahead without one, because the three-part quote of 18 December 2026 does not name it.
- **Open questions:**
  - Q-S4-F03-1: What is the funding code in Emami's process, which document carries it (the quote email, a separate Funding Code Confirmation, or another letter), and what does a real one look like? The scope shows only the example 'FC-XXXX'.

### S4-D04 | Documents used | Document | in build: Yes P0
> Confirmation Cost Statement

- **Requirement:** The system shall keep the confirmation cost as the rate of the confirmation part of the quote, and shall let finance attach the bank's cost statement to it.
- **Business rules:**
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - Confirmation cost currency is the same as the LC currency. (PM R15)
- **Exceptions:**
  - The confirmation charge is later billed in more than one slab (sample: after an LC enhancement). - Out of the build: charges after the LC are not tracked (process map section 7). No handling in Step 4.
- **Acceptance criteria:**
  - Given a quote email that states a confirmation rate, when it is read, then the rate is stored on the LC line as it was written, and its percent per year goes to the LC draft and MIS.
  - Given finance corrects the rate before the go-ahead, when the go-ahead is given, then the corrected value, not the extracted one, flows to the LC step.
  - Given a bank's cost statement, when finance uploads it for the trade and attaches it to the LC line, then it is shown beside the quote, and a user without the financing view right neither sees nor opens it.
- **Exclusions:**
  - Confirmation-cost validation against bank statements is not done (P-X13).
  - Multi-currency financing computations are not done (P-X11).
- **Assumptions:**
  - Default for Q-S4-D04-1: It is treated as a document the bank sends with or as its quote. Finance attaches it to the quote of the LC line, where only finance can open it. The system does not read or produce one.
  - Default for Q-S4-F04-1: The rate of each part is stored as it was written, for example 'SOFR + 0.90%'. The confirmation cost in percent per year is taken from the rate of the confirmation part; basis points are turned into percent.
- **Open questions:**
  - Q-S4-D04-1: What is the Confirmation Cost Statement: a document the bank sends, or a sheet Treasury prepares? Can Emami share a sample?
  - Q-S4-F04-1: How is the confirmation cost expressed and stored: as a percent or in basis points, per year or for the full tenor? The real quotes give a confirmation rate per year with a minimum charge.

### S4-D05 | Documents used | Document | in build: Yes P0
> Sample: Bank A - 3000 MT @ 0.45% confirmation, Funding Code FC-XXXX, Tenor 180 days

- **Requirement:** The system shall read a quote with the values of the scope sample (bank, confirmation percentage, funding code) into the matching fields of the LC line. Quantity and tenor come from the line.
- **Business rules:**
  - Sample quote: Bank A, 3000 MT at 0.45% confirmation, Funding Code FC-XXXX, Tenor 180 days. (S4-D05)
- **Acceptance criteria:**
  - Given a quote email with a confirmation bank, the rate 0.45% and the funding code FC-XXXX for an LC line of 3,000 MT, when it is read, then the line shows that bank, 0.45% and FC-XXXX, and keeps its 3,000 MT and its 180 days from the LC plan.
  - Given the same quote, when the confirmation cost is shown and passed to the LC step, then it keeps the value as it was written.
- **Assumptions:**
  - Default for Q-S4-F04-1: The rate of each part is stored as it was written, for example 'SOFR + 0.90%'. The confirmation cost in percent per year is taken from the rate of the confirmation part; basis points are turned into percent.
  - Default for Q-S4-F03-1: The funding code is recorded as finance or the bank writes it and is never created by the system. It is read from the quote email or typed, as free text with no fixed format. A line can get the go-ahead without one, because the three-part quote of 18 December 2026 does not name it.
- **Open questions:**
  - Q-S4-F04-1: How is the confirmation cost expressed and stored: as a percent or in basis points, per year or for the full tenor? The real quotes give a confirmation rate per year with a minimum charge.
  - Q-S4-F03-1: What is the funding code in Emami's process, which document carries it (the quote email, a separate Funding Code Confirmation, or another letter), and what does a real one look like? The scope shows only the example 'FC-XXXX'.

### S4-F01 | Key field | Field | in build: Yes P0
> Bank Name [Per nominated bank]

- **Requirement:** The system shall record the LC bank of each LC line as a bank of the Bank Master. A name in the plan that is not clearly one bank of the master is kept as written until a user chooses the bank.
- **Business rules:**
  - Bank Name is captured per nominated bank. (S4-F01)
  - The bank list is pre-configured by the client. (S4-M01)
  - The Bank Master holds RFQ templates, contact emails and document templates per bank. (P-M14)
- **Acceptance criteria:**
  - Given the plan names a bank that is in the Bank Master, when the version is read, then the line is linked to that bank.
  - Given the plan names a bank that is not in the Bank Master, when the version is read, then the line shows the name as written and waits for the bank.
- **Assumptions:**
  - Bank list pre-configured by the client (S4-M01, P-M14).
  - Default for Q-S4-A03-1: Finance asks the banks from the system: it chooses the LC lines, the bank and the parts, sees the email and sends it (decision D35). A quote has up to three parts (confirmation, interim funding and RA funding), each possibly from a different bank (decision D34). An administrator can switch this off; then the system asks the finance address for the quote, and finance gets it outside the system.
- **Open questions:**
  - Q-S4-A03-1: Which banks receive an RFQ? The scope sends one RFQ to each bank in Treasury's allocation. In the real sample, the confirmation quote came from the seller's nominated confirming bank and the funding quote from a London reimbursing bank (process map section 7, A1). Is the bank in the allocation the issuing bank, the confirming bank or the reimbursing bank, and does one allocation line need more than one quote?

### S4-F02 | Key field | Field | in build: Yes P0
> Allocated Quantity [MT (must equal contract qty)]

- **Requirement:** The system shall record the quantity in MT of each LC line, and the LC lines of a contract together shall be within the contract quantity plus or minus its tolerance.
- **Business rules:**
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
- **Exceptions:**
  - The contract allows 2% more or less at the seller's option. - Open question Q9
  - The contract ships on more than one vessel. - Open question Q-S4-A02-1
- **Acceptance criteria:**
  - Given a 5,000 MT contract, when one LC line has 1,000 MT and another 4,000 MT, then each line shows its quantity and the total is right.
  - Given the same contract, when the lines total 4,000 MT, then the trade screen names the total and the allowed range, and the final LC documents cannot be made.
- **Assumptions:**
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
  - Default for Q-S4-A02-1: Each LC line can name its own vessel. The LC lines of a contract together must be within the contract quantity plus or minus its tolerance, on whatever vessels they are (decision D31).
- **Open questions:**
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?
  - Q-S4-A02-1: When one contract is shipped on more than one vessel (the sample contract allows part shipment), must the bank split of each Financing Request total the full contract quantity, or only the quantity on that vessel?

### S4-F03 | Key field | Field | in build: Yes P0
> Funding Code [Bank-issued code]

- **Requirement:** The system shall record the funding code of each LC line as finance or the bank wrote it, and shall not create funding codes itself.
- **Business rules:**
  - The funding code is a bank-issued code. (S4-F03)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Exceptions:**
  - The bank's reply carries no funding code. - Treasury edits before approval (S4-A06); Open question Q-S4-F03-1.
- **Acceptance criteria:**
  - Given a quote email with a funding code, when it is read, then the code is stored on the LC line as it was written.
  - Given a line with a funding code and the go-ahead, when its LC documents are made, then the LC draft shows the same funding code.
- **Exclusions:**
  - No validation of the funding code against bank statements (P-X13).
- **Assumptions:**
  - Default for Q-S4-F03-1: The funding code is recorded as finance or the bank writes it and is never created by the system. It is read from the quote email or typed, as free text with no fixed format. A line can get the go-ahead without one, because the three-part quote of 18 December 2026 does not name it.
- **Open questions:**
  - Q-S4-F03-1: What is the funding code in Emami's process, which document carries it (the quote email, a separate Funding Code Confirmation, or another letter), and what does a real one look like? The scope shows only the example 'FC-XXXX'.
- **Conflicts:** The objective S4-O01 says this step "generates funding codes"; field S4-F03 says the funding code is bank-issued. For the build, S4-F03 wins: the system captures the funding code from the bank and never creates one.

### S4-F04 | Key field | Field | in build: Yes P0
> Confirmation Cost [% (basis points)]

- **Requirement:** The system shall record the confirmation cost of each LC line as the rate of the confirmation part, as it was written, and work out its percent per year.
- **Business rules:**
  - Confirmation Cost is captured as % (basis points). (S4-F04)
  - Confirmation cost currency is the same as the LC currency; no multi-currency LC. (PM R15)
  - Currency for confirmation cost is consistent with LC currency. (P-M21)
- **Exceptions:**
  - The bank quotes a rate per year with a minimum charge. - Open questions Q-S4-F04-1 and Q17
- **Acceptance criteria:**
  - Given the rate '0.45% p.a.', when it is captured, then the line shows it as written, and the LC draft and MIS show 0.45 percent.
  - Given the rate '45 bps', when it is captured, then the LC draft and MIS show 0.45 percent.
- **Exclusions:**
  - Multi-currency LC or multi-currency financing computations (P-X11).
  - No validation of confirmation cost against bank statements (P-X13).
- **Assumptions:**
  - Default for Q-S4-F04-1: The rate of each part is stored as it was written, for example 'SOFR + 0.90%'. The confirmation cost in percent per year is taken from the rate of the confirmation part; basis points are turned into percent.
  - Default for Q17: Not built as fields. The rate text of a quote part can hold such a charge as the bank wrote it.
- **Open questions:**
  - Q-S4-F04-1: How is the confirmation cost expressed and stored: as a percent or in basis points, per year or for the full tenor? The real quotes give a confirmation rate per year with a minimum charge.
  - Q17: Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not?

### S4-F05 | Key field | Field | in build: Yes P0
> Tenor [Days]

- **Requirement:** The system shall take the tenor in days of each LC from the payment type of its LC line and pass it to the LC step.
- **Business rules:**
  - Tenor is captured in days. (S4-F05)
  - The SWIFT LC draft field 42C (draft at) takes the tenor from the financing terms. (PM section 6 Step 5)
- **Acceptance criteria:**
  - Given an LC line with the payment type 180 days, when its LC draft is shown, then the tenor is 180 days.
  - Given a line with the payment type CAD, when the trade is opened, then the line has no LC draft and needs no go-ahead.

### S4-F06 | Key field | Field | in build: Yes P0
> Margin / Spread [%]

- **Requirement:** The system shall record the margin or spread as part of the rate text of each quote part, as it was written.
- **Business rules:**
  - Margin / Spread is captured in %. (S4-F06)
  - The quote has up to three parts (confirmation, interim funding, RA funding), each possibly from a different bank. (D34)
- **Acceptance criteria:**
  - Given the rate 'SOFR + 0.90%', when it is read, then the part shows that text unchanged.
  - Given a quote without one of the three parts, when finance opens the line, then that part is empty and no value is filled in.

### S4-F07 | Key field | Field | in build: Yes P0
> Reference Rate [LIBOR / SOFR / Term-SOFR]

- **Requirement:** The system shall record the reference rate as part of the rate text of each quote part, as the bank quoted it.
- **Business rules:**
  - Reference Rate values: LIBOR / SOFR / Term-SOFR. (S4-F07)
- **Exceptions:**
  - A bank quotes against a reference rate not in the list. - Open question Q-S4-F07-1
- **Acceptance criteria:**
  - Given a rate over SOFR, when the quote is captured, then the rate text of that part names SOFR.
  - Given any quote, then the system does not fetch the value of the reference rate from any outside feed.
- **Exclusions:**
  - Real-time interest rate feeds (S4-X04, P-X05).
- **Assumptions:**
  - Default for Q-S4-F07-1: Yes. The reference rate is part of the rate text of each quote part, as the bank wrote it. No list limits it.
  - Default for Q-S4-A04-2: Yes. The rate of each part and the last valid day are read, and from the rate text also the base rate, the margin, a minimum charge and the number of days. A value that was not read clearly must be checked by finance before the go-ahead.
- **Open questions:**
  - Q-S4-F07-1: If a bank quotes against a reference rate other than LIBOR, SOFR or Term-SOFR, may Treasury record it, and how?
  - Q-S4-A04-2: S4-A04 names four values to extract from a bank reply (funding code, confirmation cost, tenor, margin). Should the system also read the reference rate and the quote validity date from the reply, or does Treasury enter them?

### S4-F08 | Key field | Field | in build: Yes P0
> Quote Validity [Date]

- **Requirement:** The system shall record the last valid day of each quote and compare it with today and with the LC date.
- **Business rules:**
  - Quote Validity is a date. (S4-F08)
- **Exceptions:**
  - A bank replies after the quote validity date, or the date passes before approval. - Open question Q-S4-F08-1
- **Acceptance criteria:**
  - Given a quote with a last valid day, when it is captured, then the day is shown on the LC line.
  - Given a quote that has ended or ends before the LC date, when finance opens the line, then this is shown and the go-ahead is refused.
  - Given a quote without a last day, when every other value is clear, then finance can give the go-ahead.
- **Assumptions:**
  - Default for Q-S4-F08-1: Finance cannot give the go-ahead on a quote that has ended or that ends before the LC date. A new quote or a new last day must be recorded first. A quote without a last day has no end date (decision D43).
  - Default for Q-S4-A04-2: Yes. The rate of each part and the last valid day are read, and from the rate text also the base rate, the margin, a minimum charge and the number of days. A value that was not read clearly must be checked by finance before the go-ahead.
- **Open questions:**
  - Q-S4-F08-1: What should happen when a quote's validity date has passed before Treasury approves it: may Treasury still approve it, or must a new quote be requested?
  - Q-S4-A04-2: S4-A04 names four values to extract from a bank reply (funding code, confirmation cost, tenor, margin). Should the system also read the reference rate and the quote validity date from the reply, or does Treasury enter them?

### S4-F09 | Key field | Field | in build: Yes P0
> Total Allocated Quantity [MT]

- **Requirement:** The system shall show the total quantity in MT of the LC lines of a trade and compare it with the contract quantity and its tolerance.
- **Business rules:**
  - Total Allocated Quantity is in MT. (S4-F09)
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
- **Exceptions:**
  - The contract tolerance would allow a total above or below the contract quantity. - Open question Q9
- **Acceptance criteria:**
  - Given LC lines of 3,000, 4,000 and 3,000 MT, when a user opens the trade, then the total shows 10,000 MT.
  - Given a user changes the quantity of one line, when the change is saved, then the total shows the new sum.
- **Assumptions:**
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
- **Open questions:**
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?

### S4-F10 | Key field | Field | in build: Yes P0
> Linked Contract Ref / Vessel [Foreign keys]

- **Requirement:** The system shall link each LC line to at most one trade and one vessel of that trade.
- **Business rules:**
  - Linked Contract Ref / Vessel are foreign keys. (S4-F10)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The seller substitutes another vessel after the LC lines have their quotes. - Open question Q-S4-M04-1
  - A revised contract arrives after the LC lines have their quotes. - Open question Q5
- **Acceptance criteria:**
  - Given an LC line of a trade, when a user opens it, then the trade and the vessel are shown.
  - Given a contract with two vessels, when a user chooses the vessel of a line, then only the vessels of that trade can be chosen.
  - Given a line is moved to another trade, when the change is saved, then its quote goes with it, and its old LC draft is kept as cancelled.
- **Assumptions:**
  - Default for Q-S4-M04-1: The LC line stays and keeps its quote and go-ahead. Only the LC documents are removed, and they are made again with the new vessel.
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
  - Default for Q-S4-A02-1: Each LC line can name its own vessel. The LC lines of a contract together must be within the contract quantity plus or minus its tolerance, on whatever vessels they are (decision D31).
- **Open questions:**
  - Q-S4-M04-1: If the seller substitutes another vessel ('obn or sub') after a Financing Request exists for the first vessel, what happens to that request, its RFQs and its quotes: are they moved to the new vessel, closed, or kept?
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?
  - Q-S4-A02-1: When one contract is shipped on more than one vessel (the sample contract allows part shipment), must the bank split of each Financing Request total the full contract quantity, or only the quantity on that vessel?

### S4-A01 | Expected automation | Requirement | in build: Yes P0
> On vessel nomination approval, system auto-creates a Financing Request linked to contract & vessel.

- **Requirement:** The system shall make the LC lines from finance's LC plan and offer each free line on the trades of its supplier and commodity. No Financing Request is created.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The seller substitutes another vessel ('obn or sub'). - Open question Q-S4-M04-1
- **Acceptance criteria:**
  - Given a free LC line of a supplier, when a user opens a trade of that supplier, then the line is offered there and can be linked with one action.
  - Given a line is already linked to a trade, when another trade of the same supplier is opened, then the line is not offered there.
- **Assumptions:**
  - One LC for each line of finance's LC plan (S4-M04, P-M20, D31).
  - Default for Q-S4-A01-1: No Financing Request is created. The financing of a trade is its LC lines, and finance works on them at any time, also while Steps 1 to 3 are open (decisions D31 and D33). Only the final LC documents wait for Steps 2 and 3.
  - Default for Q6: A nomination that arrives first is stored, linked when possible and may be reviewed, but Step 3 can only be approved after Step 2 is approved.
  - Default for Q-S4-M04-1: The LC line stays and keeps its quote and go-ahead. Only the LC documents are removed, and they are made again with the new vessel.
- **Open questions:**
  - Q-S4-A01-1: The scope creates the Financing Request when the vessel is approved (S4-A01), but the current workflow sends the approved contract and vessel together (S4-W01), and a nomination can arrive before the contract. If the vessel is approved before the contract is confirmed, should the Financing Request be created at once, or only when both are approved?
  - Q6: A nomination may arrive before the contract. Should it wait and link when the contract arrives?
  - Q-S4-M04-1: If the seller substitutes another vessel ('obn or sub') after a Financing Request exists for the first vessel, what happens to that request, its RFQs and its quotes: are they moved to the new vessel, closed, or kept?
- **Conflicts:** The scope says the approval of the vessel creates a Financing Request. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

### S4-A02 | Expected automation | Requirement | in build: Yes P0
> Treasury user enters bank-wise allocation in UI (validated to total = contract qty).

- **Requirement:** The system shall read each new version of finance's LC plan by itself, apply what changed, and ask a user when it must not decide. A user of Trade, Treasury or Finance can correct a line until it is given to the bank.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - A line can change in every value until the application is given to the bank; then it is locked. Every change is in the history. (D32)
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
  - Banks come from the Bank Master pre-configured by the client. (P-M14)
- **Exceptions:**
  - The contract has a 2% tolerance. - Open question Q9
  - The contract ships on more than one vessel. - Open question Q-S4-A02-1
- **Acceptance criteria:**
  - Given a new version of the plan with another quantity for a line, when it is read, then the line has the new quantity, and the change list shows the old and the new one.
  - Given a person changed a value of a line, when a new version says something else, then the line keeps the person's value and the system asks which one to use.
  - Given a value that was read with a low confidence, when the version is read, then the line is not changed and the system asks.
  - Given a line is missing in a new version, when the version is read, then the line stays and the system asks if it should be removed.
  - Given a line was given to the bank, when a new version has other values for it, then the line does not change and the change list says why.
  - Given a user of Audit or Import-Export, when they try to change a line, then the system refuses.
  - Given a user of the Trade team, when they try to change the LC date, then the system refuses, because only finance sets it.
  - Given notes, totals or a hidden sheet in the file, when it is read, then none of them becomes an LC line, and the rows that were not read are named.
  - Given two people change the plan at the same moment, when both save, then one waits for the other and no change is lost.
- **Assumptions:**
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
  - Default for Q-S4-A02-1: Each LC line can name its own vessel. The LC lines of a contract together must be within the contract quantity plus or minus its tolerance, on whatever vessels they are (decision D31).
  - Default for Q-S4-A06-1: One level: a user of Treasury or Finance gives the go-ahead for each LC line (decision D34). The final quote email of such a user is the go-ahead itself (decision D41). No second person is asked for.
- **Open questions:**
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?
  - Q-S4-A02-1: When one contract is shipped on more than one vessel (the sample contract allows part shipment), must the bank split of each Financing Request total the full contract quantity, or only the quantity on that vessel?
  - Q-S4-A06-1: Is Treasury approval given by one person, or does a second person have to check it? Which Treasury users may enter the allocation, and which may approve it?
- **Conflicts:** The scope says a Treasury user enters the allocation in the UI. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

### S4-A03 | Expected automation | Requirement | in build: Yes P0
> System generates and sends RFQ emails to nominated banks using configured templates.

- **Requirement:** The system shall never email a bank by itself. Finance chooses the LC lines, the bank and the parts, sees the email, and sends it from the shared trade mailbox.
- **Business rules:**
  - No email goes to a bank by itself: finance sees it and sends it. Asking banks is on from the start, and an administrator can switch it off. (D34, D35)
  - Outbound RFQ email is sent through Microsoft Graph Mail.Send from the shared mailbox. (D17)
  - Mail is read and sent through Microsoft Graph on the shared trade mailbox; no IMAP. (D19)
  - The Bank Master holds the RFQ email templates and contact emails. (P-M14)
- **Exceptions:**
  - A bank has no RFQ text or contact address in the Bank Master while the option to ask banks is on. - Open question Q-S4-M01-1
- **Acceptance criteria:**
  - Given the option to ask banks is off, when anyone tries to send a request to a bank, then the server refuses.
  - Given the option is on, when a user who is not of Treasury or Finance tries to ask a bank, then the system refuses.
  - Given the option is on, when finance sends the email it has seen, then it goes to the address of that bank in the Bank Master only, with its own reference in the subject.
  - Given the mailbox fails to send the email, when finance opens the line, then the request shows as failed with the reason.
  - Given two complete LC lines of a trade, when finance asks a bank for both, then one email goes out and each line has its request.
  - Given a text with a field that was not filled, when finance presses send, then nothing is sent and the field is named.
- **Exclusions:**
  - Direct bank API integration for live financing quotes; RFQs go by email only (S4-X01, P-X03).
- **Assumptions:**
  - Bank list and RFQ templates pre-configured by the client (S4-M01, P-M14).
  - Default for Q-S4-A03-1: Finance asks the banks from the system: it chooses the LC lines, the bank and the parts, sees the email and sends it (decision D35). A quote has up to three parts (confirmation, interim funding and RA funding), each possibly from a different bank (decision D34). An administrator can switch this off; then the system asks the finance address for the quote, and finance gets it outside the system.
  - Default for Q-S4-W03-1: Only Treasury or Finance can send a request to a bank, after seeing the email (decision D35). While asking banks is switched off, the system asks the finance address once by email for the quote of a complete line (decision D34).
  - Default for Q-S4-M01-1: Each bank's contact address and its own RFQ text, if it has one, are kept in the Bank Master, beside one shared text. A new installation has a first wording for the shared text, which an administrator can change. No email can be sent to a bank without an address and a text, and the screen says what is missing.
- **Open questions:**
  - Q-S4-A03-1: Which banks receive an RFQ? The scope sends one RFQ to each bank in Treasury's allocation. In the real sample, the confirmation quote came from the seller's nominated confirming bank and the funding quote from a London reimbursing bank (process map section 7, A1). Is the bank in the allocation the issuing bank, the confirming bank or the reimbursing bank, and does one allocation line need more than one quote?
  - Q-S4-W03-1: The scope says Treasury drafts and sends the RFQs (S4-W03). In the real sample, Emami Finance asked the banks for the quotes (process map section 7, A1). In the build, who sends the RFQs and who may approve the quotes: Treasury, Finance, or both?
  - Q-S4-M01-1: Which RFQ email template and which contact addresses does each bank use, what does each template contain, and who in Emami keeps them up to date in the Bank Master?
- **Conflicts:** Proposal exclusion P-X20 lists outbound email as out of scope. Decision D17 (Final) puts outbound RFQ email in the build, sent through Microsoft Graph from the shared mailbox. D17 wins for the build. The scope says the system sends RFQ emails to the nominated banks. Decision D34 (Final, meeting of 18 December 2026) changed this. D34 wins for the build. Finance sends the request from the system after seeing it (D35).

### S4-A04 | Expected automation | Requirement | in build: Yes P0
> Banks reply via email; system OCR/parser extracts funding code, confirmation cost, tenor, margin and posts to UI.

- **Requirement:** The system shall read the quote email of finance, or a bank's reply to a request of the system, find its LC line, and fill the three parts, the last valid day and the funding code.
- **Business rules:**
  - The quote has up to three parts (confirmation, interim funding, RA funding), each possibly from a different bank. (D34)
  - The trade mailbox is the single entry point for bank quote emails. (PM R1)
  - Extraction uses Azure OpenAI with JSON-schema output; Azure AI Document Intelligence for scanned files; pdfplumber for digital PDFs. (D19)
  - Scanned-document extraction is in the build. (D17)
- **Exceptions:**
  - A bank does not reply, or replies outside the trade mailbox. - Open question Q-S4-A04-3
  - A bank replies after the quote validity date. - Open question Q-S4-F08-1
  - Quote terms come in a format the parser has not seen. - Treasury reviews and edits before approval (S4-A06, S4-M03).
  - A bank declines or quotes only part of a line. - A user changes the line (S4-A06); Open question Q-S4-A06-2.
- **Acceptance criteria:**
  - Given a quote email of finance that names an LC line, when it arrives, then the parts, the last valid day and the funding code are stored on that line.
  - Given an answer in the email thread of the request that names no line, when the request was about one line, then the quote is stored on that line.
  - Given the older email is quoted below the answer, when the answer is read, then only the new values are used.
  - Given a value that was not read clearly, when finance opens the line, then it is marked to be checked, and the go-ahead waits for it.
  - Given finance gave the go-ahead or corrected the quote, when a later email of a colleague without the go-ahead right arrives, then the stored quote does not change and the newer email is named beside it.
  - Given a quote email is taken off its trade, when nobody corrected the quote, then the quote is removed with it.
  - Given finance asked two banks, when a bank replies to one of two requests, then the reply is stored on the request it answers only.
  - Given one email with rates that name no LC and several LCs named below them, when it is read, then each of these lines gets the rates.
  - Given a quote that names a line but another bank, amount or quantity, when it is read, then each difference is shown and the go-ahead waits for a check.
  - Given a quote that was sent earlier than the stored one, when it arrives later, then nothing changes.
- **Exclusions:**
  - Direct bank API integration (S4-X01, P-X03).
  - Funding-code and confirmation-cost validation against bank statements (P-X13).
- **Assumptions:**
  - Banks respond by email in a recognisable format (S4-M02, P-M17).
  - Default for Q-S4-A04-1: The quote email of finance is matched by the LC line number in it, else by the contract number, else by the email thread of the request, else by LC bank, supplier, vessel, amount and quantity when exactly one line fits. A value in the email that does not fit the line must be checked by finance. Anything else waits in the mailbox for a user. A bank's reply is matched by the reference in the subject or the email thread, and only when it comes from that bank's own email domain.
  - Default for Q-S4-A04-2: Yes. The rate of each part and the last valid day are read, and from the rate text also the base rate, the margin, a minimum charge and the number of days. A value that was not read clearly must be checked by finance before the go-ahead.
  - Default for Q-S4-A04-3: Yes, finance may type or correct a quote, and the record shows that it was typed. No reminder is sent by itself. The Trade team can ask finance for the go-ahead by email.
  - Default for Q17: Not built as fields. The rate text of a quote part can hold such a charge as the bank wrote it.
  - Default for Q-S4-A06-2: Nothing is sent to a bank by itself. When the terms of a line change, its go-ahead is removed, the open requests to banks are closed, and finance can ask again for the new terms.
  - Default for Q-S4-F08-1: Finance cannot give the go-ahead on a quote that has ended or that ends before the LC date. A new quote or a new last day must be recorded first. A quote without a last day has no end date (decision D43).
- **Open questions:**
  - Q-S4-A04-1: How should a bank's reply be matched to its Financing Request: by the reply thread to the RFQ email, by a reference in the subject, or in another way? A bank may have RFQs open for more than one trade at the same time.
  - Q-S4-A04-2: S4-A04 names four values to extract from a bank reply (funding code, confirmation cost, tenor, margin). Should the system also read the reference rate and the quote validity date from the reply, or does Treasury enter them?
  - Q-S4-A04-3: When a bank does not reply, replies outside the trade mailbox, or replies in a form the system cannot read, may Treasury enter the quote by hand? Should the system remind Treasury about banks that have not replied, and after how long?
  - Q17: Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not?
  - Q-S4-A06-2: When a bank declines or quotes for only part of its allocation, Treasury changes the split. Should the system then send a new RFQ to any bank whose quantity was added or changed?
  - Q-S4-F08-1: What should happen when a quote's validity date has passed before Treasury approves it: may Treasury still approve it, or must a new quote be requested?
- **Conflicts:** Proposal exclusion P-X23 lists image-based (scanned) extraction as out of scope, and assumption P-M29 names IMAP access. Decision D17 (Final) puts scanned-document extraction in the build, and D16 and D19 (Final) read the mailbox through Microsoft Graph with no IMAP. The decisions win for the build.

### S4-A05 | Expected automation | Requirement | in build: Yes P0
> UI shows side-by-side quote comparison across banks.

- **Requirement:** The system shall show the three parts of the quote together on each LC line. While banks are asked from the system, it shall show their replies side by side for each part and leave the choice to finance.
- **Business rules:**
  - No email goes to a bank by itself: finance sees it and sends it. Asking banks is on from the start, and an administrator can switch it off. (D34, D35)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
- **Exceptions:**
  - A bank has not replied yet. - Open question Q-S4-A04-3
- **Acceptance criteria:**
  - Given two banks replied to the request of a line, when finance opens the line, then the rate of both banks is shown for each part, with the last valid day.
  - Given finance chooses the reply of one bank for a part, when the choice is saved, then the quote names that bank and rate, and still waits for the go-ahead.
  - Given the replies are shown, then the system does not pick or rank a bank on its own.
- **Assumptions:**
  - Default for Q-S4-A05-1: No total is calculated, because no source gives the formula. When banks are asked from the system, their rates are shown side by side for each part, and finance chooses.
  - Default for Q17: Not built as fields. The rate text of a quote part can hold such a charge as the bank wrote it.
  - Default for Q-S4-A04-3: Yes, finance may type or correct a quote, and the record shows that it was typed. No reminder is sent by itself. The Trade team can ask finance for the go-ahead by email.
- **Open questions:**
  - Q-S4-A05-1: Should the quote comparison show a total financing cost per bank? If yes, which formula does Treasury use to combine confirmation cost, margin, reference rate and tenor?
  - Q17: Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not?
  - Q-S4-A04-3: When a bank does not reply, replies outside the trade mailbox, or replies in a form the system cannot read, may Treasury enter the quote by hand? Should the system remind Treasury about banks that have not replied, and after how long?

### S4-A06 | Expected automation | Requirement | in build: Yes P0
> Treasury reviews, edits if required, and approves the final allocation.

- **Requirement:** The system shall let finance check and correct the quote and give the go-ahead for each LC line. Every change and the go-ahead shall be recorded.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
  - Every action is in the audit trail. (PM R17)
- **Exceptions:**
  - A bank declines or quotes for only part of a line. - A user changes the line; see Q-S4-A06-2.
  - The last valid day of a quote has passed before the go-ahead. - Open question Q-S4-F08-1
- **Acceptance criteria:**
  - Given a complete line with a valid quote, when finance gives the go-ahead, then it is saved with the user, the time and the LC value it was given for.
  - Given finance corrects a value that was read from the email, when the change is saved, then the history shows the old and the new value, the user and the time.
  - Given a line has the go-ahead, when its bank, quantity, rate or payment type changes, then the go-ahead is removed and finance must give it again.
  - Given a user of Trade, Import-Export or Audit, when they try to give the go-ahead, then the system refuses.
  - Given a final quote email of a user with the go-ahead right, when every value is clear and fits the line, then the line has the go-ahead, and the screen says that it came by email.
  - Given the same email from a bank, or from a colleague without the right, when it is read, then no go-ahead is given.
  - Given a reply of finance that only has the rates of the bank below it, when it is read, then the go-ahead waits for a check.
- **Assumptions:**
  - Default for Q-S4-A06-1: One level: a user of Treasury or Finance gives the go-ahead for each LC line (decision D34). The final quote email of such a user is the go-ahead itself (decision D41). No second person is asked for.
  - Default for Q-S4-A06-2: Nothing is sent to a bank by itself. When the terms of a line change, its go-ahead is removed, the open requests to banks are closed, and finance can ask again for the new terms.
  - Default for Q-S4-F08-1: Finance cannot give the go-ahead on a quote that has ended or that ends before the LC date. A new quote or a new last day must be recorded first. A quote without a last day has no end date (decision D43).
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
- **Open questions:**
  - Q-S4-A06-1: Is Treasury approval given by one person, or does a second person have to check it? Which Treasury users may enter the allocation, and which may approve it?
  - Q-S4-A06-2: When a bank declines or quotes for only part of its allocation, Treasury changes the split. Should the system then send a new RFQ to any bank whose quantity was added or changed?
  - Q-S4-F08-1: What should happen when a quote's validity date has passed before Treasury approves it: may Treasury still approve it, or must a new quote be requested?
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?

### S4-A07 | Expected automation | Requirement | in build: Yes P0
> Approved allocation, funding codes and confirmation costs are saved against the contract and auto-flow into the LC Application Preparation step.

- **Requirement:** The system shall use the bank, quantity, funding code and confirmation cost of an LC line with the go-ahead as the input of its LC application.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Exceptions:**
  - A revised contract arrives after the go-ahead. - Open question Q5
  - A line must change after the go-ahead. - Open question Q-S4-A07-1
- **Acceptance criteria:**
  - Given a line with the go-ahead, when its LC documents are made, then they carry its bank, quantity, funding code and confirmation cost.
  - Given a line without the go-ahead, when its final documents are asked for, then the system refuses.
  - Given an approved quote, when a user moves it to a line of another trade with the same terms, then it stays approved there and the first line has no quote.
  - Given the other line has another supplier, bank, amount, payment or commodity, when a user moves the quote, then each difference is shown, and the quote stays approved only when finance confirms.
  - Given the application of one of the two lines was given to the bank, when a user moves the quote, then the system refuses.
- **Assumptions:**
  - Default for Q-S4-A07-1: There is no allocation to reopen. An LC line can be changed until the application is given to the bank (decision D32). A change of bank, quantity, rate, currency or payment removes the go-ahead and the LC documents, and Step 4 opens again when it was completed. An approved quote can move to another trade until then and stays approved when finance confirms what is different there (decision D42). Finance can also take the go-ahead back until then.
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q-S4-A07-1: After Treasury approves the allocation, can it be reopened and changed? If yes, what happens to LC drafts already created from it?
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?

### S4-A08 | Expected automation | Requirement | in build: Yes P0
> Audit trail of allocation, quotes received, and approval captured.

- **Requirement:** The system shall record in the audit trail every version of the LC plan, every change of a line, every request and quote, every correction and the go-ahead, each with the user or the system and the time.
- **Business rules:**
  - Audit trail of the LC plan, quotes received and the go-ahead is captured. (S4-A08)
  - Every action is in the audit trail. (PM R17)
  - Time from vessel approval to LC pack approved is measured from audit trail timestamps. (PM section 10)
- **Acceptance criteria:**
  - Given a plan version, a change by a user, a quote email and the go-ahead, when the history of the LC line is opened, then each of these is listed with the user (or the system) and the time.
  - Given finance corrects a value of the quote, when the audit trail is opened, then the correction is listed separately from the quote that arrived.

### S4-X01 | Exclusion | Exclusion | in build: No P2
> Direct bank API integration for live financing quotes

- **Requirement:** The system shall not connect to any bank API for live financing quotes. Quotes come by email or are typed by finance.
- **Business rules:**
  - Direct bank API integration for live financing quotes is excluded. (S4-X01)
  - Direct bank API integration is excluded; RFQs go via email only. (P-X03)
  - Only bank API, SWIFT, FX hedging and live rate feeds stay out of Step 4. (D21)
- **Acceptance criteria:**
  - Given an LC line, then the system offers no connection to a bank system for quotes, and quotes enter only from an email, an uploaded file or by finance typing them.
- **Exclusions:**
  - Direct bank API integration for live financing quotes (S4-X01, P-X03, P-X19, D21).
- **Assumptions:**
  - Bank replies to RFQs arrive by email in a recognizable format (P-M17).

### S4-X02 | Exclusion | Exclusion | in build: No P2
> Automatic SWIFT messaging

- **Requirement:** The system shall not send or receive SWIFT messages in Step 4.
- **Business rules:**
  - Automatic SWIFT messaging is excluded. (S4-X02)
  - Automatic SWIFT messaging is excluded. (P-X04)
  - SWIFT stays out of the build. (D21)
- **Acceptance criteria:**
  - Given an LC line at any stage, then the system offers no option to create, send or read a SWIFT message.
- **Exclusions:**
  - Automatic SWIFT messaging (S4-X02, P-X04, D21).

### S4-X03 | Exclusion | Exclusion | in build: No P2
> FX hedging automation

- **Requirement:** The system shall not automate FX hedging or book forward contracts.
- **Business rules:**
  - FX hedging automation is excluded. (S4-X03)
  - FX hedging automation is excluded. (P-X05)
  - FX hedging stays out of the build. (D21)
- **Acceptance criteria:**
  - Given an LC line or its quote, then the system offers no FX hedging or forward contract function.
- **Exclusions:**
  - FX hedging automation (S4-X03, P-X05, D21).

### S4-X04 | Exclusion | Exclusion | in build: No P2
> Real-time interest rate feeds

- **Requirement:** The system shall not take live interest rates from any feed. The reference rate and spread are recorded as the bank quoted them.
- **Business rules:**
  - Real-time interest rate feeds are excluded. (S4-X04)
  - Real-time interest-rate feeds are excluded. (P-X05)
  - Live rate feeds stay out of the build. (D21)
- **Acceptance criteria:**
  - Given a quote based on SOFR, then the system offers no live SOFR value and does not change the quote with any outside rate.
- **Exclusions:**
  - Real-time interest rate feeds (S4-X04, P-X05, D21).

### S4-M01 | Assumption | Assumption | in build: Yes 
> Bank list and RFQ templates pre-configured by client

- **Requirement:** The build relies on Emami providing the bank list. Contact addresses and RFQ texts are needed only while the option to ask banks is on. What happens when one is missing is Open question Q-S4-M01-1.
- **Business rules:**
  - Bank Master with RFQ email templates, contact emails and document templates per bank is pre-configured by the client. (P-M14)
  - Bank master data is provided by Emami. (D12)
  - Master data is kept in Django admin. (D19)
  - Fresh production admin screens are in the build. (D20)
- **Acceptance criteria:**
  - Given the option to ask banks is on and a bank has no address or no text, when finance asks that bank, then sending is refused and the message names what is missing.
- **Assumptions:**
  - Default for Q-S4-M01-1: Each bank's contact address and its own RFQ text, if it has one, are kept in the Bank Master, beside one shared text. A new installation has a first wording for the shared text, which an administrator can change. No email can be sent to a bank without an address and a text, and the screen says what is missing.
- **Open questions:**
  - Q-S4-M01-1: Which RFQ email template and which contact addresses does each bank use, what does each template contain, and who in Emami keeps them up to date in the Bank Master?
- **Conflicts:** Proposal exclusion P-X12 says there is no master data maintenance UI and the client keeps the masters in its source system. Decisions D19 (Django admin for master data), D20 (fresh admin screens) and D13 (admin enters supplier clauses in the Supplier Master) are Final and put master maintenance screens in the build. The decisions win.

### S4-M02 | Assumption | Assumption | in build: Yes 
> Banks respond via email in a recognisable format

- **Requirement:** The build relies on finance sending its quote emails in a form the system can read. If a value cannot be read, finance checks or types it before the go-ahead.
- **Business rules:**
  - Bank replies to RFQs arrive by email in a recognizable format (no live bank API). (P-M17)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
- **Acceptance criteria:**
  - Given real quote emails of finance are run in UAT, when the share of values that finance had to correct is measured, then the team can see how well the format held.
- **Assumptions:**
  - Default for Q-S4-A04-3: Yes, finance may type or correct a quote, and the record shows that it was typed. No reminder is sent by itself. The Trade team can ask finance for the go-ahead by email.
- **Open questions:**
  - Q-S4-A04-3: When a bank does not reply, replies outside the trade mailbox, or replies in a form the system cannot read, may Treasury enter the quote by hand? Should the system remind Treasury about banks that have not replied, and after how long?

### S4-M03 | Assumption | Assumption | in build: Yes 
> Treasury performs final validation before approval

- **Requirement:** The build relies on finance doing the final check of each LC line and its quote. The system shall not give the go-ahead on its own.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - The user confirms every extracted record before it is used downstream (human-in-command). (PM R3)
- **Acceptance criteria:**
  - Given any line with the go-ahead, when its history is opened, then the go-ahead was given by a named user of Treasury or Finance and not by the system.
- **Assumptions:**
  - Default for Q-S4-A06-1: One level: a user of Treasury or Finance gives the go-ahead for each LC line (decision D34). The final quote email of such a user is the go-ahead itself (decision D41). No second person is asked for.
- **Open questions:**
  - Q-S4-A06-1: Is Treasury approval given by one person, or does a second person have to check it? Which Treasury users may enter the allocation, and which may approve it?

### S4-M04 | Assumption | Assumption | in build: Yes 
> One financing request per contract / vessel combination

- **Requirement:** The build relies on one LC for each line of finance's LC plan. A contract can have several lines, also at the same bank or on several vessels.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The seller substitutes another vessel. - Open question Q-S4-M04-1
  - One contract ships on more than one vessel. - Open question Q-S4-A02-1
- **Acceptance criteria:**
  - Given a contract with two LC lines at the same bank, when Step 5 is opened, then there are two LC drafts, one for each line.
- **Assumptions:**
  - Default for Q-S4-M04-1: The LC line stays and keeps its quote and go-ahead. Only the LC documents are removed, and they are made again with the new vessel.
  - Default for Q-S4-A02-1: Each LC line can name its own vessel. The LC lines of a contract together must be within the contract quantity plus or minus its tolerance, on whatever vessels they are (decision D31).
- **Open questions:**
  - Q-S4-M04-1: If the seller substitutes another vessel ('obn or sub') after a Financing Request exists for the first vessel, what happens to that request, its RFQs and its quotes: are they moved to the new vessel, closed, or kept?
  - Q-S4-A02-1: When one contract is shipped on more than one vessel (the sample contract allows part shipment), must the bank split of each Financing Request total the full contract quantity, or only the quantity on that vessel?
- **Conflicts:** The scope says there is one financing request for each contract and vessel. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

## Step 5: LC Application Preparation (Highest Automation ROI)

### S5-O01 | Business objective | Objective | in build: Yes P0
> Prepare the Letter of Credit (LC) application package for bank submission. Converts all trade details into bank-specific LC format with all mandatory declarations. Most effort-heavy step.

- **Requirement:** The system shall prepare the LC application pack for bank submission: one bank-specific pack for each LC line, built from the confirmed contract and the financing data, with all mandatory declarations. A person checks, prints and gets the documents signed, and gives them to the bank.
- **Business rules:**
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - Each pack follows the issuing bank's own format and document set, which varies by issuing bank. (S5-D09)
  - FEMA declaration, OGL status and insurance value are required on every LC. (PM R13)
  - The user edits only exceptional fields and submits the LC for approval. (PM R14)
  - Every action in LC preparation is recorded in the audit trail. (PM R17)
  - The first LC may not be the final LC (the sample LC was opened for one tranche and enhanced later), so the LC record must leave room for later amendment data, although amendments are not built now. (PM section 7)
- **Exceptions:**
  - The approval authority returns the draft for changes. - The draft goes back to LC preparation, is changed and is submitted again (PM section 5).
  - The LC draft differs from the contract's LC clauses (in the sample: partial shipment and expiry). - Open question Q11
  - The bank's form or template changes. - Open question Q-S5-A05-1
- **Acceptance criteria:**
  - Given a confirmed contract with three LC lines at three banks (for example 3,000 / 4,000 / 3,000 MT), when the user opens Step 5, then there are three LC drafts, one for each line, each with that bank's own document set.
  - Given an LC draft with the FEMA declaration, OGL status or insurance value missing, when the user submits it for approval, then the system does not submit it and shows which required item is missing.
  - Given any create, edit or submit action on an LC draft, when it is saved, then the audit trail shows the action, the user and the time.
- **Exclusions:**
  - Digital signature (S5-X01)
  - Bank API submission (S5-X02)
  - SWIFT generation (S5-X03)
- **Assumptions:**
  - Finance gives the go-ahead before the final LC documents (S5-M06, D34)
  - Contract data is available (S5-M07)
  - User performs final validation (S5-M08)
  - Default for Q10: One approval level: a user with change rights on the LC area approves the LC pack, and must be a different user from the one who prepared it. An administrator can switch this check off; it is on at the start.
  - Default for Q14: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
  - Default for Q11: Not built. The system does not check the LC draft against the contract's LC terms; the preparer and the approver check them.
  - Default for Q-S5-A05-1: The admin loads the new template in the Bank Master, and the old one is kept, not overwritten. Documents already made keep the template they were made with. Until the application is given to the bank, the user may make the documents again with the new template.
- **Open questions:**
  - Q10: Who is the approval authority for the LC pack, and is it one level or more?
  - Q14: Who does what between the Trade team and the Finance team in Step 5?
  - Q11: Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)?
  - Q-S5-A05-1: When a bank changes its form or template, who loads the new template, and what happens to drafts already made with the old one?
- **Conflicts:** The scope excludes automated bank dispatch (S5-X04) and the proposal says LC submission to the bank is manual and outbound email is excluded (P-M28, P-X20), but decision D17 (Final) puts the LC pack email to the bank in scope, sent through Microsoft Graph from the shared mailbox. D17 wins for the build.

### S5-W01 | Current workflow | Manual step replaced | in build: Yes P0
> User receives finalized contract from supplier

- **Requirement:** Instead of the user receiving the contract by hand, the system shall take the contract confirmed in Step 2 (received in the trade mailbox or uploaded by hand) and make it available to LC preparation.
- **Business rules:**
  - The trade mailbox is the single entry point for contract emails. (PM R1)
  - A contract can be uploaded by hand when it does not come by email or there is no TC. (PM R2)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - Once confirmed by the user, the contract information is marked as confirmed and available for further processing. (S2-A05)
- **Exceptions:**
  - The contract arrives after the vessel nomination. - LC creation waits until the contract record is confirmed (S5-A01, S5-M07).
  - A revised contract replaces an earlier one. - Open question Q5
- **Acceptance criteria:**
  - Given a contract confirmed in Step 2, when the user opens LC preparation for that contract, then the contract data is shown from the system and no file has to be opened by hand.
  - Given a contract that has been extracted but not yet confirmed by the user, when a user asks for the final LC documents, then the system refuses and names Step 2.
- **Exclusions:**
  - Contract negotiation automation (S2-X01)
- **Assumptions:**
  - Contract data is available (S5-M07)
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?

### S5-W02 | Current workflow | Manual step replaced | in build: Yes P0
> User receives approved bank allocation, funding codes & confirmation costs from Treasury

- **Requirement:** Instead of an email from Treasury, the system shall carry the bank, quantity, funding code and confirmation cost of each LC line straight into its LC draft.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Exceptions:**
  - A bank declines or quotes only part of a line, so the line must change. - Open question Q-S5-A03-1
- **Acceptance criteria:**
  - Given finance gave the go-ahead for an LC line, when a user with the financing right opens its LC draft, then its quantity, funding code and confirmation cost are shown.
  - Given an LC line without the go-ahead, when a user opens its LC draft, then the draft says that the go-ahead is missing, and its final documents cannot be made.
- **Exclusions:**
  - Funding-code and confirmation-cost validation against bank statements (P-X13)
- **Assumptions:**
  - Finance gives the go-ahead before the final LC documents (S5-M06, D34)
  - Default for Q14: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
  - Default for Q-S5-A03-1: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays. When a line moves to another trade, the old draft is kept as cancelled and a new one is made. Nothing can be changed after the application is given to the bank (decision D32).
- **Open questions:**
  - Q14: Who does what between the Trade team and the Finance team in Step 5?
  - Q-S5-A03-1: If Treasury changes an approved allocation after LC drafts exist (for example a bank declines or quotes only part of its share), what happens to the drafts already made?

### S5-W03 | Current workflow | Manual step replaced | in build: Yes P0
> User opens internal working Excel file

- **Requirement:** The system shall make the internal working Excel file unnecessary for LC preparation: the LC draft record for each tranche holds the working data, and any view can still be exported to Excel.
- **Business rules:**
  - For each LC draft the system retrieves contract data, vessel data, funding code, confirmation cost, supplier-specific standard clauses and bank-specific document templates. (S5-A04)
  - Excel export of any view (full or filtered) with one click. (S6-A06)
  - MIS uses the system's own data only. (PM R16)
- **Acceptance criteria:**
  - Given an LC draft has been created, when the user prepares the pack, then every Step 5 field is on the draft screen and the user does not need a separate working Excel.
  - Given the user wants the LC draft data in Excel, when they export the view, then the export holds the same values as the draft.
- **Assumptions:**
  - Default for Q-S5-W03-1: The build uses the Step 5 scope fields only. Nothing else from the working Excel is carried into the system.
- **Open questions:**
  - Q-S5-W03-1: Does the internal working Excel used today for LC preparation hold any data that the LC pack needs but that is not one of the Step 5 scope fields?

### S5-W04 | Current workflow | Manual step replaced | in build: Yes P0
> User manually extracts trade details from contract

- **Requirement:** Instead of the user reading the contract by hand, the system shall use the terms extracted in Step 2 and confirmed by the user, and fill them into each LC draft.
- **Business rules:**
  - The system extracts the details of the contract and stores them in backend storage. (S2-A03)
  - Extraction from scanned documents (image PDFs) is done with Azure AI Document Intelligence. (D17)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - Contract Number, Commodity, Price, Beneficiary Name and Address, Shipment Date, Expiry Date, Tolerance, Load Port, Discharge Port and Shipment Terms are taken from the contract. (S5-F01)
- **Exceptions:**
  - A contract field could not be read and was left empty at contract confirmation. - The user fills it on the draft as an exceptional field (S5-A08).
- **Acceptance criteria:**
  - Given a confirmed contract, when the LC drafts are created, then each draft shows the contract number, commodity, price, beneficiary name and address, shipment date, expiry date, tolerance, load port, discharge port and shipment terms from the confirmed contract record.
  - Given a contract field that is empty in the confirmed contract record, when the draft is created, then the field is shown empty for the user to fill and no value is guessed.
- **Assumptions:**
  - Contract data is available (S5-M07)
  - Contracts contain recognizable clauses (S2-M01)
- **Conflicts:** The proposal excludes image-based (scanned) extraction (P-X23), but decision D17 (Final) puts extraction from scanned documents in scope through Azure AI Document Intelligence. D17 wins for the build; this matters because the sample contract is a scanned PDF.

### S5-W05 | Current workflow | Manual step replaced | in build: Yes P0
> User enters data into Excel working sheet

- **Requirement:** Instead of typing data into an Excel working sheet, the system shall store all LC data on the LC draft record, filled from its sources, so the user only adds or corrects exceptional fields.
- **Business rules:**
  - For each LC draft the system retrieves the data it needs from the system's records. (S5-A04)
  - The user edits only exceptional fields. (PM R14)
  - Every action is recorded in the audit trail. (PM R17)
- **Acceptance criteria:**
  - Given an LC draft has been created, when the user opens it, then every field that has a source in the system is already filled and the user does not type it again.
  - Given the user changes a field on the draft, when the change is saved, then the audit trail records the old value, the new value, the user and the time.
- **Assumptions:**
  - Default for Q-S5-A08-1: The quantity, price, LC amount, currency, issuing bank, funding code and confirmation cost cannot be edited on the draft; they are changed on the LC line or its quote. Every other field may be edited on the draft, and every edit keeps the old and the new value in the audit trail.
- **Open questions:**
  - Q-S5-A08-1: Which LC draft fields may the user edit, and which must stay as taken from their source (contract, Treasury allocation, financing quote, masters)?

### S5-W06 | Current workflow | Manual step replaced | in build: Yes P0
> User identifies issuing bank for each LC tranche (per Treasury allocation)

- **Requirement:** Instead of the user identifying the issuing bank for each tranche, the system shall take it from the LC line.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
- **Exceptions:**
  - The LC line changes after its draft is made. - Open question Q-S5-A03-1
- **Acceptance criteria:**
  - Given an LC line of 1,000 MT at a bank, when its LC draft is opened, then the draft names that bank as issuing bank.
  - Given a trade with LC lines at two banks, when Step 5 is opened, then each draft names the bank of its own line and no other bank.
- **Assumptions:**
  - Finance gives the go-ahead before the final LC documents (S5-M06, D34)
  - Default for Q-S5-A03-1: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays. When a line moves to another trade, the old draft is kept as cancelled and a new one is made. Nothing can be changed after the application is given to the bank (decision D32).
- **Open questions:**
  - Q-S5-A03-1: If Treasury changes an approved allocation after LC drafts exist (for example a bank declines or quotes only part of its share), what happens to the drafts already made?
- **Conflicts:** The 9 June proposal Step 5 page says the user selects the issuing bank and the template follows, but the scope says the system splits LC creation per Treasury bank allocation (S5-A03, S5-F07). The scope wins for the build (D21: the build follows the 9 June full scope).

### S5-W07 | Current workflow | Manual step replaced | in build: Yes P0
> User selects bank-specific LC template

- **Requirement:** Instead of the user picking the bank's LC template, the system shall use the document templates set up for the tranche's issuing bank in the Bank Master.
- **Business rules:**
  - The Bank Master holds RFQ email templates, contact emails and 10 to 12 document templates per bank, pre-configured by the client. (P-M14)
  - For each LC draft the system retrieves the bank-specific document templates. (S5-A04)
  - Supplier and bank master data are provided by Emami. (D12)
- **Exceptions:**
  - The issuing bank has no templates in the Bank Master. - Open question Q-S5-A04-1
  - The bank's form or template changes. - Open question Q-S5-A05-1
- **Acceptance criteria:**
  - Given bank A has its templates in the Bank Master, when a draft is created for a tranche with bank A, then every document of that draft uses bank A's templates.
  - Given the issuing bank of a line has no templates in the Bank Master, when its documents are asked for, then the system does not use another bank's templates and names what is missing.
- **Assumptions:**
  - Number of templates per bank - upto 12 (S5-M04)
  - Default for Q-S5-A04-1: The documents of that line cannot be made, with a message naming the missing templates. The other lines of the trade are not affected.
  - Default for Q-S5-A05-1: The admin loads the new template in the Bank Master, and the old one is kept, not overwritten. Documents already made keep the template they were made with. Until the application is given to the bank, the user may make the documents again with the new template.
- **Open questions:**
  - Q-S5-A04-1: What should the system do when the issuing bank of a tranche has no document templates in the Bank Master: stop LC creation for that bank, or create the draft with the missing documents marked?
  - Q-S5-A05-1: When a bank changes its form or template, who loads the new template, and what happens to drafts already made with the old one?

### S5-W08 | Current workflow | Manual step replaced | in build: Yes P0
> User opens LC template document (10-12 different document types per bank)

- **Requirement:** Instead of the user opening each of the 10 to 12 template documents, the system shall generate every document of the issuing bank's set for the tranche in one go.
- **Business rules:**
  - The system auto-generates the full bank-specific document set (10 to 12 documents), including FEMA, OGL, insurance declaration, LC undertaking and covering letter. (S5-A06)
  - The document set varies by issuing bank. (S5-D09)
- **Exceptions:**
  - A document in the set cannot be produced by the system (stamp paper, insurance policy copy). - Open questions Q-S5-D07-1 and Q-S5-D08-1
- **Acceptance criteria:**
  - Given a bank whose document set is set up in the Bank Master, when a draft is created for that bank, then every document in that set is generated for the tranche without the user opening any template.
  - Given two banks with different document sets, when drafts are created for both, then each draft holds its own bank's set and not the other bank's.
- **Assumptions:**
  - Number of templates per bank - upto 12 (S5-M04)
  - Default for Q-S5-D07-1: If the bank's template set includes a stamp paper text, it is filled like any other template. Otherwise the stamp paper is listed in the pack as an item the user arranges.
  - Default for Q-S5-D08-1: The user attaches the current policy copy to each LC pack. The pack cannot be submitted for approval while it is missing.
- **Open questions:**
  - Q-S5-D07-1: For the stamp paper, should the system produce the text to be printed on it, or only list it as an item of the pack for the user to arrange?
  - Q-S5-D08-1: Where does the marine insurance open cover policy copy come from (uploaded once and kept on file, or attached per LC), and who keeps it current?

### S5-W09 | Current workflow | Manual step replaced | in build: Yes P0
> User manually copies beneficiary name from contract

- **Requirement:** Instead of copying the beneficiary name from the contract, the system shall take it from the confirmed contract record and use it in every document of the pack that needs it.
- **Business rules:**
  - Beneficiary Name is taken from the contract. (S5-F05)
  - In the SWIFT LC draft, the beneficiary is field 59, taken from the contract. (PM section 6 Step 5)
- **Exceptions:**
  - The user corrected the beneficiary name when confirming the contract. - The draft uses the confirmed value (PM R3).
- **Acceptance criteria:**
  - Given the confirmed contract names ADM International SARL as seller, when the draft is generated, then field 59 of the SWIFT LC draft and the beneficiary place on the application form show ADM International SARL as on the confirmed contract.
  - Given the user corrected the beneficiary name during contract review, when the draft is generated, then the corrected confirmed name is used and not the first extracted value.

### S5-W10 | Current workflow | Manual step replaced | in build: Yes P0
> User pastes beneficiary into LC form

- **Requirement:** Instead of pasting the beneficiary into the LC form, the system shall place the beneficiary name and address into the issuing bank's LC form and every other document of the pack that carries them.
- **Business rules:**
  - Beneficiary Name is taken from the contract. (S5-F05)
  - Beneficiary Address is taken from the contract. (S5-F06)
  - The system maps fields to bank-specific templates. (S5-A05)
- **Acceptance criteria:**
  - Given a bank form with places for beneficiary name and address, when the draft is generated, then both places are filled from the confirmed contract.
  - Given the user edits the beneficiary address on a draft, when the documents are generated again, then every document of that draft shows the edited address.

### S5-W11 | Current workflow | Manual step replaced | in build: Yes P0
> User fills Commodity, Shipment dates, Port, Quantity, LC amount, Funding Code, Confirmation Cost

- **Requirement:** Instead of the user filling commodity, shipment dates, port, quantity, LC amount, funding code and confirmation cost, the system shall fill each one from its recorded source into the bank documents.
- **Business rules:**
  - Commodity is taken from the contract. (S5-F02)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - LC Amount per tranche is calculated. (S5-F09)
  - Shipment Date is taken from the contract. (S5-F11)
  - Load Port and Discharge Port are taken from the contract. (S5-F14)
  - Funding Code and Confirmation Cost come from the financing quotation (Step 4). (S5-F20)
- **Exceptions:**
  - The quote validity date of the approved financing has passed when the LC is created. - Open question Q-S5-F20-1
- **Acceptance criteria:**
  - Given the sample contract (USD 1,174 per MT, discharge port Kandla) and an LC line of 1,000 MT with the go-ahead, when the documents are made, then they show quantity 1,000 MT, LC amount USD 1,174,000 and discharge port Kandla.
  - Given two LC lines with different quotes, when their documents are made, then each one shows the funding code and confirmation cost of its own line.
- **Assumptions:**
  - Default for Q-S5-F11-1: The latest shipment date is the last day of the contract shipment period. The extension clause is carried as clause text; the system does not move the date.
  - Default for Q-S5-F20-1: The final documents need the go-ahead of finance, and the application cannot be recorded as given to the bank after the last valid day of the quote. Finance records a new quote or a new last day first.
- **Open questions:**
  - Q-S5-F11-1: Which contract date fills the LC 'Shipment Date' (latest shipment date, 44C): the last day of the contract shipment period, or another date? How is the contract's shipment period extension clause handled?
  - Q-S5-F20-1: If the quote validity date of the approved financing has passed when the LC is created, should the system warn, block, or ask Treasury to confirm again?

### S5-W12 | Current workflow | Manual step replaced | in build: Yes P0
> User refers to past LC examples and supplier-specific standard clauses

- **Requirement:** Instead of the user looking up past LCs and supplier clauses, the system shall add the supplier's standard clauses from the Supplier Master to each draft.
- **Business rules:**
  - Supplier-specific standard clauses are taken from the Supplier Master. (S5-F22)
  - Supplier contract details (standard clauses and terms) are entered by hand by the admin in the Supplier Master. (D13)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Exceptions:**
  - The supplier on the contract has no standard clauses in the Supplier Master. - Open question Q-S5-F22-1
- **Acceptance criteria:**
  - Given the supplier on the contract has standard clauses in the Supplier Master, when the draft is generated, then those clauses appear in the draft.
  - Given the admin changes a supplier's clauses in the Supplier Master, when a new draft is created for that supplier, then the new draft uses the changed clauses.
- **Assumptions:**
  - Supplier-specific standard clauses are maintained as a configurable master (S5-M05)
  - Default for Q-S5-W12-1: No separate view is built. The LC list can be filtered by supplier, so earlier drafts can be opened to read; nothing is copied from them automatically.
  - Default for Q-S5-F22-1: LC creation is blocked for that supplier until the admin adds its standard clauses in the Supplier Master. The message names what is missing.
- **Open questions:**
  - Q-S5-W12-1: Does the user still need to see earlier LC drafts for the same supplier as a reference while preparing a new one, now that the clauses come from the Supplier Master?
  - Q-S5-F22-1: What should the system do when the supplier on the contract has no standard clauses in the Supplier Master?
- **Conflicts:** The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. The decisions win for the build.

### S5-W13 | Current workflow | Manual step replaced | in build: Yes P0
> User prepares FEMA, OGL, Insurance declarations and LC undertaking manually

- **Requirement:** Instead of preparing them by hand, the system shall generate the FEMA declaration, OGL declaration, insurance declaration and LC undertaking from the issuing bank's templates for each tranche.
- **Business rules:**
  - The generated document set includes FEMA, OGL, insurance declaration and LC undertaking. (S5-A06)
  - FEMA declaration, OGL status and insurance value are required on every LC. (PM R13)
- **Acceptance criteria:**
  - Given the issuing bank's templates for the FEMA, OGL and insurance declarations and the LC undertaking, when the draft is generated, then all four documents are produced with the tranche's data.
  - Given the OGL status is not filled on a draft, when the user submits the draft, then the system does not submit it and shows the OGL status as missing.
- **Assumptions:**
  - Default for Q-S5-F17-1: The FEMA declaration is the bank's fixed text filled with the trade data, and any other choice or value the form asks for is entered by the user. The draft cannot be submitted until it is filled.
  - Default for Q-S5-F18-1: The user sets the OGL status on each draft, and the system never fills it on its own. The user selects it from a list kept as an admin setting; the list starts empty, and while it is empty the user types the status. The draft cannot be submitted without it.
  - Default for Q-S5-F19-1: The user enters the insurance value on each draft, and the system does not calculate it. The tranche LC amount is shown next to the field for reference. The draft cannot be submitted without it.
- **Open questions:**
  - Q-S5-F17-1: What does the FEMA declaration need from the system: only the bank's fixed text filled with trade data, or also a choice or value that the user must give?
  - Q-S5-F18-1: What values can 'OGL Status' take, and where does the value come from (commodity, contract, or a user choice)?
  - Q-S5-F19-1: How is the insurance value on the insurance declaration worked out (from the tranche LC amount, by a basis the insurer sets, or entered by the user)?

### S5-W14 | Current workflow | Manual step replaced | in build: Yes P0
> User prepares Covering Letter manually

- **Requirement:** Instead of writing the covering letter by hand, the system shall generate it from the issuing bank's template, listing the enclosures of that tranche's pack.
- **Business rules:**
  - The generated document set includes the covering letter. (S5-A06)
  - The covering letter lists the enclosures. (PM section 6 Step 5)
- **Acceptance criteria:**
  - Given a generated pack, when the user opens the covering letter, then it lists each enclosure of that pack.
  - Given two banks with different document sets, when both covering letters are generated, then each letter lists only its own bank's enclosures.

### S5-W15 | Current workflow | Manual step replaced | in build: Yes P0
> User checks all forms manually

- **Requirement:** The system shall reduce the manual form check by filling every document of a draft from one set of values and writing the amount in words from the calculated amount; the user still reviews each draft before submitting it.
- **Business rules:**
  - The amount in words must match the amount in figures. (PM section 6 Step 5)
  - User reviews each generated draft. (S5-A07)
  - User performs final validation. (S5-M08)
- **Exceptions:**
  - The draft differs from the contract's LC clauses (in the sample: partial shipment 'NOT ALLOWED' where the contract allows part shipment; expiry 30 Sep 2025 where the contract asks for at least 60 days after 31 Aug 2025). - Open question Q11
- **Acceptance criteria:**
  - Given a generated pack, when the user reviews it, then the same field (for example the LC amount) shows the same value in every document of that pack.
  - Given an LC amount of USD 1,174,000, when the documents are generated, then the amount in words states the same amount as the figures.
- **Assumptions:**
  - User performs final validation (S5-M08)
  - Default for Q11: Not built. The system does not check the LC draft against the contract's LC terms; the preparer and the approver check them.
- **Open questions:**
  - Q11: Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)?

### S5-W16 | Current workflow | Manual step replaced | in build: Yes P0
> User saves completed LC package

- **Requirement:** Instead of the user saving the package in a folder, the system shall store the generated documents of each tranche against its LC draft and let the user download them in Word or PDF form.
- **Business rules:**
  - Bank documents are published in Word or PDF format. (S5-M05)
  - Documents are filled with docxtpl on the bank Word forms and turned into PDF with Gotenberg; files are kept in Azure Blob Storage in Emami's subscription. (D19)
  - The documents are ready to download in PDF or Word. (9 June proposal)
- **Acceptance criteria:**
  - Given a generated pack, when the user downloads it, then each document can be downloaded in Word and in PDF form.
  - Given the user leaves a draft before submitting it, when they open it again, then the generated documents and their edits are still there.
- **Assumptions:**
  - Format for publishing Bank documents - Word/PDF (S5-M05)
  - Default for Q-S5-M05-1: Both. Each document is filled on the bank's Word form and also produced as a PDF (D19). The user may download either.
- **Open questions:**
  - Q-S5-M05-1: For each bank document, is the published format Word, PDF, or both?

### S5-W17 | Current workflow | Manual step replaced | in build: Yes P0
> LC draft forwarded to approval authority

- **Requirement:** Instead of forwarding the draft by email, the system shall send each submitted LC draft into an approval workflow where the approval authority approves it or returns it for changes.
- **Business rules:**
  - User submits LC for approval workflow. (S5-A09)
  - The approval authority approves or returns the LC draft before it goes to the bank. (PM section 3)
  - A returned draft goes back to LC preparation. (PM section 5)
- **Exceptions:**
  - The approval authority returns the draft for changes. - The draft goes back to LC preparation, is changed and is submitted again (PM section 5).
- **Acceptance criteria:**
  - Given a submitted LC draft, when the approval authority opens it, then they can approve it or return it for changes.
  - Given the approval authority returns a draft, when the preparer opens it, then the draft can be changed and submitted again, and the return is in the audit trail.
- **Assumptions:**
  - Default for Q10: One approval level: a user with change rights on the LC area approves the LC pack, and must be a different user from the one who prepared it. An administrator can switch this check off; it is on at the start.
  - Default for Q13: LC Status has five values: Draft, Submitted for approval, Approved, Given to bank and Issued.
  - Default for Q14: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
- **Open questions:**
  - Q10: Who is the approval authority for the LC pack, and is it one level or more?
  - Q13: Which statuses does "LC Status" have after submission (submitted, approved, sent, issued, amended)?
  - Q14: Who does what between the Trade team and the Finance team in Step 5?

### S5-D01 | Documents used | Document | in build: Yes P0
> Import LC Application Form

- **Requirement:** The system shall fill the issuing bank's own Import LC Application Form for each tranche from that bank's Word template, with the SWIFT LC draft (Annexure I) where the bank's set includes it.
- **Business rules:**
  - Document templates (10 to 12 per bank) are part of the Bank Master, pre-configured by the client. (P-M14)
  - Bank Word forms are filled with docxtpl; PDF copies are made with Gotenberg. (D19)
  - The system maps fields to bank-specific templates. (S5-A05)
- **Exceptions:**
  - The bank changes its application form. - Open question Q-S5-A05-1
- **Acceptance criteria:**
  - Given the issuing bank's application form template, when the draft is generated, then the form carries the tranche's contract number, beneficiary, quantity, LC amount and currency from the draft.
  - Given two tranches with two different banks, when both drafts are generated, then each application form is that bank's own form.
- **Exclusions:**
  - Bank API submission (S5-X02)
- **Assumptions:**
  - Format for publishing Bank documents - Word/PDF (S5-M05)
  - Default for Q-S5-A05-1: The admin loads the new template in the Bank Master, and the old one is kept, not overwritten. Documents already made keep the template they were made with. Until the application is given to the bank, the user may make the documents again with the new template.
- **Open questions:**
  - Q-S5-A05-1: When a bank changes its form or template, who loads the new template, and what happens to drafts already made with the old one?

### S5-D02 | Documents used | Document | in build: Yes P0
> FEMA Declaration

- **Requirement:** The system shall generate the FEMA declaration for every LC tranche from the issuing bank's template.
- **Business rules:**
  - The generated document set includes the FEMA declaration. (S5-A06)
  - FEMA Declaration is a required field on every LC. (S5-F17)
- **Acceptance criteria:**
  - Given the issuing bank's FEMA declaration template, when the draft is generated, then a FEMA declaration is produced for that tranche.
  - Given a draft without its FEMA declaration content complete, when the user submits it, then the system does not submit it and shows the FEMA declaration as missing.
- **Assumptions:**
  - Default for Q-S5-F17-1: The FEMA declaration is the bank's fixed text filled with the trade data, and any other choice or value the form asks for is entered by the user. The draft cannot be submitted until it is filled.
- **Open questions:**
  - Q-S5-F17-1: What does the FEMA declaration need from the system: only the bank's fixed text filled with trade data, or also a choice or value that the user must give?

### S5-D03 | Documents used | Document | in build: Yes P0
> OGL Declaration

- **Requirement:** The system shall generate the OGL declaration for every LC tranche from the issuing bank's template, using the OGL status on the draft.
- **Business rules:**
  - The generated document set includes the OGL declaration. (S5-A06)
  - OGL Status is a required field on every LC. (S5-F18)
- **Acceptance criteria:**
  - Given the issuing bank's OGL declaration template and an OGL status on the draft, when the draft is generated, then the OGL declaration shows that status.
  - Given a draft with no OGL status, when the user submits it, then the system does not submit it and shows the OGL status as missing.
- **Assumptions:**
  - Default for Q-S5-F18-1: The user sets the OGL status on each draft, and the system never fills it on its own. The user selects it from a list kept as an admin setting; the list starts empty, and while it is empty the user types the status. The draft cannot be submitted without it.
- **Open questions:**
  - Q-S5-F18-1: What values can 'OGL Status' take, and where does the value come from (commodity, contract, or a user choice)?

### S5-D04 | Documents used | Document | in build: Yes P0
> Insurance Declaration

- **Requirement:** The system shall generate the insurance declaration (declaration for marine insurance) for every LC tranche from the issuing bank's template, using the insurance value on the draft.
- **Business rules:**
  - The generated document set includes the insurance declaration. (S5-A06)
  - Insurance Value is a required field on every LC. (S5-F19)
  - Under the contract, insurance is by the buyer (Emami). (PM section 6 Step 2)
- **Acceptance criteria:**
  - Given the issuing bank's insurance declaration template and an insurance value on the draft, when the draft is generated, then the declaration shows that value.
  - Given a draft with no insurance value, when the user submits it, then the system does not submit it and shows the insurance value as missing.
- **Assumptions:**
  - Default for Q-S5-F19-1: The user enters the insurance value on each draft, and the system does not calculate it. The tranche LC amount is shown next to the field for reference. The draft cannot be submitted without it.
- **Open questions:**
  - Q-S5-F19-1: How is the insurance value on the insurance declaration worked out (from the tranche LC amount, by a basis the insurer sets, or entered by the user)?

### S5-D05 | Documents used | Document | in build: Yes P0
> LC Undertaking

- **Requirement:** The system shall generate the LC undertaking for every LC tranche from the issuing bank's template.
- **Business rules:**
  - The generated document set includes the LC undertaking. (S5-A06)
- **Acceptance criteria:**
  - Given the issuing bank's LC undertaking template, when the draft is generated, then an LC undertaking is produced with the tranche's data.
  - Given a bank whose set has no LC undertaking template in the Bank Master, when the draft is generated, then the system does not take another bank's undertaking template.
- **Exclusions:**
  - Digital signature (S5-X01)
- **Assumptions:**
  - Default for Q-S5-A04-1: The documents of that line cannot be made, with a message naming the missing templates. The other lines of the trade are not affected.
- **Open questions:**
  - Q-S5-A04-1: What should the system do when the issuing bank of a tranche has no document templates in the Bank Master: stop LC creation for that bank, or create the draft with the missing documents marked?

### S5-D06 | Documents used | Document | in build: Yes P0
> Covering Letter

- **Requirement:** The system shall generate the covering letter for every LC tranche from the issuing bank's template, listing all enclosures of that tranche's pack.
- **Business rules:**
  - The generated document set includes the covering letter. (S5-A06)
  - The covering letter lists the enclosures. (PM section 6 Step 5)
- **Acceptance criteria:**
  - Given a generated pack, when the covering letter is produced, then it lists each enclosure of that pack.
  - Given the bank's document set differs from another bank's, when the covering letters are produced, then each letter lists only its own pack's enclosures.
- **Exclusions:**
  - Digital signature (S5-X01)

### S5-D07 | Documents used | Document | in build: Yes P0
> Stamp Paper

- **Requirement:** The system shall show the stamp paper as an item of the issuing bank's pack where the bank's set needs it. What the system produces for it is an open question.
- **Business rules:**
  - Stamp Paper is one of the documents used in LC preparation. (S5-D07)
  - Stamp paper is part of the real sample pack for one bank. (PM section 6 Step 5)
- **Acceptance criteria:**
  - Given a bank whose document set includes stamp paper, when the pack is generated, then the stamp paper appears as an item of that pack.
  - Given a bank whose document set has no stamp paper template, when the pack is shown, then it lists a line 'Stamp paper' as arranged by the user, with no file, and the line does not block the pack.
- **Assumptions:**
  - Default for Q-S5-D07-1: If the bank's template set includes a stamp paper text, it is filled like any other template. Otherwise the stamp paper is listed in the pack as an item the user arranges.
- **Open questions:**
  - Q-S5-D07-1: For the stamp paper, should the system produce the text to be printed on it, or only list it as an item of the pack for the user to arrange?

### S5-D08 | Documents used | Document | in build: Yes P0
> Insurance Copy

- **Requirement:** The system shall include a copy of the marine insurance policy in each pack whose bank set needs it. Where the copy comes from is an open question.
- **Business rules:**
  - Insurance Copy is one of the documents used in LC preparation. (S5-D08)
  - The real pack includes the marine insurance open cover policy copy. (PM section 6 Step 5)
- **Exceptions:**
  - The policy copy on file has expired or is missing. - Open question Q-S5-D08-1
- **Acceptance criteria:**
  - Given a policy copy is held in the system and the bank's set needs it, when the pack is generated, then the policy copy is part of the pack.
  - Given no policy copy is held in the system, when the pack is generated, then the pack shows the insurance copy as missing.
  - Given declarations were typed, when the quantity, bank, rate, currency or payment of the line changes, then they are empty again and only the expiry date stays.
- **Assumptions:**
  - Default for Q-S5-D08-1: The user attaches the current policy copy to each LC pack. The pack cannot be submitted for approval while it is missing.
- **Open questions:**
  - Q-S5-D08-1: Where does the marine insurance open cover policy copy come from (uploaded once and kept on file, or attached per LC), and who keeps it current?

### S5-D09 | Documents used | Document | in build: Yes P0
> Bank-specific document set (10-12 documents per bank - varies by issuing bank)

- **Requirement:** The system shall hold, for each issuing bank, its own document set as set up in the Bank Master, and shall generate that whole set for each tranche with that bank.
- **Business rules:**
  - Each bank has a set of 10 to 12 documents, which varies by issuing bank. (S5-D09)
  - Document templates are part of the Bank Master, pre-configured by the client. (P-M14)
  - The system auto-generates the full bank-specific document set. (S5-A06)
- **Exceptions:**
  - A document in the set needs a signature or self-certification. - Open question Q-S5-D09-1
  - The bank's form or template changes. - Open question Q-S5-A05-1
- **Acceptance criteria:**
  - Given bank A and bank B with different document sets in the Bank Master, when drafts are created for both, then each draft holds exactly its own bank's set.
  - Given a bank's document set is changed in the Bank Master, when a new draft is created for that bank, then the new draft uses the changed set.
- **Exclusions:**
  - Digital signature (S5-X01)
- **Assumptions:**
  - Number of banks - 4 (S5-M03)
  - Number of templates per bank - upto 12 (S5-M04)
  - Default for Q-S5-D09-1: Yes. The system produces unsigned documents for wet signature. Digital signature stays excluded (S5-X01).
  - Default for Q-S5-A05-1: The admin loads the new template in the Bank Master, and the old one is kept, not overwritten. Documents already made keep the template they were made with. Until the application is given to the bank, the user may make the documents again with the new template.
- **Open questions:**
  - Q-S5-D09-1: For documents that need a signature or self-certification (for example the self-certified copy of the sales contract), does the system produce an unsigned copy for a wet signature?
  - Q-S5-A05-1: When a bank changes its form or template, who loads the new template, and what happens to drafts already made with the old one?

### S5-D10 | Documents used | Document | in build: Yes P0
> Supplier-specific standard clauses & terms

- **Requirement:** The system shall keep each supplier's standard clauses and terms in the Supplier Master, entered by the admin, and use them in every LC draft for that supplier.
- **Business rules:**
  - Supplier contract details (standard clauses and terms) are entered by hand by the admin in the Supplier Master. (D13)
  - Supplier-specific standard clauses are taken from the Supplier Master. (S5-F22)
  - Supplier-specific standard clauses are maintained as a configurable master. (S5-M05)
- **Exceptions:**
  - The supplier has no standard clauses in the Supplier Master. - Open question Q-S5-F22-1
- **Acceptance criteria:**
  - Given the admin has entered standard clauses for a supplier, when an LC draft is created for a contract with that supplier, then the draft carries those clauses.
  - Given two suppliers with different clauses, when drafts are created for each, then each draft carries only its own supplier's clauses.
- **Assumptions:**
  - Supplier-specific standard clauses are maintained as a configurable master (S5-M05)
  - Default for Q-S5-F22-1: LC creation is blocked for that supplier until the admin adds its standard clauses in the Supplier Master. The message names what is missing.
  - Default for Q-S5-A05-2: Documents required (46A) and additional conditions (47A) come from the Supplier Master clauses, and presentation period (48), charges (71B) and instructions (78) come from the issuing bank's template. The contract's clause text is shown next to each for the user to compare. A field with no text is flagged, and the draft cannot be submitted until the user fills it.
- **Open questions:**
  - Q-S5-F22-1: What should the system do when the supplier on the contract has no standard clauses in the Supplier Master?
  - Q-S5-A05-2: Where do the texts for documents required (46A), additional conditions (47A), presentation period (48), charges (71B) and instructions (78) come from: the Supplier Master clauses, the bank's template, or the contract?
- **Conflicts:** The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. The decisions win for the build.

### S5-F01 | Key field | Field | in build: Yes P0
> Contract Number [From Contract]

- **Requirement:** The system shall take the contract number from the confirmed contract record and show it on the LC draft and in every document that needs it.
- **Business rules:**
  - Source: From Contract. (S5-F01)
  - The contract email subject starts with the seller's contract number, followed by the TC subject. (PM section 6 Step 2)
- **Exceptions:**
  - The contract was uploaded by hand without a TC. - The contract number is the one confirmed by the user on that contract (PM R2, PM R3).
- **Acceptance criteria:**
  - Given a confirmed contract numbered 520/20431600, when the LC drafts are generated, then every document that shows the contract number shows 520/20431600.
  - Given a contract uploaded by hand without a TC, when an LC draft is created, then the draft shows the contract number confirmed on that contract.

### S5-F02 | Key field | Field | in build: Yes P0
> Commodity [From Contract]

- **Requirement:** The system shall take the commodity from the confirmed contract record and use it in the goods description of the LC documents.
- **Business rules:**
  - Source: From Contract. (S5-F02)
  - Goods are field 45A in the SWIFT LC draft. (PM section 6 Step 5)
- **Exceptions:**
  - The TC uses a short form (for example 'CDSBO'). - The LC uses the contract's commodity, not the TC text (S5-F02).
- **Acceptance criteria:**
  - Given the confirmed contract commodity is crude degummed soybean oil, when the draft is generated, then the goods description shows the contract's commodity and not the TC short form 'CDSBO'.
  - Given the user corrected the commodity during contract review, when the draft is generated, then the corrected confirmed value is used.
- **Assumptions:**
  - Default for Q-S5-F02-1: The system fills the goods description from the confirmed contract: commodity, tranche quantity, price, parity and origin as written. The user checks it on the draft.
- **Open questions:**
  - Q-S5-F02-1: What text goes into the goods description (45A): the commodity name only, or the commodity with quantity, price, origin and parity as in Emami's past drafts?

### S5-F03 | Key field | Field | in build: Yes P0
> Quantity (per bank tranche from Treasury allocation) [From Treasury Allocation]

- **Requirement:** The system shall set the quantity of each LC draft to the quantity of its LC line.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
- **Exceptions:**
  - The lines use the contract's 2% tolerance. - Open question Q9
  - The line changes after its draft exists. - Open question Q-S5-A03-1
- **Acceptance criteria:**
  - Given LC lines of 3,000 / 4,000 / 3,000 MT, when Step 5 is opened, then the drafts show 3,000 MT, 4,000 MT and 3,000 MT for their banks.
  - Given the quantity of a line changes before it is given to the bank, when the draft is opened, then it shows the new quantity and its documents must be made again.
- **Assumptions:**
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
  - Default for Q-S5-A03-1: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays. When a line moves to another trade, the old draft is kept as cancelled and a new one is made. Nothing can be changed after the application is given to the bank (decision D32).
- **Open questions:**
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?
  - Q-S5-A03-1: If Treasury changes an approved allocation after LC drafts exist (for example a bank declines or quotes only part of its share), what happens to the drafts already made?

### S5-F04 | Key field | Field | in build: Yes P0
> Price [From Contract]

- **Requirement:** The system shall take the price per MT from the confirmed contract record and use it in the LC amount and the LC documents.
- **Business rules:**
  - Source: From Contract. (S5-F04)
  - LC amount per tranche is quantity x price. (PM R11)
- **Exceptions:**
  - The user corrected the price during contract review. - The draft uses the confirmed value (PM R3).
- **Acceptance criteria:**
  - Given the confirmed contract price is USD 1,174 per MT, when the draft is generated, then the price on the draft is USD 1,174 per MT.
  - Given the TC and the contract show different prices, when the draft is generated, then the price comes from the confirmed contract and not from the TC.

### S5-F05 | Key field | Field | in build: Yes P0
> Beneficiary Name [From Contract]

- **Requirement:** The system shall take the beneficiary name from the confirmed contract record and use it in field 59 of the SWIFT LC draft and the other documents.
- **Business rules:**
  - Source: From Contract. (S5-F05)
  - Beneficiary is field 59 in the SWIFT LC draft, from the contract. (PM section 6 Step 5)
- **Exceptions:**
  - The extracted name was wrong and corrected at contract review. - The draft uses the confirmed value (PM R3).
- **Acceptance criteria:**
  - Given the confirmed contract beneficiary is ADM International SARL, when the draft is generated, then field 59 shows ADM International SARL.
  - Given the beneficiary name is empty in the confirmed contract record, when the draft is created, then the field is shown empty for the user to fill (S5-A08).

### S5-F06 | Key field | Field | in build: Yes P0
> Beneficiary Address [From Contract]

- **Requirement:** The system shall take the beneficiary address from the confirmed contract record and use it with the beneficiary name in the LC documents.
- **Business rules:**
  - Source: From Contract. (S5-F06)
  - Beneficiary is field 59 in the SWIFT LC draft, from the contract. (PM section 6 Step 5)
- **Exceptions:**
  - The address is missing from the confirmed contract record. - The user fills it on the draft as an exceptional field (S5-A08).
- **Acceptance criteria:**
  - Given the confirmed contract carries the beneficiary address, when the draft is generated, then field 59 shows that address with the beneficiary name.
  - Given the address is empty in the confirmed contract record, when the draft is created, then the address is shown empty for the user to fill and no address is guessed.

### S5-F07 | Key field | Field | in build: Yes P0
> Issuing Bank Name (per tranche) [From Treasury Allocation]

- **Requirement:** The system shall take the issuing bank of each LC from its LC line.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - The drawee (42A) in the SWIFT LC draft is the issuing bank. (PM section 6 Step 5)
- **Exceptions:**
  - A bank declines after approval, so the split changes. - Open question Q-S5-A03-1
- **Acceptance criteria:**
  - Given three LC lines at three banks, when Step 5 is opened, then each draft names the bank of its line as issuing bank and as drawee (42A).
  - Given an LC line without a bank, when Step 5 is opened, then there is no draft for it and the line says that the bank is missing.
- **Assumptions:**
  - Default for Q-S5-A03-1: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays. When a line moves to another trade, the old draft is kept as cancelled and a new one is made. Nothing can be changed after the application is given to the bank (decision D32).
- **Open questions:**
  - Q-S5-A03-1: If Treasury changes an approved allocation after LC drafts exist (for example a bank declines or quotes only part of its share), what happens to the drafts already made?
- **Conflicts:** The 9 June proposal Step 5 page says the user selects the issuing bank and the template follows, but the scope says the system splits LC creation per Treasury bank allocation (S5-A03, S5-F07). The scope wins for the build (D21: the build follows the 9 June full scope).

### S5-F08 | Key field | Field | in build: Yes P0
> SWIFT Code [From Bank Master]

- **Requirement:** The system shall take the SWIFT code from the Bank Master.
- **Business rules:**
  - Source: From Bank Master. (S5-F08)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Exceptions:**
  - The seller's nominated advising and confirming bank is not in the Bank Master. - Open question Q-S5-F08-1
- **Acceptance criteria:**
  - Given the issuing bank's SWIFT code is in the Bank Master, when the draft is generated, then that SWIFT code appears where the bank's template asks for it.
  - Given the Bank Master has no SWIFT code for a bank needed on the draft, when the draft is generated, then the field is shown empty for the user to fill, no code is guessed, and a typed code carries a 'check this' flag for the approver.
- **Assumptions:**
  - Default for Q-S5-F08-1: The SWIFT Code field covers every bank named in the LC (issuing, advising and confirming, reimbursing), with codes from the Bank Master. If the seller's nominated bank is not in the Bank Master, the user types its SWIFT code on the draft, and the field is flagged for the approver to check.
- **Open questions:**
  - Q-S5-F08-1: Which banks' SWIFT codes does the 'SWIFT Code' field cover (issuing, advising and confirming, reimbursing), and where does the SWIFT code of the seller's nominated bank come from if that bank is not in the Bank Master?

### S5-F09 | Key field | Field | in build: Yes P0
> LC Amount (per tranche) [Calculated]

- **Requirement:** The system shall calculate the LC amount of each tranche as tranche quantity x contract price, and write the amount in words from the same figure.
- **Business rules:**
  - Source: Calculated. (S5-F09)
  - LC amount per tranche is calculated as quantity x price; currency USD; tolerance carried from the contract. (PM R11)
  - Amount 32B is quantity x price for the tranche, with the amount also in words. (PM section 6 Step 5)
  - The amount in words must match the amount in figures. (PM section 6 Step 5)
- **Exceptions:**
  - The contract says the LC amount must include the 2% tolerance, while the sample SWIFT draft shows tolerance in 39A. - Open question Q-S5-F09-1
- **Acceptance criteria:**
  - Given a tranche of 1,000 MT and a contract price of USD 1,174 per MT, when the draft is generated, then 32B shows USD 1,174,000 and the amount in words states the same amount.
  - Given the quantity or price on a draft changes, when the draft is saved, then the LC amount and the amount in words are calculated again from the new values.
- **Assumptions:**
  - Default for Q-S5-F09-1: Yes. The LC amount in 32B is the tranche quantity x the contract price, and the tolerance is shown only in 39A, as in rule R11 and the sample SWIFT draft.
- **Open questions:**
  - Q-S5-F09-1: The sample contract says the LC amount must include the 2% tolerance, while the sample SWIFT draft puts quantity x price in 32B and the tolerance in 39A. Is 32B always quantity x price, with the tolerance shown only in 39A?
- **Conflicts:** The sample contract says the LC amount is to include the 2% tolerance (PM section 6 Step 2), while rule R11 and the sample SWIFT draft put quantity x price in 32B and the tolerance in 39A. The build follows R11 and the sample draft until Emami answers Q-S5-F09-1.

### S5-F10 | Key field | Field | in build: Yes P0
> LC Currency [USD]

- **Requirement:** The system shall create every LC in USD.
- **Business rules:**
  - LC Currency: USD. (S5-F10)
  - Confirmation cost currency is the same as the LC currency; no multi-currency LC. (PM R15)
- **Exceptions:**
  - A contract is priced in a currency other than USD. - Open question Q-S5-F10-1
- **Acceptance criteria:**
  - Given a contract priced in USD, when the draft is generated, then 32B shows the amount in USD.
  - Given any LC draft, when the user reviews it, then the system offers no choice of a second LC currency.
- **Exclusions:**
  - Multi-currency LC or multi-currency financing computations (P-X11)
- **Assumptions:**
  - Currency for confirmation cost is consistent with LC currency (P-M21)
  - Default for Q-S5-F10-1: LC creation is blocked for that contract with a message, because the LC currency is USD and multi-currency LCs are excluded (P-X11). The LC is prepared outside the system.
- **Open questions:**
  - Q-S5-F10-1: What should the system do if a contract is priced in a currency other than USD?

### S5-F11 | Key field | Field | in build: Yes P0
> Shipment Date [From Contract]

- **Requirement:** The system shall take the shipment date for the LC (latest shipment date, 44C) from the confirmed contract record.
- **Business rules:**
  - Source: From Contract. (S5-F11)
  - Latest shipment date is field 44C in the SWIFT LC draft. (PM section 6 Step 5)
- **Exceptions:**
  - The contract allows the shipment period to be extended for load-port delays, with the LC extended the same way. - Open question Q-S5-F11-1
- **Acceptance criteria:**
  - Given a confirmed contract with a shipment period, when the draft is created, then the shipment date on the draft comes from that contract and not from the TC or the vessel nomination.
  - Given the shipment date is empty in the confirmed contract record, when the draft is created, then the field is shown empty for the user to fill and no date is guessed.
- **Assumptions:**
  - Default for Q-S5-F11-1: The latest shipment date is the last day of the contract shipment period. The extension clause is carried as clause text; the system does not move the date.
- **Open questions:**
  - Q-S5-F11-1: Which contract date fills the LC 'Shipment Date' (latest shipment date, 44C): the last day of the contract shipment period, or another date? How is the contract's shipment period extension clause handled?

### S5-F12 | Key field | Field | in build: Yes P0
> Expiry Date [From Contract]

- **Requirement:** The system shall take the LC expiry date and place of expiry (31D) from the confirmed contract record.
- **Business rules:**
  - Source: From Contract. (S5-F12)
  - Expiry date and place are field 31D in the SWIFT LC draft. (PM section 6 Step 5)
  - The sample contract asks for LC expiry at least 60 days after the last shipment day, in the advising bank's country. (PM section 6 Step 2)
- **Exceptions:**
  - The expiry date on the draft does not meet the contract's expiry rule (the sample draft had 30 Sep 2025). - Open question Q11
- **Acceptance criteria:**
  - Given the expiry date is set on the draft, when the draft is generated, then 31D shows that date and the place of expiry from the contract.
  - Given the contract gives only an expiry rule and no date, when the draft is created, then the system does not put in a date that no source gives.
- **Assumptions:**
  - Default for Q-S5-F12-1: The user enters the expiry date, with the contract's expiry rule shown next to the field; the system does not work the date out from the rule.
  - Default for Q11: Not built. The system does not check the LC draft against the contract's LC terms; the preparer and the approver check them.
- **Open questions:**
  - Q-S5-F12-1: The contract gives an expiry rule (at least 60 days after the last shipment day) rather than a date. Does the system work out the expiry date from that rule, or does the user enter it?
  - Q11: Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)?

### S5-F13 | Key field | Field | in build: Yes P0
> Tolerance [From Contract]

- **Requirement:** The system shall take the quantity tolerance from the confirmed contract record and show it in field 39A of the SWIFT LC draft.
- **Business rules:**
  - Source: From Contract. (S5-F13)
  - Tolerance 39A reads 'plus or minus 2 percent', from the contract. (PM section 6 Step 5)
  - Tolerance is carried from the contract. (PM R11)
- **Exceptions:**
  - The contract has no tolerance clause. - The field is shown empty for the user to fill (S5-A08).
- **Acceptance criteria:**
  - Given the contract tolerance is 2% more or less at seller's option, when the draft is generated, then 39A shows plus or minus 2 percent.
  - Given the tolerance is empty in the confirmed contract record, when the draft is created, then 39A is shown empty for the user to fill.

### S5-F14 | Key field | Field | in build: Yes P0
> Load Port [From Contract]

- **Requirement:** The system shall take the load port from the confirmed contract record and show it in field 44E of the SWIFT LC draft.
- **Business rules:**
  - Source: From Contract. (S5-F14)
  - Load port 44E is taken from the contract. (PM section 6 Step 5)
- **Exceptions:**
  - The contract names only an origin, while the nomination names the actual load ports. - Open question Q-S5-F14-1
- **Acceptance criteria:**
  - Given the confirmed contract names a load port, when the draft is generated, then 44E shows that port.
  - Given the confirmed contract names no load port, when the draft is created, then 44E shows the contract's origin text as written and no port is taken from the TC or the vessel nomination.
- **Assumptions:**
  - Default for Q-S5-F14-1: The system fills 44E with the load port or origin text as written in the confirmed contract. The user may change it on the draft, for example to the load ports named in the vessel nomination, and the change is kept in the audit trail.
- **Open questions:**
  - Q-S5-F14-1: When the contract names only an origin (for example 'any origin except Paraguay') and the vessel nomination names the actual load ports, what goes into the load port field (44E)?

### S5-F15 | Key field | Field | in build: Yes P0
> Discharge Port [From Contract]

- **Requirement:** The system shall take the discharge port from the confirmed contract record and show it in field 44F of the SWIFT LC draft.
- **Business rules:**
  - Source: From Contract. (S5-F15)
  - Discharge port 44F is taken from the contract. (PM section 6 Step 5)
- **Exceptions:**
  - The discharge port changes during the voyage (port change emails). - The LC draft keeps the contract value; port changes are linked to the vessel timeline (S3-A06).
- **Acceptance criteria:**
  - Given the confirmed contract parity is CNF one safe port Kandla, when the draft is generated, then 44F shows Kandla.
  - Given the discharge port is empty in the confirmed contract record, when the draft is created, then 44F is shown empty for the user to fill.

### S5-F16 | Key field | Field | in build: Yes P0
> Shipment Terms [From Contract]

- **Requirement:** The system shall take the shipment terms from the confirmed contract record and place them in the LC documents.
- **Business rules:**
  - Source: From Contract. (S5-F16)
  - Partial shipment is field 43P and transshipment is field 43T in the SWIFT LC draft. (PM section 6 Step 5)
- **Exceptions:**
  - The draft states partial shipment 'NOT ALLOWED' where the contract allows part shipment (sample). - Open question Q11
- **Acceptance criteria:**
  - Given the confirmed contract parity is CNF one safe port Kandla, when the draft is generated, then the shipment terms on the draft are the contract's terms.
  - Given the contract allows part shipment, when the draft is generated, then 43P does not state a term that differs from the contract without the user seeing it.
- **Assumptions:**
  - Default for Q-S5-F16-1: Shipment Terms covers parity, partial shipment (43P), transshipment (43T) and the shipment period extension, each from the confirmed contract. A term the contract does not state is left empty and flagged, and the draft cannot be submitted until the user fills it.
  - Default for Q11: Not built. The system does not check the LC draft against the contract's LC terms; the preparer and the approver check them.
- **Open questions:**
  - Q-S5-F16-1: Which contract terms make up 'Shipment Terms' on the LC: the parity (for example CNF), partial shipment (43P), transshipment (43T), the shipment period extension, or all of these?
  - Q11: Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)?

### S5-F17 | Key field | Field | in build: Yes P0
> FEMA Declaration [Required]

- **Requirement:** The system shall require the FEMA declaration on every LC draft and shall not submit a draft for approval without it.
- **Business rules:**
  - FEMA Declaration: Required. (S5-F17)
  - FEMA declaration, OGL status and insurance value are required on every LC. (PM R13)
- **Acceptance criteria:**
  - Given a draft with the FEMA declaration complete, when the user submits it, then the submission is accepted.
  - Given a draft without the FEMA declaration, when the user submits it, then the system does not submit it and shows the FEMA declaration as missing.
- **Assumptions:**
  - Default for Q-S5-F17-1: The FEMA declaration is the bank's fixed text filled with the trade data, and any other choice or value the form asks for is entered by the user. The draft cannot be submitted until it is filled.
- **Open questions:**
  - Q-S5-F17-1: What does the FEMA declaration need from the system: only the bank's fixed text filled with trade data, or also a choice or value that the user must give?

### S5-F18 | Key field | Field | in build: Yes P0
> OGL Status [Required]

- **Requirement:** The system shall require the OGL status on every LC draft and shall not submit a draft for approval without it.
- **Business rules:**
  - OGL Status: Required. (S5-F18)
  - FEMA declaration, OGL status and insurance value are required on every LC. (PM R13)
- **Acceptance criteria:**
  - Given a draft with the OGL status filled, when the draft is generated, then the OGL declaration shows that status.
  - Given a draft with no OGL status, when the user submits it, then the system does not submit it and shows the OGL status as missing.
- **Assumptions:**
  - Default for Q-S5-F18-1: The user sets the OGL status on each draft, and the system never fills it on its own. The user selects it from a list kept as an admin setting; the list starts empty, and while it is empty the user types the status. The draft cannot be submitted without it.
- **Open questions:**
  - Q-S5-F18-1: What values can 'OGL Status' take, and where does the value come from (commodity, contract, or a user choice)?

### S5-F19 | Key field | Field | in build: Yes P0
> Insurance Value [Required]

- **Requirement:** The system shall require the insurance value on every LC draft and shall not submit a draft for approval without it.
- **Business rules:**
  - Insurance Value: Required. (S5-F19)
  - FEMA declaration, OGL status and insurance value are required on every LC. (PM R13)
  - Under the contract, insurance is by the buyer (Emami). (PM section 6 Step 2)
- **Acceptance criteria:**
  - Given a draft with an insurance value, when the draft is generated, then the insurance declaration shows that value.
  - Given a draft with no insurance value, when the user submits it, then the system does not submit it and shows the insurance value as missing.
- **Assumptions:**
  - Default for Q-S5-F19-1: The user enters the insurance value on each draft, and the system does not calculate it. The tranche LC amount is shown next to the field for reference. The draft cannot be submitted without it.
- **Open questions:**
  - Q-S5-F19-1: How is the insurance value on the insurance declaration worked out (from the tranche LC amount, by a basis the insurer sets, or entered by the user)?

### S5-F20 | Key field | Field | in build: Yes P0
> Funding Code (from Step 4.0) [From Financing Quotation]

- **Requirement:** The system shall take the funding code of each LC from the quote of its LC line.
- **Business rules:**
  - Source: From Financing Quotation (Step 4). (S5-F20)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
- **Exceptions:**
  - The quote validity date has passed when the LC is created. - Open question Q-S5-F20-1
- **Acceptance criteria:**
  - Given a line whose quote has the funding code FC-XXXX and the go-ahead, when its LC draft is opened, then the draft shows FC-XXXX.
  - Given two lines with different funding codes, when their drafts are opened, then each draft shows only the code of its own line.
  - Given a line in another currency than its contract, when its documents are asked for, then the system refuses and names both currencies.
- **Exclusions:**
  - Funding-code and confirmation-cost validation against bank statements (P-X13)
- **Assumptions:**
  - Default for Q-S5-F20-1: The final documents need the go-ahead of finance, and the application cannot be recorded as given to the bank after the last valid day of the quote. Finance records a new quote or a new last day first.
- **Open questions:**
  - Q-S5-F20-1: If the quote validity date of the approved financing has passed when the LC is created, should the system warn, block, or ask Treasury to confirm again?

### S5-F21 | Key field | Field | in build: Yes P0
> Confirmation Cost (from Step 4.0) [From Financing Quotation]

- **Requirement:** The system shall take the confirmation cost of each LC from the confirmation part of the quote of its LC line.
- **Business rules:**
  - Source: From Financing Quotation (Step 4). (S5-F21)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - Confirmation cost currency is the same as the LC currency. (PM R15)
- **Exceptions:**
  - The real bank quote also carries a handling charge per claim and a minimum confirmation charge. - Open question Q17
- **Acceptance criteria:**
  - Given a line whose quote has a confirmation rate of 0.45% and the go-ahead, when its LC draft is opened, then the draft shows 0.45%.
  - Given two banks with different approved confirmation costs, when their drafts are created, then each draft shows only its own bank's confirmation cost.
- **Exclusions:**
  - Funding-code and confirmation-cost validation against bank statements (P-X13)
- **Assumptions:**
  - Currency for confirmation cost is consistent with LC currency (P-M21)
  - Default for Q17: Not built as fields. The rate text of a quote part can hold such a charge as the bank wrote it.
  - Default for Q-S5-F21-1: The confirmation cost is kept on the LC record. It is printed in a bank document only where that bank's template has a place for it.
- **Open questions:**
  - Q17: Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not?
  - Q-S5-F21-1: Where is the confirmation cost printed in the bank's documents (application form, covering letter), or is it only kept on the LC record?

### S5-F22 | Key field | Field | in build: Yes P0
> Supplier-specific Standard Clauses [From Supplier Master]

- **Requirement:** The system shall take the supplier-specific standard clauses from the Supplier Master record of the contract's supplier.
- **Business rules:**
  - Source: From Supplier Master. (S5-F22)
  - Supplier contract details (standard clauses and terms) are entered by hand by the admin in the Supplier Master. (D13)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
- **Exceptions:**
  - The supplier has no clauses in the Supplier Master. - Open question Q-S5-F22-1
- **Acceptance criteria:**
  - Given the supplier has standard clauses in the Supplier Master, when the draft is generated, then the draft carries those clauses.
  - Given the supplier has no clauses in the Supplier Master, when the draft is created, then the system does not take another supplier's clauses.
- **Assumptions:**
  - Default for Q-S5-F22-1: LC creation is blocked for that supplier until the admin adds its standard clauses in the Supplier Master. The message names what is missing.
  - Default for Q-S5-A05-2: Documents required (46A) and additional conditions (47A) come from the Supplier Master clauses, and presentation period (48), charges (71B) and instructions (78) come from the issuing bank's template. The contract's clause text is shown next to each for the user to compare. A field with no text is flagged, and the draft cannot be submitted until the user fills it.
- **Open questions:**
  - Q-S5-F22-1: What should the system do when the supplier on the contract has no standard clauses in the Supplier Master?
  - Q-S5-A05-2: Where do the texts for documents required (46A), additional conditions (47A), presentation period (48), charges (71B) and instructions (78) come from: the Supplier Master clauses, the bank's template, or the contract?
- **Conflicts:** The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. The decisions win for the build.

### S5-A01 | Expected automation | Requirement | in build: Yes P0
> Contract record + approved Treasury financing allocation available in system.

- **Requirement:** The system shall show the LC draft of a line at any time, and shall make the final LC documents only when Steps 2 and 3 are approved, the total of the lines is right, and finance gave the go-ahead.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - LC preparation can start at any time; the final documents wait for the contract, the vessel and the go-ahead (D33). (PM section 6 Step 5)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
- **Exceptions:**
  - A revised contract arrives after LC drafts exist. - Open question Q5
  - The LC line changes after its draft exists. - Open question Q-S5-A03-1
- **Acceptance criteria:**
  - Given a trade with Steps 2 and 3 approved, the right total and the go-ahead for a line, when the user asks for the documents of that line, then they are made.
  - Given the same trade without the go-ahead, when the user asks for the documents, then the system refuses and says that the go-ahead of finance is missing.
  - Given a trade whose contract or vessel is not approved yet, when the user opens Step 5, then the draft is shown, and the documents are refused with the name of the open step.
- **Assumptions:**
  - Finance gives the go-ahead before the final LC documents (S5-M06, D34)
  - Contract data is available (S5-M07)
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
  - Default for Q-S5-A03-1: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays. When a line moves to another trade, the old draft is kept as cancelled and a new one is made. Nothing can be changed after the application is given to the bank (decision D32).
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?
  - Q-S5-A03-1: If Treasury changes an approved allocation after LC drafts exist (for example a bank declines or quotes only part of its share), what happens to the drafts already made?
- **Conflicts:** The scope says LC creation needs an approved Treasury allocation. Decision D33 (Final, meeting of 18 December 2026) changed this. D33 wins for the build.

### S5-A02 | Expected automation | Requirement | in build: Yes P0
> User selects 'Create LC' for the contract.

- **Requirement:** The system shall show on each trade which LC lines are ready for their documents, and let the user make the documents of a line with one action. A separate 'Create LC' action is not needed.
- **Business rules:**
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - The user opens the LC list, and contract, bank, quantity and funding code are already filled. (9 June proposal)
- **Exceptions:**
  - The documents are asked for again for a line that already has a draft. - Open question Q-S5-A02-1
- **Acceptance criteria:**
  - Given a trade with one line that is ready and one that is not, when the user opens Step 5, then the first one offers its documents, and the second one says what is missing.
  - Given the user makes the documents of a line, when the action completes, then the documents are stored on its draft and the action is in the audit trail.
- **Assumptions:**
  - Default for Q-S5-A02-1: There is no 'Create LC' action. Every LC line that is linked to a trade and has a bank has one LC draft, which the system makes and keeps up to date, so a second one cannot exist.
  - Default for Q16: Not built. No LC opening deadline is shown.
  - Default for Q14: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
- **Open questions:**
  - Q-S5-A02-1: What should happen when 'Create LC' is selected again for a contract that already has LC drafts: block it, replace the drafts, or add new ones?
  - Q16: Should the build show an LC opening deadline per trade (the contract ties it to the seller's shipment advice and the vessel's ETA at the load port; Emami's vessel tracker has an "LC Opening Deadline" column)?
  - Q14: Who does what between the Trade team and the Finance team in Step 5?
- **Conflicts:** The scope says the user selects 'Create LC' for a contract. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

### S5-A03 | Expected automation | Requirement | in build: Yes P0
> System auto-splits LC creation into multiple drafts per Treasury bank allocation (e.g., 3 LC drafts for 3,000/4,000/3,000 MT).

- **Requirement:** The system shall keep one LC draft for each LC line, carrying the line's bank, quantity, funding code and confirmation cost.
- **Business rules:**
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
- **Exceptions:**
  - The lines use the contract tolerance, so they do not add up exactly to the contract quantity. - Open question Q9
  - The LC line changes after its draft exists. - Open question Q-S5-A03-1
- **Acceptance criteria:**
  - Given LC lines of 3,000 / 4,000 / 3,000 MT, when Step 5 is opened, then there are three drafts with those quantities and banks.
  - Given a trade with a single LC line, when Step 5 is opened, then there is one draft.
  - Given a line is changed, when its draft is opened, then the draft follows the line, and the documents, the go-ahead and the values typed in the draft are removed.
- **Assumptions:**
  - Finance gives the go-ahead before the final LC documents (S5-M06, D34)
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
  - Default for Q-S5-A03-1: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays. When a line moves to another trade, the old draft is kept as cancelled and a new one is made. Nothing can be changed after the application is given to the bank (decision D32).
- **Open questions:**
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?
  - Q-S5-A03-1: If Treasury changes an approved allocation after LC drafts exist (for example a bank declines or quotes only part of its share), what happens to the drafts already made?
- **Conflicts:** The 9 June proposal Step 5 page says the user selects the issuing bank and the template follows, but the scope says the system splits LC creation per Treasury bank allocation (S5-A03, S5-F07). The scope wins for the build (D21: the build follows the 9 June full scope). The scope says LC creation is split by the Treasury allocation. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

### S5-A04 | Expected automation | Requirement | in build: Yes P0
> For each LC draft, system retrieves: contract data, vessel data, funding code, confirmation cost, supplier-specific standard clauses, and bank-specific document templates.

- **Requirement:** For each LC draft, the system shall retrieve the contract data, vessel data, funding code, confirmation cost, supplier-specific standard clauses and the issuing bank's document templates from their recorded sources.
- **Business rules:**
  - For each LC draft the system retrieves contract data, vessel data, funding code, confirmation cost, supplier-specific standard clauses and bank-specific document templates. (S5-A04)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - The SWIFT LC draft also needs the draft tenor (42C, from the financing terms) and the reimbursing bank (53D, from financing), which are not in the Step 5 field list. (PM section 6 Step 5)
  - Vessel particulars come from the Q88 and the nomination. (D12)
- **Exceptions:**
  - The issuing bank has no templates in the Bank Master. - Open question Q-S5-A04-1
  - The supplier has no clauses in the Supplier Master. - Open question Q-S5-F22-1
  - The seller substitutes the vessel ('obn or sub') after drafts are made. - Open question Q-S5-A04-3
- **Acceptance criteria:**
  - Given a confirmed contract, an approved vessel and an LC line with the go-ahead, when its documents are made, then they hold the contract data, the vessel data, the line's funding code and confirmation cost, the supplier's clauses and its own bank's templates.
  - Given the issuing bank of a line has no templates in the Bank Master, when its documents are asked for, then the system does not use another bank's templates for it.
- **Assumptions:**
  - Contract data is available (S5-M07)
  - Supplier-specific standard clauses are maintained as a configurable master (S5-M05)
  - Default for Q-S5-A04-1: The documents of that line cannot be made, with a message naming the missing templates. The other lines of the trade are not affected.
  - Default for Q-S5-A04-2: Vessel name and IMO number are filled in every document whose bank template has a place for them. No other vessel value is used.
  - Default for Q-S5-A04-3: The documents made are removed and made again with the new vessel. The quote and the go-ahead stay.
  - Default for Q-S5-F22-1: LC creation is blocked for that supplier until the admin adds its standard clauses in the Supplier Master. The message names what is missing.
- **Open questions:**
  - Q-S5-A04-1: What should the system do when the issuing bank of a tranche has no document templates in the Bank Master: stop LC creation for that bank, or create the draft with the missing documents marked?
  - Q-S5-A04-2: Which vessel data (for example vessel name, IMO number) must appear in which LC documents, given that the Step 5 field list names no vessel field?
  - Q-S5-A04-3: If the seller substitutes the vessel after LC drafts are made, are the drafts updated with the new vessel or made again?
  - Q-S5-F22-1: What should the system do when the supplier on the contract has no standard clauses in the Supplier Master?

### S5-A05 | Expected automation | Requirement | in build: Yes P0
> System maps fields to bank-specific templates.

- **Requirement:** The system shall place each LC field into its place in each of the issuing bank's templates, so that the bank's own forms and the SWIFT LC draft are filled from the draft's values.
- **Business rules:**
  - System maps fields to bank-specific templates. (S5-A05)
  - Bank Word forms are filled with docxtpl; PDF copies are made with Gotenberg. (D19)
  - SWIFT LC draft fields and their sources: 40A irrevocable; 31D expiry and place; 50 applicant (Emami); 59 beneficiary (contract); 32B amount (quantity x price for the tranche, also in words); 39A tolerance (contract); 41A the seller's nominated bank by negotiation; 42C draft at (financing terms); 42A drawee (issuing bank); 43P and 43T; 44E and 44F (contract); 44C latest shipment date; 45A goods; 46A documents required; 47A additional conditions; 71B charges; 48 presentation period; 49 confirmation; 53D reimbursing bank (financing); 78 instructions; 57D advise through; 72 sender to receiver. (PM section 6 Step 5)
- **Exceptions:**
  - The bank's form or template changes. - Open question Q-S5-A05-1
  - No source is stated for the texts of 46A, 47A, 48, 71B and 78. - Open question Q-S5-A05-2
- **Acceptance criteria:**
  - Given the sample contract and a 1,000 MT tranche, when the SWIFT LC draft is generated, then 50 shows Emami, 59 shows the contract beneficiary, 32B shows USD 1,174,000, 39A shows plus or minus 2 percent and 44F shows Kandla.
  - Given a field that has a place in the bank's template but no value on the draft, when the document is generated, then the place is left empty and no value is guessed.
- **Exclusions:**
  - SWIFT generation (S5-X03)
- **Assumptions:**
  - Format for publishing Bank documents - Word/PDF (S5-M05)
  - Default for Q-S5-A05-1: The admin loads the new template in the Bank Master, and the old one is kept, not overwritten. Documents already made keep the template they were made with. Until the application is given to the bank, the user may make the documents again with the new template.
  - Default for Q-S5-A05-2: Documents required (46A) and additional conditions (47A) come from the Supplier Master clauses, and presentation period (48), charges (71B) and instructions (78) come from the issuing bank's template. The contract's clause text is shown next to each for the user to compare. A field with no text is flagged, and the draft cannot be submitted until the user fills it.
- **Open questions:**
  - Q-S5-A05-1: When a bank changes its form or template, who loads the new template, and what happens to drafts already made with the old one?
  - Q-S5-A05-2: Where do the texts for documents required (46A), additional conditions (47A), presentation period (48), charges (71B) and instructions (78) come from: the Supplier Master clauses, the bank's template, or the contract?

### S5-A06 | Expected automation | Requirement | in build: Yes P0
> System auto-generates the full bank-specific document set (10-12 documents) including FEMA, OGL, Insurance declaration, LC undertaking, Covering letter.

- **Requirement:** The system shall generate the full bank-specific document set for each tranche (10 to 12 documents), including the FEMA, OGL and insurance declarations, the LC undertaking and the covering letter.
- **Business rules:**
  - System auto-generates the full bank-specific document set (10 to 12 documents) including FEMA, OGL, insurance declaration, LC undertaking and covering letter. (S5-A06)
  - Up to 12 templates per bank. (S5-M04)
  - Bank documents are published in Word or PDF format. (S5-M05)
  - The covering letter lists the enclosures. (PM section 6 Step 5)
  - The amount in words must match the amount in figures. (PM section 6 Step 5)
- **Exceptions:**
  - Stamp paper cannot be generated as a document. - Open question Q-S5-D07-1
  - The insurance policy copy is a file, not a generated document. - Open question Q-S5-D08-1
  - A document needs a signature or self-certification. - Open question Q-S5-D09-1
- **Acceptance criteria:**
  - Given a bank whose document set is set up in the Bank Master, when the draft is generated, then every document of that set is produced, including the FEMA, OGL and insurance declarations, the LC undertaking and the covering letter.
  - Given the generated pack, when the user opens the covering letter, then it lists every enclosure of that pack.
  - Given the generated pack, when the user compares the amount in words with the amount in figures, then they state the same amount.
- **Exclusions:**
  - Digital signature (S5-X01)
- **Assumptions:**
  - Number of templates per bank - upto 12 (S5-M04)
  - Format for publishing Bank documents - Word/PDF (S5-M05)
  - Default for Q-S5-D07-1: If the bank's template set includes a stamp paper text, it is filled like any other template. Otherwise the stamp paper is listed in the pack as an item the user arranges.
  - Default for Q-S5-D08-1: The user attaches the current policy copy to each LC pack. The pack cannot be submitted for approval while it is missing.
  - Default for Q-S5-D09-1: Yes. The system produces unsigned documents for wet signature. Digital signature stays excluded (S5-X01).
- **Open questions:**
  - Q-S5-D07-1: For the stamp paper, should the system produce the text to be printed on it, or only list it as an item of the pack for the user to arrange?
  - Q-S5-D08-1: Where does the marine insurance open cover policy copy come from (uploaded once and kept on file, or attached per LC), and who keeps it current?
  - Q-S5-D09-1: For documents that need a signature or self-certification (for example the self-certified copy of the sales contract), does the system produce an unsigned copy for a wet signature?

### S5-A07 | Expected automation | Requirement | in build: Yes P0
> User reviews each generated draft.

- **Requirement:** The system shall let the user review each generated LC draft and each document in it, as it will go to the bank, before submitting it.
- **Business rules:**
  - User reviews each generated draft. (S5-A07)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - User performs final validation. (S5-M08)
  - QA for accuracy of extracted data is done by the client. (P-M26)
- **Exceptions:**
  - The draft differs from the contract's LC clauses. - Open question Q11
- **Acceptance criteria:**
  - Given a contract with three drafts, when the user opens LC review, then each draft can be opened on its own with its bank, tranche quantity and documents.
  - Given a generated pack, when the user reviews it, then each document can be opened in the form in which it will go to the bank (Word or PDF).
  - Given the user returns to a draft later, when they open it, then the review shows the latest values, including earlier edits.
- **Assumptions:**
  - User performs final validation (S5-M08)
  - Default for Q11: Not built. The system does not check the LC draft against the contract's LC terms; the preparer and the approver check them.
- **Open questions:**
  - Q11: Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)?

### S5-A08 | Expected automation | Requirement | in build: Yes P0
> User edits only exceptional fields.

- **Requirement:** The system shall let the user edit exceptional fields on a draft, apply each edit to every document of that draft, and record each edit in the audit trail.
- **Business rules:**
  - User edits only exceptional fields. (S5-A08)
  - The user edits only exceptional fields and submits the LC for approval. (PM R14)
  - Every action is recorded in the audit trail. (PM R17)
- **Exceptions:**
  - The user edits a value that came from the contract, the LC line or its quote. - Open question Q-S5-A08-1
- **Acceptance criteria:**
  - Given the user edits a field on a draft, when the change is saved, then every document of that draft shows the new value and the audit trail records the old value, the new value, the user and the time.
  - Given the user edits a field on the draft for bank A, when the change is saved, then the drafts for the other banks do not change.
  - Given a 46A or 47A text of 100 lines of 65 characters, when the user changes its last word, then the change is saved and the audit trail shows the whole old and new text.
- **Assumptions:**
  - Default for Q-S5-A08-1: The quantity, price, LC amount, currency, issuing bank, funding code and confirmation cost cannot be edited on the draft; they are changed on the LC line or its quote. Every other field may be edited on the draft, and every edit keeps the old and the new value in the audit trail.
  - Default for Q14: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
- **Open questions:**
  - Q-S5-A08-1: Which LC draft fields may the user edit, and which must stay as taken from their source (contract, Treasury allocation, financing quote, masters)?
  - Q14: Who does what between the Trade team and the Finance team in Step 5?

### S5-A09 | Expected automation | Requirement | in build: Yes P0
> User submits LC for approval workflow.

- **Requirement:** The system shall let the user submit a reviewed LC draft into the approval workflow, where the approval authority approves it or returns it for changes.
- **Business rules:**
  - User submits LC for approval workflow. (S5-A09)
  - The approval authority is accountable for Step 5; Treasury is consulted on funding codes and costs; the issuing bank is informed by receiving the pack. (PM section 4)
  - The approval authority approves or returns the LC draft; a returned draft goes back to LC preparation. (PM section 5)
  - FEMA declaration, OGL status and insurance value are required on every LC. (PM R13)
  - After approval, the pack is printed, signed and given to the bank by hand; an email is an optional copy (D36). (D17)
  - Every action is recorded in the audit trail. (PM R17)
- **Exceptions:**
  - The approval authority returns the draft for changes. - The draft goes back to LC preparation, is changed and is submitted again (PM section 5).
  - A required item (FEMA declaration, OGL status or insurance value) is missing. - The draft is not submitted until it is filled (PM R13, S5-F17, S5-F18, S5-F19).
- **Acceptance criteria:**
  - Given a reviewed draft with all required items, when the user submits it, then the approval authority can open it and approve it or return it.
  - Given two users who each prepared the pack of one bank, when each opens the other's pack, then they can approve it, and neither can approve the pack they prepared or changed.
  - Given the approval authority returns a draft, when the preparer opens it, then they can change it and submit it again, and both the return and the new submission are in the audit trail.
  - Given a draft without the OGL status, when the user submits it, then the system does not submit it and shows the missing item.
  - Given the LC date has not come or the quote has ended, when the application is given to the bank by hand or by email, then the system refuses.
  - Given an application was given to the bank, when an LC with an earlier issue date is recorded, then the system refuses.
- **Exclusions:**
  - Digital signature (S5-X01)
  - Bank API submission (S5-X02)
- **Assumptions:**
  - User performs final validation (S5-M08)
  - Default for Q10: One approval level: a user with change rights on the LC area approves the LC pack, and must be a different user from the one who prepared it. An administrator can switch this check off; it is on at the start.
  - Default for Q13: LC Status has five values: Draft, Submitted for approval, Approved, Given to bank and Issued.
  - Default for Q14: As in the current role matrix: the Trade team and Import/Export prepare and approve LC packs; Treasury and Finance own financing (Step 4); Finance maintains the masters; Audit views everything.
  - Default for Q12: The user types the LC number and the issue date after the bank issues the LC. The system does not read them from bank emails.
- **Open questions:**
  - Q10: Who is the approval authority for the LC pack, and is it one level or more?
  - Q13: Which statuses does "LC Status" have after submission (submitted, approved, sent, issued, amended)?
  - Q14: Who does what between the Trade team and the Finance team in Step 5?
  - Q12: How does the LC number reach the system after the bank issues the LC (typed by the user, or read from a bank email)?
- **Conflicts:** The scope excludes automated bank dispatch (S5-X04) and the proposal says LC submission to the bank is manual and outbound email is excluded (P-M28, P-X20), but decision D17 (Final) puts the LC pack email to the bank in scope, sent through Microsoft Graph from the shared mailbox. D17 wins for the build.

### S5-X01 | Exclusion | Exclusion | in build: No P2
> Digital signature

- **Requirement:** The system shall not apply digital signatures to LC documents. Documents that need a signature are signed outside the system.
- **Business rules:**
  - Digital signature is excluded from Step 5. (S5-X01)
  - Digital signature handling is excluded. (P-X22)
- **Acceptance criteria:**
  - Given a generated LC pack, when the user reviews or downloads it, then the system offers no digital signature option.
- **Exclusions:**
  - Digital signature (S5-X01, P-X22)
- **Assumptions:**
  - Default for Q-S5-D09-1: Yes. The system produces unsigned documents for wet signature. Digital signature stays excluded (S5-X01).
- **Open questions:**
  - Q-S5-D09-1: For documents that need a signature or self-certification (for example the self-certified copy of the sales contract), does the system produce an unsigned copy for a wet signature?

### S5-X02 | Exclusion | Exclusion | in build: No 
> Bank API submission

- **Requirement:** The system shall not submit LC applications to any bank through a bank API.
- **Business rules:**
  - Bank API submission is excluded from Step 5. (S5-X02)
  - Bank API integration is excluded. (P-X19)
  - Bank API stays out of the build. (D21)
- **Acceptance criteria:**
  - Given an approved LC pack, then the system offers no submission to the bank through a bank API; the pack is downloaded and given to the bank by hand (D36).
- **Exclusions:**
  - Bank API submission (S5-X02, P-X19, D21)

### S5-X03 | Exclusion | Exclusion | in build: No 
> SWIFT generation

- **Requirement:** The system shall not create or send SWIFT messages. It fills the bank's SWIFT-format LC draft (Annexure I) only as a Word or PDF document in the pack.
- **Business rules:**
  - SWIFT generation is excluded from Step 5. (S5-X03)
  - Automatic SWIFT messaging is excluded. (P-X04)
  - SWIFT stays out of the build. (D21)
  - The real pack includes the SWIFT LC draft (Annexure I) as a document. (PM section 6 Step 5)
- **Acceptance criteria:**
  - Given an approved LC pack, then the system offers no creation or sending of a SWIFT message.
  - Given the issuing bank's set includes the SWIFT LC draft (Annexure I), when the pack is generated, then the draft is produced as a Word or PDF document only.
- **Exclusions:**
  - SWIFT generation (S5-X03, P-X04, D21)
- **Assumptions:**
  - Default for Q-S5-X03-1: Yes. The SWIFT-format LC draft (Annexure I) is filled as a Word and PDF document in the pack. Creating or sending a SWIFT message stays excluded.
- **Open questions:**
  - Q-S5-X03-1: Please confirm that the SWIFT-format LC draft (Annexure I) is filled as a Word or PDF document in the pack, and that only creating or sending a SWIFT message is excluded.
- **Conflicts:** The scope excludes SWIFT generation (S5-X03, P-X04), while the real bank pack includes a SWIFT-format LC draft (Annexure I) that the build fills as a document (PM section 6 Step 5). Read together, the build fills Annexure I as a Word or PDF document and does not create or send a SWIFT message; Emami to confirm (Q-S5-X03-1).

### S5-X04 | Exclusion | Exclusion | in build: Yes P0
> Automated bank dispatch (LC files exported for manual submission)

- **Requirement:** The system shall let the user download the approved LC documents, which a person prints, gets signed and gives to the bank, and shall record the date. A copy can also be emailed to the bank from the shared trade mailbox.
- **Business rules:**
  - Outbound email, including the LC pack email to the bank, is sent through Microsoft Graph Mail.Send from the shared mailbox. (D17)
  - Only the approved pack goes to the issuing bank. (PM section 6 Step 5)
  - The Bank Master holds the banks' contact emails. (P-M14)
  - LC files are exported for manual submission. (S5-X04)
  - Every action is recorded in the audit trail. (PM R17)
- **Exceptions:**
  - The approval authority has not approved the pack. - The pack is not sent; it goes to the bank only after approval (PM section 5).
- **Acceptance criteria:**
  - Given an approved LC pack, when the user records the day it was given to the bank, then the LC line is locked, and the LC register and MIS show 'Given to bank' with that day.
  - Given the LC date of finance is tomorrow, when a user records today as the day it was given to the bank, then the system refuses, because the LC must not go to the bank before that date.
  - Given an approved LC pack, when the user chooses to download it, then all files of the pack can be downloaded for manual submission.
- **Exclusions:**
  - Bank API submission (S5-X02)
- **Assumptions:**
  - Default for Q-S5-X04-1: The documents are printed, signed and given to the bank by hand, and a user records the date, which locks the line (decision D36). An email with the pack is an optional copy. Only Treasury or Finance can send it, after seeing the email.
  - Default for Q12: The user types the LC number and the issue date after the bank issues the LC. The system does not read them from bank emails.
- **Open questions:**
  - Q-S5-X04-1: Is the approved LC pack emailed to the bank automatically on approval, or when a user selects send, and who may send it?
  - Q12: How does the LC number reach the system after the bank issues the LC (typed by the user, or read from a bank email)?
- **Conflicts:** The scope excludes automated bank dispatch (S5-X04) and the proposal says LC submission to the bank is manual and outbound email is excluded (P-M28, P-X20), but decision D17 (Final) puts the LC pack email to the bank in scope, sent through Microsoft Graph from the shared mailbox. D17 wins for the build. The download for manual submission named in the scope stays as well. The scope says the pack is submitted by download or by hand, and D17 added an email to the bank. Decision D36 (Final, meeting of 18 December 2026) changed this. D36 wins for the build.

### S5-M01 | Assumption | Assumption | in build: Not a build item 
> POC assumptions

- **Requirement:** This line is the heading of the POC volume assumptions that follow (S5-M02 to S5-M05). It carries no requirement of its own; whether these POC numbers hold for the production build is an open question.
- **Business rules:**
  - The screens are built as production code for the live application, not as a prototype. (D22)
- **Acceptance criteria:**
  - Given the BRD playback with Emami, when the POC volume assumptions are reviewed, then Emami confirms whether they hold for the production build.
- **Assumptions:**
  - POC assumptions (S5-M01)
  - Default for Q-S5-M01-1: The counts are design volumes, not limits: the masters accept more without a code change. Whether extra volume is a change request is for the owner to decide.
- **Open questions:**
  - Q-S5-M01-1: Do the POC volume assumptions (10 suppliers, 4 banks, up to 12 templates per bank) still hold for the production build, and what happens if Emami has more?
- **Conflicts:** The scope and proposal call these POC assumptions (S5-M01, P-M01), but decisions D21 and D22 (Final) make this a live production build on the 9 June full scope. The decisions win for the build; the numbers stay as stated until Emami answers Q-S5-M01-1.

### S5-M02 | Assumption | Assumption | in build: Yes 
> Number of suppliers - 10

- **Requirement:** The build relies on about 10 suppliers in the Supplier Master. No source says what happens if Emami has more; this is an open question.
- **Business rules:**
  - Number of suppliers - 10. (S5-M02)
  - Number of suppliers - 10. (P-M02)
- **Exceptions:**
  - Emami has more than 10 suppliers. - Open question Q-S5-M01-1
- **Acceptance criteria:**
  - Given the Supplier Master at go-live, when the team counts the suppliers with standard clauses, then the count is within the assumed 10, or the difference is raised with Emami.
- **Assumptions:**
  - Number of suppliers - 10 (S5-M02, P-M02)
  - Default for Q-S5-M01-1: The counts are design volumes, not limits: the masters accept more without a code change. Whether extra volume is a change request is for the owner to decide.
- **Open questions:**
  - Q-S5-M01-1: Do the POC volume assumptions (10 suppliers, 4 banks, up to 12 templates per bank) still hold for the production build, and what happens if Emami has more?

### S5-M03 | Assumption | Assumption | in build: Yes 
> Number of banks - 4

- **Requirement:** The build relies on 4 banks in the Bank Master, each with its own document set. No source says what happens if Emami uses more; this is an open question.
- **Business rules:**
  - Number of banks - 4. (S5-M03)
  - Number of banks - 4. (P-M03)
- **Exceptions:**
  - Emami uses more than 4 banks. - Open question Q-S5-M01-1
- **Acceptance criteria:**
  - Given the Bank Master at go-live, when the team counts the banks with LC document sets, then the count is within the assumed 4, or the difference is raised with Emami.
- **Assumptions:**
  - Number of banks - 4 (S5-M03, P-M03)
  - Default for Q-S5-M01-1: The counts are design volumes, not limits: the masters accept more without a code change. Whether extra volume is a change request is for the owner to decide.
- **Open questions:**
  - Q-S5-M01-1: Do the POC volume assumptions (10 suppliers, 4 banks, up to 12 templates per bank) still hold for the production build, and what happens if Emami has more?

### S5-M04 | Assumption | Assumption | in build: Yes P0
> Number of templates per bank - upto 12

- **Requirement:** The system shall support a document set of up to 12 templates for each bank. No source says what happens if a bank needs more; this is an open question.
- **Business rules:**
  - Number of templates per bank - up to 12. (S5-M04)
  - Number of templates per bank - up to 12. (P-M04)
  - 10 to 12 documents per bank, varying by issuing bank. (S5-D09)
- **Exceptions:**
  - A bank needs more than 12 templates. - Open question Q-S5-M01-1
- **Acceptance criteria:**
  - Given a bank with 12 templates in the Bank Master, when a draft is generated for that bank, then all 12 documents are produced.
  - Given the Bank Master at go-live, when the team counts each bank's templates, then no bank has more than 12, or the difference is raised with Emami.
- **Assumptions:**
  - Number of templates per bank - upto 12 (S5-M04, P-M04)
  - Default for Q-S5-M01-1: The counts are design volumes, not limits: the masters accept more without a code change. Whether extra volume is a change request is for the owner to decide.
- **Open questions:**
  - Q-S5-M01-1: Do the POC volume assumptions (10 suppliers, 4 banks, up to 12 templates per bank) still hold for the production build, and what happens if Emami has more?

### S5-M05 | Assumption | Assumption | in build: Yes P0
> Format for publishing Bank documents - Word/PDFSupplier-specific standard clauses are maintained as a configurable master

- **Requirement:** This scope line joins two assumptions. The system shall publish bank documents in Word or PDF format, and shall keep supplier-specific standard clauses in a configurable Supplier Master that the admin maintains.
- **Business rules:**
  - Format for publishing bank documents is Word or PDF. (S5-M05)
  - Format for publishing bank documents is Word or PDF. (P-M05)
  - Bank Word forms are filled with docxtpl; PDF copies are made with Gotenberg; Django admin is used for master data. (D19)
  - Supplier contract details (standard clauses and terms) are entered by hand by the admin in the Supplier Master. (D13)
- **Acceptance criteria:**
  - Given a generated pack, when the user downloads a document, then it is available in Word and in PDF form; a missing PDF is flagged and the pack cannot be submitted.
  - Given the admin changes a supplier's clauses in the Supplier Master, when a new draft is created for that supplier, then the new clauses are used without any code change.
- **Assumptions:**
  - Format for publishing Bank documents - Word/PDF (S5-M05, P-M05)
  - Supplier Master with standard clauses and terms per supplier relationship (P-M15)
  - Default for Q-S5-M05-1: Both. Each document is filled on the bank's Word form and also produced as a PDF (D19). The user may download either.
- **Open questions:**
  - Q-S5-M05-1: For each bank document, is the published format Word, PDF, or both?
- **Conflicts:** The proposal says the Supplier Master is pre-configured by the client and excludes a master data maintenance UI (P-M15, P-X12), but decision D13 (Final) says the admin enters supplier clauses by hand in the Supplier Master, and D19 and D20 (Final) put Django admin and fresh admin screens in the build. The decisions win for the build.

### S5-M06 | Assumption | Assumption | in build: Yes P0
> Treasury allocation is finalized and approved before LC creation

- **Requirement:** The build relies on finance giving the go-ahead before the final LC documents, and enforces it: without the go-ahead no final document is made.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
- **Exceptions:**
  - The LC line changes after its draft exists. - Open question Q-S5-A03-1
- **Acceptance criteria:**
  - Given an LC line without the go-ahead, when the user asks for its documents, then the system refuses.
  - Given a line is moved to another trade, when the change is saved, then its old draft is kept as cancelled and cannot be given to the bank.
  - Given LC documents exist, when the team checks the audit trail, then the go-ahead of finance is recorded before the documents.
- **Assumptions:**
  - Finance gives the go-ahead before the final LC documents (S5-M06, P-M16, D34)
  - Default for Q-S5-A03-1: The draft follows its LC line. A change of bank, quantity, rate or payment removes the go-ahead, the documents made and the values typed in the draft; the expiry date stays. When a line moves to another trade, the old draft is kept as cancelled and a new one is made. Nothing can be changed after the application is given to the bank (decision D32).
- **Open questions:**
  - Q-S5-A03-1: If Treasury changes an approved allocation after LC drafts exist (for example a bank declines or quotes only part of its share), what happens to the drafts already made?
- **Conflicts:** The scope says Treasury finalizes the allocation before LC creation. Decision D34 (Final, meeting of 18 December 2026) changed this. D34 wins for the build.

### S5-M07 | Assumption | Assumption | in build: Yes P0
> Contract data is available

- **Requirement:** The build relies on a confirmed contract record from Step 2 (by email or by hand upload). Without it, no final LC document is made.
- **Business rules:**
  - Contract data is available. (S5-M07)
  - A contract can be uploaded by hand when it does not come by email or there is no TC. (PM R2)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Exceptions:**
  - The contract arrives after the vessel nomination. - LC creation waits until the contract record is confirmed (S5-A01).
  - A revised contract arrives. - Open question Q5
- **Acceptance criteria:**
  - Given an LC line with the go-ahead but no confirmed contract, when the user asks for its documents, then the system refuses and names Step 2.
  - Given LC drafts exist, when the team checks the audit trail, then the contract confirmation is recorded before the LC creation.
- **Assumptions:**
  - Contract data is available (S5-M07)
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?

### S5-M08 | Assumption | Assumption | in build: Yes P0
> User performs final validation

- **Requirement:** The build relies on the user doing the final validation of every LC draft before submitting it; the system does not replace that check. Whether the system should also check the draft against the contract's LC terms is an open question.
- **Business rules:**
  - User performs final validation. (S5-M08)
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - QA for accuracy of extracted data is done by the client. (P-M26)
- **Exceptions:**
  - The draft differs from the contract's LC clauses. - Open question Q11
- **Acceptance criteria:**
  - Given an LC draft is submitted, when the team checks the audit trail, then it shows which user submitted the draft and when.
  - Given a draft that has not been submitted by a user, then it does not reach the approval authority.
- **Assumptions:**
  - User performs final validation (S5-M08)
  - Default for Q11: Not built. The system does not check the LC draft against the contract's LC terms; the preparer and the approver check them.
- **Open questions:**
  - Q11: Should the build check the LC draft against the contract's LC terms (expiry, partial shipment, confirmation, documents)?

## Step 6: MIS Reporting & Excel Export

### S6-O01 | Business objective | Objective | in build: Yes P0
> Provide consolidated reporting and analytics across all trade-lifecycle data captured in Steps 1-5; enable Excel export of any extracted data and supplier-wise / bank-wise comparison for management review.

- **Requirement:** The system shall give management one consolidated view and dashboard across the data captured in Steps 1 to 5, with supplier-wise and bank-wise comparison and Excel export of any view.
- **Business rules:**
  - MIS covers trade-lifecycle data captured in Steps 1 to 5, with Excel export and supplier-wise and bank-wise comparison. (S6-O01)
  - MIS uses the system's own data only; Excel export only, no PDF reports; up to 10 to 12 reports. (PM R16)
  - The workflow ends at MIS reporting. (P-M27)
- **Acceptance criteria:**
  - Given trades captured through Steps 1 to 5, when a manager opens MIS, then they see the trade, contract, vessel, financing and LC data of each trade in one view and can export it to Excel.
  - Given a trade that has not yet reached the LC step, when it is shown in the consolidated view, then the columns for the later steps are empty and no value is filled in for them.
- **Exclusions:**
  - BI tool integration (S6-X01, P-X07).
  - PDF report generation in MIS (P-X10).
- **Assumptions:**
  - Source data is captured in a standard format across Steps 1 to 5 (S6-M01).
  - Default for Q-S6-A07-2: The build delivers the reports the scope names: the consolidated view, supplier-wise statistics, the bank-wise LC distribution, and the side-by-side supplier and bank comparisons. These are S6-A02 to S6-A05; supplier-wise statistics also serve as the Supplier Performance Report. Columns are the Step 6 scope fields and filters are those in S6-A01. Emami may name further reports, up to the number the proposal includes.
  - Default for Q-S6-A02-1: One row for each LC line, as in the scope's sample sheet ('Allocation per Bank'). The trade values repeat on each row. A trade without an LC line that finance released shows as one row with the financing and LC columns empty.
- **Open questions:**
  - Q-S6-A07-2: Which reports, up to the 10 to 12 included in the proposal, does Emami want, and which columns and filters does each one have?
  - Q-S6-A02-1: Should the consolidated view have one row per trade, or one row per bank tranche (LC)? One trade can have several LCs, and the scope's sample consolidated sheet shows 'Allocation per Bank'.

### S6-W01 | Current workflow | Manual step replaced | in build: Yes P0
> Today: Different teams maintain separate Excel sheets for trade, contract, vessel, financing and LC data

- **Requirement:** Instead of each team keeping its own Excel sheet, the system shall hold trade, contract, vessel, financing and LC data in its own database, and MIS shall read only from it.
- **Business rules:**
  - MIS data is sourced from the app's own database; no real-time pull from external sources. (P-M22)
  - MIS uses the system's own data only. (PM R16)
- **Acceptance criteria:**
  - Given a trade has been confirmed, its contract confirmed, its vessel approved and an LC line released by finance, when MIS is opened, then all four are shown for that trade with no Excel upload.
  - Given a team still keeps a value only in its own Excel sheet, when MIS is opened, then that value does not appear, because MIS reads only the system's data.

### S6-W02 | Current workflow | Manual step replaced | in build: Yes P0
> Analyst manually consolidates data from multiple sources into a single Excel

- **Requirement:** Instead of an analyst merging sheets by hand, the system shall build the consolidated view across Steps 1 to 5 and export it to Excel in one click.
- **Business rules:**
  - Consolidated tabular view across Steps 1 to 5. (S6-A02)
  - Excel export of any view, full or filtered, with one click. (S6-A06)
- **Acceptance criteria:**
  - Given trades in several steps, when the analyst exports the consolidated view, then one Excel file holds the data of all trades across Steps 1 to 5.
  - Given a filter on one supplier, when the analyst exports, then the Excel file holds only that supplier's trades.
- **Assumptions:**
  - Default for Q-S6-A02-1: One row for each LC line, as in the scope's sample sheet ('Allocation per Bank'). The trade values repeat on each row. A trade without an LC line that finance released shows as one row with the financing and LC columns empty.
- **Open questions:**
  - Q-S6-A02-1: Should the consolidated view have one row per trade, or one row per bank tranche (LC)? One trade can have several LCs, and the scope's sample consolidated sheet shows 'Allocation per Bank'.

### S6-W03 | Current workflow | Manual step replaced | in build: Yes P0
> Supplier-wise and bank-wise comparisons done manually

- **Requirement:** Instead of manual supplier-wise and bank-wise comparisons, the system shall compute supplier-wise statistics and bank-wise distribution and show suppliers or banks side by side.
- **Business rules:**
  - Supplier-wise statistics: count of LCs, total value, average confirmation cost, quantity discharged, on-time vs delayed. (S6-A03)
  - Bank-wise distribution: count and value of LCs per bank, average confirmation cost per bank. (S6-A04)
  - Side-by-side supplier comparison and side-by-side bank comparison. (S6-A05)
- **Acceptance criteria:**
  - Given LCs for two suppliers and two banks, when a manager opens the comparison, then the supplier statistics and bank statistics are shown side by side without manual work.
  - Given a supplier with no LC yet, when supplier statistics are shown, then its LC count is zero and no average is shown for it.
- **Assumptions:**
  - Default for Q-S6-A03-1: Only LCs with status Approved, Given to bank or Issued are counted. Drafts and LCs waiting for approval are not counted. The screen states which statuses are counted.
  - Default for Q-S6-A03-2: A simple average across the counted LCs. The screen labels it as a simple average.
  - Default for Q15: On time means the vessel ETD (or the first load date) is on or before the last day of the contract shipment period. Any later date counts as delayed.
- **Open questions:**
  - Q-S6-A03-1: In the LC counts and values, which LCs are counted: every LC draft, only LCs submitted for approval, only approved LCs, or only LCs the bank has issued?
  - Q-S6-A03-2: Is the average confirmation cost a simple average across LCs, or weighted by LC amount?
  - Q15: Which "on-time vs delayed" measure does supplier statistics use (shipment date against shipment period, or discharge against ETA)?

### S6-W04 | Current workflow | Manual step replaced | in build: Yes P0
> Management reports prepared on ad-hoc basis

- **Requirement:** Instead of ad-hoc management reports, the system shall produce the agreed reports on demand and on a schedule.
- **Business rules:**
  - On-demand and scheduled report generation. (S6-A07)
  - Up to 10 to 12 reports are included; additional reports are a change request. (P-M22)
- **Acceptance criteria:**
  - Given an agreed report, when a user runs it on demand, then the system produces it from the current data and offers it as an Excel file.
  - Given a report set on a schedule, when the scheduled time comes, then the system produces it without a user starting it.
- **Assumptions:**
  - Default for Q-S6-A07-1: Scheduled reports are saved in the system for download only; they are not emailed (reports are not among the emails the system sends, see Q-P-X20-1). The admin sets which reports run and how often; the schedule list starts empty.
  - Default for Q-S6-A07-2: The build delivers the reports the scope names: the consolidated view, supplier-wise statistics, the bank-wise LC distribution, and the side-by-side supplier and bank comparisons. These are S6-A02 to S6-A05; supplier-wise statistics also serve as the Supplier Performance Report. Columns are the Step 6 scope fields and filters are those in S6-A01. Emami may name further reports, up to the number the proposal includes.
- **Open questions:**
  - Q-S6-A07-1: How is a scheduled report delivered (by email from the shared mailbox, or saved in the system for download), to whom, and how often? Decision D17 covers outbound email only for RFQs and the LC pack.
  - Q-S6-A07-2: Which reports, up to the 10 to 12 included in the proposal, does Emami want, and which columns and filters does each one have?

### S6-W05 | Current workflow | Manual step replaced | in build: Yes P0
> No standard view of LC lifecycle KPIs

- **Requirement:** The system shall give a standard view of the LC lifecycle for every trade, from Trade Confirmation to LC, and shall record the measures in the process map section 10 so KPIs can be set later.
- **Business rules:**
  - Consolidated tabular view across Steps 1 to 5 (Trade Confirmation, Contract, Vessel, Financing, LC). (S6-A02)
  - MIS dashboard filters include Lifecycle Stage. (S6-A01)
  - The build records time from TC email to trade confirmed, time from vessel approval to LC pack approved, share of fields edited, variances per trade and unlinked emails. (PM section 10)
- **Acceptance criteria:**
  - Given a trade at any step, when a manager opens the lifecycle view, then the trade's current lifecycle stage and the dates it passed each earlier stage are shown.
  - Given trades whose vessel approval and LC pack approval are both recorded, when the measures are read, then the time between the two is available per trade from the audit trail.
- **Assumptions:**
  - Default for Q-S6-W05-1: The MIS shows the five measures in section 7 of the BRD: time from TC email to trade confirmed, time from vessel approval to LC pack approved, share of extracted fields edited, variances per trade, and unlinked emails. No targets are set.
  - Default for Q-S6-F16-1: Yes: Trade Confirmation, Contract, Vessel, Financing and LC. A trade moves to the next stage when a user approves the current one: TC confirmed, contract approved, vessel approved, every LC line released by finance.
- **Open questions:**
  - Q-S6-W05-1: Which LC lifecycle KPIs does management want to see? The process map records time from TC email to trade confirmed, time from vessel approval to LC pack approved, share of fields edited, variances per trade and unlinked emails, but no targets are set.
  - Q-S6-F16-1: Are the lifecycle stages exactly the five steps named in S6-A02 (Trade Confirmation, Contract, Vessel, Financing, LC), and which event moves a trade from one stage to the next?

### S6-D01 | Documents used | Document | in build: Yes P0
> Internal MIS Excel

- **Requirement:** The system shall replace the Internal MIS Excel with the consolidated view and its Excel export.
- **Business rules:**
  - Consolidated tabular view across Steps 1 to 5. (S6-A02)
  - Excel export of any view. (S6-A06)
  - Excel export only, no PDF reports. (PM R16)
- **Acceptance criteria:**
  - Given the consolidated view, when a user exports it, then the Excel file holds the same rows and columns as the view on screen.
  - Given the MIS screens, then no PDF report option is offered.
- **Exclusions:**
  - PDF report generation in MIS (P-X10).
- **Assumptions:**
  - Default for Q-S6-D01-1: No. The export follows the Step 6 scope fields. No other columns are added.
- **Open questions:**
  - Q-S6-D01-1: Should the MIS Excel export follow the column layout of Emami's 'LC details file' for the column groups this build covers (Trade Conf, Contracts, Nomination / Vessel information, Letter of Credit, Finance Quote)?

### S6-D02 | Documents used | Document | in build: Yes P0
> Supplier Performance Report

- **Requirement:** The system shall produce the Supplier Performance Report from the supplier-wise statistics.
- **Business rules:**
  - Supplier-wise statistics: count of LCs, total value, average confirmation cost, quantity discharged, on-time vs delayed. (S6-A03)
  - Side-by-side supplier comparison. (S6-A05)
- **Acceptance criteria:**
  - Given LCs for several suppliers, when the Supplier Performance Report is run, then each supplier shows its LC count, total value, average confirmation cost, quantity discharged and on-time vs delayed count.
  - Given a date range filter, when the report is run, then only data in that range is counted.
- **Assumptions:**
  - Default for Q-S6-D02-1: The two reports follow the measures in the scope (S6-A03, S6-A04) and the Step 6 fields only.
  - Default for Q15: On time means the vessel ETD (or the first load date) is on or before the last day of the contract shipment period. Any later date counts as delayed.
  - Default for Q-S6-A03-1: Only LCs with status Approved, Given to bank or Issued are counted. Drafts and LCs waiting for approval are not counted. The screen states which statuses are counted.
- **Open questions:**
  - Q-S6-D02-1: Can Emami share a current Supplier Performance Report and Bank-wise LC Distribution Report, so the build follows their layout and measures?
  - Q15: Which "on-time vs delayed" measure does supplier statistics use (shipment date against shipment period, or discharge against ETA)?
  - Q-S6-A03-1: In the LC counts and values, which LCs are counted: every LC draft, only LCs submitted for approval, only approved LCs, or only LCs the bank has issued?

### S6-D03 | Documents used | Document | in build: Yes P0
> Bank-wise LC Distribution Report

- **Requirement:** The system shall produce the Bank-wise LC Distribution Report from the bank-wise distribution.
- **Business rules:**
  - Bank-wise distribution: count and value of LCs per bank, average confirmation cost per bank. (S6-A04)
  - Side-by-side bank comparison. (S6-A05)
- **Acceptance criteria:**
  - Given LCs with three banks, when the Bank-wise LC Distribution Report is run, then each bank shows its LC count, LC value and average confirmation cost.
  - Given one bank has no LC in the selected period, when the report is run, then that bank shows a count of zero.
- **Assumptions:**
  - Default for Q-S6-D02-1: The two reports follow the measures in the scope (S6-A03, S6-A04) and the Step 6 fields only.
  - Default for Q-S6-A03-1: Only LCs with status Approved, Given to bank or Issued are counted. Drafts and LCs waiting for approval are not counted. The screen states which statuses are counted.
  - Default for Q-S6-A03-2: A simple average across the counted LCs. The screen labels it as a simple average.
- **Open questions:**
  - Q-S6-D02-1: Can Emami share a current Supplier Performance Report and Bank-wise LC Distribution Report, so the build follows their layout and measures?
  - Q-S6-A03-1: In the LC counts and values, which LCs are counted: every LC draft, only LCs submitted for approval, only approved LCs, or only LCs the bank has issued?
  - Q-S6-A03-2: Is the average confirmation cost a simple average across LCs, or weighted by LC amount?

### S6-D04 | Documents used | Document | in build: Yes P0
> Sample: Consolidated sheet showing Trade ID, Contract Ref, Vessel, Allocation per Bank, Funding Code, LC Number, Status, Confirmation Cost

- **Requirement:** The consolidated view shall include at least the columns of the scope sample: Trade ID, Contract Ref, Vessel, Allocation per Bank, Funding Code, LC Number, Status, Confirmation Cost.
- **Business rules:**
  - Sample consolidated sheet: Trade ID, Contract Ref, Vessel, Allocation per Bank, Funding Code, LC Number, Status, Confirmation Cost. (S6-D04)
- **Exceptions:**
  - The LC number is given by the bank after the build's last step. - Open question Q12
- **Acceptance criteria:**
  - Given a trade with released LC lines at two banks, when the consolidated view is opened, then it shows the Trade ID, Contract Ref, Vessel, each line's bank and quantity, funding code, LC Number, Status and Confirmation Cost.
  - Given an LC with no LC number yet, when the view is opened, then the LC Number column is empty for it.
- **Assumptions:**
  - Default for Q-S6-A02-1: One row for each LC line, as in the scope's sample sheet ('Allocation per Bank'). The trade values repeat on each row. A trade without an LC line that finance released shows as one row with the financing and LC columns empty.
  - Default for Q12: The user types the LC number and the issue date after the bank issues the LC. The system does not read them from bank emails.
  - Default for Q13: LC Status has five values: Draft, Submitted for approval, Approved, Given to bank and Issued.
- **Open questions:**
  - Q-S6-A02-1: Should the consolidated view have one row per trade, or one row per bank tranche (LC)? One trade can have several LCs, and the scope's sample consolidated sheet shows 'Allocation per Bank'.
  - Q12: How does the LC number reach the system after the bank issues the LC (typed by the user, or read from a bank email)?
  - Q13: Which statuses does "LC Status" have after submission (submitted, approved, sent, issued, amended)?

### S6-F01 | Key field | Field | in build: Yes P0
> Trade ID [Foreign keys for filtering & grouping across all reports]

- **Requirement:** The system shall show the Trade ID on every MIS row and use it to group and filter all records of one trade across Steps 1 to 5.
- **Business rules:**
  - Trade ID is a foreign key for filtering and grouping across all reports. (S6-F01)
- **Exceptions:**
  - The broker sends the same TC again, which could create a second trade. - Open question Q1
- **Acceptance criteria:**
  - Given a trade with a contract, a vessel and two LC lines with their drafts, when a user filters MIS by its Trade ID, then all of these records are shown and no record of another trade.
  - Given one TC email received more than once, when MIS is opened, then the trade is counted once.
  - Given a confirmed trade, when a report or export that lists trades is opened, then it shows the Trade ID and the broker's TC number side by side.
- **Assumptions:**
  - Default for Q-S6-F01-1: MIS shows both the system's Trade ID and the broker's TC number, as for Q-S1-F01-1.
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
- **Open questions:**
  - Q-S6-F01-1: Is the Trade ID in MIS the broker's TC number (sample 'SI25-ADM-EAL-AUG-208'), an Emami internal number, or a number the system gives? The scope's Step 1 field 'Contract Reference' is described as 'Trade ID'.
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?

### S6-F02 | Key field | Field | in build: Yes P0
> Contract Reference

- **Requirement:** The system shall show the contract reference of the confirmed Sales Contract for each trade.
- **Business rules:**
  - Contract Reference is an MIS field. (S6-F02)
  - Once the user confirms the contract, it is the source for later steps. (S2-A05)
- **Exceptions:**
  - A revised contract replaces an earlier one. - Open question Q5
- **Acceptance criteria:**
  - Given a trade with a confirmed contract, when MIS is opened, then the contract reference is shown as extracted and confirmed.
  - Given a trade with no confirmed contract, when MIS is opened, then the contract reference is empty.
- **Assumptions:**
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?

### S6-F03 | Key field | Field | in build: Yes P0
> Supplier Name

- **Requirement:** The system shall show the supplier for each trade, named as in the Supplier Master, and use it for supplier filters and statistics.
- **Business rules:**
  - Supplier Name is an MIS field and a dashboard filter. (S6-A01)
  - Supplier Master and Bank Master are maintained. (S6-M02)
  - Supplier contract details are kept in the Supplier Master by the admin. (D13)
- **Exceptions:**
  - The seller in the contract is not in the Supplier Master. - Open question Q-S6-M02-1
- **Acceptance criteria:**
  - Given two contracts from the same supplier, when supplier statistics are shown, then both are counted under the one Supplier Master name.
  - Given a filter on one supplier, when MIS is opened, then only that supplier's trades are shown.
- **Assumptions:**
  - Default for Q-S6-M02-1: The records show in MIS under the name as extracted, flagged 'not in master', so nothing is hidden. They group with the master entry once the admin adds it and a user links them.
- **Open questions:**
  - Q-S6-M02-1: When a contract's seller or a bank is not yet in the Supplier Master or Bank Master, should its records wait until the admin adds it, or show in MIS under the extracted name?

### S6-F04 | Key field | Field | in build: Yes P0
> Commodity

- **Requirement:** The system shall show the commodity of each trade as confirmed in the contract.
- **Business rules:**
  - Commodity is an MIS field. (S6-F04)
  - Once the user confirms the contract, it is the source for later steps. (S2-A05)
- **Exceptions:**
  - The TC uses a short form such as 'CDSBO'. - Open question Q-S6-F04-1
- **Acceptance criteria:**
  - Given a trade whose commodity is matched to a master record in Step 1, when MIS is opened or exported, then each row shows the commodity master name and, next to it, the commodity as written.
  - Given two trades whose documents write the same commodity differently and that are matched to the same master record, when MIS is filtered by that commodity, then both trades are shown together.
- **Assumptions:**
  - Default for Q-S6-F04-1: MIS groups by the commodity selected from the commodity master during review (Q-S1-F02-1). The name as written stays on the record.
- **Open questions:**
  - Q-S6-F04-1: Is there a standard list of commodity names to group MIS by, so that a short form such as 'CDSBO' and the full name 'Crude Degummed Soybean Oil' fall in one group?

### S6-F05 | Key field | Field | in build: Yes P0
> Quantity

- **Requirement:** The system shall show the contract quantity in MT for each trade.
- **Business rules:**
  - Quantity is an MIS field. (S6-F05)
  - Once the user confirms the contract, it is the source for later steps. (S2-A05)
- **Exceptions:**
  - The trade has a confirmed TC but no confirmed contract. - Open question Q-S6-F05-1
- **Acceptance criteria:**
  - Given the sample contract of 5,000 MT, when MIS is opened, then the quantity shows 5,000 MT.
  - Given the TC and the contract give different quantities, when MIS is opened, then the quantity shown is the contract's while the contract is confirmed, and the TC's, marked 'from TC', while it is not.
- **Assumptions:**
  - Default for Q-S6-F05-1: MIS shows the TC quantity and price, marked 'from TC', until the contract is confirmed. Then it shows the contract values.
- **Open questions:**
  - Q-S6-F05-1: For a trade that has a confirmed TC but no confirmed contract yet, should MIS show the TC quantity and price, or leave them empty until the contract is confirmed?

### S6-F06 | Key field | Field | in build: Yes P0
> Price

- **Requirement:** The system shall show the contract price in USD per MT for each trade.
- **Business rules:**
  - Price is an MIS field. (S6-F06)
  - Price is captured in USD/MT. (S1-F04)
  - Once the user confirms the contract, it is the source for later steps. (S2-A05)
- **Exceptions:**
  - The trade has a confirmed TC but no confirmed contract. - Open question Q-S6-F05-1
- **Acceptance criteria:**
  - Given the sample contract price of USD 1,174 per MT, when MIS is opened, then the price shows USD 1,174 per MT.
  - Given any trade, then the price is shown in one currency only.
  - Given a price in a currency other than US dollars, when MIS is opened, then the US dollar column is empty for it.
- **Exclusions:**
  - Multi-currency LC or multi-currency financing computations (P-X11).
- **Assumptions:**
  - Default for Q-S6-F05-1: MIS shows the TC quantity and price, marked 'from TC', until the contract is confirmed. Then it shows the contract values.
- **Open questions:**
  - Q-S6-F05-1: For a trade that has a confirmed TC but no confirmed contract yet, should MIS show the TC quantity and price, or leave them empty until the contract is confirmed?

### S6-F07 | Key field | Field | in build: Yes P0
> Vessel Name

- **Requirement:** The system shall show the vessel name of each trade from the approved vessel record and use it for the vessel filter.
- **Business rules:**
  - Vessel name is the unique key that links follow-up emails to the vessel record. (PM R5)
  - Vessel is a dashboard filter. (S6-A01)
- **Exceptions:**
  - Two live trades are on the same vessel (co-loading). - Both trades show the same vessel; the vessel filter shows both (S6-A01).
- **Acceptance criteria:**
  - Given an approved vessel for a trade, when MIS is opened, then the vessel name from the vessel record is shown.
  - Given two trades on the same vessel, when MIS is filtered by that vessel, then both trades are shown.

### S6-F08 | Key field | Field | in build: Yes P0
> Discharged Quantity

- **Requirement:** The system shall show the discharged quantity for each trade from the discharge events linked to its vessel record.
- **Business rules:**
  - Discharged Quantity (MT) is captured per discharge event. (S3-F07)
  - Follow-up emails with discharge quantities are linked to the vessel record by vessel name. (S3-A06)
  - Supplier-wise statistics include quantity discharged. (S6-A03)
- **Exceptions:**
  - Two live trades share one vessel. - Open question Q-S6-F08-1
  - A follow-up email writes the vessel name differently and is not linked. - Open question Q-S6-F08-1 for the total; the email stays unlinked and is counted in the unlinked-email measure (PM section 10).
- **Acceptance criteria:**
  - Given discharge events linked to a vessel record for one trade, when MIS is opened, then the discharged quantity comes only from those linked events.
  - Given a vessel with no discharge event yet, when MIS is opened, then the discharged quantity is empty.
  - Given a discharge event on a vessel that was rejected or replaced, when MIS is opened, then it is not counted.
- **Assumptions:**
  - Default for Q-S6-F08-1: The discharged quantity is the sum of the discharge events linked to that trade. When a vessel carries more than one trade, each discharge email is linked to one trade by the user (Q-S3-F01-1), so the system never splits a quantity on its own.
- **Open questions:**
  - Q-S6-F08-1: Is the discharged quantity in MIS the sum of all discharge events linked to the vessel for that trade? When two trades share one vessel, how is the discharged quantity split between them?

### S6-F09 | Key field | Field | in build: Yes P0
> Bank Name

- **Requirement:** The system shall show the bank of each released LC line, named as in the Bank Master, and use it for the bank filter and bank statistics.
- **Business rules:**
  - Bank Name is captured per nominated bank in Step 4. (S4-F01)
  - Bank is a dashboard filter. (S6-A01)
  - Supplier Master and Bank Master are maintained. (S6-M02)
- **Acceptance criteria:**
  - Given three released LC lines at three banks, when MIS is opened, then each of them is shown with its own row.
  - Given a filter on one bank, when MIS is opened, then only trades with an LC line at that bank are shown.

### S6-F10 | Key field | Field | in build: Yes P0
> Allocated Quantity

- **Requirement:** The system shall show the quantity in MT of each LC line that finance released, that is at the bank, or that is CAD.
- **Business rules:**
  - The LC lines of a contract together are within the contract quantity plus or minus its tolerance. (PM R8)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
- **Exceptions:**
  - The line is on the plan but not released yet. - Open question Q-S6-M01-1
- **Acceptance criteria:**
  - Given a released LC line of 1,000 MT, when MIS is opened, then its quantity shows 1,000 MT.
  - Given the quantity of a line was changed and released again, when MIS is opened, then it shows the new quantity and not the earlier one.
- **Assumptions:**
  - Default for Q-S6-M01-1: Only records confirmed by a user are included in MIS. MIS shows an LC line once finance released it, once it is at the bank, or when it is CAD. Other lines are only on the LC plan.
  - Default for Q9: The LC lines of a contract together must be within the contract quantity plus or minus the contract tolerance.
- **Open questions:**
  - Q-S6-M01-1: Should MIS include records that are extracted but not yet confirmed by the user, or only confirmed records?
  - Q9: Does the bank split have to equal the contract quantity exactly, or may it use the 2% tolerance?

### S6-F11 | Key field | Field | in build: Yes P0
> Funding Code

- **Requirement:** The system shall show the funding code of each LC line from its quote.
- **Business rules:**
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - The funding code is a bank-issued code. (S4-F03)
- **Acceptance criteria:**
  - Given a released LC line with a funding code, when a user with the financing view right opens MIS, then the row shows the code exactly as it was recorded.
  - Given a line with no funding code, when MIS is opened, then the funding code is empty for it.
- **Assumptions:**
  - Default for Q-S4-F03-1: The funding code is recorded as finance or the bank writes it and is never created by the system. It is read from the quote email or typed, as free text with no fixed format. A line can get the go-ahead without one, because the three-part quote of 18 December 2026 does not name it.
  - Default for Q-S6-A06-1: Every user sees and exports only what their role may view. Funding codes and confirmation costs are shown and exported only to users with view rights on the financing area.
- **Open questions:**
  - Q-S4-F03-1: What is the funding code in Emami's process, which document carries it (the quote email, a separate Funding Code Confirmation, or another letter), and what does a real one look like? The scope shows only the example 'FC-XXXX'.
  - Q-S6-A06-1: Which users may see the MIS and export it to Excel? May every user export financing data such as funding codes and confirmation costs?

### S6-F12 | Key field | Field | in build: Yes P0
> Confirmation Cost

- **Requirement:** The system shall show the confirmation cost of each bank line from the approved financing quote, in the same unit as Step 4.
- **Business rules:**
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - Confirmation Cost is captured as % (basis points). (S4-F04)
  - Supplier and bank statistics include average confirmation cost. (S6-A03)
- **Acceptance criteria:**
  - Given an approved confirmation cost of 0.45% for one bank, when MIS is opened, then 0.45% is shown for that bank line.
  - Given LCs with and without a confirmation cost, when the average is computed, then it is the simple average of the counted LCs that have a cost, and the screen and the Excel file label it 'Average confirmation cost (simple average)'.
- **Assumptions:**
  - Default for Q-S4-F04-1: The rate of each part is stored as it was written, for example 'SOFR + 0.90%'. The confirmation cost in percent per year is taken from the rate of the confirmation part; basis points are turned into percent.
  - Default for Q-S6-A03-2: A simple average across the counted LCs. The screen labels it as a simple average.
- **Open questions:**
  - Q-S4-F04-1: How is the confirmation cost expressed and stored: as a percent or in basis points, per year or for the full tenor? The real quotes give a confirmation rate per year with a minimum charge.
  - Q-S6-A03-2: Is the average confirmation cost a simple average across LCs, or weighted by LC amount?

### S6-F13 | Key field | Field | in build: Yes P0
> LC Number

- **Requirement:** The system shall show the LC Number of each LC once it is in the system. How it enters the system is open.
- **Business rules:**
  - LC Number is an MIS field. (S6-F13)
- **Exceptions:**
  - The bank gives the LC number after the build's last step (LC application). - Open question Q12
- **Acceptance criteria:**
  - Given an LC whose number is in the system, when MIS is opened, then the LC Number is shown on that LC's line.
  - Given an LC draft with no LC number yet, when MIS is opened, then the LC Number is empty and no made-up number is shown.
- **Assumptions:**
  - Default for Q12: The user types the LC number and the issue date after the bank issues the LC. The system does not read them from bank emails.
- **Open questions:**
  - Q12: How does the LC number reach the system after the bank issues the LC (typed by the user, or read from a bank email)?

### S6-F14 | Key field | Field | in build: Yes P0
> LC Amount

- **Requirement:** The system shall show the LC amount of each LC tranche as calculated in Step 5: tranche quantity times contract price, in USD.
- **Business rules:**
  - LC amount per tranche is calculated as quantity x price; currency USD; tolerance carried from the contract. (PM R11)
  - LC Amount (per tranche) is calculated. (S5-F09)
- **Acceptance criteria:**
  - Given an LC tranche of 1,000 MT at USD 1,174 per MT, when MIS is opened, then the LC Amount equals the tranche quantity multiplied by the price, in USD.
  - Given several LCs for one supplier, when supplier statistics are shown, then the total value is the sum of the LC Amounts of the LCs that are Approved, Given to bank or Issued.
- **Assumptions:**
  - Default for Q-S6-A03-1: Only LCs with status Approved, Given to bank or Issued are counted. Drafts and LCs waiting for approval are not counted. The screen states which statuses are counted.
- **Open questions:**
  - Q-S6-A03-1: In the LC counts and values, which LCs are counted: every LC draft, only LCs submitted for approval, only approved LCs, or only LCs the bank has issued?

### S6-F15 | Key field | Field | in build: Yes P0
> LC Status

- **Requirement:** The system shall show the LC Status of each LC, using the status list Emami agrees.
- **Business rules:**
  - LC Status is an MIS field and Status is a dashboard filter. (S6-A01)
  - The user submits the LC into the approval workflow. (S5-A09)
- **Exceptions:**
  - The statuses after submission are not defined. - Open question Q13
- **Acceptance criteria:**
  - Given an LC submitted for approval, when MIS is opened, then the LC Status shows the step of the approval workflow the system has recorded for it.
  - Given a filter on one LC Status, when MIS is opened, then only LCs with that status are shown.
- **Assumptions:**
  - Default for Q13: LC Status has five values: Draft, Submitted for approval, Approved, Given to bank and Issued.
  - Default for Q-S6-A01-1: Status means the LC Status (Draft, Submitted for approval, Approved, Given to bank, Issued). The step a trade is in is covered by the Lifecycle Stage filter.
- **Open questions:**
  - Q13: Which statuses does "LC Status" have after submission (submitted, approved, sent, issued, amended)?
  - Q-S6-A01-1: Does the 'Status' filter mean the LC Status, or the status of each step's record (TC, contract, vessel, financing)?

### S6-F16 | Key field | Field | in build: Yes P0
> Lifecycle Stage

- **Requirement:** The system shall show the lifecycle stage of each trade, from Trade Confirmation through Contract, Vessel and Financing to LC.
- **Business rules:**
  - Consolidated view across Trade Confirmation, Contract, Vessel, Financing, LC. (S6-A02)
  - Lifecycle Stage is a dashboard filter. (S6-A01)
  - On confirmation, the trade moves to the Contract stage. (S1-A05)
- **Exceptions:**
  - The vessel nomination arrives before the contract, so stages are not passed in order. - Open question Q-S6-F16-1
- **Acceptance criteria:**
  - Given a trade whose TC is confirmed and whose contract is not, when MIS is opened, then its lifecycle stage is Contract.
  - Given a filter on one lifecycle stage, when MIS is opened, then only trades at that stage are shown.
- **Assumptions:**
  - Default for Q-S6-F16-1: Yes: Trade Confirmation, Contract, Vessel, Financing and LC. A trade moves to the next stage when a user approves the current one: TC confirmed, contract approved, vessel approved, every LC line released by finance.
- **Open questions:**
  - Q-S6-F16-1: Are the lifecycle stages exactly the five steps named in S6-A02 (Trade Confirmation, Contract, Vessel, Financing, LC), and which event moves a trade from one stage to the next?

### S6-F17 | Key field | Field | in build: Yes P0
> Date Stamps

- **Requirement:** The system shall show the date stamps of each trade's key events, taken from the audit trail, and use them for the date range filter.
- **Business rules:**
  - Every action is in the audit trail. (PM R17)
  - Date range is a dashboard filter. (S6-A01)
  - Time measures are taken from audit trail timestamps. (PM section 10)
- **Acceptance criteria:**
  - Given a trade confirmed on one date, when MIS is opened or exported, then the confirmation date shown equals the time in the audit trail, and it is empty while that step is reopened.
  - Given two banks whose LCs were submitted or sent on different dates, when MIS is opened, then each bank row shows the dates of its own LC.
  - Given a date range filter, when MIS is opened, then only trades whose TC email was received in that range are shown.
- **Assumptions:**
  - Default for Q-S6-F17-1: MIS shows a date stamp for each confirmation, approval and LC event, and the 'Date range' filter uses the date the TC email was received. The date stamps are: TC email received, TC confirmed, contract confirmed, vessel approved, go-ahead of finance, LC submitted for approval, LC approved, LC given to bank and LC issue date.
  - Default for Q16: Not built. No LC opening deadline is shown.
- **Open questions:**
  - Q-S6-F17-1: Which date stamps should MIS show (for example email received, record confirmed, vessel approved, allocation approved, LC submitted), and which date does the 'Date range' filter use?
  - Q16: Should the build show an LC opening deadline per trade (the contract ties it to the seller's shipment advice and the vessel's ETA at the load port; Emami's vessel tracker has an "LC Opening Deadline" column)?

### S6-A01 | Expected automation | Requirement | in build: Yes P0
> MIS Dashboard with filters: Supplier, Bank, Date range, Vessel, Lifecycle Stage, Status.

- **Requirement:** The system shall give an MIS dashboard with filters for Supplier, Bank, Date range, Vessel, Lifecycle Stage and Status, which can be used together.
- **Business rules:**
  - MIS Dashboard with filters: Supplier, Bank, Date range, Vessel, Lifecycle Stage, Status. (S6-A01)
- **Exceptions:**
  - Two trades share one vessel. - The vessel filter shows both trades (S6-A01 filters by vessel).
- **Acceptance criteria:**
  - Given trades of several suppliers and banks, when a user sets the Supplier and Bank filters together, then only trades that match both are shown.
  - Given filters are set, when the user exports the view, then the Excel file holds only the filtered rows (S6-A06).
  - Given a filter that matches no trade, when it is applied, then the dashboard shows that no records match.
- **Assumptions:**
  - Default for Q-S6-A01-1: Status means the LC Status (Draft, Submitted for approval, Approved, Given to bank, Issued). The step a trade is in is covered by the Lifecycle Stage filter.
  - Default for Q-S6-F17-1: MIS shows a date stamp for each confirmation, approval and LC event, and the 'Date range' filter uses the date the TC email was received. The date stamps are: TC email received, TC confirmed, contract confirmed, vessel approved, go-ahead of finance, LC submitted for approval, LC approved, LC given to bank and LC issue date.
  - Default for Q13: LC Status has five values: Draft, Submitted for approval, Approved, Given to bank and Issued.
- **Open questions:**
  - Q-S6-A01-1: Does the 'Status' filter mean the LC Status, or the status of each step's record (TC, contract, vessel, financing)?
  - Q-S6-F17-1: Which date stamps should MIS show (for example email received, record confirmed, vessel approved, allocation approved, LC submitted), and which date does the 'Date range' filter use?
  - Q13: Which statuses does "LC Status" have after submission (submitted, approved, sent, issued, amended)?

### S6-A02 | Expected automation | Requirement | in build: Yes P0
> Consolidated tabular view across Steps 1-5 (Trade Confirmation to Contract to Vessel to Financing to LC).

- **Requirement:** The system shall show one consolidated table across Steps 1 to 5 (Trade Confirmation, Contract, Vessel, Financing, LC) for every trade.
- **Business rules:**
  - Consolidated tabular view across Steps 1 to 5. (S6-A02)
  - MIS data is sourced from the app's own database. (P-M22)
- **Exceptions:**
  - One trade has several LC tranches. - Open question Q-S6-A02-1
  - The LC number is not yet known. - Open question Q12
- **Acceptance criteria:**
  - Given the sample trade with its TC, contract, vessel, released LC lines and LC drafts, when the consolidated view is opened, then the data of all five steps is shown for that trade.
  - Given a trade only at the Contract stage, when the consolidated view is opened, then the Vessel, Financing and LC columns are empty for it.
- **Assumptions:**
  - Default for Q-S6-A02-1: One row for each LC line, as in the scope's sample sheet ('Allocation per Bank'). The trade values repeat on each row. A trade without an LC line that finance released shows as one row with the financing and LC columns empty.
  - Default for Q12: The user types the LC number and the issue date after the bank issues the LC. The system does not read them from bank emails.
  - Default for Q-S6-M01-1: Only records confirmed by a user are included in MIS. MIS shows an LC line once finance released it, once it is at the bank, or when it is CAD. Other lines are only on the LC plan.
- **Open questions:**
  - Q-S6-A02-1: Should the consolidated view have one row per trade, or one row per bank tranche (LC)? One trade can have several LCs, and the scope's sample consolidated sheet shows 'Allocation per Bank'.
  - Q12: How does the LC number reach the system after the bank issues the LC (typed by the user, or read from a bank email)?
  - Q-S6-M01-1: Should MIS include records that are extracted but not yet confirmed by the user, or only confirmed records?

### S6-A03 | Expected automation | Requirement | in build: Yes P0
> Supplier-wise statistics: count of LCs, total value, avg confirmation cost, qty discharged, on-time vs delayed.

- **Requirement:** The system shall compute supplier-wise statistics: count of LCs, total value, average confirmation cost, quantity discharged, and on-time vs delayed.
- **Business rules:**
  - Supplier-wise statistics: count of LCs, total value, average confirmation cost, quantity discharged, on-time vs delayed. (S6-A03)
- **Exceptions:**
  - The measure of on-time vs delayed is not defined. - Open question Q15
  - Two trades share one vessel, so discharged quantity must be split. - Open question Q-S6-F08-1
- **Acceptance criteria:**
  - Given LCs for one supplier, when supplier statistics are shown, then the count of LCs and total value cover the LCs that are Approved, Given to bank or Issued, and no other.
  - Given a supplier whose vessels have discharge events, when statistics are shown, then the quantity discharged comes only from discharge events linked to that supplier's trades.
- **Assumptions:**
  - Default for Q15: On time means the vessel ETD (or the first load date) is on or before the last day of the contract shipment period. Any later date counts as delayed.
  - Default for Q-S6-A03-1: Only LCs with status Approved, Given to bank or Issued are counted. Drafts and LCs waiting for approval are not counted. The screen states which statuses are counted.
  - Default for Q-S6-A03-2: A simple average across the counted LCs. The screen labels it as a simple average.
  - Default for Q-S6-F08-1: The discharged quantity is the sum of the discharge events linked to that trade. When a vessel carries more than one trade, each discharge email is linked to one trade by the user (Q-S3-F01-1), so the system never splits a quantity on its own.
- **Open questions:**
  - Q15: Which "on-time vs delayed" measure does supplier statistics use (shipment date against shipment period, or discharge against ETA)?
  - Q-S6-A03-1: In the LC counts and values, which LCs are counted: every LC draft, only LCs submitted for approval, only approved LCs, or only LCs the bank has issued?
  - Q-S6-A03-2: Is the average confirmation cost a simple average across LCs, or weighted by LC amount?
  - Q-S6-F08-1: Is the discharged quantity in MIS the sum of all discharge events linked to the vessel for that trade? When two trades share one vessel, how is the discharged quantity split between them?

### S6-A04 | Expected automation | Requirement | in build: Yes P0
> Bank-wise distribution: count and value of LCs per bank, avg confirmation cost per bank.

- **Requirement:** The system shall compute bank-wise distribution: count and value of LCs per bank, and average confirmation cost per bank.
- **Business rules:**
  - Bank-wise distribution: count and value of LCs per bank, average confirmation cost per bank. (S6-A04)
- **Acceptance criteria:**
  - Given LCs with three banks, when bank-wise distribution is shown, then each bank shows its LC count, LC value and average confirmation cost.
  - Given one bank holds LCs for two suppliers, when the bank-wise distribution is shown, then the LCs of both suppliers are counted under that bank.
- **Assumptions:**
  - Default for Q-S6-A03-1: Only LCs with status Approved, Given to bank or Issued are counted. Drafts and LCs waiting for approval are not counted. The screen states which statuses are counted.
  - Default for Q-S6-A03-2: A simple average across the counted LCs. The screen labels it as a simple average.
- **Open questions:**
  - Q-S6-A03-1: In the LC counts and values, which LCs are counted: every LC draft, only LCs submitted for approval, only approved LCs, or only LCs the bank has issued?
  - Q-S6-A03-2: Is the average confirmation cost a simple average across LCs, or weighted by LC amount?

### S6-A05 | Expected automation | Requirement | in build: Yes P0
> Comparison tools: side-by-side supplier comparison, side-by-side bank comparison.

- **Requirement:** The system shall let a user put suppliers side by side, and banks side by side, using the statistics of S6-A03 and S6-A04.
- **Business rules:**
  - Comparison tools: side-by-side supplier comparison, side-by-side bank comparison. (S6-A05)
  - Supplier statistics measures. (S6-A03)
  - Bank distribution measures. (S6-A04)
- **Acceptance criteria:**
  - Given two suppliers chosen by the user, when the comparison is opened, then their supplier statistics are shown side by side for the same filters.
  - Given two banks chosen by the user, when the comparison is opened, then their LC count, LC value and average confirmation cost are shown side by side.
- **Assumptions:**
  - Default for Q-S6-A03-1: Only LCs with status Approved, Given to bank or Issued are counted. Drafts and LCs waiting for approval are not counted. The screen states which statuses are counted.
- **Open questions:**
  - Q-S6-A03-1: In the LC counts and values, which LCs are counted: every LC draft, only LCs submitted for approval, only approved LCs, or only LCs the bank has issued?

### S6-A06 | Expected automation | Requirement | in build: Yes P0
> Excel export of any view (full or filtered) with one click.

- **Requirement:** The system shall export any MIS view, full or filtered, to Excel in one click.
- **Business rules:**
  - Excel export of any view (full or filtered) with one click. (S6-A06)
  - Excel export only, no PDF reports. (PM R16)
  - Excel files are written with openpyxl. (D19)
- **Acceptance criteria:**
  - Given a filtered view, when the user clicks export, then an Excel file downloads with exactly the rows of the filtered view, and the funding code and confirmation cost are in it only for a user with view rights on the financing area.
  - Given an unfiltered view, when the user clicks export, then the Excel file holds all rows of that view.
  - Given any MIS view, then no PDF export is offered.
- **Exclusions:**
  - PDF report generation in MIS (P-X10).
- **Assumptions:**
  - Default for Q-S6-A06-1: Every user sees and exports only what their role may view. Funding codes and confirmation costs are shown and exported only to users with view rights on the financing area.
- **Open questions:**
  - Q-S6-A06-1: Which users may see the MIS and export it to Excel? May every user export financing data such as funding codes and confirmation costs?

### S6-A07 | Expected automation | Requirement | in build: Yes P0
> On-demand and scheduled report generation.

- **Requirement:** The system shall generate the agreed reports on demand and on a schedule.
- **Business rules:**
  - On-demand and scheduled report generation. (S6-A07)
  - Up to 10 to 12 reports are included; additional reports are a change request. (P-M22)
  - Background jobs run on django-q2 on Postgres. (D19)
- **Exceptions:**
  - Delivery of a scheduled report needs outbound email, which is not among the emails the system sends (Q-P-X20-1). - Open question Q-S6-A07-1
- **Acceptance criteria:**
  - Given an agreed report, when a user runs it on demand, then the report is produced from the current data as an Excel file.
  - Given a report set on a schedule by an administrator, when the scheduled time passes, then the report has been produced without a user starting it, and the run is recorded. A report that fails shows the failure on its schedule and does not stop the others.
- **Assumptions:**
  - Default for Q-S6-A07-1: Scheduled reports are saved in the system for download only; they are not emailed (reports are not among the emails the system sends, see Q-P-X20-1). The admin sets which reports run and how often; the schedule list starts empty.
  - Default for Q-S6-A07-2: The build delivers the reports the scope names: the consolidated view, supplier-wise statistics, the bank-wise LC distribution, and the side-by-side supplier and bank comparisons. These are S6-A02 to S6-A05; supplier-wise statistics also serve as the Supplier Performance Report. Columns are the Step 6 scope fields and filters are those in S6-A01. Emami may name further reports, up to the number the proposal includes.
- **Open questions:**
  - Q-S6-A07-1: How is a scheduled report delivered (by email from the shared mailbox, or saved in the system for download), to whom, and how often? Decision D17 covers outbound email only for RFQs and the LC pack.
  - Q-S6-A07-2: Which reports, up to the 10 to 12 included in the proposal, does Emami want, and which columns and filters does each one have?

### S6-X01 | Exclusion | Exclusion | in build: No P2
> BI tool integration (Power BI / Tableau)

- **Requirement:** The system shall not integrate with BI tools such as Power BI or Tableau.
- **Business rules:**
  - BI tool integration (Power BI / Tableau) is excluded. (S6-X01)
  - BI tool integration (Power BI / Tableau / Qlik) is excluded. (P-X07)
- **Acceptance criteria:**
  - Given the MIS, then the system offers no connector or data feed to Power BI, Tableau or Qlik; data leaves only by Excel export.
- **Exclusions:**
  - BI tool integration (S6-X01, P-X07).

### S6-X02 | Exclusion | Exclusion | in build: No P2
> Real-time streaming analytics

- **Requirement:** The system shall not provide real-time streaming analytics.
- **Business rules:**
  - Real-time streaming analytics is excluded. (S6-X02)
  - Real-time streaming analytics is excluded. (P-X08)
  - No real-time pull from external sources. (P-M22)
- **Acceptance criteria:**
  - Given the MIS dashboard, then the system offers no streaming analytics and no live pull from outside sources.
- **Exclusions:**
  - Real-time streaming analytics (S6-X02, P-X08).

### S6-X03 | Exclusion | Exclusion | in build: No P2
> Predictive / forecasting analytics

- **Requirement:** The system shall not provide predictive or forecasting analytics.
- **Business rules:**
  - Predictive / forecasting analytics is excluded. (S6-X03)
  - Predictive / forecasting analytics is excluded. (P-X08)
- **Acceptance criteria:**
  - Given the MIS, then the system offers no forecast or prediction of volumes, prices, costs or dates.
- **Exclusions:**
  - Predictive / forecasting analytics (S6-X03, P-X08).

### S6-X04 | Exclusion | Exclusion | in build: No P2
> Mobile dashboard

- **Requirement:** The system shall not provide a mobile dashboard, mobile app or PWA for MIS.
- **Business rules:**
  - Mobile dashboard is excluded. (S6-X04)
  - Mobile dashboard / PWA for MIS is excluded. (P-X09)
  - Mobile application / PWA development is excluded. (P-X24)
- **Acceptance criteria:**
  - Given the MIS, then the system offers no mobile app, no installable PWA and no separate mobile dashboard.
- **Exclusions:**
  - Mobile dashboard (S6-X04, P-X09, P-X24).

### S6-M01 | Assumption | Assumption | in build: Yes 
> Source data is captured in standardized format across Steps 1-5

- **Requirement:** The build relies on Steps 1 to 5 storing their data in one standard form, confirmed by the user. No source says what MIS does with records not yet confirmed; this is Open question Q-S6-M01-1.
- **Business rules:**
  - The user confirms every extracted record before it is used downstream. (PM R3)
  - Source data is captured in a standardized format across Steps 1 to 5. (S6-M01)
- **Exceptions:**
  - The same TC is stored twice, which would double MIS counts. - Open question Q1
- **Acceptance criteria:**
  - Given the sample trade is run through Steps 1 to 5 in UAT, when the consolidated view is opened, then every field is filled from its step with no manual correction, and the trade appears once.
- **Assumptions:**
  - Default for Q-S6-M01-1: Only records confirmed by a user are included in MIS. MIS shows an LC line once finance released it, once it is at the bank, or when it is CAD. Other lines are only on the LC plan.
  - Default for Q1: A repeated TC number never creates a second trade and never replaces the first TC on its own. If it arrives with identical content, the email is stored and linked to the existing trade as a duplicate. If any field is different, it is held as a possible revision next to the first TC, and a user chooses to accept it (its values replace the earlier ones and the step is reopened) or to ignore it.
- **Open questions:**
  - Q-S6-M01-1: Should MIS include records that are extracted but not yet confirmed by the user, or only confirmed records?
  - Q1: When the broker sends the same TC number again, is it a duplicate to ignore or a revision that replaces the first one?

### S6-M02 | Assumption | Assumption | in build: Yes 
> Supplier Master and Bank Master are maintained

- **Requirement:** The build relies on the Supplier Master and Bank Master being kept up to date by Emami's admin, so supplier and bank names group correctly. What happens when a name is missing from a master is Open question Q-S6-M02-1.
- **Business rules:**
  - Supplier and bank master data are provided by Emami. (D12)
  - Supplier contract details are entered manually by the admin in the Supplier Master. (D13)
  - Django admin is used for master data. (D19)
  - Fresh production admin screens are in the build. (D20)
- **Acceptance criteria:**
  - Given the masters are loaded in UAT, when MIS groups the sample trades by supplier, then each trade linked to a master record falls under that record, and a seller that is not in the master shows as written with the flag 'not in master' until a user links it.
- **Assumptions:**
  - Default for Q-S6-M02-1: The records show in MIS under the name as extracted, flagged 'not in master', so nothing is hidden. They group with the master entry once the admin adds it and a user links them.
- **Open questions:**
  - Q-S6-M02-1: When a contract's seller or a bank is not yet in the Supplier Master or Bank Master, should its records wait until the admin adds it, or show in MIS under the extracted name?
- **Conflicts:** Proposal exclusion P-X12 says there is no master data maintenance UI and the client keeps the masters in its source system. Decisions D13 (admin enters supplier clauses in the Supplier Master), D19 (Django admin for master data) and D20 (fresh admin screens) are Final and put master maintenance in the build. The decisions win.

### S6-M03 | Assumption | Assumption | in build: Yes 
> Excel format is acceptable for export (no PDF reports in Phase 1)

- **Requirement:** The build relies on Excel being an acceptable export format. The system shall give no PDF reports in this phase.
- **Business rules:**
  - Excel format is acceptable for MIS export (no PDF reports). (P-M23)
  - PDF report generation in MIS is excluded. (P-X10)
  - Excel export only, no PDF reports. (PM R16)
- **Acceptance criteria:**
  - Given the MIS exports are shown to Emami in UAT, when management reviews them, then they accept the Excel files without asking for PDF.
- **Exclusions:**
  - PDF report generation in MIS (P-X10).

## Proposal terms

### P-M01 | Proposal assumption | Project term | in build: Not a build item 
> Please refer "Iksula_Emami Trade to LC POC Scope of work 09 June 2026.xlsx" for POC development

- **Requirement:** The build follows the 9 June 2026 scope of work (6 steps). This is a contract term, not a system behaviour.
- **Business rules:**
  - The architecture, screen design and build follow the 9 June full scope: all 6 steps. (D21)
  - Scope stays the 9 June 6-step scope; only the screen design is new. (D20)
- **Assumptions:**
  - The 9 June 2026 scope workbook is the scope for development (P-M01).
- **Conflicts:** Row P-M01 names the 9 June 2026 scope file as the scope for development. Row P-M33 (and the footnote on proposal pages 3 to 8) names the older 27 March 2026 scope file as the only tasks eligible for development. D20 and D21 fix the build basis as the 9 June 6-step scope, so the 9 June file wins for the build. The proposal text should be corrected by the owner. The proposal is also titled a POC proposal, while D22 builds production code for the live application; D22 wins for the build.

### P-M02 | Proposal assumption | Assumption | in build: Yes 
> Number of suppliers - 10

- **Requirement:** The build relies on about 10 suppliers being set up in the Supplier Master. No source says what happens when Emami has more suppliers, so this is an open question.
- **Business rules:**
  - Number of suppliers - 10. (S5-M02)
  - Supplier contract details (standard clauses and terms) are entered by the admin in the Supplier Master. (D13)
- **Acceptance criteria:**
  - Given the Supplier Master is loaded before go-live, when the team counts the suppliers set up in it, then the count is checked against the assumed 10 and any difference is raised with the owner.
- **Assumptions:**
  - Number of suppliers - 10 (P-M02, S5-M02).
  - Default for Q-P-M02-1: They are design volumes, not limits: the masters accept more without a code change. Whether extra volume is a change request is for the owner to decide.
- **Open questions:**
  - Q-P-M02-1: Are the proposal counts (10 suppliers, 4 banks, up to 12 document templates per bank) design volumes only, or limits? What happens when Emami needs more: are they added in the masters, or raised as a change request?

### P-M03 | Proposal assumption | Assumption | in build: Yes 
> Number of banks - 4

- **Requirement:** The build relies on 4 issuing banks being set up in the Bank Master. No source says what happens when Treasury needs a fifth bank, so this is an open question.
- **Business rules:**
  - Number of banks - 4. (S5-M03)
  - One LC draft for each LC line; it exists as soon as the line has a trade and a bank. (D31)
- **Acceptance criteria:**
  - Given the Bank Master is loaded before go-live, when the team counts the banks set up in it, then the count is checked against the assumed 4 and any difference is raised with the owner.
- **Assumptions:**
  - Number of banks - 4 (P-M03, S5-M03).
  - Default for Q-P-M02-1: They are design volumes, not limits: the masters accept more without a code change. Whether extra volume is a change request is for the owner to decide.
- **Open questions:**
  - Q-P-M02-1: Are the proposal counts (10 suppliers, 4 banks, up to 12 document templates per bank) design volumes only, or limits? What happens when Emami needs more: are they added in the masters, or raised as a change request?

### P-M04 | Proposal assumption | Assumption | in build: Yes P0
> Number of templates per bank - upto 12

- **Requirement:** The system shall generate, for each LC draft, one document from each template set up for that bank in the Bank Master; the proposal assumes up to 12 templates per bank.
- **Business rules:**
  - Number of templates per bank - up to 12. (S5-M04)
  - The bank-specific document set is 10 to 12 documents per bank and varies by issuing bank. (S5-D09)
  - The system auto-generates the full bank-specific document set (10-12 documents) including FEMA, OGL, Insurance declaration, LC undertaking, Covering letter. (S5-A06)
- **Exceptions:**
  - The bank's form or template changes. - Open question Q-P-X01-1
- **Acceptance criteria:**
  - Given a bank in the Bank Master with its document templates set up, when the user creates the LC draft for that bank's tranche, then the system generates one document for each template set up for that bank.
  - Given two banks with different document sets, when LC drafts are created for both, then each draft holds only its own bank's documents.
- **Assumptions:**
  - Number of templates per bank - up to 12 (P-M04, S5-M04).
  - Default for Q-P-M02-1: They are design volumes, not limits: the masters accept more without a code change. Whether extra volume is a change request is for the owner to decide.
  - Default for Q-P-X01-1: The admin loads a new template in the Bank Master through the admin screens, with no code change. Whether help from the build team with it is excluded work is for the owner to decide.
- **Open questions:**
  - Q-P-M02-1: Are the proposal counts (10 suppliers, 4 banks, up to 12 document templates per bank) design volumes only, or limits? What happens when Emami needs more: are they added in the masters, or raised as a change request?
  - Q-P-X01-1: What does the excluded "template change" cover? When a bank changes its LC form or document template after go-live, who updates the template in the Bank Master, and is that work excluded?

### P-M05 | Proposal assumption | Assumption | in build: Yes P0
> Format for publishing Bank documents - Word/PDF

- **Requirement:** The system shall make each generated bank document available to download in Word and in PDF format.
- **Business rules:**
  - Format for publishing bank documents - Word/PDF. (S5-M05)
  - Documents are filled with docxtpl on the bank Word forms and converted to PDF with Gotenberg. (D19)
  - All documents ready to download in pdf/word (proposal appendix, Step 5 screen). (P-M05)
- **Acceptance criteria:**
  - Given an LC draft whose documents have been generated, when the user downloads a document, then it is available both as a Word file and as a PDF file.
  - Given the user edits an exceptional field on the draft, when the documents are generated again, then both the Word and the PDF versions carry the edited value.
- **Assumptions:**
  - Format for publishing bank documents - Word/PDF (P-M05, S5-M05).

### P-M06 | Proposal assumption | Assumption | in build: Not a build item 
> Refer appendix for screenshots of Web interface

- **Requirement:** Superseded for the build by D20: the appendix screenshots are not the approved design. Fresh production designs are made for the user and admin screens.
- **Business rules:**
  - The 9 June prototype screens are not treated as approved and are not rebuilt as they are. (D20)
- **Conflicts:** The proposal says to refer to the appendix screenshots for the web interface. D20 says the 9 June prototype screens are not approved and fresh production designs are made. D20 wins for the build.

### P-M07 | Proposal assumption | Assumption | in build: Not a build item 
> The design created for prototyping is deemed as final design and will be applied for final production

- **Requirement:** Superseded for the build by D20 and D22: the prototype design is not the final design. The screens are freshly designed and built as production code.
- **Business rules:**
  - Fresh production designs are made for the user screens and the admin screens. (D20)
  - The screens are built as production code for the live application, not as a prototype, with Tailwind CSS and Base UI; Ant Design is not used. (D22)
- **Conflicts:** The proposal says the prototype design is deemed final and will be applied to production. D20 and D22 say the prototype is not approved and the screens are freshly designed and built as production code. D20 and D22 win for the build.

### P-M08 | Proposal assumption | Assumption | in build: Not a build item 
> Only Brand guidelines will be changed (Logo, fonts, color guidelines)

- **Requirement:** Superseded for the build by D20: the screen design is new, not only the brand guidelines (logo, fonts, colours).
- **Business rules:**
  - Only the screen design is new; scope stays the 9 June 6-step scope and the frozen stack. (D20)
- **Conflicts:** The proposal says only brand guidelines will change. D20 makes fresh production designs for all user and admin screens. D20 wins for the build. Which brand guidelines (Emami logo, fonts, colours) the fresh designs use is not stated in the sources.

### P-M09 | Proposal assumption | Assumption | in build: Yes 
> Default/free icons will be used for production version

- **Requirement:** The build relies on default or free icons for the production screens; no paid icon set is used.
- **Business rules:**
  - Default/free icons will be used for the production version. (P-M09)
- **Acceptance criteria:**
  - Given the production screens, when the team reviews the icons used, then every icon comes from a default or free icon set and needs no paid licence.
- **Assumptions:**
  - Default/free icons will be used for the production version (P-M09).

### P-M10 | Proposal assumption | Assumption | in build: Yes 
> Only English is considered as platform language

- **Requirement:** The system shall show all screens, generated documents and reports in English only.
- **Business rules:**
  - Only English is considered as platform language. (P-M10)
  - Vernacular languages are excluded. (P-X01)
- **Acceptance criteria:**
  - Given any user or admin screen, when it is opened, then all labels and messages are in English and no language choice is offered.
- **Exclusions:**
  - Vernacular languages (P-X01).
- **Assumptions:**
  - Only English is considered as platform language (P-M10).
  - Default for Q-P-M10-1: Only English documents are read. A document in another language is stored and flagged 'not English', and the user types its fields by hand.
- **Open questions:**
  - Q-P-M10-1: Can incoming documents (TC, contract, Q88, bank replies) arrive in a language other than English? If so, what should the system do with them?

### P-M11 | Proposal assumption | Assumption | in build: Yes 
> As suppliers may have the different terminologies for the documents, hence this needs to be made standardized to make the document readable, e.g. such mails can be tagged with standard terms like "Trade contract"

- **Requirement:** The build relies on incoming emails being identifiable by document type. The system shall classify each incoming email into a standard document type, using a standard tag such as "Trade contract" where one is present.
- **Business rules:**
  - Supplier terminology for documents is to be standardized, for example by tagging mails with standard terms like "Trade contract". (P-M11)
  - A small Azure OpenAI model classifies incoming documents. (D19)
  - The trade mailbox is the single entry point for TC, contract, nomination, follow-up and bank quote emails. (PM R1)
- **Exceptions:**
  - Suppliers and brokers use their own terms for the same document (for example "CDSBO", "Argie origin" in the TC). - Open question Q-P-M11-1
  - An email cannot be classified to any known document type. - It stays unlinked and is counted as an email not linked to any record (PM section 10).
- **Acceptance criteria:**
  - Given an email tagged with a standard term such as "Trade contract", when the system reads the mailbox, then it classifies the email as that document type.
  - Given an email that the system cannot classify to a known document type, when processing ends, then the email is not linked to any record and is counted in the unlinked-email measure (PM section 10).
- **Assumptions:**
  - Mails can be tagged with standard terms (P-M11).
  - Default for Q-P-M11-1: Nobody needs to tag emails. The system sets each email's type from its content, and a user corrects the type on the review screen when needed.
- **Open questions:**
  - Q-P-M11-1: Who tags incoming emails with standard terms such as "Trade contract" (the sender, an Emami mailbox rule, or nobody), and what is the list of standard terms?

### P-M12 | Proposal assumption | Assumption | in build: Yes 
> This will help bot to identify the mail faster and extract the data

- **Requirement:** This line gives the reason for P-M11: standard tags help the system find the mail and extract the data faster. It adds no separate behaviour; the build relies on it as stated in P-M11.
- **Business rules:**
  - Standard tags help the bot identify the mail faster and extract the data. (P-M12)
- **Acceptance criteria:**
  - Given an incoming email carries a standard tag, when the system classifies it, then the document type it picks matches the tag.
- **Assumptions:**
  - Standard tags help identification and extraction (P-M12).
  - Default for Q-P-M11-1: Nobody needs to tag emails. The system sets each email's type from its content, and a user corrects the type on the review screen when needed.
- **Open questions:**
  - Q-P-M11-1: Who tags incoming emails with standard terms such as "Trade contract" (the sender, an Emami mailbox rule, or nobody), and what is the list of standard terms?

### P-M13 | Proposal assumption | Assumption | in build: Yes P0
> A single recipient mailbox is a prerequisite to read the incoming mails from different stakeholders

- **Requirement:** The system shall read incoming emails from one shared trade mailbox through Microsoft Graph. A document that does not reach that mailbox is not seen by the system; a contract can then be uploaded by hand.
- **Business rules:**
  - A single recipient mailbox is a prerequisite to read the incoming mails from different stakeholders. (P-M13)
  - The trade mailbox is the single entry point for TC, contract, nomination, follow-up and bank quote emails. (PM R1)
  - The mailbox is read through Microsoft Graph; no IMAP. (D16)
  - Mail: Microsoft Graph read and Mail.Send on the shared trade mailbox. (D19)
  - A contract can be uploaded by hand when it does not come by email or there is no TC. (PM R2)
- **Exceptions:**
  - A contract does not come to the mailbox. - The user uploads the contract by hand (D12, D13).
  - A TC, nomination, follow-up or bank quote email is sent only to another Emami address. - Open question Q-P-M13-1
- **Acceptance criteria:**
  - Given the shared trade mailbox is connected through Microsoft Graph, when a TC, contract, vessel nomination, follow-up or bank quote email arrives in it, then the system picks the email up for processing.
  - Given a contract that did not arrive in the mailbox, when the user uploads it by hand, then the system processes it in the same way as a mailed contract.
  - Given the first weeks after go-live, when the team compares the documents received by Emami with the emails the system picked up, then any document that missed the shared mailbox is raised with Emami IT.
- **Assumptions:**
  - A single recipient mailbox is a prerequisite (P-M13).
  - Default for Q-P-M13-1: The build reads only the shared trade mailbox (P-M13). An email that does not reach it is not read; a user may forward it to the mailbox.
- **Open questions:**
  - Q-P-M13-1: Will every Trade Confirmation, contract, vessel nomination, follow-up (ETA, ETD, NOR, discharge) and bank quote email reach the shared trade mailbox, as recipient, copy or forward? The sample TC was sent to five Emami addresses.

### P-M14 | Proposal assumption | Assumption | in build: Yes P0
> Bank Master (with RFQ email templates, contact emails, document templates 10-12 per bank) is pre-configured by client

- **Requirement:** The system shall use the Bank Master (contact emails, document templates per bank, SWIFT code and the RFQ text) for LC documents, for copies of the LC pack, and for requests to banks while that option is on. Emami provides the bank data; it is maintained in the build's admin screens (D19, D20).
- **Business rules:**
  - Bank Master (with RFQ email templates, contact emails, document templates 10-12 per bank) is pre-configured by client. (P-M14)
  - Supplier and bank master data are provided by Emami. (D12)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - No email goes to a bank by itself: finance sees it and sends it. Asking banks is on from the start, and an administrator can switch it off. (D34, D35)
  - Django admin for master data; fresh admin screens are designed. (D19)
- **Exceptions:**
  - The bank of an LC line has no contact email or document templates in the Bank Master. - Open question Q-P-M14-1
  - The bank's form or template changes. - Open question Q-P-X01-1
- **Acceptance criteria:**
  - Given the option to ask banks is on and a bank in the Bank Master with a contact email, when finance asks that bank, then the email uses that bank's own text, else the shared one, and goes to that bank's contact email.
  - Given a bank in the Bank Master with a SWIFT code, when an LC draft is created for that bank's tranche, then the SWIFT code on the draft is the one in the Bank Master.
- **Assumptions:**
  - Bank Master is pre-configured by client (P-M14, S4-M01, S6-M02).
  - Default for Q-P-M14-1: An LC line can still name the bank, but its LC documents cannot be made until the admin completes the Bank Master. The screen names what is missing.
  - Default for Q-P-X01-1: The admin loads a new template in the Bank Master through the admin screens, with no code change. Whether help from the build team with it is excluded work is for the owner to decide.
- **Open questions:**
  - Q-P-M14-1: What should the system do when a bank in the Treasury allocation has no RFQ email template, contact email or document templates in the Bank Master?
  - Q-P-X01-1: What does the excluded "template change" cover? When a bank changes its LC form or document template after go-live, who updates the template in the Bank Master, and is that work excluded?
- **Conflicts:** The proposal says the client pre-configures the Bank Master and (P-X12) that no master data maintenance UI is built. D19 puts Django admin for master data in the build and D20 adds fresh admin screens. D19 and D20 win for the build: the admin screens maintain the Bank Master; Emami still provides the data (D12).

### P-M15 | Proposal assumption | Assumption | in build: Yes P0
> Supplier Master with standard clauses & terms per supplier relationship is pre-configured by client

- **Requirement:** The system shall take supplier-specific standard clauses and terms from the Supplier Master when it prepares each LC draft. The admin enters these details in the Supplier Master (D13).
- **Business rules:**
  - Supplier Master with standard clauses and terms per supplier relationship is pre-configured by client. (P-M15)
  - Supplier contract details (standard clauses and terms) are entered manually by the admin in the Supplier Master. (D13)
  - Funding code and confirmation cost for the LC come from the quote that has the go-ahead of finance. (PM R12)
  - Supplier-specific standard clauses are maintained as a configurable master. (S5-M05)
- **Acceptance criteria:**
  - Given a supplier with standard clauses in the Supplier Master, when an LC draft is created for a contract with that supplier, then the draft carries that supplier's standard clauses.
  - Given the admin changes a supplier's standard clause in the Supplier Master, when a new LC draft is created for that supplier, then the new draft carries the changed clause.
- **Assumptions:**
  - Supplier Master is pre-configured by client (P-M15, S6-M02).
- **Conflicts:** The proposal says the client pre-configures the Supplier Master and (P-X12) that no master data maintenance UI is built. D13 says the admin enters supplier details in the Supplier Master; D19 puts Django admin for master data in the build and D20 adds fresh admin screens. The decisions win for the build.

### P-M16 | Proposal assumption | Assumption | in build: Yes P0
> Treasury team will manually approve bank-wise allocation in the UI before LC creation

- **Requirement:** The system shall let finance give the go-ahead for each LC line, and shall not make any final LC document for a line before it.
- **Business rules:**
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
- **Acceptance criteria:**
  - Given an LC line without the go-ahead, when a user asks for its final documents, then the system makes none and says that the go-ahead is missing.
  - Given finance gives the go-ahead for a line, when Steps 2 and 3 are approved and the total is right, then the documents of that line can be made.
  - Given finance gives the go-ahead, then the go-ahead, the user and the time are in the audit trail (PM R17).
- **Assumptions:**
  - Finance gives the go-ahead for each LC line before its final documents (P-M16, D34).
- **Conflicts:** The scope says Treasury approves a bank-wise allocation in the UI. Decision D34 (Final, meeting of 18 December 2026) changed this. D34 wins for the build.

### P-M17 | Proposal assumption | Assumption | in build: Yes P0
> Bank replies to RFQs arrive via email in a recognizable format (no live bank API integration)

- **Requirement:** The system shall read quote emails from the shared mailbox and extract their values; there is no bank API. Finance can correct the values before the go-ahead.
- **Business rules:**
  - Bank replies to RFQs arrive via email in a recognizable format (no live bank API integration). (P-M17)
  - The quote has up to three parts (confirmation, interim funding, RA funding), each possibly from a different bank. (D34)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
  - Direct bank API integration for live financing quotes is excluded. (P-X03)
- **Exceptions:**
  - Quote terms are in a format the parser has not seen. - Treasury reviews and edits the values before approval (S4-A06).
  - A bank does not reply, or replies after the quote validity date. - Open question Q-P-M17-1
  - A bank declines or quotes only part of a line. - A user changes the line before it is given to the bank (S4-A06).
- **Acceptance criteria:**
  - Given finance sends its quote by email to the shared mailbox, when the system reads it, then bank and rate of each part, the last valid day and the funding code are shown on the LC line.
  - Given a value was extracted wrongly from a bank reply, when Treasury corrects it before approval, then the corrected value is saved and the change is in the audit trail.
  - Given the first live quotes, when finance compares the extracted values with the emails, then the share of values that had to be corrected is recorded (PM section 10) to show whether the format was recognizable.
- **Exclusions:**
  - Direct bank API integration for live financing quotes (P-X03, S4-X01).
- **Assumptions:**
  - Banks respond via email in a recognisable format (P-M17, S4-M02).
  - Default for Q-P-M17-1: A quote whose last valid day has passed cannot get the go-ahead (Q-S4-F08-1). When banks are asked from the system, a request without a reply shows as waiting, and finance decides what to do.
  - Default for Q17: Not built as fields. The rate text of a quote part can hold such a charge as the bank wrote it.
- **Open questions:**
  - Q-P-M17-1: What should the system do when a bank does not reply to an RFQ, or replies after the quote validity date?
  - Q17: Should the financing quote capture handling charge per claim and minimum confirmation charge, which the real bank quotes carry but the scope fields do not?

### P-M18 | Proposal assumption | Assumption | in build: Yes P0
> Vessel name appears consistently in subject/body of follow-up emails - used as the unique identifier for auto-linking discharge / ETA / quantity emails

- **Requirement:** The system shall use the vessel name as the unique key to link follow-up emails (ETA, ETD, discharge details, discharge quantities) to the vessel record and show them on one timeline. How to link a variant name or a vessel with two live trades is an open question.
- **Business rules:**
  - Vessel name is the unique key that links follow-up emails to the vessel record. (PM R5)
  - Vessel name appears consistently in subject/body of follow-up emails. (S3-M02)
  - System uses Vessel Name as the unique identifier to auto-link discharge details, quantities, ETA/ETD updates to the original vessel record. (S3-A06)
- **Exceptions:**
  - Follow-up emails write the vessel name differently ("MT DALMACIJA", "Dalmacija", "VSL"). - Open question Q-P-M18-1
  - Two live trades are on the same vessel (co-loading), so the vessel name alone cannot pick the trade. - Open question Q-P-M18-1
  - The seller substitutes another vessel ("obn or sub"). - The substitute is a new nomination (PM section 6 Step 3).
- **Acceptance criteria:**
  - Given a follow-up email whose vessel name matches exactly one vessel record, when the system processes it, then the email is linked to that vessel and shown on its timeline.
  - Given a follow-up email whose vessel name matches no vessel record, when processing ends, then the email is not linked and is counted as an unlinked email (PM section 10).
  - Given the first live voyages, when the team reviews the count of unlinked follow-up emails, then they can see whether the vessel name appeared consistently.
- **Assumptions:**
  - Vessel name appears consistently in follow-up emails (P-M18, S3-M02).
  - Default for Q-P-M18-1: As for Q-S3-F01-2 and Q-S3-F01-1, the system links on its own only on an exact vessel name match with exactly one open trade, and otherwise the user picks the record from the unlinked list.
- **Open questions:**
  - Q-P-M18-1: How should the system link a follow-up email when it writes the vessel name differently ("MT DALMACIJA", "Dalmacija", "VSL") or when two live trades are on the same vessel? Should the user pick the record?

### P-M19 | Proposal assumption | Assumption | in build: Yes P0
> All discharge-related communications come to the same configured mailbox as nominations

- **Requirement:** The system shall read discharge-related emails from the same shared mailbox as nominations. Emails sent elsewhere are not seen by the system.
- **Business rules:**
  - All discharge-related communications come to the same configured mailbox as nominations. (P-M19)
  - All discharge communications come to the configured mailbox. (S3-M03)
  - The trade mailbox is the single entry point for TC, contract, nomination, follow-up and bank quote emails. (PM R1)
- **Exceptions:**
  - Agents or ship operators send ETA, NOR or discharge updates to another address. - Open question Q-P-M13-1
- **Acceptance criteria:**
  - Given a discharge update email arrives in the shared trade mailbox, when the system processes it, then it is linked to the vessel record by vessel name (PM R5).
  - Given the first live voyages, when the team compares the discharge updates Emami received with those on the vessel timelines, then any update that missed the mailbox is raised with Emami IT.
- **Assumptions:**
  - All discharge communications come to the configured mailbox (P-M19, S3-M03).
  - Default for Q-P-M13-1: The build reads only the shared trade mailbox (P-M13). An email that does not reach it is not read; a user may forward it to the mailbox.
- **Open questions:**
  - Q-P-M13-1: Will every Trade Confirmation, contract, vessel nomination, follow-up (ETA, ETD, NOR, discharge) and bank quote email reach the shared trade mailbox, as recipient, copy or forward? The sample TC was sent to five Emami addresses.

### P-M20 | Proposal assumption | Assumption | in build: Yes P0
> One financing request per contract / vessel combination

- **Requirement:** The system shall keep one LC for each line of finance's LC plan. A contract can have several lines, also on several vessels, and no financing request is created.
- **Business rules:**
  - Finance sends its LC plan as an Excel file, and each line of it is one LC. The system reads every new version by itself. (D31)
  - Finance works on the LC lines at any time; Step 4 does not wait for Steps 1 to 3. (D33)
- **Exceptions:**
  - The seller substitutes the vessel after the LC lines have their quotes. - Open question Q-P-M20-1
  - A revised contract replaces an earlier one after the LC lines have their quotes. - Open question Q5
- **Acceptance criteria:**
  - Given a contract with two LC lines, when the trade is opened, then both lines are shown, each with its own bank, quantity, quote and LC draft.
  - Given a new version of the plan has the same lines, when it is read, then no line is added twice.
- **Assumptions:**
  - One LC for each line of finance's LC plan (P-M20, S4-M04, D31).
  - Default for Q-P-M20-1: As for Q-S4-M04-1: the LC line stays with its quote, and its LC documents are made again with the new vessel.
  - Default for Q5: A revised contract is held as a possible revision and never replaces the current one on its own; when a user accepts it, Step 2 and every later step for that trade are reopened.
- **Open questions:**
  - Q-P-M20-1: When the seller substitutes the vessel after a financing request exists for the first vessel, does the request move to the new vessel, or is a new request created and the first one closed?
  - Q5: When a revised contract arrives, does it replace the earlier one, and what happens to approvals already given?
- **Conflicts:** The scope says there is one financing request for each contract and vessel. Decision D31 (Final, meeting of 18 December 2026) changed this. D31 wins for the build.

### P-M21 | Proposal assumption | Assumption | in build: Yes P0
> Currency for confirmation cost is consistent with LC currency

- **Requirement:** The system shall record the confirmation cost in the same currency as the LC (USD) and shall not support multi-currency LCs or financing.
- **Business rules:**
  - Confirmation cost currency is the same as the LC currency; no multi-currency LC. (PM R15)
  - LC Currency is USD. (S5-F10)
  - Multi-currency LC or multi-currency financing computations are excluded. (P-X11)
- **Exceptions:**
  - A bank quotes a confirmation cost or charge in a currency other than the LC currency. - Open question Q-P-M21-1
- **Acceptance criteria:**
  - Given an LC tranche in USD, when the confirmation cost from the approved quote is placed on the LC draft, then it is shown in USD.
  - Given any financing or LC screen, then the system offers no choice of a second currency.
- **Exclusions:**
  - Multi-currency LC or multi-currency financing computations (P-X11).
- **Assumptions:**
  - Currency for confirmation cost is consistent with LC currency (P-M21).
  - Default for Q-P-M21-1: The quote cannot be approved until Treasury records the charge in the LC currency, as confirmed by the bank, with the original figure noted in the remarks text. The system does no currency conversion (P-X11).
- **Open questions:**
  - Q-P-M21-1: What should the system do if a bank quotes a confirmation cost or charge in a currency other than the LC currency?

### P-M22 | Proposal assumption | Assumption | in build: Yes P0
> MIS data is sourced from the app's own database; no real-time pull from external sources, up to 10-12 reports are included, additional report generation to be considered as CR

- **Requirement:** The system shall build MIS reports only from its own database, with no real-time pull from outside sources. Up to 10 to 12 reports are included; more reports are a change request.
- **Business rules:**
  - MIS uses the system's own data only; Excel export only, no PDF reports; up to 10 to 12 reports. (PM R16)
  - MIS data is sourced from the app's own database; additional report generation is a CR. (P-M22)
  - Consolidated tabular view across Steps 1-5. (S6-A02)
- **Exceptions:**
  - MIS needs LC Number and LC Status, but the LC number is given by the bank after the build's last step. - Open question Q12
- **Acceptance criteria:**
  - Given data captured in Steps 1 to 5, when the user opens any MIS report, then every figure comes from the system's own database.
  - Given the agreed report set, when the team counts the reports delivered, then there are no more than 12 and any further report request is logged as a change request.
- **Exclusions:**
  - Real-time pull from external sources (P-M22).
- **Assumptions:**
  - MIS data is sourced from the app's own database; up to 10-12 reports (P-M22, S6-M01).
  - Default for Q-P-M22-1: As for Q-S6-A07-2, the reports the scope names are built, and none runs on a schedule until the admin sets one. Scheduled reports are saved for download only (Q-S6-A07-1).
  - Default for Q12: The user types the LC number and the issue date after the bank issues the LC. The system does not read them from bank emails.
- **Open questions:**
  - Q-P-M22-1: Which reports make up the included set of 10 to 12 MIS reports, and which of them must run on a schedule?
  - Q12: How does the LC number reach the system after the bank issues the LC (typed by the user, or read from a bank email)?

### P-M23 | Proposal assumption | Assumption | in build: Yes P0
> Excel format is acceptable for MIS export (no PDF reports in POC)

- **Requirement:** The system shall export MIS views to Excel only; it shall not generate PDF reports.
- **Business rules:**
  - Excel format is acceptable for export (no PDF reports in Phase 1). (S6-M03)
  - Excel export of any view (full or filtered) with one click. (S6-A06)
  - openpyxl for Excel. (D19)
- **Acceptance criteria:**
  - Given a filtered MIS view, when the user clicks export, then the system downloads an Excel file holding the rows of that filtered view.
  - Given any MIS view, then the system offers no PDF report or PDF export.
- **Exclusions:**
  - PDF report generation in MIS (P-X10).
- **Assumptions:**
  - Excel format is acceptable for MIS export (P-M23, S6-M03).

### P-M24 | Proposal assumption | Project term | in build: Not a build item 
> Hosting server/DB to be provided by the client

- **Requirement:** Emami provides the hosting. The build runs on Emami's own Azure subscription (D16), using the Azure services fixed in D19.
- **Business rules:**
  - Emami will host the Trade to LC build on its own Azure subscription. (D16)
  - Azure: Container Apps, Database for PostgreSQL Flexible Server, Blob Storage, Container Registry, Key Vault, Application Insights, all in Emami's subscription. (D19)
- **Assumptions:**
  - Hosting server and database are provided by the client (P-M24).

### P-M25 | Proposal assumption | Project term | in build: Not a build item 
> Open AI license cost and token billing to be paid directly by client

- **Requirement:** Emami pays the AI licence and token cost directly. For the build the AI service is Azure OpenAI in Emami's Azure subscription (D16, D19).
- **Business rules:**
  - AI: Azure OpenAI only; no Anthropic model. (D19)
  - All services in Emami's Azure. (D16)
- **Assumptions:**
  - Open AI licence cost and token billing paid directly by client (P-M25, P-M34).
- **Conflicts:** The proposal names "Open AI" (and page 11 shows "IMAP + Rules + Haiku"; page 19 prices Azure Logic Apps and Azure Functions). D19 fixes Azure OpenAI only, no Anthropic model, no Logic Apps and no Azure Functions. D19 wins for the build; the token cost falls on Emami's Azure subscription.

### P-M26 | Proposal assumption | Assumption | in build: Yes 
> QA for Accuracy of extracted data to be done by client

- **Requirement:** The build relies on Emami users checking the accuracy of extracted data. The system shall show every extracted record for the user to check and confirm before it is used downstream.
- **Business rules:**
  - QA for accuracy of extracted data is done by the client. (P-M26)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Acceptance criteria:**
  - Given an extracted record the user has not confirmed, when a later step needs it, then the system does not use it.
  - Given the first weeks after go-live, when the team reviews the share of extracted fields users had to edit per document type and supplier (PM section 10), then they can see whether client QA is catching extraction errors.
- **Assumptions:**
  - QA for accuracy of extracted data to be done by client (P-M26).

### P-M27 | Proposal assumption | Assumption | in build: Yes 
> Workflow stops at LC generation" to change to: "Workflow ends at MIS reporting

- **Requirement:** The system shall cover the workflow from Trade Confirmation receipt to the LC application pack, with MIS reporting (Step 6) across Steps 1 to 5. Steps after the LC application stay manual, but the LC record shall leave room for later amendment data.
- **Business rules:**
  - The build covers all 6 steps, including MIS. (D21)
  - After the LC application (LC issue, amendments, shipping documents, discrepancies, payment, Bill of Entry) is not in the build. (PM section 2)
  - The first LC may not be the final LC; the LC record must allow later amendment data, though amendments are not built now. (PM section 7)
- **Acceptance criteria:**
  - Given an LC pack has been approved and sent, then the system offers no LC issue, amendment, shipping document, discrepancy, payment or Bill of Entry functions.
  - Given the MIS, when the user opens the consolidated view, then it covers data from Steps 1 to 5 (S6-A02).
- **Exclusions:**
  - LC issue, MT740 and MT799, amendments, shipping documents, Shipping Guarantee, discrepancies, payment and interest, Bill of Entry, debit notes (PM section 2).
- **Assumptions:**
  - Workflow ends at MIS reporting (P-M27, after the unfinished edit).
- **Conflicts:** The proposal line carries an unfinished edit: it still shows the old text "Workflow stops at LC generation" with an instruction to change it to "Workflow ends at MIS reporting", so the sent text states the boundary in two ways. D21 (all 6 steps, including MIS) supports "ends at MIS reporting" and wins for the build. The owner should correct the proposal text.

### P-M28 | Proposal assumption | Assumption | in build: Yes P0
> Submission of LC to bank are to be done manually and any changes in the LC pertaining to feedback received from bank

- **Requirement:** D17 wins for the build: the system shall send the approved LC pack to the issuing bank by email from the shared trade mailbox through Microsoft Graph. Changes to the LC that follow bank feedback stay manual.
- **Business rules:**
  - Outbound email from the system (quote requests to finance, requests and pack copies to banks) is sent through Microsoft Graph Mail.Send from the shared mailbox. (D17)
  - D17 adds sending the approved pack to the bank by email from the shared mailbox. (PM section 6 Step 5)
  - Every action is in the audit trail. (PM R17)
  - Amendments and other steps after the LC application stay manual. (PM section 7)
- **Exceptions:**
  - The approval authority returns the draft for changes. - The draft goes back to the Trade team for changes before it can be sent (PM section 5 flow).
  - The bank asks for changes after receiving the pack. - Handled by hand outside the system (P-M28, PM section 7).
- **Acceptance criteria:**
  - Given an LC pack approved by the approval authority, when the user sends it, then the system emails the pack from the shared trade mailbox to the issuing bank and records the send in the audit trail.
  - Given an LC pack that is not yet approved, then the system does not offer to send it to the bank.
  - Given the bank asks for a change to the LC, then the system offers no LC amendment function.
- **Exclusions:**
  - Changes in the LC following bank feedback (P-M28).
- **Assumptions:**
  - Default for Q10: One approval level: a user with change rights on the LC area approves the LC pack, and must be a different user from the one who prepared it. An administrator can switch this check off; it is on at the start.
  - Default for Q13: LC Status has five values: Draft, Submitted for approval, Approved, Given to bank and Issued.
- **Open questions:**
  - Q10: Who is the approval authority for the LC pack, and is it one level or more?
  - Q13: Which statuses does "LC Status" have after submission (submitted, approved, sent, issued, amended)?
- **Conflicts:** The proposal says LC submission to the bank is done by hand, and scope row S5-X04 excludes automated bank dispatch. D17 puts the LC pack email to the bank in scope for the 9 June build. D17 wins for the build. Changes after bank feedback stay manual. D17 applies to the 9 June option only; the 26 Oct limited option keeps sending mail out of scope (D04).

### P-M29 | Proposal assumption | Project term | in build: Not a build item 
> Start of the development : Development will commence only once Iksula has received all prerequisites - IMAP access, sample PDFs, supplier master data and LC templates and Open AI license

- **Requirement:** Development depends on prerequisites from Emami. For the build these are Microsoft Graph access to the shared trade mailbox (read and Mail.Send), Microsoft Entra ID sign-in, Azure OpenAI and Azure AI Document Intelligence in Emami's Azure, sample documents, supplier master data and LC templates.
- **Business rules:**
  - Mailbox read through Microsoft Graph, sign-in through Microsoft Entra ID, all services in Emami's Azure. (D16)
  - Microsoft Graph read and Mail.Send on the shared trade mailbox (no IMAP); Azure OpenAI only. (D19)
  - Outbound email through Microsoft Graph Mail.Send; scanned extraction with Azure AI Document Intelligence. (D17)
- **Assumptions:**
  - Development starts once all prerequisites are received (P-M29).
- **Conflicts:** The proposal lists IMAP access and an Open AI licence as prerequisites. D16 and D19 replace IMAP with Microsoft Graph and fix Azure OpenAI only in Emami's Azure. D16 and D19 win for the build.

### P-M30 | Proposal assumption | Project term | in build: Not a build item 
> Features and Integrations: POC covers Document Intelligence, LC Generation, Vessel Compliance and Trade Workflow as defined in scope. No additional features or integrations to be included in this phase

- **Requirement:** The build covers the 9 June 6-step scope (D21) and no other features or integrations beyond those fixed in the decisions.
- **Business rules:**
  - The build follows Option 1, the 9 June full scope: all 6 steps, including Step 4 Financing Quotation. (D21)
  - Mail through Microsoft Graph and sign-in through Microsoft Entra ID. (D16)
- **Assumptions:**
  - No additional features or integrations in this phase (P-M30).
- **Conflicts:** The proposal names only Document Intelligence, LC Generation, Vessel Compliance and Trade Workflow and says no integrations. D21 also puts Step 4 Financing Quotation and Step 6 MIS in the build, and D16, D17 and D19 put Microsoft Graph (read and send) and Microsoft Entra ID sign-in in the build. The decisions win for the build.

### P-M31 | Proposal assumption | Project term | in build: Not a build item 
> Delivery - Iksula will follow Hybrid agile delivery methodology for this engagement

- **Requirement:** Iksula follows a hybrid agile delivery method. This is a project term, not a system behaviour.
- **Assumptions:**
  - Hybrid agile delivery methodology (P-M31).

### P-M32 | Proposal assumption | Project term | in build: Not a build item 
> Detailed project plan and dependencies will be shared by Iksula project manager during kick off. This shall be mutually agreed between Iksula and client team

- **Requirement:** The Iksula project manager shares a detailed project plan and dependencies at kick-off, to be agreed with Emami. This is a project term, not a system behaviour.
- **Assumptions:**
  - Project plan agreed at kick-off (P-M32).

### P-M33 | Proposal assumption | Project term | in build: Not a build item 
> Tasks mentioned in Iksula_Emami Trade to LC POC Scope of work 27 March 2026.xlsx are only eligible for development. If there are any changes to the original scope required during the implementation, that shall be raised as a change request and will go through the change request process

- **Requirement:** Only tasks in the agreed scope file are developed; scope changes go through the change request process. For the build the agreed scope is the 9 June 6-step scope (D20, D21).
- **Business rules:**
  - The build follows the 9 June full scope: all 6 steps. (D21)
  - Scope stays the 9 June 6-step scope. (D20)
- **Assumptions:**
  - Scope changes are raised as change requests (P-M33).
  - Default for Q-P-M33-1: No change to the build. The owner decides the commercial treatment.
- **Open questions:**
  - Q-P-M33-1: Final decisions add items that the sent proposal excludes or does not call out (D17 outbound email and scanned extraction, D20 and D22 fresh user and admin screens, D19 admin for master data). Are these handled as change requests under this clause, or as part of the agreed price?
- **Conflicts:** This line names the older "Scope of work 27 March 2026.xlsx" as the only tasks eligible for development, while P-M01 names the 9 June 2026 file. D20 and D21 fix the 9 June 6-step scope as the build basis, so the 9 June file wins for the build. The owner should correct the proposal text.

### P-M34 | Proposal assumption | Project term | in build: Not a build item 
> All 3rd party licensing, OCR / AI API, plugin and cloud infrastructure costs to be borne by the client and shall be paid directly

- **Requirement:** Emami pays all third-party licence, OCR and AI API, plugin and cloud costs directly. This is a commercial term, not a system behaviour.
- **Business rules:**
  - All services run in Emami's Azure subscription. (D16)
  - pdfplumber is used for digital PDFs, not PyMuPDF (AGPL). (D19)
- **Assumptions:**
  - Third-party licensing, OCR / AI API, plugin and cloud costs borne by the client (P-M34).

### P-M35 | Proposal assumption | Project term | in build: Not a build item 
> Client to assign a Point-of-Contact (POC Authorized) who would be appropriately authorized to take decisions, provide clarifications, accept solutions, take delivery, provide sign-offs and authorize various project activities and commercial invoices in a timely manner

- **Requirement:** Emami names one authorized point of contact who takes decisions, gives clarifications, accepts deliveries and gives sign-offs. This is a project term, not a system behaviour.
- **Assumptions:**
  - Client assigns an authorized point of contact (P-M35).

### P-M36 | Proposal assumption | Project term | in build: Not a build item 
> Hosting environment to be provided by client for the POC duration.

- **Requirement:** Emami provides the hosting environment. For the build this is Emami's own Azure subscription (D16), for a live application (D22).
- **Business rules:**
  - Emami will host the build on its own Azure subscription. (D16)
  - The screens are built as production code for the live application, not as a prototype. (D22)
- **Assumptions:**
  - Hosting environment provided by client for the POC duration (P-M36).
  - Default for Q-P-M36-1: No change to the build. The owner decides the commercial treatment.
- **Open questions:**
  - Q-P-M36-1: The proposal provides hosting "for the POC duration", but D22 builds a live application on Emami's Azure (D16). Who runs and pays for the live hosting after the POC duration and the stabilization period?
- **Conflicts:** The proposal provides hosting "for the POC duration". D22 builds production code for the live application on Emami's Azure (D16). D16 and D22 win for the build; who runs the live hosting after the POC duration is open (Q-P-M36-1).

### P-M37 | Proposal assumption | Project term | in build: Not a build item 
> UAT Sign Off - The project is on a tight 8 weeks timeline. Client team is requested to provide all necessary approval sign-offs within 2 working days of such requests

- **Requirement:** Emami gives approval sign-offs within 2 working days of a request, to keep the 8-week timeline. This is a project term, not a system behaviour.
- **Assumptions:**
  - Client sign-offs within 2 working days on an 8-week timeline (P-M37).

### P-M38 | Proposal assumption | Project term | in build: Not a build item 
> Documentation - No new documentation will be provided

- **Requirement:** The proposal says no new documentation is provided. This is a project term, not a system behaviour.
- **Assumptions:**
  - No new documentation will be provided (P-M38).
  - Default for Q-P-X18-1: No change to the build. The owner decides the commercial treatment.
- **Open questions:**
  - Q-P-X18-1: The proposal excludes business requirements, functional documentation and test plans unless paid for separately, but this BRD and the process map are being written now. Is this documentation delivered to Emami within the price, as a paid change, or kept as internal working documents? (For the owner to decide.)
- **Conflicts:** The proposal says no new documentation will be provided (and P-X18 excludes business requirements, functional documentation and test plans), while this BRD and the process map are being written. Not resolved here: for the owner to decide (Q-P-X18-1).

### P-M39 | Proposal assumption | Project term | in build: Not a build item 
> Training to Emami team - 3 days onsite training is inclusive.

- **Requirement:** Three days of onsite training for the Emami team are included. This is a project term, not a system behaviour.
- **Assumptions:**
  - 3 days onsite training is included (P-M39).

### P-M40 | Proposal assumption | Project term | in build: Not a build item 
> Any additional training to be provided virtually only at additional CR rate

- **Requirement:** Any training beyond the included three days is given virtually at the change request rate. This is a project term, not a system behaviour.
- **Assumptions:**
  - Additional training virtually at CR rate (P-M40).

### P-X01 | Proposal exclusion | Exclusion | in build: Yes P0
> UI/UX custom design, template change, vernacular languages

- **Requirement:** D20 wins for screen design: fresh, custom production designs are made for the user and admin screens. The system shall not offer vernacular languages.
- **Business rules:**
  - Fresh production designs are made for the user screens and the admin screens. (D20)
  - The screens are built as production code with Tailwind CSS and Base UI. (D22)
  - Only English is considered as platform language. (P-M10)
- **Exceptions:**
  - The bank's form or template changes. - Open question Q-P-X01-1
- **Acceptance criteria:**
  - Given the production user and admin screens, when they are reviewed, then they follow the fresh production designs, not the 9 June prototype screens.
  - Given any screen, then the system offers no language other than English.
- **Exclusions:**
  - Vernacular languages (P-X01).
  - Template change (P-X01); its meaning is open question Q-P-X01-1.
- **Assumptions:**
  - Default for Q-P-X01-1: The admin loads a new template in the Bank Master through the admin screens, with no code change. Whether help from the build team with it is excluded work is for the owner to decide.
- **Open questions:**
  - Q-P-X01-1: What does the excluded "template change" cover? When a bank changes its LC form or document template after go-live, who updates the template in the Bank Master, and is that work excluded?
- **Conflicts:** The proposal excludes UI/UX custom design. D20 and D22 put fresh production designs for user and admin screens in the build. D20 and D22 win for the build. Vernacular languages stay excluded.

### P-X02 | Proposal exclusion | Exclusion | in build: Yes P0
> Custom UI, Admin panel, integration with any system is out of scope during POC

- **Requirement:** D19, D20 and D22 win: the system shall include custom user screens and admin screens, and the integrations fixed in the decisions (Microsoft Graph mail, Microsoft Entra ID sign-in). The system shall not integrate with any other system.
- **Business rules:**
  - Fresh production designs are made for the user screens and the admin screens. (D20)
  - Django admin for master data. (D19)
  - Mailbox read through Microsoft Graph, sign-in through Microsoft Entra ID. (D16)
  - SAP is not integrated; bank API, SWIFT, FX hedging and live rate feeds stay out. (D21)
- **Acceptance criteria:**
  - Given an admin user, when they sign in through Microsoft Entra ID, then they can open the admin screens to maintain master data.
  - Given the build, then it offers no integration with SAP, a CTRM, a bank API or WhatsApp.
- **Exclusions:**
  - Integration with any system other than Microsoft Graph and Microsoft Entra ID (P-X02, P-X19, D21).
- **Conflicts:** The proposal excludes custom UI, an admin panel and integration with any system. D20 and D22 put fresh user and admin screens in the build, D19 puts Django admin for master data in the build, and D16, D17 and D19 put Microsoft Graph and Microsoft Entra ID in the build. The decisions win for the build.

### P-X03 | Proposal exclusion | Exclusion | in build: No 
> Direct bank API integration for live financing quotes (RFQs go via email only)

- **Requirement:** The system shall not connect to bank APIs for live financing quotes; quotes come by email or are typed by finance.
- **Business rules:**
  - Bank API stays out. (D21)
  - Direct bank API integration for live financing quotes is excluded. (S4-X01)
  - No email goes to a bank by itself: finance sees it and sends it. Asking banks is on from the start, and an administrator can switch it off. (D34, D35)
- **Acceptance criteria:**
  - Given an LC line, then the system offers no live quote from any bank API.
- **Exclusions:**
  - Direct bank API integration for live financing quotes (P-X03, S4-X01, D21).

### P-X04 | Proposal exclusion | Exclusion | in build: No P2
> Automatic SWIFT messaging

- **Requirement:** The system shall not send or receive SWIFT messages. The design should leave room for later SWIFT-related data (MT740, MT799) after the LC application.
- **Business rules:**
  - SWIFT stays out. (D21)
  - Automatic SWIFT messaging is excluded. (S4-X02)
  - Steps after the LC application, including MT740 and MT799, are mapped so the data model leaves room for them later. (PM section 7)
- **Acceptance criteria:**
  - Given an approved LC pack, then the system offers no SWIFT message sending; the pack goes to the bank by email (D17).
- **Exclusions:**
  - Automatic SWIFT messaging (P-X04, S4-X02, D21).

### P-X05 | Proposal exclusion | Exclusion | in build: No 
> FX hedging automation / real-time interest-rate feeds

- **Requirement:** The system shall not automate FX hedging and shall not take real-time interest-rate feeds.
- **Business rules:**
  - FX hedging and live rate feeds stay out. (D21)
  - FX hedging automation is excluded. (S4-X03)
  - Real-time interest rate feeds are excluded. (S4-X04)
- **Acceptance criteria:**
  - Given a financing quote, then the system offers no FX hedging function and shows the reference rate only as quoted by the bank.
- **Exclusions:**
  - FX hedging automation (S4-X03).
  - Real-time interest-rate feeds (S4-X04).

### P-X06 | Proposal exclusion | Exclusion | in build: No P2
> AIS or live vessel position tracking; port authority integration

- **Requirement:** The system shall not track live vessel positions (AIS) and shall not integrate with port authorities. The design should leave room for a vessel tracking source later.
- **Business rules:**
  - AIS / live position tracking is excluded. (S3-X02)
  - Port authority integration is excluded. (S3-X03)
  - External vessel tracking API is deferred. (S3-X01)
- **Acceptance criteria:**
  - Given a vessel record, then the system offers no live position and no port authority data; the timeline shows only events from emails.
- **Exclusions:**
  - AIS or live vessel position tracking (S3-X02).
  - Port authority integration (S3-X03).

### P-X07 | Proposal exclusion | Exclusion | in build: No 
> BI tool integration (Power BI / Tableau / Qlik)

- **Requirement:** The system shall not integrate with BI tools such as Power BI, Tableau or Qlik.
- **Business rules:**
  - BI tool integration (Power BI / Tableau) is excluded. (S6-X01)
- **Acceptance criteria:**
  - Given the MIS, then the system offers no connector to Power BI, Tableau or Qlik; data leaves the system only by Excel export.
- **Exclusions:**
  - BI tool integration (S6-X01).

### P-X08 | Proposal exclusion | Exclusion | in build: No 
> Real-time streaming analytics or predictive / forecasting analytics

- **Requirement:** The system shall not provide real-time streaming analytics or predictive and forecasting analytics.
- **Business rules:**
  - Real-time streaming analytics is excluded. (S6-X02)
  - Predictive / forecasting analytics is excluded. (S6-X03)
- **Acceptance criteria:**
  - Given the MIS, then the system offers no forecast, prediction or streaming analytics view.
- **Exclusions:**
  - Real-time streaming analytics (S6-X02).
  - Predictive / forecasting analytics (S6-X03).

### P-X09 | Proposal exclusion | Exclusion | in build: No 
> Mobile dashboard / PWA for MIS

- **Requirement:** The system shall not provide a mobile dashboard or PWA for MIS.
- **Business rules:**
  - Mobile dashboard is excluded. (S6-X04)
- **Acceptance criteria:**
  - Given the MIS, then the system offers no mobile app, mobile dashboard or installable PWA.
- **Exclusions:**
  - Mobile dashboard / PWA for MIS (S6-X04).

### P-X10 | Proposal exclusion | Exclusion | in build: No 
> PDF report generation in MIS (Excel export only)

- **Requirement:** The system shall not generate PDF reports in MIS; MIS export is Excel only.
- **Business rules:**
  - Excel export only, no PDF reports. (PM R16)
  - Excel format is acceptable for export (no PDF reports in Phase 1). (S6-M03)
- **Acceptance criteria:**
  - Given any MIS view, then the system offers no PDF report; the only export is Excel.
- **Exclusions:**
  - PDF report generation in MIS (P-X10, S6-M03).

### P-X11 | Proposal exclusion | Exclusion | in build: No 
> Multi-currency LC or multi-currency financing computations

- **Requirement:** The system shall not support multi-currency LCs or multi-currency financing computations.
- **Business rules:**
  - Confirmation cost currency is the same as the LC currency; no multi-currency LC. (PM R15)
  - LC Currency is USD. (S5-F10)
- **Exceptions:**
  - A bank quotes a cost in a currency other than the LC currency. - Open question Q-P-M21-1
- **Acceptance criteria:**
  - Given an LC draft or financing quote, then the system offers no second currency and no currency conversion.
- **Exclusions:**
  - Multi-currency LC or multi-currency financing computations (P-X11).
- **Assumptions:**
  - Default for Q-P-M21-1: The quote cannot be approved until Treasury records the charge in the LC currency, as confirmed by the bank, with the original figure noted in the remarks text. The system does no currency conversion (P-X11).
- **Open questions:**
  - Q-P-M21-1: What should the system do if a bank quotes a confirmation cost or charge in a currency other than the LC currency?

### P-X12 | Proposal exclusion | Exclusion | in build: Yes P0
> Master data maintenance UI for Bank Master / Supplier Master (client maintains masters in source system)

- **Requirement:** D13, D19 and D20 win: the system shall provide admin screens to maintain the Bank Master and the Supplier Master. Emami provides the master data.
- **Business rules:**
  - Supplier contract details are entered manually by the admin in the Supplier Master. (D13)
  - Django admin for master data. (D19)
  - Fresh production designs are made for the admin screens. (D20)
  - Supplier and bank master data are provided by Emami. (D12)
- **Acceptance criteria:**
  - Given an admin user, when they add or change a bank's RFQ text, contact email, document templates or SWIFT code, then the change is saved and used by the next request or the next LC documents for that bank.
  - Given an admin user, when they add or change a supplier's standard clauses, then the next LC draft for that supplier uses the changed clauses.
  - Given a master data change, then the user, the time and the change are in the audit trail (PM R17).
- **Conflicts:** The proposal excludes a master data maintenance UI (client maintains masters in the source system). D13 has the admin enter supplier details in the Supplier Master, D19 puts Django admin for master data in the build, and D20 adds fresh admin screens. The decisions win for the build.

### P-X13 | Proposal exclusion | Exclusion | in build: No 
> Funding-code / confirmation-cost validation against bank statements (extracted from email only)

- **Requirement:** The system shall not validate funding codes or confirmation costs against bank statements; these values come from bank emails and Treasury review only.
- **Business rules:**
  - The quote has up to three parts (confirmation, interim funding, RA funding), each possibly from a different bank. (D34)
  - Finance checks the quote and gives the go-ahead for each LC line before the final LC documents are made. (D34)
- **Acceptance criteria:**
  - Given an approved financing quote, then the system offers no check of the funding code or confirmation cost against bank statements.
- **Exclusions:**
  - Funding-code / confirmation-cost validation against bank statements (P-X13).

### P-X14 | Proposal exclusion | Exclusion | in build: No 
> Use of Ready built bots likes of UiPath, Automation anywhere, Blue Prism etc.

- **Requirement:** The system shall not use ready-built RPA bots such as UiPath, Automation Anywhere or Blue Prism.
- **Business rules:**
  - The build stack is React, Django, django-q2, Microsoft Graph, Azure OpenAI and Azure AI Document Intelligence in Emami's Azure. (D19)
- **Acceptance criteria:**
  - Given the deployed solution, then it contains no UiPath, Automation Anywhere or Blue Prism component.
- **Exclusions:**
  - Ready-built bots (P-X14).

### P-X15 | Proposal exclusion | Exclusion | in build: No 
> Vulnerability Assessment, Performance and load testing

- **Requirement:** Vulnerability assessment, performance testing and load testing are not part of the build.
- **Acceptance criteria:**
  - Given the delivery plan, then it contains no vulnerability assessment, performance test or load test activity.
- **Exclusions:**
  - Vulnerability Assessment, Performance and load testing (P-X15).

### P-X16 | Proposal exclusion | Exclusion | in build: No 
> Any scope item not called out as part of this proposal

- **Requirement:** The system shall not include any scope item that the proposal does not call out, except items added by Final decisions (D17, D19, D20, D21, D22).
- **Business rules:**
  - Outbound email and scanned extraction are in scope for the 9 June build. (D17)
  - Fresh user and admin screens are in scope. (D20)
  - All 6 steps of the 9 June scope are in the build. (D21)
- **Acceptance criteria:**
  - Given a feature request that neither the proposal, the 9 June scope nor a Final decision names, then it is raised as a change request and not built.
- **Exclusions:**
  - Any scope item not called out as part of this proposal (P-X16).
- **Assumptions:**
  - Default for Q-P-M33-1: No change to the build. The owner decides the commercial treatment.
- **Open questions:**
  - Q-P-M33-1: Final decisions add items that the sent proposal excludes or does not call out (D17 outbound email and scanned extraction, D20 and D22 fresh user and admin screens, D19 admin for master data). Are these handled as change requests under this clause, or as part of the agreed price?
- **Conflicts:** Final decisions add items the proposal excludes or does not call out (D17 outbound email and scanned extraction, D19 admin for master data, D20 and D22 fresh user and admin screens). The decisions win for the build.

### P-X17 | Proposal exclusion | Exclusion | in build: Not a build item 
> Any performance or accuracy impact caused by third-party OCR / AI APIs or external data sources is outside Iksula guarantee

- **Requirement:** Iksula does not guarantee performance or accuracy losses caused by third-party OCR or AI APIs or outside data sources. This is a commercial term, not a system behaviour.
- **Business rules:**
  - Azure OpenAI extracts; Azure AI Document Intelligence reads scanned files. (D19)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Exclusions:**
  - Performance or accuracy impact of third-party OCR / AI APIs or external data sources (P-X17).

### P-X18 | Proposal exclusion | Exclusion | in build: Not a build item 
> No documentation i.e. Business requirements, Functional documentation, Test plan, etc.. are factored into this plan. However, if required it can be done on additional cost/time basis

- **Requirement:** The proposal excludes business requirements, functional documentation and test plans unless paid for separately. This is a commercial term, not a system behaviour.
- **Exclusions:**
  - Business requirements, functional documentation, test plan (P-X18).
- **Assumptions:**
  - Default for Q-P-X18-1: No change to the build. The owner decides the commercial treatment.
- **Open questions:**
  - Q-P-X18-1: The proposal excludes business requirements, functional documentation and test plans unless paid for separately, but this BRD and the process map are being written now. Is this documentation delivered to Emami within the price, as a paid change, or kept as internal working documents? (For the owner to decide.)
- **Conflicts:** The proposal excludes business requirements, functional documentation and test plans (and P-M38 says no new documentation), while this BRD and the process map are being written. Not resolved here: for the owner to decide (Q-P-X18-1).

### P-X19 | Proposal exclusion | Exclusion | in build: No 
> SAP / CTRM / Bank API / WhatsApp Business API / or any other integration

- **Requirement:** The system shall not integrate with SAP, a CTRM, bank APIs, the WhatsApp Business API or any other system, except Microsoft Graph and Microsoft Entra ID fixed in the decisions.
- **Business rules:**
  - SAP is not integrated; bank API stays out. (D21)
  - Mail through Microsoft Graph and sign-in through Microsoft Entra ID. (D16)
- **Acceptance criteria:**
  - Given the build, then it offers no SAP, CTRM, bank API or WhatsApp Business API connection.
  - Given a deal agreed by phone or chat, then the system does not capture it from SAP or WhatsApp; the trade starts from the TC email (PM section 2).
- **Exclusions:**
  - SAP / CTRM / Bank API / WhatsApp Business API integration (P-X19, D21).
- **Conflicts:** The proposal excludes "any other integration". D16, D17 and D19 put Microsoft Graph (mail read and send) and Microsoft Entra ID sign-in in the build. The decisions win for those two; all other integrations stay excluded.

### P-X20 | Proposal exclusion | Exclusion | in build: Yes P0
> Outbound email sending functionality

- **Requirement:** D17, D34 and D35 win: the system shall send, only when a user of finance presses send after seeing it, a request to a bank or a copy of the LC pack, through Microsoft Graph Mail.Send from the shared trade mailbox.
- **Business rules:**
  - Outbound email from the system (quote requests to finance, requests and pack copies to banks) through Microsoft Graph Mail.Send from the shared mailbox. (D17)
  - No email goes to a bank by itself: finance sees it and sends it. Asking banks is on from the start, and an administrator can switch it off. (D34, D35)
  - Every action is in the audit trail. (PM R17)
- **Exceptions:**
  - Other emails (to the broker for a corrected TC, to the seller for a substitute vessel). - Open question Q-P-X20-1
- **Acceptance criteria:**
  - Given an LC line is complete, when the system asks for its quote, then the email goes to the finance address only, from the shared trade mailbox, and is recorded in the audit trail.
  - Given an LC pack approved by the approval authority, when the user sends it, then the system emails the pack to the issuing bank from the shared trade mailbox and records the send in the audit trail.
  - Given an LC pack that is not approved, then the system does not offer to send it.
- **Assumptions:**
  - Default for Q-P-X20-1: No. The system sends only these emails: the request for the go-ahead to finance, and, when a user presses send after seeing it, a request to a bank and a copy of the LC pack. While asking banks is switched off, the quote request goes to finance by itself. All other emails are sent by hand outside the system.
  - Default for Q10: One approval level: a user with change rights on the LC area approves the LC pack, and must be a different user from the one who prepared it. An administrator can switch this check off; it is on at the start.
- **Open questions:**
  - Q-P-X20-1: D17 puts two outbound emails in scope: RFQ emails to banks and the LC pack email to the bank. Should the system send any other email (for example to the broker for a corrected TC, or to the seller for a substitute vessel), or are all other emails sent by hand?
  - Q10: Who is the approval authority for the LC pack, and is it one level or more?
- **Conflicts:** The proposal excludes outbound email sending, and scope row S5-X04 excludes automated bank dispatch, yet scope row S4-A03 already has the system send RFQ emails. D17 puts RFQ emails and the LC pack email in scope for the 9 June build. D17 wins for the build. D17 applies to the 9 June option only; the 26 Oct limited option keeps sending mail out (D04).

### P-X21 | Proposal exclusion | Exclusion | in build: No P2
> Third-party vessel API for live data

- **Requirement:** The system shall not use a third-party vessel API for live data; vessel data comes from the nomination and Q88. The design should leave room for a vessel data source later.
- **Business rules:**
  - External vessel tracking API is deferred. (S3-X01)
  - Vessel particulars come from the Q88 / nomination, entered by hand. (D12)
- **Acceptance criteria:**
  - Given a vessel nomination, then the system takes vessel data only from the nomination email and the Q88, and offers no lookup in a third-party vessel API.
- **Exclusions:**
  - Third-party vessel API for live data (P-X21, S3-X01).

### P-X22 | Proposal exclusion | Exclusion | in build: No 
> Digital signature handling

- **Requirement:** The system shall not handle digital signatures. Signing, countersigning and stamp paper stay manual.
- **Business rules:**
  - Digital signature is excluded. (S5-X01)
  - Countersigning and returning the contract stays manual. (PM section 6 Step 2)
- **Acceptance criteria:**
  - Given a generated LC document or a received contract, then the system offers no digital signing.
- **Exclusions:**
  - Digital signature handling (P-X22, S5-X01).

### P-X23 | Proposal exclusion | Exclusion | in build: Yes P0
> Image-based data extraction (scanned)

- **Requirement:** D17 wins: the system shall extract data from scanned documents (image PDFs) using Azure AI Document Intelligence, and show the result for the user to review and confirm.
- **Business rules:**
  - Extraction from scanned documents (image PDFs) using Azure AI Document Intelligence is in scope. (D17)
  - Azure AI Document Intelligence for scanned files; pdfplumber for digital PDFs. (D19)
  - The user confirms every extracted record before it is used downstream. (PM R3)
- **Exceptions:**
  - A scanned document is too poor to read. - Open question Q-P-X23-1
- **Acceptance criteria:**
  - Given a scanned contract PDF with no text layer, when the system processes it, then it extracts the contract terms with Azure AI Document Intelligence and shows them for the user to review.
  - Given a digital PDF with a text layer, when the system processes it, then it reads the text directly (pdfplumber) without OCR.
  - Given extracted fields from a scanned document, when the user has not confirmed them, then the system does not use them downstream.
- **Assumptions:**
  - Default for Q-P-X23-1: The user types the fields by hand on the review screen, and the record shows that they were entered by hand.
- **Open questions:**
  - Q-P-X23-1: What should the system do when a scanned document is too poor to read (for example, low-quality scan or handwriting)? Does the user type the fields by hand on the review screen?
- **Conflicts:** The proposal excludes image-based (scanned) data extraction, and scope row S2-M02 assumes readable PDFs. D17 puts scanned extraction with Azure AI Document Intelligence in scope for the 9 June build. D17 wins for the build.

### P-X24 | Proposal exclusion | Exclusion | in build: No 
> Mobile application/PWA development

- **Requirement:** The system shall not include a mobile application or PWA.
- **Acceptance criteria:**
  - Given the build, then it offers no mobile app and no installable PWA.
- **Exclusions:**
  - Mobile application / PWA development (P-X24).

### P-X25 | Proposal exclusion | Exclusion | in build: No 
> Application performance Reports

- **Requirement:** The system shall not produce application performance reports. Business measures from the audit trail (PM section 10) are not application performance reports.
- **Business rules:**
  - The build records process metrics from the audit trail so targets can be set later. (PM section 10)
- **Acceptance criteria:**
  - Given the build, then it offers no application performance report (for example response time or uptime reports).
- **Exclusions:**
  - Application performance reports (P-X25).
