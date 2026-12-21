"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { GoogleSignInButton } from "@/components/GoogleSignInButton";
import { Logo } from "@/components/Logo";
import { SkipLink } from "@/components/SkipLink";
import { PasswordInput } from "@/components/PasswordInput";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { useAuth } from "@/lib/AuthProvider";

function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string; form?: string }>({});
  const [busy, setBusy] = useState(false);

  return (
    <div className="hero-backdrop grid min-h-dvh place-items-center bg-bg px-4 py-8">
      <SkipLink />
      <main id="main-content" tabIndex={-1} className="w-full max-w-md outline-none">
      <Card className="w-full p-5 shadow-pop sm:p-8">
<Logo />
        <h1 className="mt-6 font-display text-2xl font-semibold text-ink">Log in</h1>
        <div className="mt-6">
          <GoogleSignInButton returnTo="login" next={searchParams.get("next") || ""} />
        </div>
        <form
          className="space-y-4"
          noValidate
          onSubmit={async (event) => {
            event.preventDefault();
            if (!/^\S+@\S+\.\S+$/.test(email.trim())) {
              setErrors({ email: "Enter a valid email address." });
              return;
            }
            if (!password) {
              setErrors({ password: "Enter your password." });
              return;
            }
            setBusy(true);
            setErrors({});
            try {
              await login(email.trim(), password);
              const next = searchParams.get("next") || "";
              // Internal paths only — never an open redirect.
              const safeNext = /^\/(?!\/)/.test(next) ? next : "/dashboard";
              router.replace(safeNext);
            } catch (loginError) {
              setErrors({ form: loginError instanceof Error ? loginError.message : "Login failed." });
            } finally {
              setBusy(false);
            }
          }}
        >
          <Field label="Email" htmlFor="email" error={errors.email}>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </Field>
          <Field label="Password" htmlFor="password" error={errors.password}>
            <PasswordInput
              id="password"
              autoComplete="current-password"
              required
              value={password}
              aria-invalid={Boolean(errors.password)}
              onChange={(event) => setPassword(event.target.value)}
            />
          </Field>
          <div className="flex items-center justify-between gap-3">
            <Link href="/forgot-password" className="text-sm font-medium text-accent hover:underline">
              Forgot password?
            </Link>
          </div>
          {errors.form && (
            <p className="rounded-card border border-danger/25 bg-danger-bg px-4 py-3 text-sm text-danger" role="alert">
              {errors.form}
            </p>
          )}
          <Button type="submit" loading={busy} className="w-full" size="lg">
            Log in
          </Button>
          <p className="text-center text-xs leading-5 text-muted">
            Your Gmail connection is send-only and revocable anytime from Settings.
          </p>
        </form>
        <p className="mt-5 text-sm text-muted">
          New here?{" "}
          <Link href="/signup" className="font-medium text-accent hover:underline">
            Create a free account
          </Link>
        </p>
      </Card>
      </main>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
