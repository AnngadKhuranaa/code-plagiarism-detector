import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

type Variant = "primary" | "secondary" | "ghost" | "danger";

const BUTTON: Record<Variant, string> = {
  primary: "bg-ink text-paper hover:bg-ink/85 border-ink",
  secondary: "bg-sheet text-ink border-rule hover:border-ink/40",
  ghost: "bg-transparent text-ink border-transparent hover:bg-wash",
  danger: "bg-sheet text-confirmed border-confirmed/40 hover:bg-confirmed-wash",
};
const BUTTON_BASE =
  "inline-flex items-center justify-center gap-2 rounded-md border px-3.5 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50";

export function Button({ variant = "primary", className = "", ...rest }: ComponentProps<"button"> & { variant?: Variant }) {
  return <button type="button" className={`${BUTTON_BASE} ${BUTTON[variant]} ${className}`} {...rest} />;
}

export function ButtonLink({ variant = "primary", className = "", ...rest }: ComponentProps<typeof Link> & { variant?: Variant }) {
  return <Link className={`${BUTTON_BASE} ${BUTTON[variant]} ${className}`} {...rest} />;
}

export function Card({ className = "", ...rest }: ComponentProps<"section">) {
  return <section className={`rounded-lg border border-rule bg-sheet ${className}`} {...rest} />;
}

export function PageHeader({ title, eyebrow, actions }: { title: ReactNode; eyebrow?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b border-rule pb-4">
      <div className="min-w-0">
        {eyebrow && <div className="mb-1 text-sm text-muted">{eyebrow}</div>}
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </header>
  );
}

export function SectionTitle({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-3 flex items-baseline justify-between gap-3">
      <h2 className="text-sm font-semibold uppercase tracking-wider text-muted">{children}</h2>
      {aside}
    </div>
  );
}

const CONTROL =
  "w-full rounded-md border border-rule bg-sheet px-3 py-2 text-sm placeholder:text-muted/70 focus:border-ink disabled:opacity-60";

export function Field({ label, hint, children, htmlFor }: { label: string; hint?: ReactNode; children: ReactNode; htmlFor: string }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="block text-sm font-medium">
        {label}
      </label>
      {children}
      {hint && <p className="text-xs text-muted">{hint}</p>}
    </div>
  );
}

export function Input({ className = "", ...rest }: ComponentProps<"input">) {
  return <input className={`${CONTROL} ${className}`} {...rest} />;
}

export function Select({ className = "", ...rest }: ComponentProps<"select">) {
  return <select className={`${CONTROL} ${className}`} {...rest} />;
}

export function ErrorNote({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p role="alert" className="rounded-md border border-confirmed/40 bg-confirmed-wash px-3 py-2 text-sm text-confirmed">
      {children}
    </p>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <p role="status" className="py-10 text-center text-sm text-muted">
      {label}
    </p>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-lg border border-dashed border-rule px-4 py-8 text-center text-sm text-muted">{children}</p>;
}

/** A language tag, shown as text. */
export function Tag({ children }: { children: ReactNode }) {
  return <span className="num rounded border border-rule bg-wash px-1.5 py-0.5 text-xs text-muted">{children}</span>;
}

/** A real <a> styled as a button, for plain downloads that must bypass client routing. */
export function ButtonAnchor({ variant = "secondary", className = "", ...rest }: ComponentProps<"a"> & { variant?: Variant }) {
  return <a className={`${BUTTON_BASE} ${BUTTON[variant]} ${className}`} {...rest} />;
}

/** A failed request, with a way to try again. 404s read as "not found", not as a fault. */
export function ErrorState({ error, onRetry }: { error: { status: number; message: string }; onRetry?: () => void }) {
  const missing = error.status === 404;
  return (
    <div role="alert" className="rounded-lg border border-confirmed/30 bg-confirmed-wash px-5 py-6">
      <p className="font-medium text-confirmed">{missing ? "Not found" : "Something went wrong"}</p>
      <p className="mt-1 text-sm">{missing ? `${error.message}. It may have been deleted, or it belongs to another account.` : error.message}</p>
      {onRetry && !missing && (
        <Button variant="secondary" className="mt-3" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}
