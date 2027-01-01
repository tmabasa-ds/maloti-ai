import type { Metadata } from "next";
import Link from "next/link";
import { Block, PageHead } from "@/components/Ui";
import { blind, utc } from "@/lib/blind";
import { practice } from "@/lib/practice";

const DATA: [string, string][] = [
  ["Weather forecast", "GEFSv12, the ensemble forecast of NOAA, the US weather agency, five members: snowfall, temperature, wind and moisture for the next day"],
  ["Satellite images", "MODIS on Terra and Aqua for the past winters, and VIIRS on NOAA-20 and NOAA-21 for the live run"],
  ["Terrain", "Height, slope and the direction each site faces, from the SRTM elevation survey"],
  ["Judges", "Copernicus Sentinel-2 first, then our own satellite snow record and USGS Landsat"],
  ["Rival forecasts", "NOAA’s, and that of ECMWF, the European weather centre, both taught the same terrain"],
];

export const metadata: Metadata = { title: "Method", description: "How the Maloti Earth snow model is made: its data, the model, how it is scored, and the blind test on the winters of 2025 and 2026." };

export default function RecordPage() {
  return (
    <div className="wrap">
      <PageHead title="Method">
        How the model is made, what it learns from, and how it is scored.
      </PageHead>
      <section className="section">
      <Block title="The question" note="There are two. Does a model that uses the terrain give a better chance of snow on the ground tomorrow morning than the weather forecast, or the latest satellite image, alone? And does it give a better chance that fresh snow will fall?" />
      <Block title="Inputs">
        <div className="scroll">
          <table>
            <tbody>{DATA.map(([what, from]) => <tr key={what}><td>{what}</td><td>{from}</td></tr>)}</tbody>
          </table>
        </div>
      </Block>
      <Block title="The model" note="Boosted decision trees, a standard method for learning from many measurements at once.">
        <p className="sub">For each site the model looks at tomorrow’s forecast, the last five days of satellite readings, how much snow was left and how fast it melts, what sites at the same height show, and the terrain. It then gives one number: the chance of snow on at least {Math.round(practice.label.snow_fraction_min * 100)}% of the ground within 3 km. A morning counts only when satellites could see at least {Math.round(practice.label.clear_min * 100)}% of that ground.</p>
      </Block>
      <Block title="The snow map" note="The same model, asked about the ground between the sites.">
        <p className="sub">The model knows a site only by its height, slope, direction, weather and satellite images, never by name, so it can be asked about any place. It gives a chance every 2.6 km. A second step then works out which 500 m squares hold the snow, from the terrain, the weather and what the VIIRS satellites last saw there. It learned from Sentinel-2 images of 2022 to 2024. The <Link href="/map/" className="textlink">map</Link> shows both steps together. For two and three days ahead, both steps were taught again at each lead, on winters up to 2024.</p>
      </Block>
      <Block title="The snowfall model" note="A second model, for fresh snow.">
        <p className="sub">For each day it estimates the chance that snow falls, and then the chance that the snow is still there when a satellite next has a clear view. It reads NOAA’s and ECMWF’s forecasts, including temperature, moisture and wind high above the mountains, and learns a small adjustment for each site.</p>
      </Block>
      <Block title="How it is scored" note="We use the Brier score, the standard measure for forecasts given as chances. It is lowest when the chances are both confident and right.">
        <p className="sub">A model is always scored on winters it did not learn from. From the third round of experiments onward, the rules were written down before any score was read. The 95% ranges show how far a score could move with a different sample of weather. For the blind test they come from redrawing whole weeks 2,000 times.</p>
      </Block>
      <Block title="The blind test" note={<>The winters of 2025 and 2026 were held back until the end. The question, the pass mark, the model and the code were written down and frozen first, and <a className="textlink" href={blind.frozen.log}>logged in a public record</a>. Then both winters were opened and scored once. The model passed.</>}>
        <p className="sub">The pass mark: clearly beat NOAA’s forecast with the terrain, and the satellites alone, over both winters together, on our own snow record and again with Sentinel-2 as the judge.</p>
      </Block>
      <Block title="The live run" note={<>Every afternoon the model gives the next morning’s chances, and each file is logged in public before the snow is seen. It is a trial run until it is scored, from 1 May to 30 September 2027, under rules set in advance.</>}>
        <p className="sub">The blind test used the Terra and Aqua satellites. Terra stopped making new observations in December 2026, so the live run uses NOAA-20 and NOAA-21, with a separate model trained for them.</p>
      </Block>
      <Block title="Records">
        <details>
          <summary>When each test was opened</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>Time (UTC)</th><th>Event</th><th>Test</th></tr></thead>
              <tbody>
                <tr><td>{utc(blind.frozen.utc)}</td><td>Model, rules and code frozen</td><td>Winters 2025 and 2026</td></tr>
                <tr><td>{utc(blind.opened.utc)}</td><td>Opened and scored once</td><td>Winters 2025 and 2026</td></tr>
              </tbody>
            </table>
          </div>
        </details>
        <details>
          <summary>Data fingerprints</summary>
          <div className="scroll">
            <table>
              <thead><tr><th>File</th><th>SHA-256, first 16 characters</th></tr></thead>
              <tbody>
                <tr><td>Models of the blind test</td><td className="mono">{blind.model_sha256.slice(0, 16)}</td></tr>
              </tbody>
            </table>
          </div>
        </details>
      </Block>
      <Block title="Scope">
        <ul className="plain">
          <li>The models forecast whether fresh snow falls, and whether snow is lying, at {practice.sites.length} mountain sites, as seen from space. They do not forecast snow depth or road conditions.</li>
          <li>All the judges so far are satellites. Checks from the ground are still to come.</li>
          <li>This is research, not travel or safety advice.</li>
        </ul>
      </Block>
      </section>
    </div>
  );
}
