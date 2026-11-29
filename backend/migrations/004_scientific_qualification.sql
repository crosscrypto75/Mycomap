begin;
create table public.community_qualifications (
 user_id uuid references public.community_profiles(id) on delete cascade,
 specialty text not null check(length(specialty) between 2 and 100),
 verified_by uuid not null references public.community_profiles(id),
 evidence text not null check(length(evidence)>=20),
 verified_at timestamptz not null default now(),
 revoked_at timestamptz,
 primary key(user_id,specialty), check(user_id<>verified_by)
);
create table public.community_competence_evidence (
 id bigint generated always as identity primary key,
 user_id uuid not null references public.community_profiles(id) on delete cascade,
 reviewer_id uuid not null references public.community_profiles(id),
 thread_id bigint references public.community_threads(id),
 specialty text not null,
 criterion text not null check(criterion in ('confirmed_identification','diagnostic_reasoning','confusion_awareness','habitat','uncertainty','correction')),
 assessment text not null check(assessment in ('positive','negative','insufficient')),
 rationale text not null check(length(rationale)>=10),
 created_at timestamptz default now(),check(user_id<>reviewer_id)
);
create table public.community_scientific_submissions (
 id bigint generated always as identity primary key,
 author_id uuid not null references public.community_profiles(id),
 specialty text not null,
 proposed_taxon text not null check(length(proposed_taxon) between 2 and 250),
 diagnostics jsonb not null check(jsonb_typeof(diagnostics)='object'),
 consent_version text not null check(length(consent_version)>0),
 consent_at timestamptz not null default now(),
 created_at timestamptz not null default now(),
 withdrawn_at timestamptz
);
create table public.community_scientific_reviews (
 submission_id bigint references public.community_scientific_submissions(id),
 reviewer_id uuid references public.community_profiles(id),
 decision text not null check(decision in ('accepted','rejected','insufficient')),
 confirmed_taxon text,
 rationale text not null check(length(rationale)>=20),
 created_at timestamptz default now(),
 primary key(submission_id,reviewer_id)
);
alter table public.community_qualifications enable row level security;
alter table public.community_competence_evidence enable row level security;
alter table public.community_scientific_submissions enable row level security;
alter table public.community_scientific_reviews enable row level security;
revoke all on public.community_qualifications,public.community_competence_evidence,public.community_scientific_submissions,public.community_scientific_reviews from public,anon,authenticated;
grant all on public.community_qualifications,public.community_competence_evidence,public.community_scientific_submissions,public.community_scientific_reviews to service_role;
grant select on public.community_scientific_submissions to authenticated;
create policy scientific_own_submission on public.community_scientific_submissions for select to authenticated using(author_id=auth.uid());
create function public.community_public_qualifications(p_user uuid) returns table(specialty text) language sql stable security definer set search_path='' as $$
 select q.specialty from public.community_qualifications q where q.user_id=p_user and q.revoked_at is null and auth.uid() is not null;
$$;
create function public.community_can_contribute(p_specialty text) returns boolean language sql stable security definer set search_path='' as $$
 select auth.uid() is not null and (public.community_has_role('expert') or exists(select 1 from public.community_qualifications q where q.user_id=auth.uid() and q.specialty=p_specialty and q.revoked_at is null));
$$;
revoke all on function public.community_public_qualifications(uuid),public.community_can_contribute(text) from public,anon;
grant execute on function public.community_public_qualifications(uuid),public.community_can_contribute(text) to authenticated;
-- All writes are server-only until reviewed APIs, upload sanitation and consent are implemented.
-- The service must verify reviewer expertise, reject self-review, and record independent evidence.
-- No training export is authorized by submission or review alone.
-- No automatic promotion from activity, likes, commercial status or AI predictions.
commit;
