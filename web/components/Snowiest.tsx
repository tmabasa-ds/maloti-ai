import { Block } from "@/components/Ui";
import ranking from "@/data/ranking.json";
import { country } from "@/lib/border";
import { count } from "@/lib/format";
import { SITES } from "@/lib/practice";

/** Fixed points to describe a site by. */
const PLACES = [["Afriski", -28.823, 28.728], ["the Amphitheatre", -28.752, 28.894], ["Thabana Ntlenyana", -29.467, 29.267], ["Sani Pass", -29.58, 29.29], ["Mafadi", -29.2, 29.36], ["Ben Macdhui", -30.63, 27.93]] as const;
const POINTS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];

/** How far and which way, e.g. "12 km south of Thabana Ntlenyana", from the nearest of the fixed points. */
function where(lat: number, lon: number) {
  const [name, dx, dy] = PLACES.map(([n, a, o]) => [n, (lon - o) * 111.32 * Math.cos((lat * Math.PI) / 180), (lat - a) * 111.32] as const)
    .sort((a, b) => Math.hypot(a[1], a[2]) - Math.hypot(b[1], b[2]))[0]!;
  const km = Math.hypot(dx, dy), turn = (Math.atan2(dx, dy) * 180) / Math.PI;
  const far = `${km < 10 ? km.toFixed(1) : Math.round(km)}\u00a0km`;
  return { far, text: `${far} ${POINTS[Math.round((turn + 360) / 45) % 8]} of ${name}` };
}

function Rows({ rows }: { rows: typeof ranking.top }) {
  const max = ranking.top[0]!.share;
  return (
    <ol className="rank">
      {rows.map((r) => {
        const s = SITES.find((x) => x.site_id === r.site_id)!;
        const ours = r.site_id === ranking.afriski.site_id;
        return (
          <li key={r.site_id} value={r.rank} className={ours ? "ours" : undefined}>
            <span className="rank-n">{r.rank}</span>
            <span className="rank-where">
              {ours ? <strong>Afriski</strong> : where(s.latitude, s.longitude).text}
              <small>{ours ? `nearest site, ${where(s.latitude, s.longitude).far} from the resort` : country(s.latitude, s.longitude)} &middot; {count(Math.round(s.elevation_m))}&nbsp;m</small>
            </span>
            <span className="rank-v">{(100 * r.share).toFixed(0)}%</span>
            <span className="rank-track"><span style={{ width: `${(100 * r.share) / max}%` }} /></span>
          </li>
        );
      })}
    </ol>
  );
}

/** Sites page: where snow is on the ground most often, and where Afriski stands. */
export function Snowiest() {
  const first = Math.max(6, ranking.afriski.rank + 1);
  return (
    <Block title="Where snow lies most often" note={<>Afriski is {ranking.afriski.rank}th of {ranking.sites} sites. The figure is the share of clear May to September mornings with snow on the ground, 2000 to 2024 without 2020. Sites close in rank are nearly level, and other satellite snow records move Afriski to between 11th and 22nd.</>}>
      <Rows rows={ranking.top.slice(0, first)} />
      <details>
        <summary>Sites {first + 1} to {ranking.top.length}</summary>
        <Rows rows={ranking.top.slice(first)} />
      </details>
    </Block>
  );
}
