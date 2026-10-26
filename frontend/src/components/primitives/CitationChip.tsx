"use client";

import React from "react";
import { BookOpen, Play, Table, Globe, Presentation, FileText } from "lucide-react";

export interface CitationData {
  label: string;
  sourceType?: string;
  pageNumber?: number | null;
  startTime?: number | null;
  endTime?: number | null;
  url?: string | null;
  snippet?: string;
}

interface CitationChipProps {
  citation: CitationData | string;
  onClick?: () => void;
  className?: string;
}

export function CitationChip({ citation, onClick, className = "" }: CitationChipProps) {
  const label = typeof citation === "string" ? citation : citation.label;
  const cleanLabel = label.replace(/^\[|\]$/g, "");

  // Determine citation icon
  let icon = <BookOpen className="w-3 h-3 text-lagoon" />;
  if (cleanLabel.includes("▶") || cleanLabel.includes("▶️")) {
    if (cleanLabel.toLowerCase().includes("slide")) {
      icon = <Presentation className="w-3 h-3 text-purple-600 dark:text-purple-400" />;
    } else {
      icon = <Play className="w-3 h-3 text-lagoon fill-lagoon/20" />;
    }
  } else if (cleanLabel.toLowerCase().startsWith("p.") || cleanLabel.toLowerCase().includes("page")) {
    icon = <FileText className="w-3 h-3 text-amber-600 dark:text-amber-400" />;
  } else if (cleanLabel.toLowerCase().includes("sheet") || cleanLabel.toLowerCase().includes("row")) {
    icon = <Table className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />;
  } else if (cleanLabel.toLowerCase().startsWith("web")) {
    icon = <Globe className="w-3 h-3 text-sky-600 dark:text-sky-400" />;
  }

  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[11px] font-mono font-medium border border-rule-light dark:border-rule-dark bg-paper-light dark:bg-panel-dark text-ink-light dark:text-ink-dark hover:border-lagoon hover:bg-lagoon-50 dark:hover:bg-lagoon-900/30 transition-all cursor-pointer shadow-2xs select-none ${className}`}
      title={`Jump to evidence: ${cleanLabel}`}
    >
      {icon}
      <span>{cleanLabel}</span>
    </button>
  );
}
