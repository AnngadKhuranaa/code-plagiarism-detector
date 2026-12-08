"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { MIN_PASSWORD_LENGTH } from "@/lib/limits";
import { useAuth } from "./auth";
import { Button, Card, ErrorNote, Field, Input } from "./ui";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const register = mode === "register";
  const { signIn } = useAuth();
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.SyntheticEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const email = String(form.get("email"));
    const password = String(form.get("password"));
    setBusy(true);
    setError("");
    try {
      const user = register
        ? await api.auth.register({ name: String(form.get("name")), email, password })
        : await api.auth.login({ email, password });
      signIn(user);
      router.replace("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <Card className="p-6">
      <h1 className="mb-5 text-xl font-semibold">{register ? "Create an instructor account" : "Sign in"}</h1>
      <form onSubmit={submit} className="space-y-4">
        {register && (
          <Field label="Name" htmlFor="name">
            <Input id="name" name="name" autoComplete="name" required maxLength={200} />
          </Field>
        )}
        <Field label="Email" htmlFor="email">
          <Input id="email" name="email" type="email" autoComplete="email" required />
        </Field>
        <Field
          label="Password"
          htmlFor="password"
          hint={register ? `At least ${MIN_PASSWORD_LENGTH} characters.` : undefined}
        >
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete={register ? "new-password" : "current-password"}
            required
            minLength={register ? MIN_PASSWORD_LENGTH : undefined}
          />
        </Field>
        <ErrorNote>{error}</ErrorNote>
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? "Please wait…" : register ? "Create account" : "Sign in"}
        </Button>
      </form>
      <p className="mt-5 text-sm text-muted">
        {register ? "Already have an account? " : "New to Doppel? "}
        <Link href={register ? "/login" : "/register"} className="text-ink underline underline-offset-2">
          {register ? "Sign in" : "Create an account"}
        </Link>
      </p>
    </Card>
  );
}
