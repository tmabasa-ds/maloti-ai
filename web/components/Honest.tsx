import { blind, utc } from "@/lib/blind";
import { SITES, practice } from "@/lib/practice";
import type { MalotiRecord } from "@/lib/types";
import { Orbit } from "./Orbit";
import { Ascent } from "./Ui";

/** The frozen models' SHA-256, set as an 8 by 8 plate. Changing anything in them changes every cell. */
function HashPlate() {
  const h = blind.model_sha256;
  return (
    <figure className="plate">
      <div className="plate-grid" aria-label={`SHA-256 ${h}`}>
        {h.split("").map((ch, i) => (
          <span key={i} style={{ ["--i" as string]: i }}>{ch}</span>
        ))}
      </div>
      <figcaption>
        <span>The frozen model, SHA-256</span>
        <span>Frozen {utc(blind.frozen.utc)}</span>
      </figcaption>
    </figure>
  );
}

export function Honest({ record }: { record: MalotiRecord }) {
  const clear = practice.clear_share;
  return (
    <section className="honest">
      <div className="wrap">
        <div className="split">
          <h2>How we <span className="accent">test it</span></h2>
          <p className="intro">We built the model on {practice.winters.length} past winters. Then we froze it, and it faced two winters whose snow it had never seen. It passed.</p>
        </div>
      </div>
      <Ascent record={record} />

      <article className="chapter wrap">
        <div className="chapter-text">
          <h3>Frozen first</h3>
          <p>This grid is the fingerprint of the model that sat the blind test. Change anything in the model and the whole grid changes. We put it in a <a className="textlink" href={blind.frozen.log}>public log</a> with the rules and the pass mark, before opening either winter.</p>
        </div>
        <HashPlate />
      </article>

      <article className="chapter wrap chapter-orbit">
        <div className="chapter-text">
          <h3>Checked from orbit</h3>
          <p>Each forecast is scored against snow seen by NASA’s MODIS satellites, and again by Sentinel-2 and Landsat, which see far finer detail. We score every morning clear enough to see the ground, about {Math.round(clear * 100)}% of them.</p>
        </div>
        <Orbit sites={SITES} clear={clear} />
      </article>
    </section>
  );
}
