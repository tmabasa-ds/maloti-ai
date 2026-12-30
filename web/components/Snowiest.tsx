import { Block } from "@/components/Ui";
import ranking from "@/data/ranking.json";
import { LESOTHO, country } from "@/lib/border";
import { count } from "@/lib/format";
import { SITES } from "@/lib/practice";

/** Fixed points to describe a site by, each checked against a published map position. */
const PLACES = [["Afriski", -28.823, 28.728], ["Thabana Ntlenyana", -29.467, 29.267], ["Sani Pass", -29.58, 29.29], ["Mafadi", -29.2, 29.36], ["Ben Macdhui", -30.63, 27.93]] as const;
const POINTS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];
const WORDS: Record<number, string> = { 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten" };

/** East and north of the second point from the first, in km. */
const offset = (lat: number, lon: number, lat2: number, lon2: number) => [(lon2 - lon) * 111.32 * Math.cos((lat * Math.PI) / 180), (lat2 - lat) * 111.32] as const;

/** "12 km south of Thabana Ntlenyana", or the position itself when no fixed point is within 40 km. */
function where(lat: number, lon: number) {
  const [name, x, y] = PLACES.map(([n, a, o]) => [n, ...offset(a, o, lat, lon)] as const).sort((a, b) => Math.hypot(a[1], a[2]) - Math.hypot(b[1], b[2]))[0]!;
  const km = Math.hypot(x, y), turn = (Math.atan2(x, y) * 180) / Math.PI;
  if (km > 40) return `${Math.abs(lat).toFixed(1)}° S, ${lon.toFixed(1)}° E`;
  return `${km < 10 ? km.toFixed(1) : Math.round(km)}\u00a0km ${POINTS[Math.round((turn + 360) / 45) % 8]} of ${name}`;
}

/** The country, or the border itself where it crosses the 3 km circle the site covers. */
function side(lat: number, lon: number) {
  const near = LESOTHO.some((p, i) => {
    const q = LESOTHO[(i + 1) % LESOTHO.length]!;
    const [ax, ay] = offset(lat, lon, p[1], p[0]), [bx, by] = offset(lat, lon, q[1], q[0]);
    const dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
    return Math.hypot(ax + t * dx, ay + t * dy) < 3;
  });
  return near ? "On the border" : country(lat, lon);
}

function Group({ group }: { group: (typeof ranking.groups)[number] }) {
  const title = group.least === ranking.records ? `In the top ${ranking.top} on all ${WORDS[ranking.records]} records` : `In the top ${ranking.top} on ${WORDS[group.least]} or ${WORDS[group.most]} of the ${WORDS[ranking.records]}`;
  return (
    <div className="rank">
      <h4>{title}</h4>
      <ul>
        {group.sites.map((id) => {
          const s = SITES.find((x) => x.site_id === id)!;
          const ours = id === ranking.afriski.site_id;
          return (
            <li key={id} className={ours ? "ours" : undefined}>
              <span>{ours ? <strong>Afriski</strong> : where(s.latitude, s.longitude)}</span>
              <small>{ours ? `Nearest site, ${where(s.latitude, s.longitude).split("\u00a0km")[0]}\u00a0km from the resort` : side(s.latitude, s.longitude)} &middot; {count(Math.round(s.elevation_m))}&nbsp;m</small>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** Sites page: where snow is on the ground most often, grouped by how firmly the records agree, with Afriski in view. */
export function Snowiest() {
  const [first, second, third] = ranking.groups as [(typeof ranking.groups)[number], (typeof ranking.groups)[number], (typeof ranking.groups)[number]];
  const a = ranking.afriski;
  return (
    <Block title="Where snow lies most often" note={<>No single satellite record gives a firm order, so these sites are grouped by how many of {WORDS[ranking.records]} records put them in the top {ranking.top} of {ranking.sites}. Within a group they are listed north to south. This is snow lying on the ground, May to September.</>}>
      <p className="sub" style={{ marginBottom: 22 }}>The site nearest Afriski is in the top {ranking.top} on {WORDS[a.held]} records, and ranks between {a.best}th and {a.worst}th. A separate check by Sentinel-2 over the resort itself agreed with that site on {Math.round(a.agree * 100)}% of {a.mornings} clear mornings.</p>
      <Group group={first} />
      <Group group={second} />
      <details>
        <summary>{third.sites.length} more sites, on {WORDS[third.least]} or {WORDS[third.most]} records</summary>
        <Group group={third} />
      </details>
      <details>
        <summary>The {WORDS[ranking.records]} records</summary>
        <p className="sub">Our own record with hidden snow restored (2000 to 2024), NASA&apos;s Terra and Aqua maps each read under two snow thresholds and two minimum snow areas (2000 and 2002 to 2026), and Sentinel-2 (2018 to 2026). The winter of 2020 is missing from our own record and from Sentinel-2.</p>
      </details>
    </Block>
  );
}
