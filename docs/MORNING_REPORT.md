# Morning report: Trade to LC build

Branch: `feat/app-foundation`. It is committed on this computer and is not merged to main. It is not pushed to GitHub yet: the push waits for your approval.

## 1. What you can open now

The whole application runs on this computer with the sample trade loaded:

- Backend: http://localhost:8000/api (Django)
- Screens: http://localhost:5174 (React, live mode, talking to the backend)
- Sign in as `trade.user`. The other demo users are `trade.approver`, `treasury.user`, `finance.user`,
  `impex.user`, `audit.user` and `admin`. All of them use the demo password in `backend/.env`
  (`DEMO_PASSWORD`). That file is on this computer only and is not in git.

The sample trade is built from the four sample emails: the trade confirmation with its PDF, the vessel
nomination with its Q88, the sales contract with its PDF, and one bank quote. The sample files are read
from the client folder outside the repository. No client file is copied into git.

## 2. How to run it again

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

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo
```

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

In a second terminal, from the repository folder:

```powershell
$env:VITE_API_MODE='live'; & 'frontend/node_modules/.bin/vite.cmd' frontend --port 5174 --strictPort
```

`seed_demo` only runs with `DJANGO_DEBUG=true`. It needs `DEMO_PASSWORD`, `DEMO_SEED_FILE` and
`SAMPLES_DIR` in `backend/.env`. To start again from an empty database, stop the backend, delete
`backend/dev.sqlite3` and run the commands again.

## 3. What works, step by step

Every step runs on the server: the screens only show what the server allows. Each step is approved
by a user, and the next step opens only after that.

- **Step 1, trade confirmation.** A TC email starts a trade. The screen shows the PDF beside the read
  fields, marks where the PDF and the email body differ, and lets the user pick a value, check or edit
  each field, then approve or reject. A revised TC with the same number waits for a decision. It never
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
- **Admin.** Users and roles, the masters (suppliers, banks, commodities, ports, templates, settings)
  and the audit log.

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
| Sign-in | Local user name and password | Entra ID |
| Background jobs | Run at once (`Q_SYNC=true`) | django-q2 worker (`manage.py qcluster`) |

The rule-based reader is weaker than Azure OpenAI. On the sample TC it reads the commodity as the origin
line. A user can correct it in review, as the BRD asks.

## 5. Checks

All of these were run on the final code before the push.

| Check | Result |
|---|---|
| Backend tests (pytest) | 142 passed |
| Lint (ruff) | Clean |
| Coding standard checker | 174 files, 0 findings; its own self-test 14/14 |
| Django system check | No issues |
| Missing database migrations | None |
| Screens: TypeScript check | 0 errors |
| Screens: production build | Passes |
| Test documents | 306 BRD rows, 248 in this build, 511 test cases (475 automated, 36 manual). Every in-build row has a case. |

Two reviews ran on the finished code, and their fixes are in the branch.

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

- **Sign-in with Entra ID is not built yet.** Sign-in is by user name and password, the Django admin
  pages are on, and there is no limit on failed sign-ins. This must be done before Emami's users go
  live.
- **The real Azure and Microsoft 365 services are not connected.** The code is ready for them. Each
  one needs its keys in `backend/.env` and a test against Emami's own tenant.
- **Reading quality.** The local reader misses some fields, as noted in section 4. Every field can be
  corrected on screen.
- **Stricter TC and contract matching.** A text line that adds a number, or writes a date in another
  format, now shows as a difference for the user to decide. This was done on purpose, to be safe.
- **Screen items parked by the design session:**
  - supplier lists for fields 46A and 47A
  - bank text for fields 48, 71B and 78
  - who sent a pack, and when
  - the LC submitted and sent dates on the MIS rows
  - a "closed" state for financing
  - the list of changes in a pending revision
  - an Excel export of the MIS measures card
- **Demo data in git.** The screen demo data first used some values copied from the sample documents,
  real Emami staff names and real email addresses. They were replaced with made-up values and role
  names in every commit before the push, so no earlier commit holds them.
- **Sample values in the BRD.** The BRD, the process map and the test cases quote values from the sample
  trade as acceptance examples, as you reviewed them. The code, the tests and the screen demo data use
  made-up values only.
