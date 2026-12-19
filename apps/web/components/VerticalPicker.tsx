"use client";

/** The five-workflow picker cards (signup + onboarding step 1). */
import { BarChart3, Briefcase, GraduationCap, Handshake, Users } from "lucide-react";

import { cn } from "@/components/ui/cn";
import { VERTICAL_LIST, type VerticalId } from "@/lib/verticals";

const ICONS: Record<VerticalId, typeof GraduationCap> = {
  job_seeker: GraduationCap,
  recruiter: Users,
  agency: Briefcase,
  business_growth: BarChart3,
  partnerships: Handshake,
};

export function VerticalPicker({
  value,
  onChange,
  compact = false,
}: {
  value: VerticalId;
  onChange: (vertical: VerticalId) => void;
  compact?: boolean;
}) {
  return (
    <div
      role="radiogroup"
      aria-label="Choose your workflow"
      className={cn("grid grid-cols-2 gap-2 sm:gap-2.5", compact ? "" : "lg:grid-cols-3")}
    >
      {VERTICAL_LIST.map((item) => {
        const selected = item.id === value;
        const Icon = ICONS[item.id];
        return (
          <button
            key={item.id}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => onChange(item.id)}
            className={cn(
              "min-h-11 rounded-card border p-3 text-left transition-[color,background-color,border-color,transform] active:scale-[0.99] sm:p-3.5",
              selected
                ? "border-accent/40 bg-accent-tint"
                : "border-line bg-surface hover:border-accent/20"
            )}
          >
            <div className="flex items-center gap-2.5">
              <span
                className={cn(
                  "grid h-8 w-8 shrink-0 place-items-center rounded-control",
                  selected ? "bg-accent text-bg" : "border border-line bg-surface-2 text-accent-strong"
                )}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
              </span>
              <span className="text-sm font-medium leading-tight text-ink sm:text-base">{item.label}</span>
            </div>
            <p className="mt-1.5 line-clamp-2 text-xs leading-4 text-muted sm:mt-2 sm:text-body-sm sm:leading-5">{item.audience}</p>
          </button>
        );
      })}
    </div>
  );
}
