import { Block, Section } from "@/components/Ui";
import { MONTHS, seasons as data, type Seasons } from "@/lib/seasons";

const fmt = (n: number) => n.toLocaleString("en-GB");

/** Snowy site-mornings per winter at the study label, against the 30 a test season needs. */
export function WintersChart({ d }: { d: Seasons }) {
  const s = d.seasons, need = d.power_min_events;
  const w = 440, h = 270, l = 26, r = 6, top = 26, base = 206;
  const top_v = Math.max(need, ...s.map((x) => x.events)) * 1.15;
  const bw = (w - l - r) / s.length;
  const Y = (v: number) => base - (v / top_v) * (base - top);
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby="wt wd" className="chart chart-winters">
      <title id="wt">Snowy site-mornings in each winter, 2016 to 2024</title>
      <desc id="wd">{s.map((x) => `${x.year}: ${x.events}`).join(", ")}. A test season needs {need}.</desc>
      {[0, 10, 20, 30].map((v) => (
        <g key={v}>
          <line x1={l} x2={w - r} y1={Y(v)} y2={Y(v)} className={v === 0 ? "base" : "grid"} />
          <text x={l - 8} y={Y(v) + 3} textAnchor="end" className="t-ax">{v}</text>
        </g>
      ))}
      <line x1={l} x2={w - r} y1={Y(need)} y2={Y(need)} className="need" />
      <text x={w - r} y={Y(need) - 7} textAnchor="end" className="t-need">{need} needed to judge one test season</text>
      {s.map((x, i) => {
        const x0 = l + i * bw + bw * 0.2, bwi = bw * 0.6;
        const ok = x.events >= need;
        return (
          <g key={x.year}>
            <rect x={x0} y={Y(x.events)} width={bwi} height={Math.max(base - Y(x.events), x.events ? 1 : 0)} className={ok ? "bar bar-ok" : "bar"}>
              <title>{`${x.year}: ${x.events} snowy site-mornings on ${x.event_dates} days, ${fmt(x.clear)} clear site-mornings`}</title>
            </rect>
            {Math.abs(Y(x.events) - Y(need)) < 16 && x.events < need
              ? <text x={x0 + bwi / 2} y={Y(x.events) + 16} textAnchor="middle" className="t-lab t-in">{x.events}</text>
              : <text x={x0 + bwi / 2} y={Y(x.events) - 7} textAnchor="middle" className="t-lab">{x.events}</text>}
            <text x={x0 + bwi / 2} y={base + 20} textAnchor="middle" className="t-yr">{x.year}</text>
            <text x={x0 + bwi / 2} y={base + 40} textAnchor="middle" className="t-ax">{x.events_ndsi10}</text>
          </g>
        );
      })}
      
    </svg>
  );
}

/** Each site down the side, highest first; each winter across. Brighter cells held snow on more clear mornings. */
export function SiteGrid({ d }: { d: Seasons }) {
  const years = d.seasons.map((s) => s.year);
  const sites = [...d.sites].sort((a, b) => b.elevation_m - a.elevation_m);
  const top = Math.max(1, ...sites.flatMap((s) => Object.values(s.events)));
  const l = 104, cw = 52, ch = 24, head = 22, w = l + cw * years.length + 52;
  const h = head + ch * sites.length + 8;
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby="gt gd" className="chart chart-wide grid-chart">
      <title id="gt">Snowy mornings by site and winter</title>
      <desc id="gd">Rows are sites from highest to lowest; columns are winters 2016 to 2024; the last column is the total.</desc>
      {years.map((y, j) => <text key={y} x={l + j * cw + cw / 2} y={14} textAnchor="middle" className="t-ax">{y}</text>)}
      <text x={l + years.length * cw + 26} y={14} textAnchor="middle" className="t-ax">All</text>
      {sites.map((s, i) => {
        const y = head + i * ch;
        const total = years.reduce((a, yr) => a + (s.events[yr] ?? 0), 0);
        return (
          <g key={s.site_id}>
            <text x={0} y={y + 16} className="t-lab">{s.site_id}</text>
            <text x={l - 10} y={y + 16} textAnchor="end" className="t-ax">{fmt(s.elevation_m)} m</text>
            {years.map((yr, j) => {
              const v = s.events[yr] ?? 0;
              return (
                <g key={yr}>
                  <rect x={l + j * cw + 2} y={y + 2} width={cw - 4} height={ch - 4} rx={2} className={v ? "cell cell-on" : "cell"}
                    style={v ? { fillOpacity: 0.2 + 0.8 * Math.sqrt(v / top) } : undefined}>
                    <title>{`${s.site_id}, ${yr}: ${v} snowy mornings`}</title>
                  </rect>
                  {v > 0 && <text x={l + j * cw + cw / 2} y={y + 16} textAnchor="middle" className={v / top > 0.45 ? "t-cell t-cell-dark" : "t-cell"}>{v}</text>}
                </g>
              );
            })}
            <text x={l + years.length * cw + 26} y={y + 16} textAnchor="middle" className="t-lab">{total}</text>
          </g>
        );
      })}
    </svg>
  );
}

