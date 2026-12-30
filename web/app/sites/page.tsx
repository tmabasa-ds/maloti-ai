import type { Metadata } from "next";
import { RidgeMap } from "@/components/RidgeMap";
import { Snowiest } from "@/components/Snowiest";
import { Block, PageHead } from "@/components/Ui";
import { country } from "@/lib/border";
import { count } from "@/lib/format";
import type { Site } from "@/lib/types";
import { FIRST, LAST, SITES } from "@/lib/practice";

export const metadata: Metadata = { title: "Sites", description: "The 97 mountain sites the snow forecast covers in Lesotho and South Africa: where they are, how high they are and how often satellites saw snow there." };

function SiteTable({ sites }: { sites: Site[] }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Site</th><th>Country</th><th className="num">Elevation</th><th className="num">Snowy mornings</th><th className="num">Latitude</th><th className="num">Longitude</th></tr></thead>
        <tbody>
          {sites.map((s) => (
            <tr key={s.site_id}>
              <td>{s.site_id}</td>
              <td>{country(s.latitude, s.longitude)}</td>
              <td className="num">{count(Math.round(s.elevation_m))} m</td>
              <td className="num">{s.development_events ?? "n/a"}</td>
              <td className="num">{s.latitude.toFixed(1).replace("-", "\u2212")}°</td>
              <td className="num">{s.longitude.toFixed(1)}°</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Sites() {
  const sites = [...SITES].sort((a, b) => b.elevation_m - a.elevation_m);
  const elev = sites.map((s) => s.elevation_m);
  const inLs = sites.filter((s) => country(s.latitude, s.longitude) === "Lesotho").length;
  const inZa = sites.length - inLs;
  return (
    <div className="wrap">
      <PageHead title="Sites">
        {`${sites.length} fixed sites across the Maloti-Drakensberg, ${inLs} in Lesotho and ${inZa} in South Africa, from ${count(Math.round(Math.min(...elev)))} m to ${count(Math.round(Math.max(...elev)))} m. Satellites check each one on every clear morning.`}
      </PageHead>
      <section className="section">
        <Snowiest />
        <figure className="mapfig reveal">
          <RidgeMap sites={SITES} />
          <figcaption>
            The Maloti-Drakensberg, drawn as one line per east&ndash;west slice of real elevation data. Lesotho is in warm colours and South Africa in blue. The border between them runs along the top of the escarpment in the east. A larger dot means more snowy mornings from {FIRST} to {LAST}.
          </figcaption>
        </figure>
        <Block title="The sites" note={`Highest first. The 20 sites with names starting with M were laid out on a grid. The 77 starting with H were chosen by height alone, above 2,500\u00a0m. Snowy mornings are totals for the winters ${FIRST} to ${LAST}, without 2020.`}>
          <SiteTable sites={sites.slice(0, 12)} />
          <details>
            <summary>The other {sites.length - 12} sites</summary>
            <SiteTable sites={sites.slice(12)} />
          </details>
        </Block>
      </section>
    </div>
  );
}
