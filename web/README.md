# Maloti Earth website

The public face of the research: a static Next.js (App Router, TypeScript) site that presents the research record. It reads `data/record.json`, which the Python engine writes, and never recomputes anything. The engine stays the single source of truth for the protocol, the sealed test seasons and the verdict.

The Live page reads the newest daily outlook from the branch `live`. This is research and gives no travel or safety guidance.

## Run it
```powershell
cd web
npm install
npm run dev        # http://localhost:3000
npm run build      # static site in out/
```
Node 20 or newer.

## Update the data
```powershell
# in the project root: produce a record (real run, or `maloti demo` for synthetic)
maloti report
# then copy it into the site
cd web
npm run sync
```
`npm run sync` refuses a record whose schema it does not know, and so does the build. A synthetic record shows a warning banner on every page, and the site tells search engines not to index it.

## Data from Supabase
`npm run build` first runs `scripts/fetch-record.mjs`, which pulls the newest record with `published = true` from the Supabase `records` table into `data/record.json`. Set `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` (see `.env.example`); without them the build uses the local file. A record only reaches the site after a rebuild (redeploy on Vercel).

Tables (schema `public`, row level security on): `datasets`, `sites`, `snow_observations`, `weather_forecasts`, `records`. The public key can read `records` (published only), `sites` and `datasets`; observations and forecasts are private. The engine writes with the secret key, which must never go into this site.

## Share it for testing
The build is plain static files, so any static host works.

- **Vercel:** import the repository, set the root directory to `web`. No other settings.
- **Cloudflare Pages:** root directory `web`, build command `npm run build`, output directory `out`.
- **Netlify:** base directory `web`, build command `npm run build`, publish directory `out`.

While it only holds synthetic data, put the link behind the host's preview protection (Vercel password or team protection, Cloudflare Access) and share it with testers only. Make it public once there is a real record you stand behind.

Ask testers to open it on a phone, install it (browser menu, "Add to Home Screen"), switch to airplane mode and reopen it. The offline copy is the last record they loaded.

## Android
1. **Now:** the site is a PWA (manifest, icons, offline service worker). On Android Chrome it installs like an app.
2. **Play Store later:** wrap the same site as a Trusted Web Activity with Bubblewrap, or with Capacitor. No separate codebase.
3. **Native only if needed:** push alerts or offline maps. Not before there is a supported result worth alerting on.

## How it is organised
- `lib/types.ts` types for `maloti.record/1`; `lib/record.ts` loads and checks the record, and writes the headline.
- `components/Charts.tsx` the four SVG charts (no chart library, no client JavaScript).
- `app/` the four pages: Overview, Evidence, Sites, Record.
- `public/sw.js` network-first offline cache, so a new record always wins when online.

The Python test `tests/test_record_contract.py` fails if the engine changes the record's shape, so the site is updated on purpose.
