# Changelog

Every change to Gigwise is recorded here, newest first. Each version has a git tag
(`v2.0`, `v2.1`, ...), so you can always see or restore the site as it was at that
version. How to add an entry is in `CLAUDE.md`.

Versions: a **new feature or redesign** bumps the middle number (`v2.0` → `v2.1`).
A **small fix** bumps the last number (`v2.1` → `v2.1.1`).

---

## v2.7 · 2026-12-01 · Verification, disputes, Code Vault, honest reviews, company trust scores

**By:** aiteam27-maker with Claude Code
**Why:** An NDA is expected; trust comes from proof and protection. Companies need to know who they're dealing with and
control what they share. Freelancers need to know the client is real, fair and pays attention.

**Added: for companies**
- **Code Vault:** every repo, server or document the client shares is recorded on the contract with when it was shared and
  when it was revoked. When a contract ends (or the freelancer backs out) the client is reminded to revoke what's still shared.
- **ID-verified freelancers:** freelancers request an ID check; the Gigwise team approves; an "ID verified" badge appears.
- **Replacement guarantee:** in the first 14 days, before any work is approved, the client can ask Gigwise for a replacement.
  If Gigwise agrees, the contract is cancelled and the project opens again.

**Added: for freelancers**
- **Verified companies:** companies submit their GSTIN (format and checksum checked straight away), the Gigwise team confirms
  it, and a "Verified company" badge shows on their projects.
- **Company trust score** on every project: hires on Gigwise, how often the company approves work on time, contracts ended
  early, and its rating from freelancers.
- **Ownership label** on each milestone: the work stays the freelancer's until approved.

**Added: for both**
- **Fair disputes:** "Raise an issue" on any active contract. Both sides add their side, Gigwise decides (record a decision,
  approve the work, or cancel), and automatic approval pauses meanwhile.
- **Honest reviews:** neither side sees the other's review until both are written (or 14 days pass), so nobody retaliates.
- **Contract timeline:** every event on the contract in order, with "Print or save as PDF".
- **The Gigwise team console** at `/app/#/admin` for the emails in `ADMIN_EMAILS`: verifications and open issues.
- Standard terms v2 (`gigwise-terms-2`) and the How Gigwise protects you page cover all of the above.

**Changed**
- `gigwise/frontend/index.html`, `gigwise/backend/app/main.py`, `gigwise/backend/app/record.py` (`client_record`),
  `gigwise/backend/sql/005_trust2.sql` (new), `gigwise/backend/tests/test_trust2.py` (new, 7 tests),
  `gigwise/backend/tests/fake_supabase.py`, `gigwise/backend/README.md`, `gigwise/backend/.env.example`, `render.yaml`.
- Backing out and Gigwise-approved replacements share one function (`cancel_contract`); approving, by hand, by Gigwise or
  automatically, still goes through `approve_and_advance`.
- All tests pass. Checked against the real server with a company, a freelancer and a Gigwise admin signed in, and on the
  offline demo on desktop and phone, day and night.

**Setup needed:** run `gigwise/backend/sql/005_trust2.sql` in the Supabase SQL Editor, and add `ADMIN_EMAILS` (your team's
emails) on Render.
**Not built (needs partners):** real escrow payments (a licensed payment partner), automatic GitHub permissions (a GitHub App),
and skill tests (test content). The Code Vault records and reminds; it doesn't change GitHub permissions itself.

---
## v2.6.1 · 2026-12-01 · "Try an example" shows different kinds of projects

**By:** aiteam27-maker with Claude Code
**Why:** "Try an example" on the posting page always filled in the AI fitness coaching app, so demos
only ever showed one kind of project.

**Changed** (`gigwise/frontend/index.html`)
- The button now cycles through 9 example projects, starting at a random one: the AI fitness app,
  Shopify store and help-center chatbot, plus a café brand kit, a dental clinic website, a sales
  dashboard, SEO blog posts, a banking app redesign and a WhatsApp ordering bot.
- After the first click it reads **Try another example**.
- Each example sets its own hours and project length, so "How big is it?" and the matches fit it.
- The home page's quick-search list is unchanged.

---

