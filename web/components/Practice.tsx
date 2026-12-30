import Link from "next/link";
import { LeadTimes } from "@/components/LeadTimes";
import { Block, Section } from "@/components/Ui";
import { blind, REPO } from "@/lib/blind";
import { count, pct } from "@/lib/format";
import { CLEAR, FIRST, LAST, MONTHS, SNOWY, practice as d, type Gain } from "@/lib/practice";

const EXAM = `${d.exam_winters[0]} to ${d.exam_winters[d.exam_winters.length - 1]}`;
const B = blind.judges.sentinel2;
/** Every winter scored on our own snow record: the development winters, then the two of the blind test. */
const YEARS = [...d.winters, ...(["2025", "2026"] as const).map((y) => ({ year: Number(y), ...blind.judges.own_record.winters[y] }))];
const AHEAD = YEARS.filter((y) => y.noaa_terrain > 0).length;

/** One bar per winter: up when the Maloti model had less error than NOAA's forecast with the terrain, down when it had more. */
export function WinterGains() {
  const down = YEARS.some((x) => x.noaa_terrain < 0);
  const w = 1000, l = 4, base = 226, top = 34, h = down ? 352 : 264, max = Math.max(...YEARS.map((x) => x.noaa_terrain));
  const bw = (w - 2 * l) / YEARS.length, k = (base - top) / max;
  return (
    <div className="scroll">
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby="wg wgd" className="chart chart-wide chart-gains">
        <title id="wg">Forecast error removed compared with NOAA&apos;s forecast plus the terrain, winter by winter</title>
        <desc id="wgd">{YEARS.map((x) => `${x.year}: ${pct(x.noaa_terrain)}`).join(", ")}</desc>
        {YEARS.map((x, i) => {
          const v = x.noaa_terrain, x0 = l + i * bw + bw * 0.16, len = Math.max(Math.abs(v) * k, 1), up = v >= 0;
          return (
            <g key={x.year}>
              <rect x={x0} y={up ? base - len : base} width={bw * 0.68} height={len} className={up ? "bar bar-ok" : "bar bar-down"}>
                <title>{`${x.year}: ${pct(v)}, ${x.snowy} snowy site-mornings`}</title>
              </rect>
              <text x={x0 + bw * 0.34} y={up ? base - len - 8 : base + len + 17} textAnchor="middle" className="t-lab">{pct(v, false)}</text>
              <text x={x0 + bw * 0.34} y={h - 6} textAnchor="middle" className="t-yr2">{x.year}</text>
            </g>
          );
        })}
        <line x1={l} x2={w - l} y1={base} y2={base} className="base" />
      </svg>
    </div>
  );
}

/** The Overview's result: the lead over both agencies, then the winters one by one. */
export function PracticeResult() {
  const g = B.gain.noaa_terrain, e = B.gain.ecmwf;
  return (
    <Section title={<>About half <span className="accent">the forecast error</span></>}
      intro={<>In a blind test on the winters of 2025 and 2026, our model made {pct(g.removed, false)} less error than NOAA&apos;s forecast and {pct(e.removed, false)} less than ECMWF&apos;s, after both were taught the same terrain. The model and the pass mark were frozen in public first, and the Sentinel-2 satellite was the judge. It combines the forecast with satellite images.</>}>
      <WinterGains />
      <div className="proof-foot">
        <p>Each bar is one winter at {d.sites.length} sites, scored on our satellite snow record by a model that had never seen that winter. It shows the error removed from NOAA&apos;s forecast with the terrain. The model was ahead in {AHEAD === YEARS.length ? "all" : `${AHEAD} of`} {YEARS.length}. The last two are the blind test.</p>
        <p>Next comes a <Link href="/live/" className="textlink">live winter</Link>, scored day by day from May 2027.</p>
        <p><Link href="/evidence/" className="hero-down">See all the results<span aria-hidden="true">{"\u2192"}</span></Link></p>
      </div>
    </Section>
  );
}

