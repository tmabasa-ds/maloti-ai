import type { Metadata } from "next";
import { Hero } from "@/components/Hero";
import { Honest } from "@/components/Honest";
import { Ascent, Section } from "@/components/Ui";
import { Verdict } from "@/components/Verdict";
import { headline, primary, record } from "@/lib/record";

export const metadata: Metadata = { title: { absolute: "Maloti Earth: does the terrain know where snow will lie?" } };

export default function Overview() {
  const { lede } = headline();
  const r = primary?.result;
  return (
    <>
      <Hero />
      {r ? (
        <div id="result"><Verdict r={r} /></div>
      ) : (
        <div className="wrap" id="result"><Section title="The test seasons are still sealed." intro={lede} /></div>
      )}
      <Honest record={record} />
      <section className="climb">
        <div className="wrap">
          <Section title="Every stage is a camp on the way up" intro="From raw data to a final answer, the study climbs in six stages. A camp lights up only when the software has checked it, not when someone says it is done." />
        </div>
        <Ascent record={record} />
      </section>
    </>
  );
}
