import Link from "next/link";
import { Block, Section } from "@/components/Ui";
import { count, pct } from "@/lib/format";
import { CLEAR, FIRST, LAST, MONTHS, SNOWY, SPELLS, practice as d, type Part, type Rival } from "@/lib/practice";

const RIVALS: { id: Rival; name: string }[] = [
  { id: "raw_forecast", name: "NOAA's own snow forecast" },
  { id: "satellite", name: "The satellites alone, no forecast" },
  { id: "no_terrain", name: "The same model without the terrain" },
];

/** One bar per winter: up when the Maloti model had less error than NOAA's forecast, down when it had more. */
export function WinterGains() {
  const down = d.winters.some((x) => x.raw_forecast < 0);
  const w = 1000, l = 4, base = 226, top = 34, h = down ? 352 : 264, max = Math.max(...d.winters.map((x) => x.raw_forecast));
  const bw = (w - 2 * l) / d.winters.length, k = (base - top) / max;
  return (
    <div className="scroll">
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby="wg wgd" className="chart chart-wide chart-gains">
        <title id="wg">Forecast error removed compared with NOAA&apos;s forecast, winter by winter</title>
        <desc id="wgd">{d.winters.map((x) => `${x.year}: ${pct(x.raw_forecast)}`).join(", ")}</desc>
        {d.winters.map((x, i) => {
          const v = x.raw_forecast, x0 = l + i * bw + bw * 0.16, len = Math.max(Math.abs(v) * k, 1), up = v >= 0;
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

/** The Overview's result: the first real score, with its limits beside it. */
export function PracticeResult() {
  const g = d.gain.all.raw_forecast;
  return (
    <Section title={<>It removes <span className="accent">{pct(g.removed, false)}</span> of the error in NOAA&apos;s snow forecast</>}
      intro={<>That is the score across {d.winters.length} development winters at {d.sites.length} sites. Each winter was graded by a model that had never seen it. The likely range is {pct(g.range[0], false)} to {pct(g.range[1], false)}.</>}>
      <WinterGains />
      <div className="proof-foot">
        <p>Each bar is one winter, and a taller bar means more error removed. It did better than NOAA&apos;s forecast in {g.better} of {g.winters}.</p>
        <p>Judged by Sentinel-2, a sharper satellite it never learned from, it removes {pct(d.gain.sentinel2.raw_forecast.removed, false)}. These are development scores, not proof. The test winters, 2025 and 2026, are held back for a blind test.</p>
        <p><Link href="/evidence/" className="hero-down">See all the scores<span aria-hidden="true">{"\u2192"}</span></Link></p>
      </div>
    </Section>
  );
}

/** How much of each rival's error the model removes, with likely ranges, on one shared scale. */
function GainChart({ part }: { part: Part }) {
  const g = d.gain[part];
  const lo = -0.04, hi = 0.62, x0 = 6, x1 = 350, rh = 66;
  const X = (v: number) => x0 + ((v - lo) / (hi - lo)) * (x1 - x0);
  return (
    <svg viewBox={`0 0 360 ${rh * RIVALS.length + 24}`} role="img" aria-labelledby={`g-${part}`} className="chart">
      <title id={`g-${part}`}>{RIVALS.map((r) => `${r.name}: ${pct(g[r.id].removed)}, likely range ${pct(g[r.id].range[0])} to ${pct(g[r.id].range[1])}`).join(". ")}</title>
      <line x1={X(0)} x2={X(0)} y1={6} y2={rh * RIVALS.length} className="zero" />
      {RIVALS.map((r, i) => {
        const y = 10 + i * rh, v = g[r.id], clear = v.range[0] > 0;
        return (
          <g key={r.id}>
            <text x={X(0) + 10} y={y + 12} className="t-lab">{r.name}</text>
            <text x={X(0) + 10} y={y + 28} className="t-val">{pct(v.removed)}, likely range {pct(v.range[0])} to {pct(v.range[1])}</text>
            <line x1={X(v.range[0])} x2={X(v.range[1])} y1={y + 42} y2={y + 42} className={`ci ${clear ? "pt-cand" : "pt-ctl"}`} />
            <circle cx={X(v.removed)} cy={y + 42} r={4.5} className={`dot ${clear ? "pt-cand" : "pt-ctl"}`} />
          </g>
        );
      })}
      <text x={x0} y={rh * RIVALS.length + 18} className="t-ax">Dashed line: no gain. Right is better. Grey: too close to call.</text>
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

/** The same ground, as Sentinel-2 saw it and as snow picked out of the picture. */
function SnowPicture() {
  return (
    <figure className="snowpic">
      <div>
        <img src="/sentinel-seen.webp" width={1600} height={1000} alt="Snow on the ridges above a bare valley, seen from space" loading="lazy" />
        <img src="/sentinel-snow.webp" width={1600} height={1000} alt="The same view with the snow marked in coral" loading="lazy" />
      </div>
      <figcaption>High ground on the border of Lesotho and South Africa on 1 June 2018, and the same view with its snow marked. The strict rule called this morning bare. The rule we use now counts it. Contains modified Copernicus Sentinel data 2018.</figcaption>
    </figure>
  );
}

/** Results page: the scores on the development winters. */
export function PracticeScores() {
  const { all, unseen_places: far, recent, sentinel2 } = d.gain;
  const top = d.reliability[d.reliability.length - 1]!;
  return (
    <>
      <Section title={<>First scores, <span className="accent">{d.winters.length} winters</span></>}
        intro={<>How much forecast error the Maloti model removes compared with three rivals. Every winter was graded by a model trained on the others. These are development winters, used to design the model, so only a blind test can confirm them.</>} />
      <section className="section section-flush">
        <Block title="Against each rival" note={<>All three gains are clear across the {d.winters.length} winters together. The satellites are the toughest rival to a forecast, because snow that was there two days ago is often still there.</>}>
          <GainChart part="all" />
          <p className="sub">The model did better in {all.raw_forecast.better}, {all.satellite.better} and {all.no_terrain.better} of {all.satellite.winters} winters, in the same order.</p>
        </Block>
        <Block title="Judged by a sharper eye" note={<>The model learns from MODIS, which sees the ground in 500 m squares. Sentinel-2 sees it in 10 to 20 m squares. The model never learned from it, so it makes a fair referee: {count(d.referee.mornings)} clear site-mornings over {sentinel2.raw_forecast.winters} winters.</>}>
          <GainChart part="sentinel2" />
          <p className="sub">One fault shows up here. The model said {pct(d.referee.said, false)} on average and Sentinel-2 saw snow {pct(d.referee.seen, false)} of the time, so its chances are still too low.</p>
        </Block>
        <Block title="The last four winters" note={<>From 2021 to {LAST} alone. The snow in these winters came and went faster, which makes them harder. Four winters are few, so read these ranges as rough.</>}>
          <GainChart part="recent" />
          <p className="sub">The model did better than NOAA&apos;s forecast in {recent.raw_forecast.better} of the {recent.raw_forecast.winters}.</p>
        </Block>
        <Block title="Places it never saw" note={<>The same test, but the sites were left out of training too, with everything within 15 km of them. This checks that the model isn&apos;t just memorising places.</>}>
          <GainChart part="unseen_places" />
          <p className="sub">Error removed against NOAA&apos;s forecast: {pct(far.raw_forecast.removed, false)}, compared with {pct(all.raw_forecast.removed, false)} at known sites.</p>
        </Block>
        <Block title="Does 30% mean 30%?" note={<>When the model says 30%, does MODIS see snow about 30% of the time? Points on the dashed line mean yes. At its most confident it says {pct(top.forecast, false)}, and snow is seen {pct(top.observed, false)} of the time.</>}>
          <PracticeReliability />
        </Block>
      </section>
      <Section title={<>What counts <span className="accent">as snow</span></>}
        intro={<>The first scores used a strict rule that only counted large, bright snow covers. Checked against Sentinel-2, it found 12% of the snowy mornings. The rule used now finds 77%.</>}>
        <SnowPicture />
        <div className="proof-foot">
          <p>The looser rule makes mistakes too. On 29% of the mornings it calls snowy, Sentinel-2 sees snow on less than 5% of the ground, though usually some.</p>
          <p>Smaller snow covers are more common and easier to forecast, so scores under the two rules can&apos;t be compared directly. Under the strict rule this model removes 27% of the error in NOAA&apos;s forecast.</p>
        </div>
      </Section>
    </>
  );
}

function SnowyWinters() {
  const w = 1000, h = 300, l = 34, top = 24, base = 256, max = Math.max(...d.winters.map((x) => x.snowy));
  const bw = (w - l) / d.winters.length, Y = (v: number) => base - (v / (max * 1.08)) * (base - top);
  return (
    <div className="scroll">
      <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby="sw swd" className="chart chart-wide chart-gains">
        <title id="sw">Snowy site-mornings in each winter</title>
        <desc id="swd">{d.winters.map((x) => `${x.year}: ${x.snowy}`).join(", ")}</desc>
        <line x1={l} x2={w} y1={base} y2={base} className="base" />
        {d.winters.map((x, i) => (
          <g key={x.year}>
            <rect x={l + i * bw + bw * 0.16} y={Y(x.snowy)} width={bw * 0.68} height={base - Y(x.snowy)} className="bar"><title>{`${x.year}: ${x.snowy} snowy site-mornings in ${x.spells} spells`}</title></rect>
            <text x={l + i * bw + bw / 2} y={Y(x.snowy) - 7} textAnchor="middle" className="t-lab">{x.snowy}</text>
            <text x={l + i * bw + bw / 2} y={base + 24} textAnchor="middle" className="t-yr2">{x.year}</text>
          </g>
        ))}
      </svg>
    </div>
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
      <Section title={<>The snow <span className="accent">they were graded on</span></>}
        intro={<>Clear mornings from May to September, {FIRST} to {LAST}, at {d.sites.length} sites, as MODIS on NASA&apos;s Terra satellite saw them. The winter of 2020 is missing because NOAA&apos;s two forecast archives don&apos;t cover it.</>}>
        <dl className="stats stats-4">
          <div><dt>winters</dt><dd>{d.winters.length}</dd></div>
          <div><dt>clear site-mornings graded</dt><dd>{count(CLEAR)}</dd></div>
          <div><dt>of them with snow on the ground</dt><dd>{count(SNOWY)}</dd></div>
          <div><dt>separate spells of snow</dt><dd>{SPELLS}</dd></div>
        </dl>
      </Section>
      <section className="section section-tight">
        <Block title="Some winters bring ten times more" note="Snowy site-mornings in each winter. The best winter had more than ten times the snow of the poorest, which is why the study needs many of them before it can say anything.">
          <SnowyWinters />
        </Block>
        <Block title="Height decides" note="Snowy mornings in every 1,000 clear ones, by height of the site. Snow that lasts to a clear morning is almost entirely a high-ground story.">
          <Bars id="bh" title="Snowy mornings per 1,000 clear mornings, by elevation" rows={bands} />
        </Block>
        <Block title="When it lands" note="All winters together. July and August bring the most snowy mornings.">
          <Bars id="bm" title="Snowy site-mornings by month" rows={MONTHS.map((m, i) => ({ name: m, value: d.months[i]!, text: count(d.months[i]!) }))} />
        </Block>
        <p className="sub source">A morning counts as snowy when snow covers at least {Math.round(d.label.snow_fraction_min * 100)}% of the ground within 3 km (NDSI at least {d.label.ndsi_min}), and as clear when the satellite could see at least {Math.round(d.label.clear_min * 100)}% of it. Snow: MODIS Terra MOD10A1.061, NASA NSIDC. Aqua (MYD10A1.061) is an extra input to the model. Forecasts: NOAA GEFSv12, five members, next day.</p>
      </section>
    </>
  );
}
