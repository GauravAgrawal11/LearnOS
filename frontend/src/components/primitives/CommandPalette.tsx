"use client";

import React, { useEffect, useState } from "react";
import { Search, Folder, MessageSquare, BookOpen, Settings, PlayCircle, Download, X } from "lucide-react";

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectProject?: (id: string) => void;
  onOpenIntro?: () => void;
  onExportProject?: () => void;
  projects?: Array<{ id: string; name: string }>;
}

export function CommandPalette({
  isOpen,
  onClose,
  onSelectProject,
  onOpenIntro,
  onExportProject,
  projects = [],
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        if (isOpen) onClose();
        else {
          // Open handled externally or toggled
        }
      }
      if (e.key === "Escape" && isOpen) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const filteredProjects = projects.filter((p) =>
    p.name.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-20 bg-black/60 backdrop-blur-xs p-4 animate-fade-in">
      <div className="w-full max-w-lg bg-panel-light dark:bg-panel-dark border border-rule-light dark:border-rule-dark rounded-xl shadow-2xl overflow-hidden flex flex-col">
        {/* Search Input */}
        <div className="flex items-center px-4 py-3 border-b border-rule-light dark:border-rule-dark">
          <Search className="w-4 h-4 text-slate-400 mr-2.5" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a command or search projects... (Ctrl+K)"
            className="flex-1 bg-transparent text-sm text-ink-light dark:text-ink-dark placeholder-slate-400 focus:outline-none"
            autoFocus
          />
          <button
            onClick={onClose}
            className="text-xs px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 hover:text-slate-700"
          >
            Esc
          </button>
        </div>

        {/* Results List */}
        <div className="max-h-72 overflow-y-auto p-2 space-y-1">
          {/* Quick Actions */}
          <div className="text-[10px] uppercase tracking-wider font-semibold text-slate-400 px-3 py-1">
            Quick Actions
          </div>
          {onOpenIntro && (
            <button
              onClick={() => {
                onOpenIntro();
                onClose();
              }}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs text-left hover:bg-slate-100 dark:hover:bg-slate-800 text-ink-light dark:text-ink-dark transition-colors"
            >
              <PlayCircle className="w-4 h-4 text-lagoon" />
              <span>Watch LearnOS Intro Guide</span>
            </button>
          )}
          {onExportProject && (
            <button
              onClick={() => {
                onExportProject();
                onClose();
              }}
              className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs text-left hover:bg-slate-100 dark:hover:bg-slate-800 text-ink-light dark:text-ink-dark transition-colors"
            >
              <Download className="w-4 h-4 text-emerald-600" />
              <span>Export Active Project as ZIP</span>
            </button>
          )}

          {/* Projects */}
          {filteredProjects.length > 0 && (
            <>
              <div className="text-[10px] uppercase tracking-wider font-semibold text-slate-400 px-3 py-1 mt-2">
                Switch Project
              </div>
              {filteredProjects.map((proj) => (
                <button
                  key={proj.id}
                  onClick={() => {
                    if (onSelectProject) onSelectProject(proj.id);
                    onClose();
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs text-left hover:bg-slate-100 dark:hover:bg-slate-800 text-ink-light dark:text-ink-dark transition-colors"
                >
                  <Folder className="w-4 h-4 text-amber-500" />
                  <span className="font-medium truncate">{proj.name}</span>
                </button>
              ))}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
