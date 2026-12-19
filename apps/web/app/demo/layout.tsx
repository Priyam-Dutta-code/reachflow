import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Live demo",
  description:
    "Explore the ReachFlow workspace on clearly-labeled sample data — leads, drafts, campaigns, and analytics. No signup needed.",
};

export default function DemoLayout({ children }: { children: ReactNode }) {
  return children;
}
