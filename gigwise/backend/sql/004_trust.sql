-- Gigwise: standard terms, freelancer protections and managed projects (v2.5).
-- Run once on an existing database, after 003_nda.sql.
--
-- How to run: Supabase dashboard -> SQL Editor -> New query -> paste this whole file -> Run.
-- Safe: it only ADDS columns. It deletes nothing and is safe to run twice.
-- Until it has been run, Gigwise works as before: contracts just don't record the terms version,
-- kill fees or submission times, and the "Managed by Gigwise" option can't be saved.
--
-- What it does
-- - projects.managed: the client hires through Gigwise. Freelancers see "Gigwise", not the company,
--   until they are hired, and an NDA is always required.
-- - contracts.terms_version / terms_accepted_at: which version of the Gigwise standard terms the
--   freelancer accepted with the offer, and when.
-- - contracts.kill_fee: what the freelancer is owed under those terms if the client ends early.
-- - milestones.submitted_at: when work was submitted, so it can be approved automatically after 7 days.

alter table projects   add column if not exists managed           boolean not null default false;
alter table contracts  add column if not exists terms_version     text;
alter table contracts  add column if not exists terms_accepted_at timestamptz;
alter table contracts  add column if not exists kill_fee          numeric;
alter table milestones add column if not exists submitted_at      timestamptz;