## v2.6 · 2026-11-30 · Verified work history and a match score that learns from outcomes

**By:** aiteam27-maker with Claude Code
**Why:** A moat. A freelancer's record on Gigwise can't be faked or taken elsewhere, and every hire makes the
match score smarter. Both grow with use, so a newcomer starts behind.

**Added: verified work history**
- A **Verified on Gigwise** card on every freelancer's profile: jobs completed, milestones approved, on-time
  delivery, repeat clients, rating from Gigwise clients, and back-outs if any. It's counted only from contracts
  on Gigwise, and nobody can edit it.
- A one-line "Verified · 3 jobs on Gigwise · 95% on time · 1 repeat client" on freelancer, match and proposal cards.
- `gigwise/backend/app/record.py` computes it. It comes with each freelancer in `GET /state` and
  `GET /freelancers/{id}` as `record`, as totals only, never other people's contracts.

**Added: a score that learns from outcomes**
- `gigwise/backend/app/learning.py` compares everyone hired with the other candidates on the same project, using
  the match events already logged. It reports the hire rate by score band, how often the top-scored candidate was
  hired, each signal's lift, and suggested weights once there are 10 or more hires.
- `GET /insights/matching` (totals only, per world), a team page at `/app/#/insights`, and a monthly command:
  `.venv/bin/python -m app.learning`.
- Suggested weights are never applied automatically. The score must stay identical in the frontend and backend,
  and users see the weights, so the team applies a suggestion by editing both (README explains how).
- Once there are 5 or more hires, the matches page tells clients "So far, X% of hires on Gigwise went to a Strong
  or Top match".

**Changed**
- `gigwise/frontend/index.html`, `gigwise/backend/app/main.py`, `gigwise/backend/README.md`.
- New: `app/record.py`, `app/learning.py`, `tests/test_moat.py` (6 tests), and 1 more test in `tests/test_login.py`.
  All 49 tests pass. The browser's offline count and the server's count give identical records.

No database change is needed.

---

## v2.5 · 2026-11-30 · Standard terms, freelancer protections and Hire through Gigwise

**By:** aiteam27-maker with Claude Code
**Why:** To set Gigwise apart. Companies need to trust that their code and identity are protected, and
freelancers need guarantees that make Gigwise the platform they choose.

**Added: for companies**
- **Hire through Gigwise**, a new option in "Is it confidential?" when posting. Freelancers see "Gigwise (managed
  project)" instead of the company name, and "Managed by Gigwise" on the project, until they are hired. The server
  enforces this in every endpoint and message. An NDA is always required for these projects.
- **Standard terms on every contract.** They cover confidentiality, the client owning each milestone's work once
  approved, 7-day reviews, the kill fee, and payments settled directly for now. Freelancers tick "I accept the
  Gigwise standard terms" to accept an offer, and the contract records the version and time. Both sides can read
  the terms from the offer and the contract page.

**Added: for freelancers**
- **Automatic approval.** Work submitted with no response for 7 days is approved, and both sides are told. The
  milestone shows "Approves automatically on …".
- **Kill fee.** If a client ends a fixed-price contract early, the freelancer is owed submitted work in full plus
  25% of the milestone in progress. It's recorded on the contract, shown to both sides, and the freelancer is told.
- **Privacy.** Clients see a first name and initial and no location until the freelancer applies to one of their
  projects. The profile explains this to clients.
- **How Gigwise protects you**, a new page (`#/trust`, linked in the footer and from posting) that lists every
  protection for both sides, honestly, including that payments aren't handled yet.

**Changed**
- `POST /offers/{id}/accept` now needs `"accept_terms": true`. The frontend sends it, and so does the demo's
  one-click hire. Existing tests were updated to send it too.
- Approving a milestone, by hand or automatically, now goes through one shared function (`approve_and_advance`).
- Files: `gigwise/frontend/index.html`, `gigwise/backend/app/main.py`, `gigwise/backend/sql/004_trust.sql`
  (new), `gigwise/backend/tests/test_login.py` (5 new tests), `gigwise/backend/tests/test_hiring.py` and
  `tests/measure_actions.py` (accept_terms), `gigwise/backend/README.md`.