/** How much of each rival's error the model removes on Sentinel-2, with 95% ranges, on one shared scale. */
function GainChart() {
  const g = B.gain, rows: { name: string; v: { removed: number; range: readonly [number, number] } }[] = [
    { name: "NOAA's forecast, taught the terrain", v: g.noaa_terrain },
    { name: "ECMWF's forecast, taught the terrain", v: g.ecmwf },
    { name: "Satellite images alone", v: g.satellite },
    { name: "NOAA's snow forecast as issued", v: g.raw_forecast },
  ];
  const hi = 0.85, x0 = 6, x1 = 350, rh = 66;
  const X = (v: number) => x0 + (v / hi) * (x1 - x0);
  return (
    <svg viewBox={`0 0 360 ${rh * rows.length + 24}`} role="img" aria-labelledby="g-s2" className="chart">
      <title id="g-s2">{rows.map((r) => `${r.name}: ${pct(r.v.removed, false)} less error, 95% range ${pct(r.v.range[0], false)} to ${pct(r.v.range[1], false)}`).join(". ")}</title>
      <line x1={X(0)} x2={X(0)} y1={6} y2={rh * rows.length} className="zero" />
      {rows.map(({ name, v }, i) => {
        const y = 10 + i * rh;
        return (
          <g key={name}>
            <text x={X(0) + 10} y={y + 12} className="t-lab">{name}</text>
            <text x={X(0) + 10} y={y + 28} className="t-val">{pct(v.removed, false)} less error, 95% range {pct(v.range[0], false)} to {pct(v.range[1], false)}</text>
            <line x1={X(v.range[0])} x2={X(v.range[1])} y1={y + 42} y2={y + 42} className="ci pt-cand" />
            <circle cx={X(v.removed)} cy={y + 42} r={4.5} className="dot pt-cand" />
          </g>
        );
      })}
      <text x={x0} y={rh * rows.length + 18} className="t-ax">Dashed line: equal error. Further right is better.</text>
    </svg>
  );
}

function PracticeReliability() {
  const size = 340, pad = 36, plot = size - 2 * pad;
  const X = (v: number) => pad + v * plot, Y = (v: number) => size - pad - v * plot;
  return (
    <svg viewBox={`0 0 ${size} ${size}`} role="img" aria-labelledby="pr prd" className="chart chart-square">
      <title id="pr">Stated chance of snow against how often snow was seen</title>
      <desc id="prd">{d.reliability.map((r) => `said ${pct(r.forecast, false)}, seen ${pct(r.observed, false)}`).join("; ")}</desc>
      <rect x={pad} y={pad} width={plot} height={plot} className="frame" />
      <line x1={X(0)} y1={Y(0)} x2={X(1)} y2={Y(1)} className="zero" />
      {[0, 0.5, 1].map((v) => (
        <g key={v}>
          <text x={X(v)} y={size - pad + 16} textAnchor="middle" className="t-ax">{v * 100}%</text>
          <text x={pad - 6} y={Y(v) + 4} textAnchor="end" className="t-ax">{v * 100}%</text>
        </g>
      ))}
      <polyline points={d.reliability.map((r) => `${X(r.forecast)},${Y(r.observed)}`).join(" ")} className="line pt-cand" />
      {d.reliability.map((r) => (
        <circle key={r.forecast} cx={X(r.forecast)} cy={Y(r.observed)} r={4} className="dot pt-cand"><title>{`Said ${pct(r.forecast, false)}, snow seen ${pct(r.observed, false)}, ${count(r.n)} site-mornings`}</title></circle>
      ))}
      <text x={size / 2} y={size - 4} textAnchor="middle" className="t-ax">What the model said</text>
      <text x={10} y={18} className="t-ax">How often snow was seen</text>
    </svg>
  );
}

