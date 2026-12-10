import { OUTLINE } from "@/lib/outline";

/** The Amphitheatre skyline, from the Eastern Buttress to the Sentinel. */
export function Mark({ className, strokeWidth = 2.2 }: { className?: string; strokeWidth?: number }) {
  return (
    <svg className={className} viewBox={`-2 -2 104 ${OUTLINE.h + 4}`} aria-hidden="true" preserveAspectRatio="xMidYMid meet">
      <path d={OUTLINE.d} fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