/** Totals across all nine winters for each month of the season. */
export function MonthChart({ d }: { d: Seasons }) {
  const tot = MONTHS.map((_, i) => d.seasons.reduce((a, s) => a + (s.by_month[String(5 + i)] ?? 0), 0));
  const max = Math.max(1, ...tot), x0 = 78, x1 = 390, rh = 34;
  return (
    <svg viewBox={`0 0 420 ${rh * MONTHS.length + 8}`} role="img" aria-labelledby="mt2" className="chart chart-months">
      <title id="mt2">Snowy site-mornings by month, all winters together</title>
      {MONTHS.map((m, i) => {
        const y = 6 + i * rh;
        const bw = ((x1 - x0) * tot[i]!) / max;
        return (
          <g key={m}>
            <text x={0} y={y + 18} className="t-lab">{m}</text>
            <rect x={x0} y={y + 7} width={x1 - x0} height={14} className="track" />
            <rect x={x0} y={y + 7} width={bw} height={14} className="bar" />
            <text x={x0 + bw + 8} y={y + 18} className="t-val">{tot[i]}</text>
          </g>
        );
      })}
    </svg>
  );
}

/** One square per season-month: filled when the archived ECMWF forecasts for it are in hand. */
export function ForecastProgress({ d }: { d: Seasons }) {
  const f = d.forecasts;
  if (!f) return null;
  const years = d.seasons.map((s) => s.year).filter((y) => Object.keys(f.months).some((k) => k.startsWith(String(y))));
  const l = 52, cw = 62, ch = 30, head = 20;
  return (
    <svg viewBox={`0 0 ${l + cw * MONTHS.length} ${head + ch * years.length + 4}`} role="img" aria-labelledby="pt pd" className="chart chart-mid">
      <title id="pt">Archived forecasts downloaded, by winter and month</title>
      <desc id="pd">{f.months_in} of {f.months_total} season-months are in.</desc>
      {MONTHS.map((m, j) => <text key={m} x={l + j * cw + cw / 2} y={12} textAnchor="middle" className="t-ax">{m.slice(0, 3)}</text>)}
      {years.map((y, i) => (
        <g key={y}>
          <text x={0} y={head + i * ch + 19} className="t-lab">{y}</text>
          {MONTHS.map((m, j) => {
            const on = f.months[`${y}-${String(5 + j).padStart(2, "0")}`];
            return <rect key={m} x={l + j * cw + 3} y={head + i * ch + 3} width={cw - 6} height={ch - 6} rx={2} className={on ? "cell cell-done" : "cell cell-wait"}><title>{`${m} ${y}: ${on ? "forecasts in" : "waiting at ECMWF"}`}</title></rect>;
          })}
        </g>
      ))}
    </svg>
  );
}

/** The nine development winters: what the satellite saw, and how far the forecast scoring has got. */
export function Winters() {
  const d = data;
  const total = d.seasons.reduce((a, s) => a + s.events, 0);
  const clear = d.seasons.reduce((a, s) => a + s.clear, 0);
  const days = d.seasons.reduce((a, s) => a + s.event_dates, 0);
  const enough = d.seasons.filter((s) => s.events >= d.power_min_events).map((s) => s.year);
  const first = d.seasons[0]!.year, last = d.seasons[d.seasons.length - 1]!.year;
  const f = d.forecasts;
  return (
    <>
      <Section title={<>Nine winters <span className="accent">from orbit</span></>}
        intro={<>Every clear morning from May to September, {first} to {last}, at {d.sites.length} sites, as the MODIS satellite saw it. These are the practice years the models learn from. The test seasons stay sealed.</>}>
        <dl className="stats stats-4">
          <div><dt>snowy site-mornings</dt><dd>{total}</dd></div>
          <div><dt>days with snow at one site or more</dt><dd>{days}</dd></div>
          <div><dt>clear site-mornings graded</dt><dd>{fmt(clear)}</dd></div>
          <div><dt>winters with the {d.power_min_events} a test needs</dt><dd>{enough.length} of {d.seasons.length}</dd></div>
        </dl>
      </Section>
      <section className="section section-tight">
        <Block title="Snow comes in a few big winters" note={<>
            {enough.length ? `Only ${enough.join(" and ")} cleared the bar of ${d.power_min_events}.` : `No winter cleared the bar of ${d.power_min_events}.`} Most winters bring fewer than ten snowy mornings at our sites, so a single test season will often be too thin to judge. That is the main risk to the study, and it is shown here before any test season is opened.
          </>}>
          <WintersChart d={d} />
          <p className="sub">Grey figures under each year: the same winter with the looser label (NDSI at least 0.1), the planned sensitivity check.</p>
        </Block>
        <Block title="Where it lands" note={<>Sites from highest to lowest. Snow that lasts to a clear morning is mostly a high-ground story, which is the idea the terrain model tests.</>}>
          <div className="scroll"><SiteGrid d={d} /></div>
        </Block>
        <Block title="When it lands" note={<>All nine winters together. Most snowy mornings fall in late winter.</>}>
          <MonthChart d={d} />
        </Block>
        {f && (
          <Block title="Scoring the forecasts" note={<>
              To grade the forecasts on these winters we need the forecasts ECMWF actually issued then. They come off tape through a shared queue, slowly. {f.months_in} of {f.months_total} months are in. No skill score for these winters is published until every month is in, so nothing here is cherry-picked.
            </>}>
            <ForecastProgress d={d} />
            <p className="sub">Last checked {f.checked_utc.replace("T", " ").slice(0, 16)} UTC. Squares cover {first} to {last - 1}; the {last} forecasts are fetched with the final run.</p>
          </Block>
        )}
        <p className="sub source">Snow label: NDSI at least {d.label.ndsi_min} on at least {Math.round(d.label.snow_fraction_min * 100)}% of the site, mornings at least {Math.round(d.label.clear_min * 100)}% clear. Source: {d.label.source}. Study plan v{d.protocol_version}.</p>
      </section>
    </>
  );
}
