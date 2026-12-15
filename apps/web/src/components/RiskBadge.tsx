// Risk level shown with an icon, text and colour together, never colour alone.
import type { Report } from "@/lib/api/client";

type Level = Report["level"];

const STYLES: Record<Level, { box: string; icon: string }> = {
  high: { box: "border-red-700 bg-red-50 text-red-900", icon: "!" },
  medium: { box: "border-amber-700 bg-amber-50 text-amber-950", icon: "!" },
  low: { box: "border-green-700 bg-green-50 text-green-900", icon: "✓" },
  not_enough_information: { box: "border-slate-500 bg-slate-100 text-slate-900", icon: "?" },
};

export function RiskBadge({ level, label }: { level: Level; label: string }) {
  const style = STYLES[level];
  return (
    <p
      className={`inline-flex items-center gap-2 rounded border-2 px-3 py-1 text-lg font-semibold ${style.box}`}
      data-level={level}
    >
      <span
        aria-hidden="true"
        className="inline-flex h-6 w-6 items-center justify-center rounded-full border-2 border-current text-sm"
      >
        {style.icon}
      </span>
      {label}
    </p>
  );
}
