import type { MalotiRecord } from "@/lib/types";
import { Orbit } from "./Orbit";

const when = (utc?: string) => {
  if (!utc) return "";
  const d = new Date(utc);
  const day = d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  return `${day}, ${utc.slice(11, 16)} UTC`;
};

/** The protocol's SHA-256, set as an 8 by 8 plate. Changing one comma changes every cell. */
function HashPlate({ record }: { record: MalotiRecord }) {
  const h = record.protocol.sha256;
  return (
    <figure className="plate">
      <div className="plate-grid" aria-label={`SHA-256 ${h}`}>
        {h.split("").map((ch, i) => (
          <span key={i} style={{ ["--i" as string]: i }}>{ch}</span>
        ))}
      </div>
      <figcaption>
        <span>Study plan v{record.protocol.version}, SHA-256</span>
        <span>{record.lock.frozen_utc ? `Locked ${when(record.lock.frozen_utc)}` : "Not locked yet"}</span>
      </figcaption>
    </figure>
  );
}

/** Each season as a seal on one rail: training is open, test seasons are opened once and logged. */
function Seasons({ record }: { record: MalotiRecord }) {
  const train = Math.min(...record.stages.flatMap((s) => s.train_years));
  const rows = [
    { y: train, role: "Learning season", state: "train", text: "Used to teach the models. Never graded." },
    ...record.stages.map((s) => {
      const opens = record.ledger.filter((e) => e.stage === s.name && e.event === "open");
      const done = record.ledger.find((e) => e.stage === s.name && e.event === "complete");
      return {
        y: s.test_year,
        role: s.role === "primary" ? "Main test" : "Second test, after a forecast model upgrade",
        state: s.state === "opened" ? (opens.length > 1 ? "reopened" : "opened") : "sealed",
        text:
          s.state === "opened"
            ? `Opened ${opens.length === 1 ? "once" : `${opens.length} times`}, ${when(opens[0]?.utc)}.${done ? " Graded and closed." : ""}`
            : "Sealed. Nobody has looked.",
      };
    }),
  ];
  return (
    <ol className="seasons">
      {rows.map((r) => (
        <li key={r.y} className={`season st-${r.state}`}>
          <span className="seal" aria-hidden="true">
            <svg viewBox="0 0 40 40">
              <circle cx="20" cy="20" r="18" />
              {r.state === "train" ? <path d="M12 24 L17 17 L21 21 L24 16 L29 24" /> : r.state === "sealed" ? <path d="M14 19h12v10H14zM16.5 19v-3a3.5 3.5 0 0 1 7 0v3" /> : <path d="M14 19h12v10H14zM16.5 19v-3a3.5 3.5 0 0 1 7 0" />}
            </svg>
          </span>
          <span className="yr">{r.y}</span>
          <strong>{r.role}</strong>
          <p>{r.text}</p>
        </li>
      ))}
    </ol>
  );
}

export function Honest({ record }: { record: MalotiRecord }) {
  const bins = record.audit.forecast_snowfall ?? [];
  const tot = bins.reduce((a, b) => a + b.rows, 0);
  const clear = tot ? bins.reduce((a, b) => a + b.rows * (b.eligible_share ?? 0), 0) / tot : 0.55;
  return (
    <section className="honest">
      <div className="wrap">
        <div className="split">
          <h2>Built so the answer can’t be bent</h2>
          <p className="intro">There are three easy ways to fool yourself with a forecast: change the question after seeing the answer, peek at the test, or mark your own homework. The software blocks all three.</p>
        </div>
      </div>

      <article className="chapter wrap">
        <div className="chapter-text">
          <span className="n">01</span>
          <h3>Fixed before testing</h3>
          <p>The question, the models and the pass mark are written into one study plan before any test season is opened, then fingerprinted. This grid is that fingerprint. Change a single comma in the plan and the whole grid changes, so nobody can quietly move the goalposts.</p>
        </div>
        <HashPlate record={record} />
      </article>

      <article className="chapter wrap flip">
        <div className="chapter-text">
          <span className="n">02</span>
          <h3>Opened once</h3>
          <p>Each test season can be graded only once, and the moment it is opened goes into a log. Open it twice and it no longer counts, so nobody can tweak the model until it passes.</p>
        </div>
        <Seasons record={record} />
      </article>

      <article className="chapter wrap chapter-orbit">
        <div className="chapter-text">
          <span className="n">03</span>
          <h3>Checked from orbit</h3>
          <p>Each forecast is graded against what NASA’s MODIS satellites photograph on their morning pass. Cloud hides the ground, so a site only counts on a clear morning, about {Math.round(clear * 100)}% of the time.</p>
        </div>
        <Orbit sites={record.sites} clear={clear} />
      </article>
    </section>
  );
}
