import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { PageShell } from "@/components/page-shell";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "MIT Extended Dataset",
    template: "%s · MIT Extended Dataset",
  },
  description:
    "Independent research platform for publicly documented MIT admissions data and applicant profiles, with transparent sources and evidence.",
};

export const viewport: Viewport = {
  colorScheme: "dark",
  themeColor: "#121212",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" className="dark">
      <body className="bg-background text-foreground min-h-screen font-sans antialiased">
        <PageShell>{children}</PageShell>
      </body>
    </html>
  );
}
