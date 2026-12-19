"use client";

import {
  Children,
  cloneElement,
  isValidElement,
  useId,
  type ReactElement,
  type ReactNode,
} from "react";

import { cn } from "./cn";

export function Label({
  htmlFor,
  className,
  children,
}: {
  htmlFor?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <label htmlFor={htmlFor} className={cn("mb-1.5 block text-body-sm font-medium text-ink-soft", className)}>
      {children}
    </label>
  );
}

/** Label + control + hint/error, with the message wired to the control via
 * aria-describedby / aria-errormessage so screen readers announce it in
 * context. Works for Input, Select, Textarea, and PasswordInput children. */
export function Field({
  label,
  htmlFor,
  hint,
  error,
  className,
  children,
}: {
  label?: string;
  htmlFor?: string;
  hint?: string;
  error?: string;
  className?: string;
  children: ReactNode;
}) {
  const generatedId = useId();
  const messageId = `${htmlFor ?? generatedId}-${error ? "error" : "hint"}`;

  let control = children;
  if ((error || hint) && Children.count(children) === 1 && isValidElement(children)) {
    const child = children as ReactElement<Record<string, unknown>>;
    const existing =
      typeof child.props["aria-describedby"] === "string"
        ? (child.props["aria-describedby"] as string)
        : undefined;
    control = cloneElement(child, {
      "aria-describedby": existing ? `${existing} ${messageId}` : messageId,
      ...(error ? { "aria-errormessage": messageId, "aria-invalid": true } : {}),
    });
  }

  return (
    <div className={className}>
      {label && <Label htmlFor={htmlFor}>{label}</Label>}
      {control}
      {error ? (
        <p id={messageId} className="mt-1.5 text-xs font-medium text-danger" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p id={messageId} className="mt-1.5 text-xs text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}
