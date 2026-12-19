"use client";

/** Inline load-failure state with retry — pages must never skeleton forever. */
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";

export function LoadError({
  message = "We couldn't load this just now. Check your connection and try again.",
  onRetry,
}: {
  message?: string;
  onRetry: () => void;
}) {
  return (
    <Card className="p-6 text-center" role="alert">
      <p className="text-sm leading-6 text-muted">{message}</p>
      <Button className="mt-4" variant="secondary" onClick={onRetry}>
        Retry
      </Button>
    </Card>
  );
}
