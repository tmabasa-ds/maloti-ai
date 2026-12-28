import { FIRST, LAST, SITES, practice } from "@/lib/practice";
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
  const plan = record.lock.frozen_utc ? record.protocol : practice.plan;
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
        <span>{record.lock.frozen_utc ? `Locked ${when(record.lock.frozen_utc)}` : "Still a draft"}</span>
      </figcaption>
    </figure>
  );
}

/** Each season as a seal on one rail: training is open, test seasons are opened once and logged. */
function Seasons({ record }: { record: MalotiRecord }) {
  const rows = [
    { y: `${FIRST}\u2013${String(LAST).slice(2)}`, role: "Development winters", state: "train", text: `${practice.winters.length} winters from ${FIRST} to ${LAST}, used to teach and compare the models.` },
    ...record.stages.map((s) => {
      const opens = record.ledger.filter((e) => e.stage === s.name && e.event === "open");
      const done = record.ledger.find((e) => e.stage === s.name && e.event === "complete");
      return {
        y: s.test_year,
        role: "Test winter",
        state: s.state === "opened" ? (opens.length > 1 ? "reopened" : "opened") : "sealed",
        text:
          s.state === "opened"
            ? `Opened ${opens.length === 1 ? "once" : `${opens.length} times`}, ${when(opens[0]?.utc)}.${done ? " Graded and closed." : ""}`
            : "Held back. We have not looked at its snow.",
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
  const clear = practice.clear_share;
  return (
    <section className="honest">
      <div className="wrap">
        <div className="split">
          <h2>Built so the answer can’t be bent</h2>
          <p className="intro">There are three easy ways to fool yourself with a forecast: change the question after seeing the answer, peek at the test, or mark your own homework. The study is built to prevent all three.</p>
        </div>
      </div>

      <article className="chapter wrap">
        <div className="chapter-text">
          <span className="n">01</span>
          <h3>Written down first</h3>
          <p>The question, the models and the pass mark go into one written plan, and this grid is its fingerprint. Change a single comma and the whole grid changes. The plan is still a draft. It will be locked before the blind test, so nobody can quietly move the goalposts afterwards.</p>
        </div>
        <HashPlate record={record} />
      </article>

      <article className="chapter wrap flip">
        <div className="chapter-text">
          <span className="n">02</span>
          <h3>Looked at once</h3>
          <p>A blind test only works the first time you look. The snow of 2025 and 2026 stays unread until the model is final, and the software logs the moment it is opened, so nobody can tweak the model until it passes.</p>
        </div>
        <Seasons record={record} />
      </article>

      <article className="chapter wrap chapter-orbit">
        <div className="chapter-text">
          <span className="n">03</span>
          <h3>Checked from orbit</h3>
          <p>Each forecast is graded against what NASA’s MODIS satellites photograph on their morning pass. Cloud hides the ground, so a site only counts on a clear morning, about {Math.round(clear * 100)}% of the time.</p>
        </div>
        <Orbit sites={SITES} clear={clear} />
      </article>
    </section>
  );
}
