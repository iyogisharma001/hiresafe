import type { Metadata } from "next";
import { StatusView } from "@/components/StatusView";

export const metadata: Metadata = {
  title: "Status",
  robots: { index: false, follow: false },
};

export default function StatusPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold">HireSafe status</h1>
      <StatusView />
    </>
  );
}
