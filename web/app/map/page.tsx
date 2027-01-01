import type { Metadata } from "next";
import { SnowMap } from "@/components/SnowMap";
import { PageHead } from "@/components/Ui";

export const metadata: Metadata = { title: "Map", description: "The chance of snow on the ground across the whole Maloti-Drakensberg, one, two and three days ahead, on real terrain, beside what the Sentinel-2 satellite saw the next morning." };

export default function MapPage() {
  return (
    <div className="wrap">
      <PageHead title="Snow map">
        The chance of snow on the ground across the whole Maloti-Drakensberg, forecast one, two and three days ahead, beside what the Sentinel-2 satellite saw that morning.
      </PageHead>
      <SnowMap />
    </div>
  );
}
