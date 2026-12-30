import type { Metadata } from "next";
import { Live } from "@/components/Live";
import { PageHead } from "@/components/Ui";

export const metadata: Metadata = { title: "Live", description: "The chance of snow on the ground tomorrow morning at 97 sites in the Maloti-Drakensberg, published every afternoon from May to September." };

export default function LivePage() {
  return (
    <div className="wrap">
      <PageHead title="Tomorrow’s snow forecast">
        From May to September, a forecast appears here every afternoon for the next morning, beside that of ECMWF, the European weather centre.
      </PageHead>
      <Live />
    </div>
  );
}
