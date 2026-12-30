"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

/** The logo as one link home: mark and name together. On the home page it goes back to the top. */
export function HomeLink({ className, children, onClick }: { className?: string; children: React.ReactNode; onClick?: () => void }) {
  const path = usePathname();
  return (
    <Link
      href="/"
      className={className}
      aria-label="Maloti Earth, home"
      onClick={(e) => {
        onClick?.();
        if (path !== "/") return;
        e.preventDefault();
        scrollTo({ top: 0, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
      }}
    >
      {children}
    </Link>
  );
}