/** Giving snow a 50% chance or more: how often that was right, and how much of the snow it caught. */
function Calls() {
  const c = B.calls;
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Model</th><th className="num">Correct</th><th className="num">Snow found</th></tr></thead>
        <tbody>
          {([["Maloti", c.maloti], ["NOAA with the terrain", c.noaa_terrain]] as const).map(([name, r]) => (
            <tr key={name}><td>{name}</td><td className="num">{pct(r.right, false)}</td><td className="num">{pct(r.caught, false)}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Two mornings of deep snow that NASA's Terra snow map marked as cloud. */
function SnowPicture() {
  return (
    <figure className="snowpic">
      <div>
        <img src="/hidden-snow-may.webp" width={1600} height={1000} alt="Mountains covered in snow under a clear sky, seen from space" loading="lazy" />
        <img src="/hidden-snow-june.webp" width={1600} height={1000} alt="Snow lying on high ridges above dark valleys, seen from space" loading="lazy" />
      </div>
      <figcaption>Two of our sites on 23 May and 10 June 2022, as Sentinel-2 saw them. On both mornings NASA&apos;s Terra snow map marked the whole site as cloud. Contains modified Copernicus Sentinel data 2022.</figcaption>
    </figure>
  );
}

/** Results page: what the model does better, judged by Sentinel-2 unless it says otherwise. */
export function PracticeScores() {
  const { unseen_places: far } = d.gain, { reader } = d;
  const top = d.reliability[d.reliability.length - 1]!;
  return (
    <>
      <section className="section section-tight">
        <dl className="stats stats-4">
          <div><dt>less error than NOAA&apos;s forecast, taught the terrain</dt><dd>{pct(B.gain.noaa_terrain.removed, false)}</dd></div>
          <div><dt>less error than ECMWF&apos;s forecast, taught the terrain</dt><dd>{pct(B.gain.ecmwf.removed, false)}</dd></div>
          <div><dt>of snowy mornings found</dt><dd>{pct(B.calls.maloti.caught, false)}</dd></div>
          <div><dt>winters ahead of NOAA, out of {YEARS.length}</dt><dd>{AHEAD}</dd></div>
        </dl>
      </section>
      <section className="section section-tight">
        <Block title="It passed the blind test" note={<>We held back the winters of 2025 and 2026 and froze the model, the rules and the pass mark <a className="textlink" href={`${REPO}/commit/${blind.frozen.commit}`}>in public</a>. Then we opened both winters and scored them once. The model had to clearly beat NOAA&apos;s forecast with the terrain, and the satellites alone, on our own snow record and again on Sentinel-2. It did all four.</>} />
        <Block title="Lower error than every rival" note={<>The error is the Brier score, the standard measure for forecasts given as chances. In the blind test Sentinel-2 saw {count(B.mornings)} clear site-mornings, {count(B.snowy)} of them with snow. NOAA and ECMWF learned the same terrain. Only our model also sees satellite images, and much of its lead comes from combining the two.</>}>
          <GainChart />
        </Block>
        <Block title={`Ahead in ${AHEAD === YEARS.length ? "all" : `${AHEAD} of`} ${YEARS.length} winters`} note={<>Error removed from NOAA&apos;s forecast with the terrain, winter by winter, on our own satellite snow record. Each winter was scored by a model that had not seen it. The last two are the blind test.</>}>
          <WinterGains />
        </Block>
        <Block title="It finds more of the snow" note={<>We count a chance of 50% or more as saying snow. The table shows how often that was correct, and how many of the snowy mornings it found, checked against Sentinel-2 in the blind test.</>}>
          <Calls />
        </Block>
        <LeadTimes />
        <Block title="It works at new places" note={<>We left sites out of training, along with everything within 15 km of them, and then tested the model there. This is on our own snow record, {EXAM}.</>}>
          <p className="sub">At these sites it made {pct(far.noaa_terrain.removed, false)} less error than NOAA&apos;s forecast with the terrain (95% range {pct(far.noaa_terrain.range[0], false)} to {pct(far.noaa_terrain.range[1], false)}). So the model is not just memorising known sites.</p>
        </Block>
        <Block title="The chances are reliable" note={<>When the model says 30%, snow should be there about 30% of the time. Points on the dashed line mean a perfect match. These are the {d.winters.length} winters up to {LAST}. At its most confident it says {pct(top.forecast, false)}, and snow is there {pct(top.observed, false)} of the time.</>}>
          <PracticeReliability />
        </Block>
      </section>
      <Section title={<>It sees snow the standard map <span className="accent">calls cloud</span></>}
        intro={<>NASA&apos;s daily snow map often marks bright mountain snow as cloud. We built a snow reader that looks at the original satellite measurements instead. Checked against Landsat, which it never learned from, it finds {pct(reader.landsat.repaired.found, false)} of snowy mornings. The standard map finds {pct(reader.landsat.current.found, false)}.</>}>
        <SnowPicture />
      </Section>
    </>
  );
}

const STEPS: [string, string][] = [
  ["Read the ground", "Satellites measure each site every clear day. Our snow reader turns those measurements into snow, bare ground or cloud."],
  ["Take the forecast", "NOAA's ensemble gives five versions of tomorrow's weather: snowfall, temperature, wind and moisture."],
  ["Add the terrain", "Height, slope and the direction a site faces shape where snow falls and how long it stays."],
  ["Learn from past winters", `The model learned how these fit together from ${d.winters.length} winters, ${FIRST} to ${LAST}.`],
  ["Test on unseen winters", "Every score comes from winters or places the model had not learned from. Sentinel-2, a sharper satellite, is the main judge."],
];

/** Results page: the process, step by step. */
export function PracticeProcess() {
  return (
    <Section title={<>How it <span className="accent">works</span></>} intro="Three sources, one chance of snow for each site, and a test on winters the model has not seen.">
      <ol className="steps">{STEPS.map(([t, x]) => <li key={t}><h3>{t}</h3><p>{x}</p></li>)}</ol>
    </Section>
  );
}

/** Results page: the bounds of the claim, in one place. */
export function PracticeLimits() {
  const w = B.winters;
  return (
    <Section title={<>What the scores <span className="accent">cover</span></>}>
      <div className="proof-foot">
        <p>They are about snow lying on the ground at {d.sites.length} sites, the next morning unless a score says otherwise. They are not about how much snow falls. There, we have not shown a lead over NOAA or ECMWF.</p>
        <p>The blind test covers two winters. On Sentinel-2 the lead over NOAA with the terrain was {pct(w["2025"].noaa_terrain, false)} in 2025 and {pct(w["2026"].noaa_terrain, false)} in 2026. Landsat saw only {count(blind.judges.landsat.snowy)} snowy site-mornings, too few to tell the two apart. The <Link href="/live/" className="textlink">live run</Link> adds a third winter from May 2027.</p>
        <p>The methods, the code and every experiment are open <a className="textlink" href="https://github.com/tmabasa-ds/maloti-ai/tree/main/docs">on GitHub</a>.</p>
      </div>
    </Section>
  );
}

/** Labelled horizontal bars. */
function Bars({ id, title, rows }: { id: string; title: string; rows: { name: string; value: number; text: string }[] }) {
  const max = Math.max(...rows.map((r) => r.value)), x0 = 118, x1 = 374, rh = 32;
  return (
    <svg viewBox={`0 0 420 ${rh * rows.length + 8}`} role="img" aria-labelledby={id} className="chart chart-months">
      <title id={id}>{title}</title>
      {rows.map((r, i) => {
        const y = 6 + i * rh, bw = ((x1 - x0) * r.value) / max;
        return (
          <g key={r.name}>
            <text x={0} y={y + 18} className="t-lab">{r.name}</text>
            <rect x={x0} y={y + 7} width={x1 - x0} height={14} className="track" />
            <rect x={x0} y={y + 7} width={bw} height={14} className="bar" />
            <text x={x0 + bw + 8} y={y + 18} className="t-val">{r.text}</text>
          </g>
        );
      })}
    </svg>
  );
}

const metres = (m: number) => m.toLocaleString("en-GB");

/** Results page: what the satellite saw in those winters. */
export function PracticeWinters() {
  const bands = d.bands.map((b, i) => ({
    name: i === 0 ? `Below ${metres(b.to_m)} m` : i === d.bands.length - 1 ? `Above ${metres(b.from_m)} m` : `${metres(b.from_m)} to ${metres(b.to_m)} m`,
    value: (1000 * b.snowy) / b.clear, text: ((1000 * b.snowy) / b.clear).toFixed(1),
  }));
  return (
    <>
      <Section title={<>Where and when <span className="accent">the snow lies</span></>}
        intro={<>{count(SNOWY)} snowy site-mornings among {count(CLEAR)} clear ones, May to September, {FIRST} to {LAST}. The winter of 2020 is missing because NOAA&apos;s two forecast archives don&apos;t cover it.</>} />
      <section className="section section-flush">
        <Block title="Height decides" note="Snowy mornings in every 1,000 clear ones, by height of the site. Lasting snow is almost entirely a high-ground story.">
          <Bars id="bh" title="Snowy mornings per 1,000 clear mornings, by elevation" rows={bands} />
        </Block>
        <Block title="July and August bring the most" note="Snowy site-mornings by month, all winters together.">
          <Bars id="bm" title="Snowy site-mornings by month" rows={MONTHS.map((m, i) => ({ name: m, value: d.months[i]!, text: count(d.months[i]!) }))} />
        </Block>
        <p className="sub source">A morning counts as snowy when snow covers at least {Math.round(d.label.snow_fraction_min * 100)}% of the ground within 3 km. Sources: MODIS Terra and Aqua (NASA NSIDC), Copernicus Sentinel-2, USGS Landsat 5, 7, 8 and 9, NOAA GEFSv12, ECMWF open forecasts.</p>
      </section>
    </>
  );
}
