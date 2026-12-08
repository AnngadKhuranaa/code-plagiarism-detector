"use client";

import { Suspense } from "react";
import { AuthProvider, useAuthRedirect } from "@/components/auth";
import { Logo } from "@/components/logo";
import { Loading } from "@/components/ui";

function Gate({ children }: { children: React.ReactNode }) {
  const state = useAuthRedirect("anonymous");
  if (state.status !== "anonymous") return <Loading />;
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6 py-12">
      <div className="mb-8">
        <Logo size={36} />
        <p className="mt-3 text-sm text-muted">
          Find copied code in programming assignments, and see exactly why it was flagged. Student
          code never leaves your server.
        </p>
      </div>
      {children}
    </main>
  );
}

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <Suspense fallback={<Loading />}>
        <Gate>{children}</Gate>
      </Suspense>
    </AuthProvider>
  );
}
