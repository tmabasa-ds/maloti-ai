import type { Metadata } from "next";
import { BinsChart } from "@/components/Charts";
import { RidgeMap } from "@/components/RidgeMap";
import { Block, PageHead, Section } from "@/components/Ui";
import { record } from "@/lib/record";
import { country } from "@/lib/border";

export const metadata: Metadata = { title: "Sites" };

export default function Sites() {
  const fs = record.audit.forecast_snowfall;
  const elev = record.sites.map((s) => s.elevation_m);
  const inLs = record.sites.filter((s) => country(s.latitude, s.longitude) === "Lesotho").length;
  const inZa = record.sites.length - inLs;
  return (
    <div className="wrap">
      <PageHead title={<>Where we <span className="accent">watch</span> the snow</>}>
        {record.sites.length
          ? `${record.sites.length} fixed sites across the Maloti-Drakensberg, ${inLs} in Lesotho and ${inZa} in South Africa, from ${Math.round(Math.min(...elev))} m to ${Math.round(Math.max(...elev))} m. Each one is checked against the satellite every clear morning.`
          : "The site list appears once the practice year has been analysed."}
      </PageHead>
      {record.sites.length > 0 && (
        <section className="section">
          <figure className="mapfig reveal">
            <RidgeMap sites={record.sites} />
            <figcaption>
              The Maloti-Drakensberg, drawn as one line per east&ndash;west slice of real elevation data. The dashed line is the border between Lesotho and South Africa, which runs along the top of the escarpment in the east. Larger dots saw more snow in the practice year.
            </figcaption>
          </figure>
          <Block title="The sites" note="An illustrative set of sites, not a random sample of the region.">
            <div className="scroll">
              <table>
                <thead><tr><th>Site</th><th>Country</th><th className="num">Latitude</th><th className="num">Longitude</th><th className="num">Elevation</th><th className="num">Snow days, practice year</th></tr></thead>
                <tbody>
                  {record.sites.map((s) => (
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
          </Block>
        </section>
      )}
      {fs && (
        <Section title={<>Clouds hide <span className="accent">the storms</span></>} intro="Satellites only see snow through clear sky. Storm days are often cloudy, so the study mostly grades the snow that lies after a storm.">
          <Block><BinsChart rows={fs} /></Block>
        </Section>
      )}
    </div>
  );
}
