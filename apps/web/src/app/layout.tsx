import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "HireSafe: check a job or internship offer", template: "%s | HireSafe" },
  description:
    "Paste a job or internship offer and see which common scam warning signs it shows.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:p-2"
        >
          Skip to content
        </a>
        <header className="border-b border-slate-300 bg-white">
          <nav
            aria-label="Main"
            className="mx-auto flex w-full max-w-2xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3"
          >
            <Link href="/" className="mr-auto text-lg font-semibold text-foreground">
              HireSafe
            </Link>
            <Link href="/how-it-works" className="text-accent underline-offset-2 hover:underline">
              How it works
            </Link>
            <Link href="/privacy" className="text-accent underline-offset-2 hover:underline">
              Privacy
            </Link>
          </nav>
        </header>
        <main id="main" className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-6 px-4 py-6">
          {children}
        </main>
        <footer className="border-t border-slate-300 px-4 py-4 text-center text-sm text-muted">
          HireSafe gives guidance, not a verdict. If you have lost money, call 1930 or visit{" "}
          <a href="https://cybercrime.gov.in" className="text-accent underline">
            cybercrime.gov.in
          </a>
          .{" "}
          <Link href="/status" className="text-accent underline">
            Status
          </Link>
        </footer>
      </body>
    </html>
  );
}
