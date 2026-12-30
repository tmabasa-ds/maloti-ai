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
  "A research model for the chances of fresh snowfall and of snow on the ground tomorrow in the Maloti-Drakensberg of Lesotho and South Africa. It combines the weather forecast, satellite images and the shape of the land.";

export const metadata: Metadata = {
  metadataBase: new URL("https://maloti.akilitech.co.za"),
  alternates: { canonical: "./" },
  title: { default: "Maloti Earth", template: "%s | Maloti Earth" },
  description,
  applicationName: "Maloti Earth",
  authors: [{ name: "Tiyani Mabasa" }, { name: "Akili Tech" }],
  robots: record.synthetic ? { index: false, follow: false } : { index: true, follow: true },
  appleWebApp: { capable: true, title: "Maloti Earth", statusBarStyle: "black-translucent" },
  openGraph: { siteName: "Maloti Earth", type: "website", locale: "en_ZA", url: "./", images: [{ url: "/share.jpg", width: 1200, height: 630, alt: "Maloti Earth: will there be snow tomorrow?" }] },
  twitter: { card: "summary_large_image" },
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
