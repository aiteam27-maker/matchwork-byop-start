# Gigwise backend

A Python API (FastAPI) that stores Gigwise data in Supabase (PostgreSQL) and runs the match score on the server.

```
Browser (gigwise/frontend)  ->  this API (FastAPI)  ->  Supabase (database)
```

The frontend (`gigwise/frontend/index.html`) uses this API when it's running (**live mode**: data saved in Supabase). On the live site it never falls back to offline data; it waits for the server and offers **Try again**. Opened as a local copy without the API, it uses its built-in offline demo, with data saved in the browser only.

## What's here

| Path | What it is |
|---|---|
| `app/main.py` | The API endpoints |
| `app/matching.py` | The match score: same formula and results as the frontend |
| `app/record.py` | Verified work history: each freelancer's totals from contracts on Gigwise |
| `app/learning.py` | Learns from outcomes: measures the score against hires and suggests weights |
| `app/db.py` | Supabase connection, reads settings from `.env` |
| `sql/schema.sql` | Database tables, to run once in Supabase |
| `sql/002_login.sql`, `sql/003_nda.sql`, `sql/004_trust.sql`, `sql/005_trust2.sql` | Updates to run once, in order, after `schema.sql` |
| `seed/` | Demo data and the script that loads it |
| `tests/` | Checks that the Python score matches the frontend |
| `.env.example` | Template for your settings. Your real `.env` is never committed |

## One-time setup

**1. Create the tables.** In Supabase, open **SQL Editor → New query**, paste all of `sql/schema.sql`, and click **Run**. Then do the same with `sql/002_login.sql`, `sql/003_nda.sql`, `sql/004_trust.sql` and `sql/005_trust2.sql`, in that order.

**2. Add your keys.** Open `gigwise/backend/.env` and fill in:
- `SUPABASE_SERVICE_ROLE_KEY`: in Supabase, go to **Project Settings → API Keys** and copy the **secret** key. Keep it private; it bypasses all security rules.
- `SUPABASE_URL` is already filled in.

Never paste keys into chat, Slack or GitHub. `.env` is listed in `.gitignore`.

**3. Install** (from `gigwise/backend`):
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

**4. Load the demo data:**
```bash
.venv/bin/python -m seed.seed
```
Re-run it any time to reset the demo.

## Run Gigwise (app + API)

