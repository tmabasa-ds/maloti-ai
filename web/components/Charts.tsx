import { label, num, span } from "@/lib/format";
import type { BinRow, Site, StageResult } from "@/lib/types";

const cls = (name: string, r: StageResult) => (name === r.candidate ? "pt-cand" : r.secondary.includes(name) ? "pt-sec" : "pt-ctl");

/** Brier skill against the raw forecast with 95% intervals, one row per model. */
export function ForestChart({ result }: { result: StageResult }) {
  const rows = Object.entries(result.metrics).filter(([n, m]) => m.skill_95pct && m.skill_vs_reference !== undefined && n !== "seasonal");
  const lo = Math.min(0, ...rows.map(([, m]) => m.skill_95pct![0])) - 0.02;
  const hi = Math.max(0, ...rows.map(([, m]) => m.skill_95pct![1])) + 0.02;
  const x0 = 14, x1 = 346, rh = 64;
  const X = (v: number) => x0 + ((v - lo) / (hi - lo)) * (x1 - x0);
  return (
    <svg viewBox={`0 0 360 ${rh * rows.length + 30}`} role="img" aria-labelledby="ft fd" className="chart">
      <title id="ft">Forecast skill against the weather forecast alone, with likely ranges</title>
      <desc id="fd">Each row is a model. The dot is the estimate and the line is the interval. Values right of the dashed line beat the weather forecast alone.</desc>
      {rows.map(([name, m], i) => {
        const y = 10 + i * rh;
        const c = cls(name, result);
        const [a, b] = m.skill_95pct!;
        return (
          <g key={name}>
            <text x={x0} y={y + 12} className="t-lab">{label(name)}</text>
            <text x={x0} y={y + 29} className="t-val">{num(m.skill_vs_reference)}, likely range {span(m.skill_95pct)}</text>
            <line x1={X(0)} x2={X(0)} y1={y + 37} y2={y + 55} className="zero" />
            <line x1={X(a)} x2={X(b)} y1={y + 46} y2={y + 46} className={`ci ${c}`} />
            <circle cx={X(m.skill_vs_reference!)} cy={y + 46} r={4.5} className={`dot ${c}`} />
          </g>
        );
      })}
      <text x={x0} y={rh * rows.length + 22} className="t-ax">Dashed line: no better than the weather forecast. Right is better.</text>
    </svg>
  );
}

/** Predicted probability against observed frequency. Points on the diagonal mean the probabilities can be trusted. */
export function ReliabilityChart({ result }: { result: StageResult }) {
  const size = 340, pad = 36, plot = size - 2 * pad, legendH = 62;
  const X = (v: number) => pad + v * plot;
  const Y = (v: number) => size - pad - v * plot;
  const series = ([[result.reference, "pt-ctl"], ["weather_only", "pt-sec"], [result.candidate, "pt-cand"]] as const)
    .map(([name, c]) => ({ name, c, pts: result.reliability.filter((r) => r.model === name) }))
    .filter((s) => s.pts.length > 0);
  return (
    <svg viewBox={`0 0 ${size} ${size + legendH}`} role="img" aria-labelledby="rt rd" className="chart">
      <title id="rt">Stated chance of snow against how often snow was seen</title>
      <desc id="rd">Points on the diagonal mean predicted probabilities match what happened.</desc>
      <rect x={pad} y={pad} width={plot} height={plot} className="frame" />
      <line x1={X(0)} y1={Y(0)} x2={X(1)} y2={Y(1)} className="zero" />
      {[0, 0.5, 1].map((v) => (
        <g key={v}>
          <text x={X(v)} y={size - pad + 16} textAnchor="middle" className="t-ax">{v}</text>
          <text x={pad - 8} y={Y(v) + 4} textAnchor="end" className="t-ax">{v}</text>
        </g>
      ))}
      {series.map((s, i) => {
        const ly = size + 10 + i * 18;
        return (
          <g key={s.name}>
            <line x1={pad} x2={pad + 18} y1={ly} y2={ly} className={`line ${s.c}`} />
            <circle cx={pad + 9} cy={ly} r={3} className={`dot ${s.c}`} />
            <text x={pad + 26} y={ly + 4} className="t-ax">{label(s.name)}</text>
            <polyline points={s.pts.map((r) => `${X(r.mean_p).toFixed(1)},${Y(r.event_rate).toFixed(1)}`).join(" ")} className={`line ${s.c}`} />
            {s.pts.map((r, j) => (
              <circle key={j} cx={X(r.mean_p)} cy={Y(r.event_rate)} r={3} className={`dot ${s.c}`}>
                <title>{`${label(s.name)}: predicted ${r.mean_p.toFixed(2)}, observed ${r.event_rate.toFixed(2)}, n ${r.n}`}</title>
              </circle>
            ))}
          </g>
        );
      })}
      <text x={size / 2} y={size - 4} textAnchor="middle" className="t-ax">Stated chance</text>
      <text x={10} y={size / 2} textAnchor="middle" className="t-ax" transform={`rotate(-90 10 ${size / 2})`}>How often snow was seen</text>
    </svg>
  );
}

