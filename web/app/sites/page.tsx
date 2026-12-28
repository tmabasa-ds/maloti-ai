import type { Metadata } from "next";
import { BinsChart } from "@/components/Charts";
import { RidgeMap } from "@/components/RidgeMap";
import { Block, PageHead, Section } from "@/components/Ui";
import { record } from "@/lib/record";
import { country } from "@/lib/border";
import type { Site } from "@/lib/types";
import { FIRST, LAST, SITES } from "@/lib/practice";

export const metadata: Metadata = { title: "Sites" };

function SiteTable({ sites }: { sites: Site[] }) {
  return (
    <div className="scroll">
      <table>
        <thead><tr><th>Site</th><th>Country</th><th className="num">Latitude</th><th className="num">Longitude</th><th className="num">Elevation</th><th className="num">Snowy mornings</th></tr></thead>
        <tbody>
          {sites.map((s) => (
            <tr key={s.site_id}>
              <td>{s.site_id}</td>
              <td>{country(s.latitude, s.longitude)}</td>
              <td className="num">{s.latitude.toFixed(3).replace("-", "\u2212")}</td>
              <td className="num">{s.longitude.toFixed(3).replace("-", "\u2212")}</td>
              <td className="num">{Math.round(s.elevation_m)} m</td>
              <td className="num">{s.development_events ?? "n/a"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function Sites() {
  const fs = record.audit.forecast_snowfall;
  const sites = [...SITES].sort((a, b) => b.elevation_m - a.elevation_m);
  const elev = sites.map((s) => s.elevation_m);
  const inLs = sites.filter((s) => country(s.latitude, s.longitude) === "Lesotho").length;
  const inZa = sites.length - inLs;
  return (
    <div className="wrap">
      <PageHead title={<>Where we <span className="accent">watch</span> the snow</>}>
        {`${sites.length} fixed sites across the Maloti-Drakensberg, ${inLs} in Lesotho and ${inZa} in South Africa, from ${Math.round(Math.min(...elev))} m to ${Math.round(Math.max(...elev))} m. Each one is checked against the satellite on every clear morning of the development winters.`}
      </PageHead>
      <section className="section">
        <figure className="mapfig reveal">
          <RidgeMap sites={SITES} />
          <figcaption>
            The Maloti-Drakensberg, drawn as one line per east&ndash;west slice of real elevation data. The dashed line is the border between Lesotho and South Africa, which runs along the top of the escarpment in the east. Larger dots saw more snow in the development winters.
          </figcaption>
        </figure>
        <Block title="The sites" note={`Highest first. The first 20 were laid out on a grid. The other 77 were chosen by height alone, above 2,500 m, without looking at snow. Snowy mornings are totals from ${FIRST} to ${LAST}.`}>
          <SiteTable sites={sites.slice(0, 12)} />
          <details>
            <summary>The other {sites.length - 12} sites</summary>
            <SiteTable sites={sites.slice(12)} />
          </details>
        </Block>
      </section>
      {fs && (
        <Section title={<>Clouds hide <span className="accent">the storms</span></>} intro="Satellites only see snow through clear sky. Storm days are often cloudy, so the study mostly grades the snow that lies after a storm. Shown here for 2024, at the first 20 sites.">
          <Block><BinsChart rows={fs} /></Block>
        </Section>
      )}
    </div>
  );
}
