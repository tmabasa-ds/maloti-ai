import type { Metadata } from "next";
import { Live, ScoreTable, type Judged } from "@/components/Live";
import { StormReplay } from "@/components/StormReplay";
import { Block, PageHead } from "@/components/Ui";
import replay from "@/data/live_replay.json";

export const metadata: Metadata = { title: "Live" };

export default function LivePage() {
  return (
    <div className="wrap">
      <PageHead title={<>Tomorrow, <span className="accent">written down today</span></>}>
        Every afternoon the model gives its chances for the next morning, beside ECMWF&apos;s and NOAA&apos;s. Each file is logged in a public record before the snow is seen. Scoring runs from 1 May to 30 September 2027.
      </PageHead>
      <Live replay={<StormReplay />} />
      <section className="section">
      <Block title="The same program on 2023 and 2024" note="We ran every afternoon of these two development winters through the live program, with models that learned from winters up to 2022 and the same two satellites that feed it now, NOAA-20 and NOAA-21.">
        <ScoreTable s={{ ...replay.cover, over: { noaa: replay.cover.over.noaa, satellite: replay.cover.over.satellite } } as unknown as Judged} />
        <p className="sub" style={{ marginTop: 18 }}>Snow on the ground, judged by Sentinel-2 on {replay.cover.snowy_days} days with snow.</p>
      </Block>
      </section>
    </div>
  );
}