- All 42 tests pass. Checked against the real server with signed-in test users, playing a company and a freelancer:
  managed posting, the hidden company, privacy before and after applying, the terms step, the contract terms and
  the kill fee. Also checked on the offline demo on desktop and phone, in day and night mode.

**Setup needed:** run `gigwise/backend/sql/004_trust.sql` (after `003_nda.sql`) in the Supabase SQL Editor. Until
then the site works as before, minus recording terms, kill fees and submission times, and saving managed projects.
**Note:** the terms wording is a draft. Have a lawyer review it.

---

## v2.4 · 2026-11-30 · Confidential projects: NDA before the private details

**By:** aiteam27-maker with Claude Code
**Why:** Many companies in India avoid freelancing because they don't want to hand their code and
systems to outsiders. Clients can now share the sensitive part of a brief only with freelancers who
have signed an NDA, and see exactly who signed.

**Added**
- Posting has an optional third question, **Is it confidential?** Ticking "Ask for an NDA before
  freelancers see the private details" opens a **private details** box (codebase, systems, access,
  specs). The normal description stays public and still drives matching, so match scores are unchanged.
- Freelancers see "Confidential details are hidden" on the project page, and **Sign the NDA to apply**
  instead of Submit a proposal. The NDA opens in a window: they type their full name, tick "I agree",
  and sign. The private details unlock and the proposal form opens straight away.
- Clients see "Confidential · signed by …" on their project, an **NDA signed** tag on each freelancer
  who signed, and a notification for every signature. Job lists show an **NDA** tag.
- Editing a project keeps (or changes) its confidentiality and private details.
- The server enforces it: `private_brief` is removed from `GET /state`, `GET /projects` and
  `GET /projects/{id}` for anyone who isn't the owner or a signer, and `POST /projects/{id}/proposals`
  refuses applications without a signature. New `POST /projects/{id}/nda` records the signature
  (name, NDA version `gigwise-nda-1`, time). The investor demo isn't redacted, because visitors
  explore it as any freelancer.
- `gigwise/backend/sql/003_nda.sql`: adds `projects.nda_required`, `projects.private_brief` and the
  `nda_signatures` table. Until it has been run, the site works as before and saving a confidential
  project explains that the database update is needed.
- Two tests in `gigwise/backend/tests/test_login.py`. Private details never leak before signing, through
  any endpoint, to the freelancer, another user or a visitor. Only the right freelancer can sign. Applying
  needs a signature. The client sees the signature, and projects without an NDA work as before.
  All 37 tests pass.
- The offline demo's "RAG chatbot for help center" is a confidential example.

**Changed**
- `gigwise/frontend/index.html`, `gigwise/backend/app/main.py`, `gigwise/backend/tests/test_login.py`,
  `gigwise/backend/tests/fake_supabase.py` (the new table), `gigwise/backend/README.md` (setup and endpoint).

**Setup needed:** run `gigwise/backend/sql/003_nda.sql` in the Supabase SQL Editor, once.
**Note:** the NDA wording is a draft. Have a lawyer review it before relying on it.

---

## v2.3.2 · 2026-11-30 · "Try the demo" is back on the site

**By:** aiteam27-maker with Claude Code
**Why:** The team wants to open the investor demo straight from the site during presentations.
This undoes the button removal from v2.2.4.

**Changed** (`gigwise/frontend/index.html`)
- **Try the demo** is back under the search bar on the home page ("Just looking? Try the demo")
  and at the bottom of the Log in / Sign up window. The home-page link is hidden while you're
  already in the demo.
- Kept from v2.2.4: the direct link `/app/?demo` still works, and the live site still never falls
  back to offline sample data when the server is slow.
- `gigwise/backend/README.md`: describes both ways into the demo.

---

## v2.3.1 · 2026-11-30 · "How big is it?" when posting a fixed-price project

**By:** aiteam27-maker with Claude Code
**Why:** If a client skipped "Estimated hours", the form guessed them as budget ÷ the typical
freelancer rate. Every fixed-price project then had a budget of about the typical rate per hour,
whatever its size, so the budget-fit part of the match score (20%) only asked "is this freelancer
cheaper than average?" instead of "do they fit this budget?". The guessed hours also showed on
the project page as if the client had estimated them.

