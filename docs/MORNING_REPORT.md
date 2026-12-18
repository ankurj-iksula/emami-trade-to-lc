# Morning report: Trade to LC build

Last updated: 18 December 2026.

Branch: `feat/app-foundation`, not merged to main. The first build is on GitHub. The work of 18 December (sections 2 to 7) is committed on this computer only: the next push waits for your approval.

## 1. What you can open now

- Backend: http://localhost:8000/api (Django)
- Screens: http://localhost:5174 (React, talking to the backend)

The database on this computer still holds two test trades and test users, because the screens are being checked with them. They are not part of the application. A new installation starts empty.

## 2. How to start it from empty

The application has no demo data (D27). Suppliers, banks, bank documents, commodities, ports, vessels, users and settings come from you: on the Admin screens, or from the Excel file in one go.

Run these from the repository folder, one at a time.

```powershell
cd backend
```

```powershell
.\.venv\Scripts\python.exe manage.py migrate
```

```powershell
.\.venv\Scripts\python.exe manage.py setup_schedules
```

Make the first full administrator. The command asks for the password:

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

Check the filled Excel file. This saves nothing and lists each problem by sheet and row:

```powershell
.\.venv\Scripts\python.exe manage.py load_masters "PATH\TO\Emami_Questions_and_Masters.xlsx" --files "FOLDER\WITH\THE\WORD\FORMS" --check
```

Run the same command without `--check` to load it. With one wrong cell, nothing is saved. A second load changes the records and does not double them.

Start the backend:

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

The steps for a server are in `docs/DEPLOY.md`.

## 3. What works, step by step

Every step runs on the server: the screens only show what the server allows. Each step is approved
by a user, and the next step opens only after that.

- **Step 1, trade confirmation.** A TC email starts a trade. The screen shows the PDF beside the read
  fields, marks where the PDF and the email body differ, and lets the user pick a value, check or edit
  each field. The user also chooses the matching commodity from the commodity master, then approves or
  rejects. A revised TC with the same number waits for a decision. It never
  replaces the values on its own.
- **Step 2, sales contract.** The contract is matched to its trade and compared with the TC, line by
  line. Each difference needs a decision before approval. A contract with no TC can be reviewed line by
  line.
- **Step 3, vessel.** The vessel nomination and its Q88 are read. The vessel checks, the timeline and
  the approval run on the server. A Q88 can also be uploaded by hand.
- **Step 4, financing.** Treasury splits the quantity across banks, sends each bank its request for
  quote, and the bank's reply is read into its quote. Treasury submits the split and a second user
  approves it.
- **Step 5, LC.** One LC draft per bank is made from the TC, the contract and the bank's details. The
  user fills the open MT 700 fields and the declarations, uploads the insurance policy, and generates
  the Word pack. The pack is submitted, approved by a different user, emailed to the bank and closed
  with the LC number.
- **Step 6, reports.** The MIS screen, the 10 reports, scheduled reports and the Excel export of every
  list run on the server.
- **Admin.** Users and roles, the masters (suppliers, banks and their documents, commodities, ports,
  vessels), the settings (LC applicant, RFQ copy address, reference rates, class societies, OGL statuses,
  confidence limits, vessel checks, RFQ email) and the audit log, with the old and the new value of each
  edited field.
- **Sign-in.** Microsoft Entra ID when its keys are filled; only users an administrator added get in.
  Failed password tries are limited. The Django admin pages are off on a server.

## 4. What runs on local stand-ins

Each outside service has a local stand-in. Filling its keys in `backend/.env` switches to the real
service with no code change.

| Service | Stand-in used now | Real service |
|---|---|---|
| Shared trade mailbox | A local drop folder of .eml files | Microsoft Graph |
| Reading fields from documents | A rule-based reader | Azure OpenAI |
| Reading PDF and image text | pypdf and python-docx | Azure AI Document Intelligence |
| File storage | `backend/media` | Azure Blob Storage |
| PDF of the LC pack | The Word file only | Gotenberg |
| Sign-in | Local user name and password | Entra ID (built; needs Emami's app registration) |
| Background jobs | Run at once (`Q_SYNC=true`) | django-q2 worker (`manage.py qcluster`) |

The rule-based reader is weaker than Azure OpenAI. A user can correct each field in review, as the BRD asks.

## 5. Checks

| Check | Result on 18 December |
|---|---|
| Backend tests (pytest) | 236 passed |
| Lint (ruff) | Clean |
| Coding standard checker | 195 files, 0 findings |
| Missing database migrations | None |
| Start on an empty database | Works; the first administrator can open the masters and settings |
| Master Excel file | The filled file passes the check with no error: 5 suppliers, 9 banks, 8 bank documents, 2 commodities, 6 ports, 2 vessels, 7 users and 3 settings. It is not loaded yet |
| Test documents | 306 BRD rows, 248 in this build, 511 test cases (475 automated, 36 manual). Every in-build row has a case. |
| Screens: TypeScript check and build | Both pass. The built files hold no sample data |
| One whole trade on the screens | Works from the TC email to an issued LC, with a made-up trade |
| Docker deployment pack | Written, never run: Docker is not on this computer |

One test about closed financing requests failed once in a full run and passed in every run after it. Some lists had no fixed order when two records had the same time; that is fixed. I could not prove it was the cause.

Two reviews ran on the first build, and their fixes are in the branch. The work of 18 December has tests but no second review.

- **Code review:** 12 findings, all fixed with tests. The main ones:
  - A rejected TC or contract could still be approved.
  - A revised document arriving during review did not block approval.
  - Dates were shown in UTC instead of India time.
  - The TC and contract comparison let different numbers and currencies pass as the same.
  - Some shipment window and validity date formats were not read.
- **Security review:** no high findings. These were fixed with tests:
  - Funding codes and bank costs were visible to roles without the financing view.
  - Anyone could email a quote that overwrote a bank's quote.
  - An admin could give themselves more roles.
  - Bank emails could copy outside addresses.
  - A user who edited an LC pack could approve it.
  - The app could start in production with the development key.

## 6. Open questions

The BRD raised 130 open questions for Emami, 63 of them blocking. The build did not wait for answers. It
follows the safest default for each one, written in `docs/OPEN_QUESTIONS.md` and in the BRD row as an
assumption. Emami can change any default later.

## 7. What is left

- **The port code.** The BRD asks for the discharge port as a port code. Which code list to use is an open
  question to Emami (Q-S3-F06-1 in the Excel file). Until it is answered, the port stays as the document writes it.
- **Your answers and masters.** The Excel file `Emami_Questions_and_Masters.xlsx` holds the open questions, the
  server settings and the master sheets. The workshop needs real suppliers, banks, users and emails loaded.
- **The web address** for the workshop server.
- **The Entra ID app registration** in Emami's tenant. Sign-in is built but has not been tried against a real
  tenant.
- **The real Azure and Microsoft 365 services are not connected.** The code is ready for them. Each one needs
  its keys and a test against Emami's own tenant.
- **A first run of the deployment pack** on a server with Docker.
- **Reading quality.** The local reader misses some fields, as noted in section 4. Every field can be
  corrected on screen.
- **Stricter TC and contract matching.** A text line that adds a number, or writes a date in another
  format, now shows as a difference for the user to decide. This was done on purpose, to be safe.
- **Sample values in the BRD.** The BRD, the process map and the test cases quote values from the sample
  trade as acceptance examples, as you reviewed them. The code and the tests use made-up values only.
