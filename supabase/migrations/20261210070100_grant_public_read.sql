grant usage on schema public to anon, authenticated;
grant select on public.records, public.sites, public.datasets to anon, authenticated;
grant select, insert, update, delete on public.datasets, public.sites, public.snow_observations, public.weather_forecasts, public.records to service_role;
