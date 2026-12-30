"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { inSeason, LATEST, returns, sastDay } from "@/lib/season";

type Latest = { schema: string; newest: { for: string; sites: { cover: { maloti: number }; fell: { maloti: number } }[] } };

const pct = (v: number) => (v < 0.005 ? "under 1%" : `${Math.round(v * 100)}%`);

function answer(data: Latest, now: Date) {
  const { for: day, sites } = data.newest;
  const today = sastDay(now);
  if (day.slice(0, 10) < today) return "Tomorrow’s forecast is not out yet.";
  const when = day.slice(0, 10) === today ? "This morning" : "Tomorrow";
  const likely = sites.filter((s) => s.cover.maloti >= 0.5).length;
  const fresh = Math.max(...sites.map((s) => s.fell.maloti));
  return `${when}: snow on the ground is likely at ${likely} of ${sites.length} sites. Chance of fresh snow: up to ${pct(fresh)}.`;
}

/** The hero’s question, answered in one line from the latest published forecast. */
export function Tomorrow() {
  const [line, setLine] = useState<string | null>(null);
  useEffect(() => {
    const now = new Date();
    if (!inSeason(now)) { setLine(`Off season now. Daily forecasts return 1\u00a0May\u00a0${returns(now)}.`); return; }
    fetch(LATEST).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((d: Latest) => { if (d.schema !== "maloti.live-site/1") throw new Error("schema"); setLine(answer(d, now)); })
      .catch(() => setLine("Tomorrow’s forecast could not be loaded."));
  }, []);
  return (
    <p className="hero-answer" aria-live="polite">
      {line && <><span>{line}</span> <Link href="/live/">See the forecast<span aria-hidden="true">{" →"}</span></Link></>}
    </p>
  );
}
