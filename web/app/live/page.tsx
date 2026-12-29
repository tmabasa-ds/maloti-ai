import type { Metadata } from "next";
import { Live, ScoreTable, type Judged } from "@/components/Live";
import { Block, PageHead } from "@/components/Ui";
import replay from "@/data/live_replay.json";

export const metadata: Metadata = { title: "Live" };

export default function LivePage() {
  return (
    <div className="wrap">
      <PageHead title={<>Tomorrow, <span className="accent">written down today</span></>}>
        Every afternoon the model gives its chances for the next morning, with ECMWF&apos;s and NOAA&apos;s forecasts beside them. The file is logged in a public record before the snow is seen, so any later change would show. Scoring starts on 1 May 2027.
      </PageHead>
      <Live />
      <section className="section">
      <Block title="The same program on 2023 and 2024" note="We ran every afternoon of those two winters through this code, with models that had learned nothing after 2022 and only the two satellites that still fly. These winters had been used before, so this checks the program. It is not new proof.">
        <ScoreTable s={replay.cover as unknown as Judged} />
        <p className="sub" style={{ marginTop: 18 }}>Snow on the ground, judged by Sentinel-2 on {replay.cover.snowy_days} days with snow. ECMWF had only its midnight run here, because we do not hold its later one, so the two ECMWF lines flatter us. Most of the lead comes from the satellite pictures, which the other forecasts do not see. For fresh snow the lead over ECMWF was not clear.</p>
      </Block>
      </section>
    </div>
  );
}
