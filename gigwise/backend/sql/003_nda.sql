-- Gigwise: confidential projects and NDAs (v2.4). Run once on an existing database, after 002_login.sql.
--
-- How to run: Supabase dashboard -> SQL Editor -> New query -> paste this whole file -> Run.
-- Safe: it only ADDS columns, a table and an index. It deletes nothing and is safe to run twice.
-- Until it has been run, Gigwise works as before; only the "Confidential" option can't be saved.
--
-- What it does
-- - projects.nda_required: freelancers must sign the project's NDA in Gigwise before they can read
--   the private details or apply.
-- - projects.private_brief: the private details (codebase, systems, access, specs). The server only
--   sends them to the project's owner and to freelancers who have signed.
-- - nda_signatures: who signed which project's NDA, under which name and NDA version, and when.

alter table projects add column if not exists nda_required  boolean not null default false;
alter table projects add column if not exists private_brief text    not null default '';

create table if not exists nda_signatures (
  id             text primary key default gw_id('n'),
  project_id     text not null references projects(id) on delete cascade,
  freelancer_id  text not null references freelancers(id) on delete cascade,
  signer_name    text not null,
  nda_version    text not null,
  signed_at      timestamptz not null default now(),
  unique (project_id, freelancer_id)
);
create index if not exists nda_signatures_freelancer_idx on nda_signatures(freelancer_id);

-- Same lock-down as every other table: only the server (secret key) can read or write it.
alter table nda_signatures enable row level security;
