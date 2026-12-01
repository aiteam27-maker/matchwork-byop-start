-- Gigwise: verification, disputes, code access register, company trust score (v2.7).
-- Run once on an existing database, after 004_trust.sql.
--
-- How to run: Supabase dashboard -> SQL Editor -> New query -> paste this whole file -> Run.
-- Safe: it only ADDS columns and tables. It deletes nothing and is safe to run twice.
-- Until it has been run, Gigwise works as before; only verification, disputes and the access
-- register can't be saved yet, and say so.
--
-- What it does
-- - Verification: companies submit their GSTIN, freelancers ask for an ID check. A Gigwise admin
--   (ADMIN_EMAILS on the server) approves or rejects; approved profiles show a Verified badge.
-- - disputes: an issue raised on a contract (a disagreement about work, or a request for a replacement
--   freelancer). Both sides add statements; a Gigwise admin decides. Automatic approval pauses meanwhile.
-- - contract_access: Code Vault. What the client shared with the freelancer (repo, staging, docs), when it
--   was granted and when it was revoked. Gigwise reminds the client to revoke access when a contract ends.
-- - milestones.auto_approved: work approved automatically because the client didn't respond in 7 days
--   (part of the company's public trust score).

alter table clients     add column if not exists gstin          text;
alter table clients     add column if not exists verify_status  text not null default 'none';
alter table clients     add column if not exists verified_at    timestamptz;
alter table freelancers add column if not exists verify_status  text not null default 'none';
alter table freelancers add column if not exists verified_at    timestamptz;
alter table milestones  add column if not exists auto_approved  boolean not null default false;

do $$ begin
  alter table clients add constraint clients_verify_status_check check (verify_status in ('none', 'pending', 'verified', 'rejected'));
exception when duplicate_object then null;
end $$;
do $$ begin
  alter table freelancers add constraint freelancers_verify_status_check check (verify_status in ('none', 'pending', 'verified', 'rejected'));
exception when duplicate_object then null;
end $$;

create table if not exists disputes (
  id           text primary key default gw_id('d'),
  contract_id  text not null references contracts(id) on delete cascade,
  kind         text not null default 'dispute' check (kind in ('dispute', 'replacement')),
  milestone    int,                                   -- position, when it's about one milestone
  raised_by    text not null check (raised_by in ('client', 'freelancer')),
  reason       text not null,
  statements   jsonb not null default '[]',           -- [{by: client|freelancer|gigwise, text, at}]
  status       text not null default 'open' check (status in ('open', 'resolved')),
  resolution   text,
  created_at   timestamptz not null default now(),
  resolved_at  timestamptz
);
create index if not exists disputes_contract_idx on disputes(contract_id);

create table if not exists contract_access (
  id           text primary key default gw_id('a'),
  contract_id  text not null references contracts(id) on delete cascade,
  label        text not null,
  url          text,
  granted_at   timestamptz not null default now(),
  revoked_at   timestamptz
);
create index if not exists contract_access_contract_idx on contract_access(contract_id);

-- Same lock-down as every other table: only the server (secret key) can read or write them.
alter table disputes        enable row level security;
alter table contract_access enable row level security;
