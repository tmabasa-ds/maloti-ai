-- Applied to Supabase project "Maloti AI" (smfqnxnnazhhkeoayixq) on 2026-12-10.
create table public.datasets (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  synthetic boolean not null,
  source text,
  notes text,
  created_at timestamptz not null default now()
);
create table public.sites (
  dataset_id uuid not null references public.datasets(id) on delete cascade,
  site_id text not null,
  latitude double precision not null check (latitude between -90 and 90),
  longitude double precision not null check (longitude between -180 and 180),
  elevation_m double precision not null,
  slope_deg double precision not null,
  aspect_sin double precision not null check (aspect_sin between -1 and 1),
  aspect_cos double precision not null check (aspect_cos between -1 and 1),
  primary key (dataset_id, site_id)
);
create table public.snow_observations (
  dataset_id uuid not null,
  site_id text not null,
  date date not null,
  valid_fraction double precision check (valid_fraction between 0 and 1),
  snow_pixel_share double precision check (snow_pixel_share between 0 and 1),
  source text not null default 'MODIS/061/MOD10A1',
  primary key (dataset_id, site_id, date),
  foreign key (dataset_id, site_id) references public.sites(dataset_id, site_id) on delete cascade
);
create table public.weather_forecasts (
  dataset_id uuid not null,
  site_id text not null,
  date date not null,
  model text not null,
  run_utc timestamptz not null,
  snowfall_cm double precision, depth_end_m double precision, depth_start_m double precision,
  temp_min_c double precision, temp_mean_c double precision, positive_degree_hours double precision,
  precip_mm double precision, humidity_mean double precision, wind_mean double precision,
  primary key (dataset_id, site_id, date, model),
  foreign key (dataset_id, site_id) references public.sites(dataset_id, site_id) on delete cascade
);
create table public.records (
  id uuid primary key default gen_random_uuid(),
  dataset_id uuid references public.datasets(id) on delete set null,
  schema text not null check (schema = 'maloti.record/1'),
  maloti_version text not null,
  protocol_version text not null,
  protocol_sha256 text not null,
  synthetic boolean not null,
  generated_utc timestamptz not null,
  record jsonb not null,
  published boolean not null default false,
  created_at timestamptz not null default now(),
  unique (protocol_sha256, generated_utc),
  constraint record_matches_columns check (record->>'schema' = schema and (record->>'synthetic')::boolean = synthetic)
);
create index records_published_idx on public.records (generated_utc desc) where published;
create index snow_observations_date_idx on public.snow_observations (date);
create index weather_forecasts_date_idx on public.weather_forecasts (date);
alter table public.datasets enable row level security;
alter table public.sites enable row level security;
alter table public.snow_observations enable row level security;
alter table public.weather_forecasts enable row level security;
alter table public.records enable row level security;
revoke insert, update, delete, truncate on public.datasets, public.sites, public.snow_observations, public.weather_forecasts, public.records from anon, authenticated;
revoke all on public.weather_forecasts, public.snow_observations from anon, authenticated;
create policy "public reads datasets" on public.datasets for select to anon, authenticated using (true);
create policy "public reads sites" on public.sites for select to anon, authenticated using (true);
create policy "public reads published records" on public.records for select to anon, authenticated using (published);
