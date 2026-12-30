import { Block } from "@/components/Ui";
import { count, pct } from "@/lib/format";
import { leads as d, type Lead, type Source } from "@/lib/leads";

const RIVALS: { key: Source; c: string; name: string }[] = [
  { key: "satellite", c: "pt-ctl", name: "Satellites alone" },
  { key: "noaa_terrain", c: "pt-sec", name: "NOAA with the terrain" },
  { key: "ecmwf", c: "pt-sec dashed", name: "ECMWF with the terrain" },
];

/** Error removed, one to five days ahead: ours against each source on its own. */
function LeadChart({ id, title, rows }: { id: string; title: string; rows: Lead[] }) {
  const w = 400, h = 262, x0 = 34, x1 = 384, y0 = 222, y1 = 22, top = 0.8;
  const X = (n: number) => x0 + 14 + ((n - 1) / 4) * (x1 - x0 - 28), Y = (v: number) => y0 - (v / top) * (y0 - y1);
  const path = (k: Source) => rows.map((r) => `${X(r.days)},${Y(r.gain[k])}`).join(" ");
  return (
    <figure className="leadfig">
      <figcaption>{title}</figcaption>
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby={id} className="chart">
        <title id={id}>{`${title}. Error removed, by days ahead. ${rows.map((r) => `${r.days}: Maloti ${pct(r.gain.maloti, false)}, NOAA ${pct(r.gain.noaa_terrain, false)}, ECMWF ${pct(r.gain.ecmwf, false)}, satellites ${pct(r.gain.satellite, false)}`).join("; ")}`}</title>
        {[0, 0.2, 0.4, 0.6, 0.8].map((v) => (
          <g key={v}>
            <line x1={x0} x2={x1} y1={Y(v)} y2={Y(v)} className={v ? "grid" : "base"} />
            <text x={x0 - 6} y={Y(v) + 3.5} textAnchor="end" className="t-ax">{Math.round(v * 100)}%</text>
          </g>
        ))}
        {RIVALS.map(({ key, c, name }) => (
          <g key={key}>
            <polyline points={path(key)} className={`line ${c}`} />
            {rows.map((r) => <circle key={r.days} cx={X(r.days)} cy={Y(r.gain[key])} r={3} className={`dot ${c}`}><title>{`${name}, ${r.days} days ahead: ${pct(r.gain[key], false)}`}</title></circle>)}
          </g>
        ))}
        <polyline points={path("maloti")} className="line pt-cand lead-ours" />
        {rows.map((r) => (
          <g key={r.days}>
            <circle cx={X(r.days)} cy={Y(r.gain.maloti)} r={4.5} className="dot pt-cand"><title>{`Maloti, ${r.days} days ahead: ${pct(r.gain.maloti, false)}`}</title></circle>
            <text x={X(r.days)} y={Y(r.gain.maloti) - 10} textAnchor="middle" className="t-lab">{pct(r.gain.maloti, false)}</text>
            <text x={X(r.days)} y={y0 + 17} textAnchor="middle" className="t-ax">{r.days}</text>
          </g>
        ))}
        <text x={(x0 + x1) / 2} y={h - 6} textAnchor="middle" className="t-ax">Days ahead</text>
      </svg>
    </figure>
  );
}

/** Results page: how the chances hold up from one to five days ahead. */
export function LeadTimes() {
  const last = d.all.leads[4]!;
  return (
    <Block title="One to five days ahead" note={<>We taught the model again for two, three, four and five days ahead and scored all five on the same {count(d.all.mornings)} mornings, {d.winters[0]} to {d.winters[1]}, against Sentinel-2. Five days ahead it still makes {pct(last.over.noaa_terrain.removed, false)} less error than NOAA’s forecast and {pct(last.over.ecmwf.removed, false)} less than ECMWF’s, both taught the terrain. These winters had been scored before, so this is not a blind test.</>}>
      <ul className="leadkey" aria-hidden="true">
        <li><i className="k-ours" />Maloti, all mornings</li><li><i className="k-new" />Maloti, new snow</li><li><i className="k-noaa" />NOAA with the terrain</li><li><i className="k-ecmwf" />ECMWF with the terrain</li><li><i className="k-sat" />Satellites alone</li>
      </ul>
      <div className="leadfigs">
        <LeadChart id="lt-all" title="All mornings" rows={d.all.leads} />
        <LeadChart id="lt-new" title="New snow, on ground that was bare" rows={d.new_snow.leads} />
      </div>
      <p className="sub">Error removed from a guess based on height, slope and time of year. Higher is better. For new snow, the lead over the agencies’ forecasts is clearest one day ahead. From day four there is no lead over NOAA’s.</p>
      <div className="scroll">
        <table>
          <thead><tr><th>Days ahead</th><th className="num">Correct</th><th className="num">Snow found</th><th className="num">New snow found</th></tr></thead>
          <tbody>{d.all.leads.map((r, i) => (
            <tr key={r.days}><td>{r.days}</td><td className="num">{pct(r.right, false)}</td><td className="num">{pct(r.caught, false)}</td><td className="num">{pct(d.new_snow.leads[i]!.caught, false)}</td></tr>
          ))}</tbody>
        </table>
      </div>
      <p className="sub">Counting a chance of 50% or more as saying snow.</p>
    </Block>
  );
}
