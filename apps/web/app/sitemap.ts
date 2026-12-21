import type { MetadataRoute } from "next";

import { VERTICAL_SLUGS } from "@/lib/marketing";

const BASE = process.env.NEXT_PUBLIC_APP_URL || "https://reachflow-indol.vercel.app";

export default function sitemap(): MetadataRoute.Sitemap {
  const staticPages = [
    "",
    "/demo",
    "/pricing",
    "/changelog",
    "/about",
    "/contact",
    "/privacy",
    "/terms",
    "/refund",
    "/acceptable-use",
  ];
  const landers = Object.keys(VERTICAL_SLUGS).map((slug) => `/for/${slug}`);

  return [...staticPages, ...landers].map((path) => ({
    url: `${BASE}${path}`,
    changeFrequency: path === "" ? "weekly" : "monthly",
    priority: path === "" ? 1 : path.startsWith("/for/") ? 0.8 : 0.5,
  }));
}
