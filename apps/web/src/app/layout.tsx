import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "HireSafe",
  description:
    "Check whether a job or internship offer shows common scam warning signs.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}
