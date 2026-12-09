"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const ITEMS = [
  { href: "/", label: "Overview", icon: "M4 11l8-7 8 7v9H4z" },
  { href: "/evidence/", label: "Evidence", icon: "M4 19V9m6 10V5m6 14v-7m4 7H3" },
  { href: "/sites/", label: "Sites", icon: "M12 21s7-6.2 7-11a7 7 0 10-14 0c0 4.8 7 11 7 11zM12 7.5a2.5 2.5 0 100 5 2.5 2.5 0 000-5z" },
  { href: "/record/", label: "Record", icon: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h7" },
] as const;

export function Nav() {
  const path = usePathname() ?? "/";
  const here = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));
  return (
    <nav className="nav" aria-label="Sections">
      <div className="brand">
        <span className="mark">Maloti Earth</span>
        <span className="by">Independent research</span>
      </div>
      {ITEMS.map((i) => (
        <Link key={i.href} href={i.href} className="tab" aria-current={here(i.href) ? "page" : undefined}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d={i.icon} /></svg>
          <span>{i.label}</span>
        </Link>
      ))}
    </nav>
  );
}
