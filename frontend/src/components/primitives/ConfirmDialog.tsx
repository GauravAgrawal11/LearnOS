"use client";

import React, { useState } from "react";
import { AlertTriangle, X } from "lucide-react";

interface ConfirmDialogProps {
  isOpen: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  requiredConfirmationText?: string;
  isDestructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export function ConfirmDialog({
  isOpen,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  requiredConfirmationText,
  isDestructive = true,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const [typedInput, setTypedInput] = useState("");

  if (!isOpen) return null;

  const isConfirmed = requiredConfirmationText
    ? typedInput.trim() === requiredConfirmationText.trim()
    : true;

  const handleConfirm = () => {
    if (isConfirmed) {
      onConfirm();
      setTypedInput("");
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 animate-fade-in">
      <div className="w-full max-w-md bg-panel-light dark:bg-panel-dark border border-rule-light dark:border-rule-dark rounded-xl shadow-2xl overflow-hidden p-6">
        <div className="flex items-start justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className={`w-9 h-9 rounded-lg flex items-center justify-center ${
              isDestructive
                ? "bg-rose-50 text-signal dark:bg-rose-950/60 dark:text-rose-400"
                : "bg-lagoon-50 text-lagoon dark:bg-lagoon-900/40 dark:text-lagoon-light"
            }`}>
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-ink-light dark:text-ink-dark">{title}</h3>
            </div>
          </div>
          <button
            onClick={onCancel}
            className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <p className="text-xs text-slate-600 dark:text-slate-300 mb-4 leading-relaxed whitespace-pre-line">
          {description}
        </p>

        {requiredConfirmationText && (
          <div className="mb-4">
            <label className="block text-[11px] font-medium text-slate-500 mb-1">
              Type <strong className="text-signal font-mono">{requiredConfirmationText}</strong> to confirm:
            </label>
            <input
              type="text"
              value={typedInput}
              onChange={(e) => setTypedInput(e.target.value)}
              placeholder={requiredConfirmationText}
              className="w-full px-3 py-1.5 text-xs font-mono rounded-lg border border-rule-light dark:border-rule-dark bg-paper-light dark:bg-paper-dark text-ink-light dark:text-ink-dark focus:outline-none focus:border-lagoon"
              autoFocus
            />
          </div>
        )}

        <div className="flex items-center justify-end gap-2 pt-2 border-t border-rule-light dark:border-rule-dark">
          <button
            type="button"
            onClick={onCancel}
            className="px-3 py-1.5 text-xs font-medium rounded-lg border border-rule-light dark:border-rule-dark text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={!isConfirmed}
            className={`px-3.5 py-1.5 text-xs font-medium rounded-lg text-white transition-all ${
              isDestructive
                ? "bg-signal hover:bg-rose-700 disabled:opacity-40"
                : "bg-lagoon hover:bg-lagoon-hover disabled:opacity-40"
            }`}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
