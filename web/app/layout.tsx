import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Doppel",
  description: "Code plagiarism detection for programming assignments",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
