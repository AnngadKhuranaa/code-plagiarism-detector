"use client";

import { Suspense } from "react";
import { AppShell } from "@/components/app-shell";
import { AuthProvider, useAuthRedirect } from "@/components/auth";
import { Loading } from "@/components/ui";

function Gate({ children }: { children: React.ReactNode }) {
  const state = useAuthRedirect("user");
  if (state.status !== "user") return <Loading />;
  return <AppShell>{children}</AppShell>;
}

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <Suspense fallback={<Loading />}>
        <Gate>{children}</Gate>
      </Suspense>
    </AuthProvider>
  );
}
