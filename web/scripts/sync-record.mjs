// Copies the engine's record.json into this site. Usage: npm run sync [-- path/to/record.json]
import { copyFileSync, existsSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const source = resolve(process.argv[2] ?? resolve(here, "../../runs/record/record.json"));
const target = resolve(here, "../data/record.json");

if (!existsSync(source)) {
  console.error(`No record at ${source}. Run \`maloti report\` (or \`maloti demo\`) in the engine first, or pass a path.`);
  process.exit(1);
}
const rec = JSON.parse(readFileSync(source, "utf8"));
if (rec.schema !== "maloti.record/1") {
  console.error(`Unsupported schema ${rec.schema}; this site reads maloti.record/1.`);
  process.exit(1);
}
copyFileSync(source, target);
console.log(`Copied ${rec.synthetic ? "SYNTHETIC " : ""}record (protocol ${rec.protocol.version}, generated ${rec.generated_utc}) to data/record.json`);
