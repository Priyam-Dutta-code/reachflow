"use client";

/** Marketing header. Desktop: inline nav. Mobile (<md): logo + compact CTA
 * + menu button opening an accessible slide-over — nothing wraps or clips
 * at 320–430px. Sticky with a solid blurred background so page content
 * never slides unreadably underneath. */
import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { Logo } from "@/components/Logo";
import { SkipLink } from "@/components/SkipLink";
import { buttonClasses } from "@/components/ui/Button";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { cn } from "@/components/ui/cn";

const NAV = [
  { href: "/demo", label: "Demo" },
  { href: "/pricing", label: "Pricing" },
  { href: "/changelog", label: "Changelog" },
] as const;

export function SiteHeader() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  return (
    <>
      <SkipLink />
      <header className="sticky top-0 z-40 border-b border-line bg-bg/85 shadow-[0_1px_0_0_transparent] backdrop-blur-md supports-[backdrop-filter]:bg-bg/70">
        <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between gap-3 px-4 sm:px-6">
          <Logo />
          <nav className="hidden items-center gap-1 md:flex" aria-label="Site">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={pathname === item.href ? "page" : undefined}
                className={cn(
                  "inline-flex min-h-11 items-center whitespace-nowrap rounded-control px-3 text-sm font-medium transition-colors",
                  pathname === item.href ? "text-ink" : "text-ink-soft hover:text-ink"
                )}
              >
                {item.label}
              </Link>
            ))}
            <Link
              href="/login"
              className="inline-flex min-h-11 items-center whitespace-nowrap rounded-control px-3 text-sm font-medium text-ink-soft transition-colors hover:text-ink"
            >
              Log in
            </Link>
            <ThemeToggle className="mx-1" />
            <Link href="/signup" className={cn(buttonClasses({ size: "sm" }), "whitespace-nowrap")}>
              Start free
            </Link>
          </nav>

          {/* mobile actions */}
          <div className="flex shrink-0 items-center gap-2 md:hidden">
            <Link
              href="/signup"
              className={cn(buttonClasses({ size: "sm" }), "whitespace-nowrap px-3.5")}
            >
              Start free
            </Link>
            <button
              type="button"
              onClick={() => setOpen(true)}
              aria-label="Open navigation menu"
              aria-haspopup="dialog"
              className="grid h-11 w-11 place-items-center rounded-control border border-line bg-surface text-ink transition-colors hover:border-accent/40"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      <dialog
        ref={dialogRef}
        onClose={() => setOpen(false)}
        onClick={(event) => {
          if (event.target === dialogRef.current) setOpen(false);
        }}
        aria-label="Site navigation"
        className="fixed inset-y-0 right-0 m-0 ml-auto h-dvh max-h-dvh w-[min(86vw,320px)] border-l border-line bg-surface p-0 text-ink shadow-pop md:hidden"
      >
        <div className="flex h-full flex-col p-5">
          <div className="flex items-center justify-between gap-3">
            <Logo />
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close navigation menu"
              className="grid h-11 w-11 shrink-0 place-items-center rounded-control text-ink-soft transition-colors hover:bg-bg hover:text-ink"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>
          <nav className="mt-8 flex flex-col gap-1" aria-label="Site">
            {[...NAV, { href: "/login", label: "Log in" }].map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={pathname === item.href ? "page" : undefined}
                className={cn(
                  "flex min-h-12 items-center rounded-control px-3.5 font-display text-lg font-semibold transition-colors",
                  pathname === item.href
                    ? "bg-accent-tint text-accent-strong"
                    : "text-ink hover:bg-bg"
                )}
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="mt-auto space-y-4 border-t border-line pt-5">
            <div className="flex items-center justify-between gap-3">
              <span className="text-sm font-medium text-ink-soft">Theme</span>
              <ThemeToggle />
            </div>
            <Link
              href="/signup"
              className={cn(buttonClasses({ size: "lg" }), "w-full whitespace-nowrap")}
            >
              Start free — no card required
            </Link>
          </div>
        </div>
      </dialog>
    </>
  );
}
