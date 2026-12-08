"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Logo } from "./logo";
import { useAuth } from "./auth";
import { Button } from "./ui";

export function AppShell({ children }: { children: React.ReactNode }) {
  const { state, signOut } = useAuth();
  const router = useRouter();
  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-sheet focus:p-2">
        Skip to content
      </a>
      <nav aria-label="Main" className="border-b border-rule bg-sheet">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
          <Link href="/" aria-label="Doppel home">
            <Logo />
          </Link>
          {state.status === "user" && (
            <div className="flex items-center gap-4 text-sm">
              <Link href="/" className="hover:underline">Courses</Link>
              <Link href="/evaluation" className="hover:underline">Evaluation</Link>
              <span className="text-muted">{state.user.name}</span>
              <Button
                variant="secondary"
                onClick={async () => {
                  await signOut();
                  router.replace("/login");
                }}
              >
                Sign out
              </Button>
            </div>
          )}
        </div>
      </nav>
      <main id="main" className="mx-auto max-w-6xl px-6 py-8">
        {children}
      </main>
    </div>
  );
}

export function Breadcrumbs({ trail }: { trail: { label: string; href?: string }[] }) {
  return (
    <nav aria-label="Breadcrumb">
      <ol className="flex flex-wrap items-center gap-1.5">
        {trail.map((item, i) => (
          <li key={i} className="flex items-center gap-1.5">
            {i > 0 && <span aria-hidden="true">/</span>}
            {item.href ? (
              <Link href={item.href} className="underline decoration-rule underline-offset-2 hover:decoration-ink">
                {item.label}
              </Link>
            ) : (
              <span aria-current="page">{item.label}</span>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}