```bash
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Then open:
- **http://localhost:8000**: the Gigwise app in live mode. Every action is saved in Supabase. Add `?demo` to the address for the demo.
- **http://localhost:8000/docs**: see and try every API endpoint.
- **http://localhost:8000/health**: whether the database is connected.

Press **Ctrl+C** to stop. **Reset demo data** in the app's footer reloads the demo data in the database (turn it off with `DEMO_RESET_ENABLED=false` in `.env`).

Opening `index.html` by double-clicking it still works, in offline mode. The browser blocks a page opened from a file from calling the API.

## Run the tests

```bash
.venv/bin/python -m unittest discover tests
```

## Endpoints

Full details and a "Try it out" button for each one: http://localhost:8000/docs

| Area | Endpoints |
|---|---|
| System | `GET /health` (also says whether AI is on), `GET /me` (who you are), `GET /auth/config` (public login settings), `GET /taxonomy` (the skill catalog) |
| Profiles | `POST /clients`, `PUT /clients/me` (signed-in users' client profile) |
| Freelancers | `GET /freelancers` (filters: q, category, max_rate, min_rating, available), `GET /freelancers/{id}`, `POST /freelancers` (create profile), `PUT /freelancers/{id}` (edit profile) |
| Projects | `GET /projects` (filters), `GET /projects/{id}`, `POST /projects` (fixed or hourly; detects skills if blank; returns matches), `PUT /projects/{id}` (edit your own, before anyone is hired), `DELETE /projects/{id}` (your own, before anyone is hired; refunds applicants' Connects) |
| Matching | `GET /projects/{id}/matches`, `GET /freelancers/{id}/matches` (reverse matching), `GET /insights/matching` (how well the score predicts hires, and suggested weights; totals only) |
| Invites | `POST /projects/{id}/invites` |
| Confidential projects | `POST /projects/{id}/nda` (sign a project's NDA as your freelancer profile). Projects with `nda_required` keep `private_brief` from everyone except the owner and freelancers who signed, in every endpoint and in `GET /state`; applying needs a signature first |
| Proposals | `GET /projects/{id}/proposals`, `POST /projects/{id}/proposals` (Connects, screening answers), `PATCH /proposals/{id}`, `POST /proposals/{id}/shortlist`, `/decline`, `/withdraw` |
| Offers | `POST /proposals/{id}/offers` (milestones or hourly terms), `GET /offers`, `GET /offers/{id}`, `POST /offers/{id}/accept` (needs `"accept_terms": true`: the Gigwise standard terms), `/decline`, `/withdraw` |
| Contracts | `GET /contracts`, `GET /contracts/{id}`, `POST /contracts/{id}/milestones/{n}/submit`, `/approve`, `/request-changes`, `POST /contracts/{id}/end`, `POST /contracts/{id}/back-out` (freelancer, before delivering anything; reopens the project) |
| Reviews | `POST /contracts/{id}/reviews` (both directions, after the contract ends; updates rating and Job Success) |
| Saved | `GET/PUT/DELETE /freelancers/{id}/saved-jobs/{project_id}`, `GET /saved-freelancers`, `PUT/DELETE /saved-freelancers/{id}` |
| Chat | `GET /threads`, `GET /threads/{id}/messages`, `POST /threads/{id}/messages`, `POST /threads/{id}/read` |
| Notifications | `GET /notifications`, `POST /notifications/read` |
| AI (optional) | `POST /ai/explain` (Claude-written match reasons for up to 8 freelancers), `POST /ai/draft-proposal` (cover letter draft) |

**Coming next:** live chat (Supabase Realtime).

## Login and the investor demo

The database holds two separate worlds:

- **Demo** (`world = 'demo'`): the sample marketplace for presentations. It opens without logging in
  from **Try the demo** (on the home page and in the login window) or the direct link
  `https://gigwise-sg.onrender.com/app/?demo` ("Exit demo" leaves it). "You" are
  the demo client Pulse Fit, or any demo freelancer. Anyone with the link can change the demo, and
  reset is off on the live site, so restore it with `.venv/bin/python -m seed.seed` (demo data only).
- **Real** (`world = 'real'`): people who sign up. They log in with email and password or Google
  (Supabase Auth). Each login can have one client profile and one freelancer profile. They see the
  real world's people, projects and reviews, and only their own proposals, offers, contracts,
  messages and notifications.

The two worlds never see each other, and resetting the demo never touches real accounts.

How it works: the browser signs in with Supabase directly (passwords never reach this server), then
sends the login token with each request (`Authorization: Bearer ...`). `app/auth.py` checks the token
with Supabase, and `app/main.py` decides what each person may see and do. Requests without a token
are demo visitors. The data all screens use comes from `GET /state`, which is scoped to the person asking.

**Setup** (once):
1. Run `sql/002_login.sql` in the Supabase SQL Editor.
2. Supabase → Authentication → Sign In / Providers: keep **Email** on with **Confirm email** on.
   For Google, add a Google OAuth client ID and secret.
3. Supabase → Authentication → URL Configuration: Site URL `https://gigwise-sg.onrender.com/app/`, and
   add redirect URLs `https://gigwise-sg.onrender.com/app/**` and `http://localhost:8000/app/**`.
4. Put the publishable key in `SUPABASE_ANON_KEY` (in `.env` and on Render).

Without `SUPABASE_ANON_KEY` the app works as before: demo only, no login.

## Confidential projects (NDA)

