// Pulls the newest published record from Supabase into data/record.json before a build.
// Runs automatically as `prebuild`. With no Supabase settings it keeps the local data/record.json.
// Settings (Vercel project env vars or a local .env): NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY.
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const target = resolve(here, "../data/record.json");
const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

if (!url || !key) {
  console.log("Supabase settings not found; building from the local data/record.json.");
  process.exit(0);
}

const endpoint = `${url.replace(/\/$/, "")}/rest/v1/records?published=eq.true&order=generated_utc.desc&limit=1&select=record`;
const res = await fetch(endpoint, { headers: { apikey: key, Authorization: `Bearer ${key}` } });
if (!res.ok) {
  console.error(`Supabase answered ${res.status}: ${await res.text()}`);
  process.exit(1);
}
const rows = await res.json();
if (!rows.length) {
  console.error("Supabase has no published record. Publish one (records.published = true) or unset the Supabase settings.");
  process.exit(1);
}
const rec = rows[0].record;
if (rec?.schema !== "maloti.record/1") {
  console.error(`Unsupported schema ${rec?.schema}; this site reads maloti.record/1.`);
  process.exit(1);
}
writeFileSync(target, JSON.stringify(rec, null, 2) + "\n");
console.log(`Fetched ${rec.synthetic ? "SYNTHETIC " : ""}record (protocol ${rec.protocol.version}, generated ${rec.generated_utc}) from Supabase.`);
