import type { Metadata } from "next";
import { BinsChart, SitesMap } from "@/components/Charts";
import { Block } from "@/components/Ui";
import { record } from "@/lib/record";

export const metadata: Metadata = { title: "Sites" };

export default function Sites() {
  const fs = record.audit.forecast_snowfall;
  if (record.sites.length === 0 && !fs) {
    return (
      <section>
        <Block>
          <h2>No site data yet</h2>
          <p className="sub">Run the development analysis to see the sites and coverage.</p>
        </Block>
      </section>
    );
  }
  return (
    <section>
      {record.sites.length > 0 && (
        <Block>
          <h2>Sampling sites</h2>
          <p className="sub">{record.sites.length} fixed sites. The selection is illustrative, not a representative sample of the region.</p>
          <SitesMap sites={record.sites} />
        </Block>
      )}
      {fs && (
        <Block>
          <h2>Where the data thin out</h2>
          <p className="sub">Only days with enough clear sky can be scored. If storm days are mostly cloudy, this endpoint mostly measures snow that stays after storms.</p>
          <BinsChart rows={fs} />
        </Block>
      )}
    </section>
  );
}
