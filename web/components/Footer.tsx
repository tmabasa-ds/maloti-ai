import Link from "next/link";
import { SKYLINE, VIEW } from "@/lib/outline";
import { DEM_CREDIT } from "@/lib/dem";
import { record } from "@/lib/record";

const PAGES = [
  { href: "/", label: "Overview" },
  { href: "/live/", label: "Live" },
  { href: "/evidence/", label: "Results" },
  { href: "/sites/", label: "Sites" },
  { href: "/record/", label: "Method" },
];

const line = "M" + SKYLINE.map(([x, y]) => `${x} ${y}`).join(" ");
const top = SKYLINE.reduce((a, p) => (p[1] < a[1] ? p : a));

/** The footer: the wall's skyline drawn over the name, then the fine print in four columns. */
export function Footer() {
  const built = new Date(record.generated_utc).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  return (
    <footer className="foot2">
      <div className="wrap">
        <div className="f2-mast">
          <div className="f2-skywrap">
          <svg className="f2-sky" viewBox={`0 3 ${VIEW.w} 17`} preserveAspectRatio="none" aria-hidden="true">
            <defs>
              <linearGradient id="f2g" x1="0" x2="1" y1="0" y2="0">
                <stop offset="0" stopColor="#ff8a5c" stopOpacity=".25" />
                <stop offset=".55" stopColor="#ff8a5c" />
                <stop offset="1" stopColor="#ff5f7e" />
              </linearGradient>
            </defs>
            <path d={line} fill="none" stroke="url(#f2g)" strokeWidth="1.4" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
          </svg>
          <span className="f2-peak" style={{ left: `${top[0]}%`, top: `${((top[1] - 3) / 17) * 100}%` }} aria-hidden="true" />
          </div>
          <p className="f2-word">Maloti Earth</p>
        </div>

        <div className="f2-grid">
          <div className="f2-col f2-about">
            <p className="f2-q">Will snow be lying tomorrow?</p>
            <p>A research model for the chance of snow lying on the ground tomorrow morning across the Maloti-Drakensberg, in Lesotho and South Africa. So far it has been tested on past winters. A daily run is being rehearsed, and is scored from 1 May 2027.</p>
          </div>
          <nav className="f2-col" aria-label="Footer">
            <h2>Pages</h2>
            <ul>{PAGES.map((p) => <li key={p.href}><Link href={p.href}>{p.label}</Link></li>)}</ul>
          </nav>
          <div className="f2-col">
            <h2>Data</h2>
            <ul>
              <li>Forecasts: NOAA GEFSv12 (open data)</li>
              <li>Snow: NASA MODIS daily snow cover (MOD10A1, MYD10A1)</li>
              <li>Snow checks: Copernicus Sentinel-2 and USGS Landsat</li>
              <li>{DEM_CREDIT.replace("Elevation data: ", "Elevation: ")}</li>
              <li>Border: Natural Earth</li>
            </ul>
          </div>
          <div className="f2-col">
            <h2>Read this first</h2>
            <p>This is research. It gives no weather warnings and no travel or safety advice. Official warnings come from the South African Weather Service and the Lesotho Meteorological Services.</p>
          </div>
        </div>

        <div className="f2-base">
          <p>An Akili Tech research project</p>
          <p>Study record {record.maloti_version}, built {built}. No cookies, no tracking.</p>
          <a href="#top" className="f2-up">Back to top <span aria-hidden="true">{"↑"}</span></a>
        </div>
      </div>
    </footer>
  );
}
