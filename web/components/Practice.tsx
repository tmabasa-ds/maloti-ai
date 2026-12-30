import Link from "next/link";
import { Compare } from "@/components/Compare";
import { LeadTimes } from "@/components/LeadTimes";
import { Block, Section } from "@/components/Ui";
import charts from "@/data/blind_charts.json";
import { blind, REPO } from "@/lib/blind";
import { count, pct } from "@/lib/format";
import { CLEAR, FIRST, LAST, MONTHS, SNOWY, practice as d, type Gain } from "@/lib/practice";

const EXAM = `${d.exam_winters[0]} to ${d.exam_winters[d.exam_winters.length - 1]}`;
const B = blind.judges.sentinel2;
/** Every winter scored on our own snow record: the development winters, then the two of the blind test. */
const YEARS = [...d.winters, ...(["2025", "2026"] as const).map((y) => ({ year: Number(y), ...blind.judges.own_record.winters[y] }))];
const AHEAD = YEARS.filter((y) => y.noaa_terrain > 0).length;

const PEAK = Math.max(...YEARS.map((x) => x.noaa_terrain));

/** Bars for some of the winters. Every row shares one scale, so rows can be compared. */
function GainBars({ years, w, className }: { years: typeof YEARS; w: number; className: string }) {
  const id = `wg-${years[0]!.year}-${years.length}`, l = 4, base = 248, top = 56, down = years.some((x) => x.noaa_terrain < 0), h = down ? 374 : 286;
  // The two blind test winters stand apart: a gap, their own colour and a label.
  const blindAt = years.findIndex((x) => x.year >= 2025), gap = blindAt > 0 ? 12 : 0;
  const bw = (w - 2 * l - gap) / years.length, k = (base - top) / PEAK;
  const left = (i: number) => l + i * bw + (blindAt >= 0 && i >= blindAt ? gap : 0);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby={`${id} ${id}d`} className={`chart chart-wide ${className}`}>
      <title id={id}>Forecast error removed compared with NOAA’s forecast plus the terrain, winter by winter</title>
      <desc id={`${id}d`}>{years.map((x) => `${x.year}: ${pct(x.noaa_terrain)}`).join(", ")}</desc>
      <defs>
        <linearGradient id={`${id}-g`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ff8a5c" /><stop offset="1" stopColor="#ff5f7e" stopOpacity=".5" /></linearGradient>
        <linearGradient id={`${id}-b`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#c58cff" /><stop offset=".55" stopColor="#ff5f7e" /><stop offset="1" stopColor="#ff8a5c" /></linearGradient>
      </defs>
      {blindAt >= 0 && (
        <g>
          <rect x={left(blindAt)} y={28} width={bw * (years.length - blindAt)} height={base - 28} rx={6} className="blind-band" />
          <text x={left(blindAt) + (bw * (years.length - blindAt)) / 2} y={18} textAnchor="middle" className="t-blind">Blind test</text>
        </g>
      )}
      {years.map((x, i) => {
        const blindYear = blindAt >= 0 && i >= blindAt;
        const v = x.noaa_terrain, x0 = left(i) + bw * 0.16, len = Math.max(Math.abs(v) * k, 1), up = v >= 0;
        return (
          <g key={x.year}>
            <rect x={x0} y={up ? base - len : base} width={bw * 0.68} height={len} className={up ? "bar" : "bar bar-down"} style={up ? { fill: `url(#${id}-${blindYear ? "b" : "g"})`, fillOpacity: 1 } : undefined}>
              <title>{`${x.year}: ${pct(v)}, ${x.snowy} snowy site-mornings`}</title>
            </rect>
            <text x={x0 + bw * 0.34} y={up ? base - len - 8 : base + len + 17} textAnchor="middle" className={blindYear ? "t-lab t-strong" : "t-lab"}>{pct(v, false)}</text>
            <text x={x0 + bw * 0.34} y={h - 6} textAnchor="middle" className="t-yr2">{x.year}</text>
          </g>
        );
      })}
      <line x1={l} x2={w - l} y1={base} y2={base} className="base" />
    </svg>
  );
}

/** One bar per winter: up when the Maloti model had less error than NOAA’s forecast with the terrain, down when it had more. Three rows on a phone. */
export function WinterGains() {
  const third = Math.ceil(YEARS.length / 3);
  return (
    <>
      <GainBars years={YEARS} w={1000} className="gains-one" />
      <div className="gains-rows">
        {[0, 1, 2].map((r) => <GainBars key={r} years={YEARS.slice(r * third, (r + 1) * third)} w={400} className="gains-row" />)}
      </div>
    </>
  );
}

/** The Overview’s result: the lead over both agencies, then the winters one by one. */
export function PracticeResult() {
  const g = B.gain.noaa_terrain, e = B.gain.ecmwf;
  return (
    <Section title={<>About half <span className="accent">the forecast error</span></>}
      intro={<>For snow on the ground, in a blind test on the winters of 2025 and 2026, our model made {pct(g.removed, false)} less error than NOAA’s forecast and {pct(e.removed, false)} less than ECMWF’s, after both were taught the same terrain. The model and the pass mark were frozen in public first, and the Sentinel-2 satellite was the judge. Our model combines NOAA’s forecast with satellite images, which the other two do not use.</>}>
      <WinterGains />
      <div className="proof-foot">
        <p>Each bar is one winter at {d.sites.length} sites, scored on our satellite snow record by a model that had never seen that winter. It shows the error removed from NOAA’s forecast with the terrain. The model was ahead in {AHEAD === YEARS.length ? "all" : `${AHEAD} of`} {YEARS.length}. The last two are the blind test. There is no bar for 2020, because NOAA’s forecast archives do not cover that winter.</p>
        <p>Next comes a <Link href="/live/" className="textlink">live winter</Link>, scored day by day from May 2027.</p>
        <p><Link href="/evidence/" className="hero-down">See all the results<span aria-hidden="true">{"\u2192"}</span></Link></p>
      </div>
    </Section>
  );
}

/** How much of each rival’s error the model removes on Sentinel-2, with 95% ranges, on one shared scale. */
function GainChart() {
  const g = B.gain, rows: { name: string; v: { removed: number; range: readonly [number, number] } }[] = [
    { name: "NOAA’s forecast, taught the terrain", v: g.noaa_terrain },
    { name: "ECMWF’s forecast, taught the terrain", v: g.ecmwf },
    { name: "Satellite images alone", v: g.satellite },
    { name: "NOAA’s snow forecast as issued", v: g.raw_forecast },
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

/** The blind test as plain counts: what happened on the snowy mornings when a 50% chance or more counts as saying snow. */
function Counts() {
  const [us, them] = [B.calls.maloti, B.calls.noaa_terrain].map((c) => {
    const found = Math.round(c.caught * B.snowy);
    return { found, missed: B.snowy - found, wrong: c.called - found, caught: c.caught, right: c.right };
  }) as [Call, Call];
  const pair = (title: string, a: number, b: number, text: (v: number) => string) => ({ title, bars: [{ name: "Maloti", v: a, text: text(a), ours: true }, { name: "NOAA", v: b, text: text(b) }] });
  const share = (v: number) => `${count(v)} (${Math.round((100 * v) / B.snowy)}%)`;
  return (
    <>
      <Compare max={B.snowy} groups={[
        pair(`Snow found, out of ${count(B.snowy)} snowy mornings`, us.found, them.found, share),
        pair("Snow missed", us.missed, them.missed, share),
        pair("False alarms (said snow, none on the ground)", us.wrong, them.wrong, count),
      ]} />
      <p className="sub" style={{ marginTop: 18 }}>Maloti found about {Math.round(us.caught * 10)} in every 10 snowy mornings, and NOAA about {Math.round(them.caught * 10)} in 10. Maloti raised more false alarms because it says snow more often. When it said snow, it was right {pct(us.right, false)} of the time, and NOAA {pct(them.right, false)}.</p>
      <p className="sub" style={{ marginTop: 12 }}>Worked out after the test: if Maloti says snow only at a chance of {pct(charts.matched.line, false)} or more, it raises {count(charts.matched.false)} false alarms, {charts.matched.false === them.wrong ? "the same as NOAA" : "no more than NOAA"}, and still finds {Math.round((100 * charts.matched.found) / B.snowy)}% of snowy mornings to NOAA&apos;s {pct(them.caught, false)}.</p>
    </>
  );
}

type Call = { found: number; missed: number; wrong: number; caught: number; right: number };

/** Does a stated chance mean what it says? The blind test’s chances in five groups. */
function Honesty() {
  const names = ["Below 20%", "20% to 40%", "40% to 60%", "60% to 80%", "80% or more"];
  return (
    <>
      <Compare max={1} groups={charts.reliability.map((r) => ({
        title: `${names[Math.round(r.low * 5)]} chance (${count(r.n)} mornings)`,
        bars: [{ name: "Said", v: r.said, text: pct(r.said, false) }, { name: "Seen", v: r.seen, text: pct(r.seen, false), ours: true }],
      }))} />
      <p className="sub" style={{ marginTop: 18 }}>Low and very high chances were close to what happened. In between, Maloti gave higher chances than it should have.</p>
    </>
  );
}

/** Snow found in each of the three months that hold nearly all of the snow. */
function Months() {
  const names: Record<number, string> = { 6: "June", 7: "July", 8: "August" };
  const [may, sep] = [5, 9].map((m) => charts.months.find((x) => x.month === m)!.snowy) as [number, number];
  return (
    <>
      <Compare max={1} groups={charts.months.filter((m) => names[m.month]).map((m) => ({
        title: `${names[m.month]} (${count(m.snowy)} snowy mornings)`,
        bars: [{ name: "Maloti", v: m.maloti, text: pct(m.maloti, false), ours: true }, { name: "NOAA", v: m.noaa_terrain, text: pct(m.noaa_terrain, false) }],
      }))} />
      <p className="sub" style={{ marginTop: 18 }}>May and September had little snow ({may} and {sep} snowy mornings). NOAA found as many or more of those.</p>
    </>
  );
}

/** A worked example of the Brier score, then the two averages behind the headline figure. */
function ErrorExample() {
  const cases = [0.9, 0.5, 0.1];
  const cost = (v: number) => (v * v).toFixed(2);
  return (
    <>
      <table className="tight">
        <thead><tr><th>Chance of snow given</th><th className="num">Error if it snows</th><th className="num">Error if it does not</th></tr></thead>
        <tbody>
          {cases.map((c) => (
            <tr key={c}><td>{pct(c, false)}</td><td className="num">{cost(1 - c)}</td><td className="num">{cost(c)}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="sub" style={{ marginTop: 18 }}>The error is the gap between the chance and what happened (1 for snow, 0 for none), multiplied by itself. A confident wrong forecast therefore costs far more than a cautious one.</p>
      <p className="sub" style={{ marginTop: 12 }}>Averaged over all {count(B.mornings)} mornings, Maloti’s error was {B.error.maloti.toFixed(3)} and NOAA’s was {B.error.noaa_terrain.toFixed(3)}. That is {pct(B.gain.noaa_terrain.removed, false)} less. It does not mean Maloti is right {pct(B.gain.noaa_terrain.removed, false)} more often.</p>
    </>
  );
}

/** Two mornings of deep snow that NASA’s Terra snow map marked as cloud. */
function SnowPicture() {
  return (
    <figure className="snowpic">
      <div>
        <img src="/hidden-snow-may.webp" width={1600} height={1000} alt="Mountains covered in snow under a clear sky, seen from space" loading="lazy" />
        <img src="/hidden-snow-june.webp" width={1600} height={1000} alt="Snow lying on high ridges above dark valleys, seen from space" loading="lazy" />
      </div>
      <figcaption>Two of our sites on 23 May and 10 June 2022, as Sentinel-2 saw them. On both mornings NASA’s Terra snow map marked the whole site as cloud. Contains modified Copernicus Sentinel data 2022.</figcaption>
    </figure>
  );
}

/** Results page: what the model does better, judged by Sentinel-2 unless it says otherwise. */
export function PracticeScores() {
  return (
    <>
      <section className="section section-tight">
        <dl className="stats stats-4">
          <div><dt>of snowy mornings found. NOAA found {pct(B.calls.noaa_terrain.caught, false)}</dt><dd>{pct(B.calls.maloti.caught, false)}</dd></div>
          <div><dt>lower average error than NOAA’s forecast</dt><dd>{pct(B.gain.noaa_terrain.removed, false)}</dd></div>
          <div><dt>lower average error than ECMWF’s forecast</dt><dd>{pct(B.gain.ecmwf.removed, false)}</dd></div>
          <div><dt>winters ahead of NOAA, out of {YEARS.length}</dt><dd>{AHEAD}</dd></div>
        </dl>
        <p className="sub" style={{ marginTop: 22 }}>The first three figures are from the blind test, judged by Sentinel-2. The fourth is on our own satellite snow record.</p>
      </section>
      <section className="section section-tight">
        <Block title="Snow found and missed" note={<>In the blind test, the Sentinel-2 satellite gave a clear view on {count(B.mornings)} site-mornings (one site on one morning). There was snow on {count(B.snowy)} of them. A forecast counts as saying snow when it gives a chance of 50% or more. NOAA here means the forecast of the US weather agency, after it was also taught the height and shape of each site.</>}>
          <Counts />
        </Block>
      </section>
    </>
  );
}

/** How the error is measured, and the blind test in full. */
export function PracticeError() {
  return (
    <>
        <Block title="What “less error” means" note={<>Both forecasts give a chance of snow, not a yes or no. The standard way to score chances is the Brier score: every forecast gets an error, and the average is taken. Lower is better.</>}>
          <ErrorExample />
        </Block>
        <Block title="The blind test" note={<>We held back the winters of 2025 and 2026 and froze the model, the rules and the pass mark <a className="textlink" href={`${REPO}/commit/${blind.frozen.commit}`}>in public</a>. Then we opened both winters and scored them once. The model had to clearly beat NOAA’s forecast with the terrain, and the satellites alone, on our own snow record and again on Sentinel-2. It met all four.</>} />
        <Block title="Error compared with other forecasts" note={<>How much less error Maloti made than each of the others in the blind test. The dot is the result. The line is the 95% range, which shows how far the figure could move with a different sample of weather. No line reaches zero. NOAA and ECMWF, the European weather centre, were both taught the terrain. Only Maloti also uses satellite images, and much of its lead comes from combining the two.</>}>
          <GainChart />
        </Block>
        <Block title="Results by winter" note={<>Error removed from NOAA’s forecast with the terrain, winter by winter, on our own satellite snow record. Each winter was scored by a model that had not seen it. The last two are the blind test. The model was ahead in {AHEAD === YEARS.length ? "all" : `${AHEAD} of`} {YEARS.length} winters. NOAA’s forecast archives do not cover 2020.</>}>
          <WinterGains />
        </Block>
    </>
  );
}

/** Further tests of the model. */
export function PracticeTests() {
  const { unseen_places: far } = d.gain;
  return (
    <>
        <LeadTimes />
        <Block title="Sites left out of training" note={<>We left sites out of training, along with everything within 15 km of them, and then tested the model there. This is on our own snow record, {EXAM}.</>}>
          <p className="sub">At these sites it made {pct(far.noaa_terrain.removed, false)} less error than NOAA’s forecast with the terrain (95% range {pct(far.noaa_terrain.range[0], false)} to {pct(far.noaa_terrain.range[1], false)}). So the skill does not come from memorising known sites.</p>
        </Block>
        <Block title="Snow found, month by month" note="The share of snowy mornings each forecast found in the blind test, in the three months with most of the snow.">
          <Months />
        </Block>
        <Block title="What a chance of snow means" note="If a forecast says 70%, snow should be seen on about 70 of every 100 such mornings. Here is what Maloti said in the blind test, beside how often snow was seen.">
          <Honesty />
        </Block>
    </>
  );
}

/** The snow that NASA’s daily map hides. */
export function PracticeCloud() {
  const { reader } = d;
  return (
      <Section title="Snow that NASA’s map marks as cloud"
        intro={<>NASA’s daily snow map often marks bright mountain snow as cloud. We built a snow reader that looks at the original satellite measurements instead. Checked against Landsat, which it never learned from, it finds {pct(reader.landsat.repaired.found, false)} of snowy mornings. The standard map finds {pct(reader.landsat.current.found, false)}.</>}>
        <SnowPicture />
      </Section>
  );
}

const STEPS: [string, string][] = [
  ["Satellite measurements", "Satellites measure each site every clear day. Our snow reader turns those measurements into snow, bare ground or cloud."],
  ["Weather forecast", "NOAA’s ensemble gives five versions of tomorrow’s weather: snowfall, temperature, wind and moisture."],
  ["Terrain", "Height, slope and the direction a site faces shape where snow falls and how long it stays."],
  ["Training", `The model learned how these fit together from ${d.winters.length} winters, ${FIRST} to ${LAST}.`],
  ["Testing", "Every score comes from winters or places the model had not learned from. Sentinel-2, a sharper satellite, is the main judge."],
];

/** Results page: the process, step by step. */
export function PracticeProcess() {
  return (
    <Section title={<>How the <span className="accent">forecast is made</span></>} intro="Three sources, one chance of snow for each site, and a test on winters the model has not seen.">
      <ol className="steps">{STEPS.map(([t, x]) => <li key={t}><h3>{t}</h3><p>{x}</p></li>)}</ol>
    </Section>
  );
}

/** Results page: the bounds of the claim, in one place. */
export function PracticeLimits() {
  const w = B.winters;
  return (
    <Section title={<>Scope of <span className="accent">the scores</span></>}>
      <div className="proof-foot">
        <p>The scores are about snow lying on the ground at {d.sites.length} sites, the next morning unless a score says otherwise. Snowfall is scored on its own: whether fresh snow falls, not how deep. It was checked on 2025 and 2026 after those winters had been scored once, so it is not a blind test.</p>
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
      <Section title="Snow by elevation and month"
        intro={<>{count(SNOWY)} snowy site-mornings among {count(CLEAR)} clear ones, May to September, {FIRST} to {LAST}. The winter of 2020 is missing because NOAA’s two forecast archives don’t cover it.</>} />
      <section className="section section-flush">
        <Block title="By elevation" note="Snowy mornings in every 1,000 clear ones, by height of the site. Lasting snow is mostly on high ground.">
          <Bars id="bh" title="Snowy mornings per 1,000 clear mornings, by elevation" rows={bands} />
        </Block>
        <Block title="By month" note="Snowy site-mornings by month, all winters together. July and August have the most.">
          <Bars id="bm" title="Snowy site-mornings by month" rows={MONTHS.map((m, i) => ({ name: m, value: d.months[i]!, text: count(d.months[i]!) }))} />
        </Block>
        <p className="sub source">A morning counts as snowy when snow covers at least {Math.round(d.label.snow_fraction_min * 100)}% of the ground within 3 km. Sources: MODIS Terra and Aqua (NASA NSIDC), Copernicus Sentinel-2, USGS Landsat 5, 7, 8 and 9, NOAA GEFSv12, ECMWF open forecasts.</p>
      </section>
    </>
  );
}
