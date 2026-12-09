import Link from "next/link";

export default function NotFound() {
  return (
    <section>
      <h1>Page not found</h1>
      <p className="lede">That page does not exist in this research record.</p>
      <p><Link href="/" className="textlink">Back to the overview</Link></p>
    </section>
  );
}
