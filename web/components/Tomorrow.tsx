"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { inSeason, LATEST, sastDay } from "@/lib/season";

type Latest = { schema: string; newest: { for: string; sites: { cover: { maloti: number }; fell: { maloti: number } }[] } };
type Answer = { when: string; likely: number; of: number; fresh: string };

const pct = (v: number) => (v < 0.005 ? "under 1%" : `${Math.round(v * 100)}%`);

/** Nothing unless the file holds numbers for today or later. */
function answer(data: Latest, now: Date): Answer | null {
  const { for: day, sites } = data.newest;
  const today = sastDay(now);
  if (day.slice(0, 10) < today) return null;
  return {
    when: day.slice(0, 10) === today ? "This morning" : "Tomorrow",
    likely: sites.filter((s) => s.cover.maloti >= 0.5).length,
    of: sites.length,
    fresh: pct(Math.max(...sites.map((s) => s.fell.maloti))),
  };
}

/** The hero’s question, answered from the latest published forecast. It takes the description’s place; out of season the hero is left as it was. */
export function Tomorrow() {
  const [a, setA] = useState<Answer | null>(null);
  useEffect(() => {
    const now = new Date();
    if (!inSeason(now)) return;
    fetch(LATEST).then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then((d: Latest) => { if (d.schema === "maloti.live-site/1") setA(answer(d, now)); })
      .catch(() => {});
  }, []);
  if (!a) return null;
  return (
    <div className="hero-answer">
      <p><strong>{a.likely}</strong><span>of {a.of} sites: snow on the ground likely {a.when.toLowerCase()}</span></p>
      <p className="is-fresh"><strong>{a.fresh}</strong><span>top chance of fresh snow at any site</span></p>
      <Link href="/live/">See the forecast<span aria-hidden="true">{" \u2192"}</span></Link>
    </div>
  );
}
