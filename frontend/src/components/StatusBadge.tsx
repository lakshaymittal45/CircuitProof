import React from "react";
import type { VerificationStatus } from "../types/circuitproof";

const STYLES: Record<VerificationStatus, string> = {
  PASS: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/80 dark:text-emerald-300 dark:border-emerald-700/70",
  FAIL: "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/80 dark:text-red-300 dark:border-red-700/70",
  UNKNOWN: "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/80 dark:text-amber-300 dark:border-amber-700/70",
  NOT_APPLICABLE: "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800/80 dark:text-slate-400 dark:border-slate-700",
  PENDING: "bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/80 dark:text-sky-300 dark:border-sky-700/70",
};

export const StatusBadge: React.FC<{ status: VerificationStatus | string }> = ({ status }) => {
  const key = (status as VerificationStatus) in STYLES ? (status as VerificationStatus) : "UNKNOWN";
  return (
    <span className={`inline-flex items-center px-2 py-0.5 text-[11px] font-mono font-semibold border rounded ${STYLES[key]}`}>
      {status}
    </span>
  );
};