**Changed** (`gigwise/frontend/index.html`)
- Step 2 of posting asks **How big is it?** for fixed-price projects: Small (under a week, about
  20 hrs), Medium (2–4 weeks, about 80 hrs) or Large (1–3 months, about 250 hrs). It fills in the
  estimated hours and project length under More options; typing your own hours overrides it.
- A fixed-price project can't be posted without a size or hours, so hours are never guessed.
- The budget hint now shows the real budget per hour for the chosen size, and how many available
  freelancers charge that or less.

The match formula itself is unchanged (frontend and backend still identical). Hourly projects
are unaffected: they already use the hourly rate the client enters.

---

## v2.3 · 2026-11-28 · Edit or delete a project; freelancers can back out

**By:** aiteam27-maker with Claude Code
**Why:** Once a client posted a project there was no way to fix a mistake in it or take it down, and a
freelancer who accepted an offer couldn't change their mind.

**Added**
- **Edit** on each open project in My projects, and **Edit project** on the project's own page. It opens
  the posting form filled in, titled "Edit project", with **Save changes**. The same checks apply as when
  posting. Everyone who applied or was invited is told about the change. Once proposals have arrived,
  the screening questions stay as they are, because those proposals answer them.
- `PUT /projects/{id}`: owner only, and only while nobody has been hired. Posting and editing share
  one set of checks (`project_fields` in `main.py`).
- **Delete** on each open project in My projects, and **Delete project** on the project's own
  page. A confirmation shows how many proposals and chats go with it.
- `DELETE /projects/{id}` in `gigwise/backend/app/main.py`. Only the project's owner can delete it,
  and only while nobody has been hired. A project with a contract keeps its history, because the
  work, milestones and reviews belong to the freelancer too. Deleting removes the project's
  proposals, offers, chats and saved entries. Everyone who applied or was invited gets a notification,
  and applicants get back the Connects they spent.
- Three tests in `gigwise/backend/tests/test_login.py`. Another user, the freelancer and a demo visitor
  can't edit or delete someone's project. The owner can, with notifications and Connects refunds, and
  the questions lock once someone has applied. A project with a hire can't be edited or deleted.
- **Back out of this job** for freelancers on the contract page, after accepting an offer and before
  delivering anything (no milestone submitted or approved). The contract is cancelled rather than
  ended, so nobody is asked for a review. The project opens again so the client can hire someone else,
  and the client is told. Once work has been delivered, **End contract** works as before.
- `POST /contracts/{id}/back-out`: only the contract's freelancer, and only before anything is delivered.
  It also sets the offer and proposal to withdrawn and takes the hire off the client's count. Two more tests
  (`test_freelancer_can_back_out_before_delivering`, `test_no_backing_out_after_delivering_work`).
  All 35 tests pass.

**Changed**
- `gigwise/frontend/index.html`: the buttons, the edit form, and the delete and back-out confirmations, plus the same rules for the offline demo.
- `gigwise/backend/README.md`: the new endpoints, the private demo link and how to restore the demo,
  and removed outdated notes ("Try the demo" button, "No login yet").

**Note:** anyone with the demo link can now edit or delete the demo's sample projects, and reset is
off on the live site. Restore the demo with `.venv/bin/python -m seed.seed` from `gigwise/backend`.

