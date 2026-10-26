"use client";

import React from "react";
import { Check, Loader2, AlertCircle, Circle } from "lucide-react";

export interface PipelineStage {
  name: string;
  label: string;
  status: "completed" | "in_progress" | "pending" | "failed";
  batchesDone?: number;
  batchesTotal?: number;
  error?: string;
}

interface StageListProps {
  stages: PipelineStage[];
  className?: string;
}

export function StageList({ stages, className = "" }: StageListProps) {
  return (
    <div className={`space-y-1.5 ${className}`}>
      {stages.map((stage) => {
        let icon = <Circle className="w-3.5 h-3.5 text-slate-300 dark:text-slate-600" />;
        let textColor = "text-slate-400 dark:text-slate-500";

        if (stage.status === "completed") {
          icon = <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 stroke-[2.5]" />;
          textColor = "text-slate-700 dark:text-slate-300";
        } else if (stage.status === "in_progress") {
          icon = <Loader2 className="w-3.5 h-3.5 text-lagoon animate-spin" />;
          textColor = "text-lagoon font-medium dark:text-lagoon-light";
        } else if (stage.status === "failed") {
          icon = <AlertCircle className="w-3.5 h-3.5 text-signal" />;
          textColor = "text-signal font-medium";
        }

        const showBatches =
          stage.status === "in_progress" &&
          stage.batchesTotal !== undefined &&
          stage.batchesTotal > 0;

        return (
          <div key={stage.name} className="flex items-center justify-between text-xs py-0.5">
            <div className="flex items-center gap-2">
              {icon}
              <span className={textColor}>{stage.label}</span>
            </div>
            {showBatches && (
              <span className="font-mono text-[11px] text-slate-500">
                {stage.batchesDone ?? 0}/{stage.batchesTotal}
              </span>
            )}
            {stage.error && (
              <span className="text-[11px] text-signal truncate max-w-[140px]" title={stage.error}>
                {stage.error}
              </span>
            )}
          </div>
        );
      })}
    </div>
  );
}