/** Share of site-days that are usable, by forecast snowfall band. */
export function BinsChart({ rows }: { rows: BinRow[] }) {
  const rh = 44, x0 = 14, x1 = 346;
  return (
    <svg viewBox={`0 0 360 ${rh * rows.length + 6}`} role="img" aria-labelledby="bt" className="chart">
      <title id="bt">Share of mornings clear enough to grade, by forecast snowfall</title>
      {rows.map((r, i) => {
        const y = 4 + i * rh;
        const share = r.eligible_share ?? 0;
        return (
          <g key={r.forecast_snowfall_bin}>
            <text x={x0} y={y + 12} className="t-lab">Forecast {r.forecast_snowfall_bin} cm</text>
            <text x={x1} y={y + 12} textAnchor="end" className="t-val">{Math.round(share * 100)}% of {r.rows.toLocaleString("en-GB")} clear</text>
            <rect x={x0} y={y + 20} width={x1 - x0} height={8} className="track" />
            <rect x={x0} y={y + 20} width={(x1 - x0) * share} height={8} className="fill" />
          </g>
        );
      })}
    </svg>
  );
}

/** A plain map of the sampling sites: position from coordinates, shade from elevation, size from development snow days. */
export function SitesMap({ sites }: { sites: Site[] }) {
  const lons = sites.map((s) => s.longitude), lats = sites.map((s) => s.latitude), elev = sites.map((s) => s.elevation_m);
  const w = 340, h = 450, pad = 40, band = 44;
  const k = Math.cos(((lats.reduce((a, b) => a + b, 0) / lats.length) * Math.PI) / 180);
  const minLon = Math.min(...lons), maxLat = Math.max(...lats);
  const dx = (Math.max(...lons) - minLon) * k || 1;
  const dy = maxLat - Math.min(...lats) || 1;
  const sc = Math.min((w - 2 * pad) / dx, (h - 2 * pad - band) / dy);
  const ox = (w - dx * sc) / 2, oy = (h - band - dy * sc) / 2;
  const emin = Math.min(...elev), emax = Math.max(...elev);
  const top = Math.max(...sites.map((s) => s.development_events ?? 0)) || 1;
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-labelledby="mt md" className="chart map">
      <title id="mt">Sampling sites</title>
      <desc id="md">Each circle is a site. Darker means higher ground. Larger means more snow days in the development year.</desc>
      {sites.map((s) => {
        const e = s.development_events ?? 0;
        const x = ox + (s.longitude - minLon) * k * sc;
        const y = oy + (maxLat - s.latitude) * sc;
        const t = emax === emin ? 0.5 : (s.elevation_m - emin) / (emax - emin);
        const r = 6 + 12 * Math.sqrt(e / top);
        return (
          <g key={s.site_id}>
            <circle cx={x} cy={y} r={r} className="site" style={{ fillOpacity: 0.35 + 0.65 * t }}>
              <title>{`${s.site_id}: ${Math.round(s.elevation_m)} m, ${e} development snow site-days`}</title>
            </circle>
            <text x={x + r + 4} y={y + 4} className="t-ax">{s.site_id}</text>
          </g>
        );
      })}
      <text x={pad} y={h - 22} className="t-ax">Darker is higher ground ({Math.round(emin)} to {Math.round(emax)} m).</text>
      <text x={pad} y={h - 6} className="t-ax">Larger is more snow days in the development year.</text>
    </svg>
  );
}
