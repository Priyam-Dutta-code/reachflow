import Link from "next/link";

import { cn } from "@/components/ui/cn";

/**
 * ReachFlow mark: three lead nodes converging into one outbound arrow —
 * discover → draft → send, drawn as a single flow. Pure SVG, theme-aware
 * via currentColor + the accent token, identical in header/footer/auth.
 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      role="img"
      aria-label="ReachFlow logo"
      className={cn("h-8 w-8 shrink-0", className)}
    >
      <rect width="32" height="32" rx="9" fill="var(--color-accent)" />
      <g fill="none" stroke="var(--color-bg)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
        <path d="M7 9.5c5 0 6.5 6.5 12 6.5" opacity="0.55" />
        <path d="M7 22.5c5 0 6.5-6.5 12-6.5" opacity="0.55" />
        <path d="M7 16h13" />
        <path d="M17.5 11.5 22 16l-4.5 4.5" />
      </g>
      <circle cx="7" cy="9.5" r="2" fill="var(--color-bg)" />
      <circle cx="7" cy="16" r="2" fill="var(--color-bg)" />
      <circle cx="7" cy="22.5" r="2" fill="var(--color-bg)" />
    </svg>
  );
}

export function Logo({
  href = "/",
  label = "ReachFlow home",
  className,
  wordmarkClassName,
}: {
  href?: string;
  label?: string;
  className?: string;
  wordmarkClassName?: string;
}) {
  return (
    <Link
      href={href}
      aria-label={label}
      className={cn("inline-flex min-w-0 shrink-0 items-center gap-2.5", className)}
    >
      <LogoMark />
      <span
        className={cn(
          "whitespace-nowrap font-display text-lg font-semibold tracking-tight text-ink",
          wordmarkClassName
        )}
      >
        ReachFlow
      </span>
    </Link>
  );
}
