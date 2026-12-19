import { Loader2 } from "lucide-react";
import { forwardRef, type ButtonHTMLAttributes } from "react";

import { cn } from "./cn";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg";

const VARIANT: Record<ButtonVariant, string> = {
  primary:
    "bg-accent text-bg shadow-[0_8px_28px_-12px_var(--color-accent)] hover:bg-accent-strong hover:shadow-[0_12px_34px_-10px_var(--color-accent)]",
  secondary: "border border-line bg-surface text-ink hover:border-accent/40 hover:bg-accent-tint",
  ghost: "text-ink-soft hover:bg-accent-tint hover:text-ink",
  danger: "border border-danger/20 bg-danger-bg text-danger hover:border-danger/40",
};

const SIZE: Record<ButtonSize, string> = {
  sm: "h-10 px-3.5 text-body-sm [@media(pointer:coarse)]:min-h-11",
  md: "h-11 px-5 text-sm",
  lg: "h-12 px-6 text-body",
};

export function buttonClasses({
  variant = "primary",
  size = "md",
  className,
}: { variant?: ButtonVariant; size?: ButtonSize; className?: string } = {}): string {
  return cn(
    "inline-flex select-none items-center justify-center gap-2 rounded-control font-semibold",
    "whitespace-nowrap transition-[color,background-color,border-color,box-shadow,transform] duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50",
    VARIANT[variant],
    SIZE[size],
    className
  );
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", loading = false, disabled, className, children, type = "button", ...props },
  ref
) {
  return (
    <button
      ref={ref}
      type={type}
      className={buttonClasses({ variant, size, className })}
      disabled={disabled || loading}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
});
