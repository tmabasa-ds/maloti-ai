import { SITES, practice } from "@/lib/practice";
import type { MalotiRecord } from "@/lib/types";
import { Orbit } from "./Orbit";
import { Ascent } from "./Ui";

const when = (utc: string) => {
  const d = new Date(utc);
  const day = d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  return `${day}, ${utc.slice(11, 16)} UTC`;
};

/** The locked plan's SHA-256, set as an 8 by 8 plate. Changing one comma changes every cell. Means nothing before the lock, so it is not shown until then. */
function HashPlate({ plan, locked }: { plan: MalotiRecord["protocol"]; locked: string }) {
  const h = plan.sha256;
  return (
    <figure className="plate">
      <div className="plate-grid" aria-label={`SHA-256 ${h}`}>
        {h.split("").map((ch, i) => (
          <span key={i} style={{ ["--i" as string]: i }}>{ch}</span>
        ))}
      </div>
      <figcaption>
        <span>Study plan v{plan.version}, SHA-256</span>
        <span>Locked {when(locked)}</span>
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
          <h2>How we stop ourselves bending the answer</h2>
          <p className="intro">So far the model, its rivals and our definition of snow have all changed as we learned from {practice.winters.length} past winters. That has to stop. The rules get locked, and then the model faces two winters whose snow it has never seen. Nothing is locked yet.</p>
        </div>
      </div>
      <Ascent record={record} />

      {record.lock.state === "valid" && record.lock.frozen_utc && (
        <article className="chapter wrap">
          <div className="chapter-text">
            <h3>Written down first</h3>
            <p>The question, the models and the pass mark are in one written plan, and this grid is its fingerprint. Change a single comma and the whole grid changes, so nobody can quietly move the goalposts.</p>
          </div>
          <HashPlate plan={record.protocol} locked={record.lock.frozen_utc} />
        </article>
      )}

      <article className="chapter wrap chapter-orbit">
        <div className="chapter-text">
          <h3>Checked from orbit</h3>
          <p>Each forecast is graded against snow read from NASA’s MODIS satellites, and checked again by Landsat and Sentinel-2, which see far finer detail. Cloud hides the ground, so a site only counts on a clear morning, about {Math.round(clear * 100)}% of the time.</p>
        </div>
        <Orbit sites={SITES} clear={clear} />
      </article>
    </section>
  );
}
