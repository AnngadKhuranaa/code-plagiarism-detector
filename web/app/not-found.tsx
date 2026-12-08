import Link from "next/link";

export default function NotFound() {
  return (
    <main className="mx-auto max-w-md px-6 py-24 text-center">
      <h1 className="text-xl font-semibold">Page not found</h1>
      <p className="mt-2 text-sm text-muted">That address does not exist.</p>
      <Link href="/" className="mt-5 inline-block text-sm underline underline-offset-2">
        Back to courses
      </Link>
    </main>
  );
}