A client can mark a project **confidential**. Its normal description stays public (matching uses it),
and its **private details** (`private_brief`) are only sent to the project's owner and to freelancers
who have e-signed the project's NDA with `POST /projects/{id}/nda`. Freelancers can't apply until they
have signed. The client sees who signed and when, and gets a notification for each signature.
Each signature records the signer's name, the NDA version (`gigwise-nda-1`) and the time.

**Setup** (once): run `sql/003_nda.sql` in the Supabase SQL Editor. Until then everything else works
as before, and saving a confidential project explains that the update is needed.

The NDA wording in `gigwise/frontend/index.html` (`ndaText`) is a draft. Have a lawyer review it, and
change `NDA_V` in the frontend and `NDA_VERSION` in `app/main.py` together whenever the wording changes.

## Standard terms, freelancer protections and managed projects

- **Standard terms.** Accepting an offer needs `"accept_terms": true`. The contract records the terms version
  (`TERMS_VERSION`, `gigwise-terms-1`) and when they were accepted. The wording is `termsText` in the frontend.
  It covers confidentiality, the client owning each milestone's work once approved, 7-day reviews, the kill fee,
  and payments being settled directly for now.
- **Automatic approval.** Work submitted more than `AUTO_APPROVE_DAYS` (7) days ago with no response is approved,
  and both sides are told. It runs whenever anyone loads `GET /state`.
- **Kill fee.** When a client ends a fixed-price contract, the contract records `kill_fee`: submitted work in full
  plus `KILL_FEE_SHARE` (25%) of the milestone in progress. The freelancer is told the amount. Gigwise doesn't move
  money, so this is a record for both sides.
- **Freelancer privacy.** For signed-in clients, freelancers show as first name and initial with no location, until
  they apply to (or are hired on) one of that client's projects. This applies in `GET /state`, `GET /freelancers` and
  `GET /freelancers/{id}`. Freelancers always see their own profile in full. The demo is unchanged.
- **Managed projects** (`"managed": true` when posting or editing). An NDA is always required, and until a freelancer
  is hired on the project they see "Gigwise (managed project)" in place of the company. That covers the project
  endpoints, `GET /state`, and every invite, proposal, offer and withdrawal message.

**Setup** (once): run `sql/004_trust.sql` in the Supabase SQL Editor. Until then everything works as before, except
that contracts don't record the terms version, kill fees or submission times, and managed projects can't be saved.

The terms wording is a draft. Have a lawyer review it, and change `TERMS_V` in the frontend and `TERMS_VERSION` in
`app/main.py` together whenever it changes.

## Skill catalog

Skills come from one catalog, `gigwise/frontend/taxonomy.js`: 12 categories, 35 specialties and about 240 skills, plus accepted alternative spellings ("ReactJS" is saved as "React"). The frontend and backend both read that file. The API only accepts catalog skills (up to 10 per project, 15 per profile), so clients and freelancers always use the same names, which keeps skill matching accurate. To add a skill, edit that file and deploy.

## Claude-written explanations (optional)

