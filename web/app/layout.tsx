import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Nav } from "@/components/Nav";
import { RegisterSW } from "@/components/RegisterSW";
import { record } from "@/lib/record";
import "./globals.css";

const description =
  "Independent research on whether terrain-aware post-processing improves next-day snow-cover prediction in the Maloti-Drakensberg. A research record, not a forecast.";

export const metadata: Metadata = {
  title: { default: "Maloti Earth", template: "%s | Maloti Earth" },
  description,
  applicationName: "Maloti Earth",
  // Synthetic pages are for testing the software. They must not be indexed or mistaken for findings.
  robots: record.synthetic ? { index: false, follow: false } : { index: true, follow: true },
  appleWebApp: { capable: true, title: "Maloti Earth", statusBarStyle: "default" },
  openGraph: { title: "Maloti Earth", description, type: "website" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f4f3ef" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1418" },
  ],
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="shell">
          <Nav />
          <main>
            <header className="top">
              <span className="mark">Maloti Earth</span>
              <span className={record.synthetic ? "pill warn" : "pill"}>{record.synthetic ? "Synthetic data" : "Exploratory research"}</span>
            </header>
            {record.synthetic && (
              <p className="banner">This page was produced from synthetic data. It checks that the software works. It says nothing about snow in Lesotho.</p>
            )}
            {children}
          </main>
        </div>
        <RegisterSW />
      </body>
    </html>
  );
}
