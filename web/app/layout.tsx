import type { Metadata, Viewport } from "next";
import { Inter, Syne } from "next/font/google";
import type { ReactNode } from "react";
import { Footer } from "@/components/Footer";
import { Nav } from "@/components/Nav";
import { RegisterSW } from "@/components/RegisterSW";
import { record } from "@/lib/record";
import "./globals.css";
import "./type.css";

const display = Syne({ subsets: ["latin"], variable: "--font-display", display: "swap" });
const sans = Inter({ subsets: ["latin"], variable: "--font-sans", display: "swap" });

const description =
  "Independent research on whether the shape of the land improves tomorrow’s snow forecast in the Maloti-Drakensberg of Lesotho and South Africa, graded against satellite images. Not a forecast.";

export const metadata: Metadata = {
  title: { default: "Maloti Earth", template: "%s | Maloti Earth" },
  description,
  applicationName: "Maloti Earth",
  robots: record.synthetic ? { index: false, follow: false } : { index: true, follow: true },
  appleWebApp: { capable: true, title: "Maloti Earth", statusBarStyle: "black-translucent" },
  openGraph: { title: "Maloti Earth", description, type: "website" },
};

export const viewport: Viewport = { width: "device-width", initialScale: 1, viewportFit: "cover", themeColor: "#030b17" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${display.variable} ${sans.variable}`}>
      <body id="top" className={record.synthetic ? "is-synthetic" : undefined}>
        <Nav synthetic={record.synthetic} />
        <main>{children}</main>
        <Footer />
        <RegisterSW />
      </body>
    </html>
  );
}
