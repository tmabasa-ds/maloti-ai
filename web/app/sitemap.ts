import type { MetadataRoute } from "next";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["/", "/live/", "/map/", "/evidence/", "/sites/", "/record/"].map((p) => ({ url: `https://maloti.akilitech.co.za${p}` }));
}