With `ANTHROPIC_API_KEY` set (in `.env` locally, and in Render's Environment for the live site), the app asks Claude (`claude-opus-5-5`) to write the match reasons and proposal drafts:

- Claude only sees the facts behind the score: skills matched and missing, rate vs budget, experience, rating, Job Success, portfolio and bio. **Never names or locations.** It is told to cite only those facts and to be honest about gaps.
- Without a key, or if a call fails or is declined, the app keeps its template text. Nothing depends on AI.
- Results are cached, and calls are capped at 30 a minute per server (`AI_MAX_CALLS_PER_MINUTE`), because without login anyone with the link can trigger them.
- If Claude declines a request, a server-side fallback model is used automatically.

## Notes

- **Live mode details.** The app loads everything it may see with one call (`GET /state`), sends each action to its endpoint, then reloads, so the screen always shows what's saved. It also refreshes every 20 seconds to pick up changes from other browsers. Match scores are calculated in the browser with the same formula as `app/matching.py`; the tests check both give identical results.
- **Who can do what.** Requests without a login act in the demo only. Signed-in users act only as their own profiles (see "Login and the investor demo").
- **Security.** Every table has Row Level Security on with no rules, so the public anon key can't read anything. Only this backend, using the secret key, can.
- **Fairness.** The score never uses name, location or other personal attributes. A test checks this.
- **No payments.** Milestone amounts track the work only.

## Verified work history and learning from outcomes

**Verified on Gigwise.** Each freelancer's record is counted only from contracts on Gigwise (`app/record.py`):
jobs completed, milestones approved, on-time delivery (work submitted by its due date), repeat clients, rating from
Gigwise clients, and back-outs. It comes with every freelancer in `GET /state` and in `GET /freelancers/{id}` as
`record`. Only the totals are sent, never other people's contracts. Freelancers can't edit it. The frontend's offline
demo counts the same way (`trackRecord` in `index.html`).

**A match score that learns.** Every invite, proposal, shortlist, offer, hire and back-out is logged in `match_events`
with the score at the time. `app/learning.py` looks at every project where someone was hired and compares the person
hired with the other candidates:
- the hire rate in each score band, and how often the highest-scored candidate was the one hired
- each signal's **lift** (how much higher it was for the people hired), and from that, **suggested weights**,
  once there are at least 10 hires and 30 candidates

The suggestion is never applied automatically, because the weights must stay identical in the frontend and the
backend, and users see them. Once a month:

```
cd gigwise/backend && .venv/bin/python -m app.learning
```

or open `/app/#/insights` on the live site. To apply a suggestion, change `WEIGHTS` in `app/matching.py` and `W` in
`gigwise/frontend/index.html` together, run the tests, and log it in the changelog. The matches page also tells
clients "So far, X% of hires went to a Strong or Top match" once there are at least 5 hires.

## Verification, disputes, Code Vault, blind reviews and company trust scores (v2.7)

- **The Gigwise team console** (`/app/#/admin`): for the emails in `ADMIN_EMAILS` (set it in `.env` and on Render).
  Everyone else gets 403. It lists companies and freelancers waiting for verification, and open issues to decide.
- **Verified companies:** `POST /clients/me/verify` with a GSTIN. The server checks the format and the mod-36
  checksum; the team then checks it belongs to the company (GST portal) and approves with
  `POST /admin/clients/{id}/verification`. Only the company itself sees its GSTIN.
- **ID-verified freelancers:** `POST /freelancers/{id}/verify` asks for an ID check (the team checks ID on a short video
  call) and approves with `POST /admin/freelancers/{id}/verification`.
- **Disputes and the replacement guarantee:** `POST /contracts/{id}/disputes` (either side; a client can ask for a
  replacement in the first 14 days before any work is approved), `POST /disputes/{id}/statements` (both sides), and
  `POST /admin/disputes/{id}/resolve` (record a decision, approve the submitted work, or cancel the contract so the
  project opens again). Automatic approval pauses while an issue is open.
- **Code Vault:** `POST /contracts/{id}/access` records what the client shared (repo, server, docs) and when;
  `POST /contracts/{id}/access/{access_id}/revoke` records removal. Ending a contract, or a freelancer backing out,
  reminds the client to revoke anything still shared. It's a register and reminder; it doesn't change GitHub
  permissions itself.
- **Blind reviews:** a review stays sealed (hidden from the other side and from everyone else) until both sides have
  reviewed or 14 days pass. The notification no longer includes the stars. Sealed reviews don't count in records.
- **Company trust score:** each client in `GET /state` has `record` (`app/record.py`, `client_record`): hires, on-time
  approvals (not left to automatic approval), contracts ended early, kill fees, rating from freelancers.
- **Standard terms v2** (`gigwise-terms-2`): work stays the freelancer's until approved, shared access is used only for
  the work and removed at the end, and disputes are decided by Gigwise.

**Setup** (once): run `sql/005_trust2.sql` in the Supabase SQL Editor, and add `ADMIN_EMAILS` on Render. Until the SQL
has run, everything else works; verification, disputes and the Code Vault say they need the update.
