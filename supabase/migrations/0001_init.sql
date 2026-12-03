-- ChainSentinel schema. Run in the Supabase SQL editor (or `supabase db push`).
--
-- Security model: only the ChainSentinel backend talks to the database, using the service-role key
-- (which bypasses RLS) and always filtering by the authenticated wallet. RLS is ENABLED with NO policies
-- on every table, so the public anon/authenticated keys can read and write nothing.
-- Never expose the service-role key to the browser.

create table if not exists public.watchlist (
    wallet_address        text        not null,
    token_address         text        not null,
    symbol                text,
    name                  text,
    image_url             text,
    added_at              timestamptz not null default now(),
    last_risk_score       integer,
    last_risk_level       text,
    last_signal_statuses  jsonb       not null default '{}'::jsonb,
    last_checked_at       timestamptz,
    primary key (wallet_address, token_address)
);

create table if not exists public.alerts (
    id              uuid        primary key,
    wallet_address  text        not null,
    token_address   text        not null,
    symbol          text,
    kind            text        not null check (kind in ('risk_level_changed', 'signal_changed')),
    message         text        not null,
    created_at      timestamptz not null default now(),
    read            boolean     not null default false
);
create index if not exists alerts_wallet_idx on public.alerts (wallet_address, created_at desc);

create table if not exists public.reports (
    id              uuid        primary key,
    wallet_address  text        not null,
    token_address   text        not null,
    symbol          text,
    name            text,
    risk_score      integer,
    risk_level      text,
    agent_status    text        not null,
    created_at      timestamptz not null default now(),
    analysis        jsonb       not null,
    report          jsonb       not null
);
create index if not exists reports_wallet_idx on public.reports (wallet_address, created_at desc);

alter table public.watchlist enable row level security;
alter table public.alerts    enable row level security;
alter table public.reports   enable row level security;
-- Intentionally no policies: deny everything except the service role.