v2.2.3, v2.2.4 and v2.3 were released together (PR #24), so all three tags point to the same commit.

No database change is needed.

---

## v2.2.4 · 2026-11-28 · Launch prep: the demo becomes a private link

**By:** aiteam27-maker with Claude Code
**Why:** Gigwise is going live. The public should only see the real site, and the investor demo
should still be available to the team.

**Changed** (`gigwise/frontend/index.html`)
- Removed the public "Try the demo" buttons from the home page and the login window.
- The demo now opens only from a private link: **`https://gigwise-sg.onrender.com/app/?demo`**.
  "Exit demo" in the demo bar leaves it. The sample data stays in the database.
- The live site no longer falls back to the offline sample data (Pulse Fit and sample freelancers)
  when the server is slow to answer. Before, it switched after 2.5 seconds, so a visitor on a slow
  connection or during a server wake-up could end up in fake data saved only in their browser.
  It now waits up to 75 seconds, shows "Starting Gigwise… this can take up to a minute", and if
  the server still can't be reached it shows "Gigwise can't be reached right now" with **Try again**.
  The offline demo still works when the page is opened outside the server (a local copy or a preview).

---

## v2.2.3 · 2026-11-28 · No demo leftovers for signed-in users

**By:** aiteam27-maker with Claude Code
**Why:** Signed-in users still saw parts of the investor demo, such as "Signed in as Pulse Fit".

**Changed** (`gigwise/frontend/index.html`)
- My projects now says "Signed in as" with your own client name. Pulse Fit only appears in the demo.
- Freelancer profiles no longer add made-up reviews ("Startup founder", "Product lead") for
  signed-in users. Only real reviews show. The demo keeps its sample reviews.
- A client's rating and hire count now come only from real reviews and contracts. They no longer
  mix in invented ratings.
- Payment notes no longer say "this demo". They now say "Gigwise doesn't handle payments yet".
- Phone header: the alerts, Client/Freelancer switch and Log out now fit on screen.

The demo itself is unchanged and still available through **Try the demo**.

---

## v2.2.2 · 2026-11-27 · Simpler footer

**By:** aiteam27-maker with Claude Code
**Why:** The footer showed technical details visitors don't need.

**Changed** (`gigwise/frontend/index.html`)
- Removed "● Live data · saved in Supabase", the "Use offline demo" / "Switch to live data" switch
  and "How scoring works" from the footer. It now shows "© 2026 Gigwise" (or "Signed in as …
  · Log out"), Privacy and Terms.
- Anyone who had chosen the offline demo before is moved back to live data automatically. The
  offline demo still appears on its own if the server can't be reached.

---

## v2.2.1 · 2026-11-27 · Privacy Policy and Terms pages

**By:** aiteam27-maker with Claude Code
**Why:** Google requires a public privacy policy before "Continue with Google" can open to
everyone, and users should know what happens to their data.

**Added**
- `gigwise/frontend/privacy.html` and `terms.html` (plain-English, with a shared `legal.css`),
  at `/app/privacy.html` and `/app/terms.html`. Contact: the Google support email.
- Links to both in the footer on every page, and an "agree to the Terms and Privacy Policy" line
  under the sign-up button.

**Note:** a sensible starting point, not legal advice. Review the wording before a public launch.

---

## v2.2 · 2026-11-27 · Real accounts: email, Google, and a separate investor demo

**By:** aiteam27-maker with Claude Code
**Why:** People need their own accounts, while the team keeps a full demo to show investors.

**Added**
- Sign up and log in with email and password (confirmed by an emailed link) or Google, using
  Supabase Auth. Passwords go straight to Supabase; Gigwise never sees them. Forgot-password included.
- Two separate worlds in the database: **demo** (the sample marketplace, open to anyone through
  **Try the demo**) and **real** (signed-up users). They never see each other.
- Signed-in users act only as their own client and freelancer profiles, and see only their own
  proposals, offers, contracts, messages and notifications. The server checks this on every request.
- First login asks "I'm hiring" or "I'm a freelancer" and sets up that profile.
- A quiet "Demo" bar while exploring the demo, with "Create an account" and "Exit demo".
- `gigwise/backend/sql/002_login.sql` (adds the demo/real split and links profiles to logins),
  `gigwise/backend/app/auth.py`, `GET /state`, `GET /auth/config`, `POST /clients`, `PUT /clients/me`,
  and 7 tests that try to read or change other people's data (`tests/test_login.py`).

**Changed**
- Simulated replies, proposals and the one-click Hire auto-accept now run only in the demo.
- Resetting the demo deletes only demo data, never real accounts.
- `render.yaml` and `.env.example`: new `SUPABASE_ANON_KEY` setting (the public key). Without it,
  the app offers only the demo, as before.

**Setup needed:** run `002_login.sql`, set the Supabase login settings, and add `SUPABASE_ANON_KEY`
on Render. See `gigwise/backend/README.md` → "Login and the investor demo".

---

## v2.1.1 · 2026-11-27 · Home page background video

**By:** a teammate (videos), pushed by aiteam27-maker with Claude Code
**Why:** v2.1 shipped without its video files, so the home page showed a plain dark
background instead of the video.

**Added**
- `gigwise/frontend/hero.mp4` (3.8 MB, wide screens) and
  `gigwise/frontend/hero-portrait.mp4` (0.7 MB, phones), taken from the teammate's
  published Claude artifact. No code changes.

---

## v2.1 · 2026-11-27 · New home page, simpler posting, one-click hire

**By:** a teammate, pushed by aiteam27-maker with Claude Code
**Why:** Make the first impression stronger and the client's path from idea to hire
shorter for demos.

**Changed** (`gigwise/frontend/index.html`)
- Home page: a full-screen opening ("Hire people who get it right") with a search bar
  that types example projects, shows suggestions on focus and filters projects,
  categories and skills as you type. Then a scrolling category strip, a three-step
  "how it works" and a closing call to post. The score breakdown, fairness note,
  featured freelancers and Hire/Work switch were removed from the home page.
- Posting a project: two questions (what you need, your budget) with the detected
  skills and budget hints. Skills, timeline and screening questions moved under
  "More options".
- Proposals: clearer cards tagged Best match / Lowest price / Fastest, and an
  "Our pick" banner.
- One-click Hire: sends an offer with suggested milestones. **Demo behaviour:** the
  freelancer accepts automatically about 4 seconds later, which creates a contract in
  the shared live data. The normal "Send offer" flow still waits for the freelancer.
- Pages fade in, sections reveal on scroll, and menu links are slightly bigger.

**Known gaps**
- The background video files (`hero.mp4`, `hero-portrait.mp4`) aren't in the
  repository yet, so the home page shows a plain dark background instead.
- Unused code remains for an activity wall and a YouTube background; neither is shown.

---

## v2.0 · 2026-11-27 · Editorial design, and a changelog

**By:** the team (design by a teammate, pushed by aiteam27-maker with Claude Code)
**Why:** The team preferred a more distinctive, magazine-like look over the plain
Upwork-style design. With two people now pushing from different computers, the team
also needed a shared record of changes and shared rules for every Claude chat.

**Changed**
- `gigwise/frontend/index.html`: the editorial design (PR #17). Warm paper colours
  with one brick-red accent in day and night mode, Newsreader and Instrument Sans
  fonts, square corners and thin rules instead of boxed cards, a typeset "Gigwise"
  wordmark instead of the logo icon, a magazine-style landing page, and freelancers
  listed as rows. Design only: matching, explanations, data and backend unchanged.

**Added**
- `CHANGELOG.md` (this file) and `CLAUDE.md` (project guide and rules that every
  Claude Code chat in this repository reads automatically).

---

## Before v2.0 · 2026-11-25 · Building Gigwise

Built before this changelog existed. Each item is a merged pull request on GitHub.

- **#1** Gigwise frontend (then called MatchWork): match scores with reasons, and
  Upwork-style features for clients and freelancers.
- **#2** Renamed MatchWork to Gigwise. The older single-file app became `demo-gigwise.html`.
- **#3, #4** Backend: FastAPI + Supabase, with server-side scoring, proposals, offers,
  contracts, milestones, reviews, saved items, messages and profiles.
- **#5** Frontend connected to the backend (live mode, with an offline fallback).
- **#6** Night/day mode.
- **#7, #8, #11, #12** Live website on Render, moved to the Singapore region.
- **#9, #10** Faster loading and actions (reused connections, parallel database calls).
- **#13** Skill catalog with a category picker (`taxonomy.js`), and optional
  Claude-written explanations (off until an Anthropic key with credits is added).
- **#14** Match explanations rewritten to read naturally.
- **#15** Minimal, flat redesign in the spirit of Upwork and Fiverr (replaced in v2.0).

Tags `v1.0`–`v1.2` belong to the earlier demo app and don't describe this version.
