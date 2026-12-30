import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Page not found" };

export default function NotFound() {
  return (
    <section className="wrap pagehead">
      <h1>Page not found</h1>
      <p className="lede">There is nothing at this address. It may have moved.</p>
      <p><Link href="/" className="textlink">Back to the overview</Link></p>
    </section>
  );
}
