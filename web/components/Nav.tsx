"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Mark } from "./Mark";

const ITEMS = [
  { href: "/", label: "Overview", icon: "M3 19l6-9 4 5 3-4 5 8z" },
  { href: "/evidence/", label: "Results", icon: "M4 19V9m6 10V5m6 14v-7m4 7H3" },
  { href: "/sites/", label: "Sites", icon: "M12 21s7-6.2 7-11a7 7 0 10-14 0c0 4.8 7 11 7 11zM12 7.5a2.5 2.5 0 100 5 2.5 2.5 0 000-5z" },
  { href: "/record/", label: "Method", icon: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7" },
] as const;

export function Nav({ synthetic }: { synthetic: boolean }) {
  const path = usePathname() ?? "/";
  const here = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));
  return (
    <>
      <header className="top">
        {synthetic && (
          <p className="notice" role="note">
            <span className="dot" aria-hidden="true" />
            <span className="long">Preview build: figures come from test data until the first real season is graded.</span>
            <span className="short">Preview: figures are test data.</span>
          </p>
        )}
        <div className="topbar">
          <Link href="/" className="brand" aria-label="Maloti Earth, overview">
            <Mark className="brand-mark" />
            <span>Maloti Earth</span>
          </Link>
          <nav className="links" aria-label="Sections">
            {ITEMS.map((i) => (
              <Link key={i.href} href={i.href} aria-current={here(i.href) ? "page" : undefined}>{i.label}</Link>
            ))}
          </nav>
        </div>
      </header>
      <nav className="tabs" aria-label="Sections">
        {ITEMS.map((i) => (
          <Link key={i.href} href={i.href} aria-current={here(i.href) ? "page" : undefined}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={i.icon} /></svg>
            <span>{i.label}</span>
          </Link>
        ))}
      </nav>
    </>
  );
}
