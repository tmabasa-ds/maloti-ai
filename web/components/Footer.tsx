import Link from "next/link";
import { SKYLINE, VIEW } from "@/lib/outline";
import { DEM_CREDIT } from "@/lib/dem";
import { HomeLink } from "./HomeLink";

const PAGES = [
  { href: "/", label: "Overview" },
  { href: "/live/", label: "Live" },
  { href: "/evidence/", label: "Results" },
  { href: "/sites/", label: "Sites" },
  { href: "/record/", label: "Method" },
];

const line = "M" + SKYLINE.map(([x, y]) => `${x} ${y}`).join(" ");
const top = SKYLINE.reduce((a, p) => (p[1] < a[1] ? p : a));

/** The footer: the wall’s skyline drawn over the name, then the fine print in four columns. */
export function Footer() {
  return (
    <footer className="foot2">
      <div className="wrap">
        <HomeLink className="f2-mast">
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
        </HomeLink>

        <div className="f2-grid">
          <div className="f2-col f2-about">
            <p className="f2-q">About</p>
            <p>A research model for the chances of fresh snowfall and of snow on the ground tomorrow across the Maloti-Drakensberg, in Lesotho and South Africa. Snow on the ground was tested on 26 winters, two of them in a blind test. The daily run is on trial and will be scored from 1&nbsp;May 2027.</p>
          </div>
          <nav className="f2-col" aria-label="Footer">
            <h2>Pages</h2>
            <ul>{PAGES.map((p) => <li key={p.href}><Link href={p.href}>{p.label}</Link></li>)}</ul>
          </nav>
          <div className="f2-col">
            <h2>Data</h2>
            <ul>
              <li>Forecasts: NOAA GEFSv12, and ECMWF open data (CC BY 4.0)</li>
              <li>Snow: NASA MODIS (MOD10A1, MYD10A1) and NOAA VIIRS</li>
              <li>Snow checks: modified Copernicus Sentinel-2 data, and Landsat from the USGS</li>
              <li>{DEM_CREDIT.replace("Elevation data: ", "Elevation: ")}</li>
              <li>Border: © OpenStreetMap contributors</li>
            </ul>
          </div>
          <div className="f2-col">
            <h2>Please note</h2>
            <p>This is research. It gives no weather warnings and no travel or safety advice. Official warnings come from the South African Weather Service and the Lesotho Meteorological Services.</p>
          </div>
        </div>

        <div className="f2-base">
          <p>A research project by Tiyani Mabasa</p>
          <p><a className="textlink" href="https://github.com/tmabasa-ds/maloti-ai">Code and data on GitHub</a></p>
          <p>No cookies, no tracking.</p>
          <a href="#top" className="f2-up">Back to top <span aria-hidden="true">{"↑"}</span></a>
        </div>
      </div>
    </footer>
  );
}
