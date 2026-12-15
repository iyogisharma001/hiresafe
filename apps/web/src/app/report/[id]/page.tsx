import type { Metadata } from "next";
import { Suspense } from "react";
import { ReportView } from "@/components/ReportView";

// Reports are private: keep them out of search engines.
export const metadata: Metadata = {
  title: "Your report",
  robots: { index: false, follow: false },
};

export default function ReportPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold">Your report</h1>
      <Suspense fallback={<p role="status">Loading your check…</p>}>
        <ReportView />
      </Suspense>
    </>
  );
}
