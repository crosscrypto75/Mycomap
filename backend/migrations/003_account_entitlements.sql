begin;
-- Commercial access is independent of scientific and moderation roles.
create table public.community_premium_subscriptions (
 user_id uuid primary key references public.community_profiles(id) on delete cascade,
 valid_until timestamptz not null,
 revoked_at timestamptz
);
create table public.community_owners (
 slot smallint primary key check(slot in (1,2)),
 user_id uuid not null unique references public.community_profiles(id) on delete restrict
);
create table public.community_access_config (
 singleton boolean primary key default true check(singleton),
 free_daily integer not null default 3 check(free_daily>=0),
 rewarded_daily integer not null default 3 check(rewarded_daily>=0),
 advertising_live boolean not null default false
);
insert into public.community_access_config(singleton) values(true);
create table public.community_daily_identifications (
 user_id uuid references public.community_profiles(id) on delete cascade,
 usage_day date not null,
 used integer not null default 0 check(used>=0),
 rewarded integer not null default 0 check(rewarded>=0),
 primary key(user_id,usage_day)
);
alter table public.community_premium_subscriptions enable row level security;
alter table public.community_owners enable row level security;
alter table public.community_access_config enable row level security;
alter table public.community_daily_identifications enable row level security;
revoke all on public.community_premium_subscriptions,public.community_owners,public.community_access_config,public.community_daily_identifications from public,anon,authenticated;
grant select,insert,update,delete on public.community_premium_subscriptions,public.community_owners,public.community_access_config,public.community_daily_identifications to service_role;
create function public.community_my_access() returns jsonb
language sql stable security definer set search_path='' as $$
 with flags as (
 select exists(select 1 from public.community_owners where user_id=auth.uid()) as owner,
 public.community_has_role('expert') as expert,
 public.community_has_role('founder') as founder,
 exists(select 1 from public.community_premium_subscriptions where user_id=auth.uid() and revoked_at is null and valid_until>now()) as subscriber
 ), access as (
 select *, (owner or expert or founder or subscriber) as premium from flags
 )
 select jsonb_build_object('status',case when owner then 'owner' when expert then 'mycologist' when founder then 'founder' when subscriber then 'premium' else 'freemium' end,
 'founder',founder,'mycologist',expert,'subscriber',subscriber,'owner',owner,
 'owner_admin_access',owner and coalesce(auth.jwt()->>'aal','')='aal2',
 'premium_access',premium,'unlimited_identifications',premium,
 'ads_enabled',not premium and c.advertising_live,
 'free_daily',case when premium then null else c.free_daily end,
 'rewarded_daily',case when premium then 0 else c.rewarded_daily end,
 'rewarded_available',not premium and c.advertising_live,
 'used_today',coalesce(d.used,0),'earned_today',coalesce(d.rewarded,0),
 'paid_events_allowed',expert)
 from access cross join public.community_access_config c
 left join public.community_daily_identifications d on d.user_id=auth.uid() and d.usage_day=(now() at time zone 'Europe/Paris')::date
 where auth.uid() is not null;
$$;
revoke all on function public.community_my_access() from public,anon;
grant execute on function public.community_my_access() to authenticated;
-- Atomic quota reservation for authenticated online identification requests.
-- Local inference still requires client integration; this is not DRM.
create function public.community_reserve_identification() returns boolean
language plpgsql security definer set search_path='' as $$
declare uid uuid:=auth.uid(); day_key date:=(now() at time zone 'Europe/Paris')::date;
 a jsonb; free_limit integer; reward_limit integer;
begin
 if uid is null then return false; end if;
 a:=public.community_my_access();
 if (a->>'unlimited_identifications')::boolean then return true; end if;
 free_limit:=(a->>'free_daily')::integer;
 reward_limit:=case when (a->>'rewarded_available')::boolean then (a->>'rewarded_daily')::integer else 0 end;
 insert into public.community_daily_identifications(user_id,usage_day) values(uid,day_key) on conflict do nothing;
 update public.community_daily_identifications set used=used+1
 where user_id=uid and usage_day=day_key and used<free_limit+least(rewarded,reward_limit);
 return found;
end; $$;
revoke all on function public.community_reserve_identification() from public,anon;
grant execute on function public.community_reserve_identification() to authenticated;
-- No reward credit endpoint or advertising SDK until verified provider integration.
-- Owners are provisioned manually by trusted operators; no self-registration.
commit;
