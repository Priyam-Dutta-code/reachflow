import type { MetadataRoute } from "next";

const BASE = process.env.NEXT_PUBLIC_APP_URL || "https://reachflow-indol.vercel.app";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/dashboard", "/leads", "/campaigns", "/analytics", "/settings", "/onboarding", "/login", "/signup", "/kitchen-sink", "/api/"],
    },
    sitemap: `${BASE}/sitemap.xml`,
  };
}
