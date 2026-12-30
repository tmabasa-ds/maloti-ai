import type { MetadataRoute } from "next";

export const dynamic = "force-static";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Maloti Earth",
    short_name: "Maloti",
    description: "A research model for the chances of fresh snowfall and of snow on the ground tomorrow in the Maloti-Drakensberg of Lesotho and South Africa. It combines the weather forecast, satellite images and the shape of the land.",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#030b17",
    theme_color: "#030b17",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
