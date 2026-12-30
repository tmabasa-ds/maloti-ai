import type { Metadata } from "next";
import { Live } from "@/components/Live";
import { PageHead } from "@/components/Ui";

export const metadata: Metadata = { title: "Live" };

export default function LivePage() {
  return (
    <div className="wrap">
      <PageHead title="Tomorrow's snow forecast">
        Made every afternoon for the next morning, and shown beside the forecast of ECMWF, the European weather centre.
      </PageHead>
      <Live />
    </div>
  );
}
