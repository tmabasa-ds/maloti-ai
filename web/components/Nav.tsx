"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Mark } from "./Mark";
import { HomeLink } from "./HomeLink";
import { SKYLINE } from "@/lib/outline";

const ITEMS = [
  { href: "/", label: "Overview", note: "Main result" },
  { href: "/live/", label: "Live", note: "Tomorrow’s snow forecast" },
  { href: "/map/", label: "Map", note: "Snow across the whole range" },
  { href: "/evidence/", label: "Results", note: "Scores" },
  { href: "/sites/", label: "Sites", note: "The 97 sites" },
  { href: "/record/", label: "Method", note: "Data, model and testing" },
] as const;

const RIDGE = "M" + SKYLINE.map(([x, y]) => `${x} ${y}`).join(" ") + " L100 30 L0 30 Z";

export function Nav({ synthetic }: { synthetic: boolean }) {
  const path = usePathname() ?? "/";
  const here = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);

  // Close when the page changes.
  useEffect(() => setOpen(false), [path]);

  useEffect(() => {
    if (!open) return;
    const root = document.documentElement;
    root.classList.add("menu-open");
    const first = panel.current?.querySelector<HTMLElement>("a,button");
    first?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setOpen(false); button.current?.focus(); return; }
      if (e.key !== "Tab" || !panel.current) return;
      const els = [button.current!, ...panel.current.querySelectorAll<HTMLElement>("a")];
      const i = els.indexOf(document.activeElement as HTMLElement);
      if (e.shiftKey && i <= 0) { e.preventDefault(); els[els.length - 1]!.focus(); }
      else if (!e.shiftKey && i === els.length - 1) { e.preventDefault(); els[0]!.focus(); }
    };
    const onWide = () => { if (innerWidth >= 860) setOpen(false); };
    document.addEventListener("keydown", onKey);
    addEventListener("resize", onWide);
    return () => { root.classList.remove("menu-open"); document.removeEventListener("keydown", onKey); removeEventListener("resize", onWide); };
  }, [open]);

  return (
    <header className={`top${open ? " is-open" : ""}`}>
      {synthetic && (
        <p className="notice" role="note">
          <span className="dot" aria-hidden="true" />
          <span className="long">Preview build: figures come from test data until the first real season is graded.</span>
          <span className="short">Preview: figures are test data.</span>
        </p>
      )}
      <div className="topbar">
        <HomeLink className="brand" onClick={() => setOpen(false)}>
          <Mark className="brand-mark" />
          <span>Maloti Earth</span>
        </HomeLink>
        <nav className="links" aria-label="Sections">
          {ITEMS.map((i) => (
            <Link key={i.href} href={i.href} aria-current={here(i.href) ? "page" : undefined}>{i.label}</Link>
          ))}
        </nav>
        <button ref={button} type="button" className="burger" aria-expanded={open} aria-controls="menu" aria-label={open ? "Close menu" : "Open menu"} onClick={() => setOpen((o) => !o)}>
          <span /><span />
        </button>
      </div>
      <div id="menu" ref={panel} className="menu" aria-hidden={!open} inert={!open} onClick={(e) => { if (e.target === e.currentTarget) setOpen(false); }}>
        <nav aria-label="Menu" className="menu-list">
          {ITEMS.map((i, k) => (
            <Link key={i.href} href={i.href} aria-current={here(i.href) ? "page" : undefined} style={{ ["--k" as string]: k }} onClick={() => setOpen(false)}>
              <span className="menu-n" aria-hidden="true">{String(k + 1).padStart(2, "0")}</span>
              <span className="menu-l">{i.label}</span>
              <span className="menu-d">{i.note}</span>
            </Link>
          ))}
        </nav>
        <svg className="menu-ridge" viewBox="0 3 100 27" preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <linearGradient id="mrg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#ff8a5c" stopOpacity=".22" /><stop offset=".6" stopColor="#0b1f38" stopOpacity="0" /></linearGradient>
            <linearGradient id="mrl" x1="0" x2="1"><stop offset="0" stopColor="#ff8a5c" stopOpacity=".35" /><stop offset="1" stopColor="#ff8a5c" /></linearGradient>
          </defs>
          <path d={RIDGE} fill="url(#mrg)" />
          <path d={"M" + SKYLINE.map(([x, y]) => `${x} ${y}`).join(" ")} fill="none" stroke="url(#mrl)" strokeWidth="1.3" vectorEffect="non-scaling-stroke" />
        </svg>
        <p className="menu-foot">Snow outlooks for the Maloti-Drakensberg</p>
      </div>
    </header>
  );
}
