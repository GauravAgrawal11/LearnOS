"use client";

import React from "react";
import { CheckCircle2, AlertCircle, Clock, Loader2, Lock } from "lucide-react";

export type StatusType = "ready" | "processing" | "pending" | "error" | "planned" | "dead";

interface StatusChipProps {
  status: StatusType | string;
  label?: string;
  size?: "sm" | "md";
  className?: string;
}

export function StatusChip({ status, label, size = "md", className = "" }: StatusChipProps) {
  const norm = (status || "pending").toLowerCase();

  const configs: Record<string, { bg: string; text: string; border: string; icon: React.ReactNode; defaultLabel: string }> = {
    ready: {
      bg: "bg-emerald-50 dark:bg-emerald-950/40",
      text: "text-emerald-700 dark:text-emerald-300",
      border: "border-emerald-200 dark:border-emerald-800",
      icon: <CheckCircle2 className="w-3.5 h-3.5" />,
      defaultLabel: "Ready",
    },
    processing: {
      bg: "bg-amber-50 dark:bg-amber-950/40",
      text: "text-amber-700 dark:text-amber-300",
      border: "border-amber-200 dark:border-amber-800",
      icon: <Loader2 className="w-3.5 h-3.5 animate-spin" />,
      defaultLabel: "Processing",
    },
    pending: {
      bg: "bg-slate-50 dark:bg-slate-900",
      text: "text-slate-600 dark:text-slate-400",
      border: "border-slate-200 dark:border-slate-800",
      icon: <Clock className="w-3.5 h-3.5" />,
      defaultLabel: "Queued",
    },
    error: {
      bg: "bg-rose-50 dark:bg-rose-950/40",
      text: "text-rose-700 dark:text-rose-300",
      border: "border-rose-200 dark:border-rose-800",
      icon: <AlertCircle className="w-3.5 h-3.5" />,
      defaultLabel: "Failed",
    },
    dead: {
      bg: "bg-slate-100 dark:bg-slate-800",
      text: "text-slate-500 dark:text-slate-400",
      border: "border-slate-300 dark:border-slate-700",
      icon: <AlertCircle className="w-3.5 h-3.5" />,
      defaultLabel: "Worker Vanished",
    },
    planned: {
      bg: "bg-slate-100 dark:bg-slate-800/60",
      text: "text-slate-500 dark:text-slate-400",
      border: "border-slate-200 dark:border-slate-700",
      icon: <Lock className="w-3 h-3" />,
      defaultLabel: "Planned",
    },
  };

  const cfg = configs[norm] || configs.pending;
  const displayText = label || cfg.defaultLabel;

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-medium rounded-full border transition-colors ${
        size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs"
      } ${cfg.bg} ${cfg.text} ${cfg.border} ${className}`}
    >
      {cfg.icon}
      <span>{displayText}</span>
    </span>
  );
}
