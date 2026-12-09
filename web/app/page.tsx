import type { Metadata } from "next";
import { Ladder, Lights } from "@/components/Ui";
import { headline, primary, record } from "@/lib/record";

export function generateMetadata(): Metadata {
  return { title: { absolute: `${headline().title} | Maloti Earth` } };
}

export default function Overview() {
  const { title, lede } = headline();
  return (
    <section>
      <h1>{title}</h1>
      <p className="lede">{lede}</p>
      <Lights result={primary?.result} />
      <h2 className="gap">Progress</h2>
      <Ladder record={record} />
    </section>
  );
}
