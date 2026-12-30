import type { Metadata } from "next";
import { Hero } from "@/components/Hero";
import { Honest } from "@/components/Honest";
import { PracticeResult } from "@/components/Practice";
import { SnowfallSummary } from "@/components/Snowfall";
import { Verdict } from "@/components/Verdict";
import { primary, record } from "@/lib/record";

export const metadata: Metadata = { title: { absolute: "Maloti Earth: snow forecasts for the Maloti-Drakensberg" } };

export default function Overview() {
  const r = primary?.result;
  return (
    <>
      <Hero />
      {r ? (
        <div id="result"><Verdict r={r} /></div>
      ) : (
        <div className="wrap" id="result"><PracticeResult /><SnowfallSummary /></div>
      )}
      <Honest record={record} />
    </>
  );
}
