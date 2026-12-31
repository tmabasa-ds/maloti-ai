import type { Metadata } from "next";
import { SnowMap } from "@/components/SnowMap";
import { PageHead } from "@/components/Ui";

export const metadata: Metadata = { title: "Map", description: "The chance of snow on the ground across the whole Maloti-Drakensberg, one day ahead, on real terrain, beside what the Sentinel-2 satellite saw the next morning." };

export default function MapPage() {
  return (
    <div className="wrap">
      <PageHead title="Snow map">
        The chance of snow on the ground across the whole Maloti-Drakensberg, forecast one day ahead, beside what the Sentinel-2 satellite saw the next morning.
      </PageHead>
      <SnowMap />
    </div>
  );
}
