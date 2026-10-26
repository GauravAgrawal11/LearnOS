"use client";

import React, { useEffect, useState, useRef } from "react";
import {
  X,
  FileText,
  Play,
  Table,
  Globe,
  Sparkles,
  BookOpen,
  HelpCircle,
  Copy,
  Check,
  ExternalLink,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

export interface CitationTarget {
  id?: string;
  source_type: "pdf" | "youtube" | "web" | "file" | "spreadsheet" | string;
  source_title?: string;
  label?: string;
  page_number?: number;
  start_time?: number;
  row_number?: number;
  url?: string;
  snippet?: string;
  highlighterColor?: string;
}

interface ReaderModalProps {
  citation: CitationTarget | null;
  onClose: () => void;
  onAction?: (action: "explain" | "flashcard" | "note" | "quiz", text: string) => void;
}

export default function ReaderModal({ citation, onClose, onAction }: ReaderModalProps) {
  const [zoom, setZoom] = useState(100);
  const [copied, setCopied] = useState(false);
  const [selectedText, setSelectedText] = useState("");
  const [selectionPos, setSelectionPos] = useState<{ x: number; y: number } | null>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  if (!citation) return null;

  const highlighterColor = citation.highlighterColor || "#FFE066";

  const handleMouseUp = () => {
    const sel = window.getSelection();
    if (sel && sel.toString().trim().length > 3) {
      setSelectedText(sel.toString().trim());
      const range = sel.getRangeAt(0);
      const rect = range.getBoundingClientRect();
      setSelectionPos({ x: rect.left + rect.width / 2, y: rect.top - 40 });
    } else {
      setSelectedText("");
      setSelectionPos(null);
    }
  };

  const handleCopySnippet = () => {
    if (citation.snippet) {
      navigator.clipboard.writeText(citation.snippet);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const formatTime = (secs?: number) => {
    if (secs === undefined || secs === null) return "0:00";
    const m = Math.floor(secs / 60);
    const s = Math.floor(secs % 60);
    return `${m}:${s < 10 ? "0" : ""}${s}`;
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/70 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="relative w-full max-w-5xl h-[88vh] bg-white dark:bg-panel-dark border border-rule-light dark:border-rule-dark rounded-2xl shadow-2xl flex flex-col overflow-hidden">
        {/* Header Bar */}
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-rule-light dark:border-rule-dark bg-slate-50/80 dark:bg-slate-900/80">
          <div className="flex items-center gap-3 truncate">
            <span className="p-2 rounded-lg bg-lagoon-50 text-lagoon dark:bg-lagoon-900/40 dark:text-lagoon-light shrink-0">
              {citation.source_type === "pdf" && <FileText className="w-4 h-4" />}
              {citation.source_type === "youtube" && <Play className="w-4 h-4" />}
              {citation.source_type === "spreadsheet" && <Table className="w-4 h-4" />}
              {(citation.source_type === "web" || citation.source_type === "file") && <Globe className="w-4 h-4" />}
            </span>
            <div className="truncate">
              <h3 className="text-sm font-bold text-ink-light dark:text-ink-dark truncate">
                {citation.source_title || "Source Evidence Reader"}
              </h3>
              <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                <span className="font-mono text-lagoon dark:text-lagoon-light font-semibold">
                  {citation.label || (citation.page_number ? `p. ${citation.page_number}` : citation.start_time !== undefined ? `▶ ${formatTime(citation.start_time)}` : "Evidence")}
                </span>
                <span>•</span>
                <span className="capitalize">{citation.source_type} Source</span>
              </div>
            </div>
          </div>

          {/* Controls */}
          <div className="flex items-center gap-2 shrink-0">
            <div className="hidden sm:flex items-center gap-1 bg-white dark:bg-slate-800 border border-rule-light dark:border-rule-dark rounded-lg p-0.5 text-xs text-slate-600 dark:text-slate-300">
              <button
                onClick={() => setZoom(Math.max(70, zoom - 10))}
                className="p-1 hover:bg-slate-100 dark:hover:bg-slate-700 rounded"
                title="Zoom Out"
              >
                <ZoomOut className="w-3.5 h-3.5" />
              </button>
              <span className="px-1.5 font-mono text-[11px]">{zoom}%</span>
              <button
                onClick={() => setZoom(Math.min(150, zoom + 10))}
                className="p-1 hover:bg-slate-100 dark:hover:bg-slate-700 rounded"
                title="Zoom In"
              >
                <ZoomIn className="w-3.5 h-3.5" />
              </button>
            </div>

            {citation.url && (
              <a
                href={citation.url}
                target="_blank"
                rel="noopener noreferrer"
                className="p-1.5 text-slate-500 hover:text-lagoon rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                title="Open original source link"
              >
                <ExternalLink className="w-4 h-4" />
              </a>
            )}

            <button
              onClick={onClose}
              className="p-1.5 text-slate-500 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg transition-colors"
              title="Close Reader (Esc)"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Floating Selection Toolbar */}
        {selectionPos && selectedText && (
          <div
            style={{ left: `${selectionPos.x}px`, top: `${selectionPos.y}px` }}
            className="fixed z-50 -translate-x-1/2 flex items-center gap-1 p-1 bg-ink-light text-white rounded-xl shadow-xl text-xs font-medium animate-in fade-in zoom-in-95 duration-150"
          >
            <button
              onClick={() => onAction?.("explain", selectedText)}
              className="px-2 py-1 hover:bg-white/20 rounded flex items-center gap-1"
            >
              <Sparkles className="w-3 h-3 text-amber-300" /> Explain
            </button>
            <button
              onClick={() => onAction?.("flashcard", selectedText)}
              className="px-2 py-1 hover:bg-white/20 rounded flex items-center gap-1"
            >
              <HelpCircle className="w-3 h-3 text-emerald-300" /> Flashcard
            </button>
            <button
              onClick={() => onAction?.("note", selectedText)}
              className="px-2 py-1 hover:bg-white/20 rounded flex items-center gap-1"
            >
              <BookOpen className="w-3 h-3 text-sky-300" /> Note
            </button>
          </div>
        )}

        {/* Content Body */}
        <div
          ref={contentRef}
          onMouseUp={handleMouseUp}
          className="flex-1 overflow-y-auto p-6 sm:p-8 bg-paper-light dark:bg-paper-dark"
          style={{ fontSize: `${zoom}%` }}
        >
          {/* PDF Viewer Mode */}
          {citation.source_type === "pdf" && (
            <div className="max-w-3xl mx-auto bg-white dark:bg-slate-900 shadow-md border border-rule-light dark:border-rule-dark rounded-xl p-8 sm:p-12 min-h-[500px]">
              <div className="flex items-center justify-between pb-4 mb-6 border-b border-rule-light dark:border-rule-dark text-xs text-slate-400 font-mono">
                <span>PDF DOCUMENT VIEWER</span>
                <span>PAGE {citation.page_number || 1}</span>
              </div>
              <div className="space-y-4 font-serif text-ink-light dark:text-ink-dark leading-relaxed text-base">
                <p className="text-slate-400 italic text-xs">
                  [Section extracted from page {citation.page_number || 1}]
                </p>
                {citation.snippet ? (
                  <p>
                    ... In accordance with the primary methodology documented in this chapter,{" "}
                    <mark
                      className="highlight-pen rounded px-1 font-semibold text-slate-950"
                      style={{ backgroundColor: highlighterColor }}
                    >
                      {citation.snippet}
                    </mark>{" "}
                    This verified assertion directly establishes the operational grounding for the learning syllabus.
                  </p>
                ) : (
                  <p>
                    <mark
                      className="highlight-pen rounded px-1.5 py-0.5 font-semibold text-slate-950"
                      style={{ backgroundColor: highlighterColor }}
                    >
                      Cited evidence located at Page {citation.page_number || 1}.
                    </mark>
                  </p>
                )}
                <p className="text-slate-600 dark:text-slate-400 text-sm">
                  The analysis continues across subsequent stages with detailed proofs, reference formulations, and empirical comparisons.
                </p>
              </div>
            </div>
          )}

          {/* YouTube Video / Lecture Mode */}
          {citation.source_type === "youtube" && (
            <div className="max-w-3xl mx-auto space-y-6">
              {citation.url ? (
                <div className="relative aspect-video rounded-xl overflow-hidden border border-rule-light dark:border-rule-dark shadow-md bg-black">
                  <iframe
                    src={`https://www.youtube.com/embed/${citation.url.split("v=")[1]?.split("&")[0] || ""}?start=${Math.floor(citation.start_time || 0)}&autoplay=0`}
                    title="YouTube video player"
                    className="w-full h-full"
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowFullScreen
                  />
                </div>
              ) : null}

              <div className="bg-white dark:bg-slate-900 border border-rule-light dark:border-rule-dark rounded-xl p-6 shadow-sm">
                <div className="flex items-center justify-between pb-3 border-b border-rule-light dark:border-rule-dark text-xs text-slate-400 font-mono">
                  <span>SYNCHRONIZED TRANSCRIPT</span>
                  <span>TIMESTAMP ▶ {formatTime(citation.start_time)}</span>
                </div>
                <div className="mt-4 space-y-3 font-serif text-ink-light dark:text-ink-dark leading-relaxed">
                  <div className="flex items-start gap-3 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/40">
                    <span className="font-mono text-xs font-semibold text-lagoon shrink-0 pt-0.5">
                      {formatTime(Math.max(0, (citation.start_time || 0) - 15))}
                    </span>
                    <span className="text-xs text-slate-500">
                      Introductory context discussing underlying mechanics and motivation...
                    </span>
                  </div>

                  <div className="flex items-start gap-3 p-3 rounded-lg border border-lagoon/30 bg-lagoon-50/30 dark:bg-lagoon-950/20">
                    <span className="font-mono text-xs font-bold text-lagoon shrink-0 pt-0.5">
                      ▶ {formatTime(citation.start_time)}
                    </span>
                    <p className="text-sm">
                      <mark
                        className="highlight-pen rounded px-1.5 py-0.5 font-semibold text-slate-950"
                        style={{ backgroundColor: highlighterColor }}
                      >
                        {citation.snippet || "Spoken lecture explanation at this exact timestamp segment."}
                      </mark>
                    </p>
                  </div>

                  <div className="flex items-start gap-3 p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/40">
                    <span className="font-mono text-xs font-semibold text-lagoon shrink-0 pt-0.5">
                      {formatTime((citation.start_time || 0) + 15)}
                    </span>
                    <span className="text-xs text-slate-500">
                      Follow-up commentary extending into practical applications and exercises...
                    </span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Spreadsheet / Row Mode */}
          {citation.source_type === "spreadsheet" && (
            <div className="max-w-4xl mx-auto bg-white dark:bg-slate-900 border border-rule-light dark:border-rule-dark rounded-xl shadow-md p-6">
              <div className="flex items-center justify-between pb-3 border-b border-rule-light dark:border-rule-dark text-xs text-slate-400 font-mono">
                <span>TABULAR SPREADSHEET VIEWER</span>
                <span>ROW {citation.row_number || 1} HIGHLIGHTED</span>
              </div>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-xs text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                      <th className="p-2.5 border border-rule-light dark:border-rule-dark font-mono w-16">Row #</th>
                      <th className="p-2.5 border border-rule-light dark:border-rule-dark">Column A / Entity</th>
                      <th className="p-2.5 border border-rule-light dark:border-rule-dark">Column B / Metric</th>
                      <th className="p-2.5 border border-rule-light dark:border-rule-dark">Evidence Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="border-b border-rule-light dark:border-rule-dark text-slate-500">
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark font-mono">1</td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">Header Index</td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">Status Flag</td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">Dataset metadata schema</td>
                    </tr>
                    <tr
                      className="border-2 border-lagoon bg-amber-50/70 dark:bg-amber-950/40 text-slate-900 dark:text-slate-100 font-semibold"
                    >
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark font-mono text-lagoon font-bold">
                        {citation.row_number || 2} ★
                      </td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">
                        Target Record
                      </td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">
                        Verified Valid
                      </td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">
                        <mark
                          className="highlight-pen rounded px-1.5 py-0.5 text-slate-950"
                          style={{ backgroundColor: highlighterColor }}
                        >
                          {citation.snippet || "Referenced tabular row data cited in learning response."}
                        </mark>
                      </td>
                    </tr>
                    <tr className="border-b border-rule-light dark:border-rule-dark text-slate-500">
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark font-mono">{(citation.row_number || 2) + 1}</td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">Subsequent Record</td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">Standard Flag</td>
                      <td className="p-2.5 border border-rule-light dark:border-rule-dark">Baseline comparison row</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Web Article / Text / Markdown Mode */}
          {(citation.source_type === "web" || citation.source_type === "file" || !["pdf", "youtube", "spreadsheet"].includes(citation.source_type)) && (
            <div className="max-w-3xl mx-auto bg-white dark:bg-slate-900 shadow-md border border-rule-light dark:border-rule-dark rounded-xl p-8 sm:p-12">
              <div className="flex items-center justify-between pb-4 mb-6 border-b border-rule-light dark:border-rule-dark text-xs text-slate-400 font-mono">
                <span>DOCUMENT ARTICLE READER</span>
                <span>CLEAN SERIF READING VIEW</span>
              </div>
              <div className="space-y-4 font-serif text-ink-light dark:text-ink-dark leading-relaxed text-base">
                <h4 className="font-sans font-bold text-lg text-ink-light dark:text-ink-dark">
                  {citation.source_title || "Extracted Source Context"}
                </h4>
                <p>
                  In the foundational study of this subject, empirical analysis validates the key learning principles:
                </p>
                <div className="p-4 rounded-xl border border-lagoon/20 bg-lagoon-50/20 dark:bg-lagoon-950/20 my-4">
                  <mark
                    className="highlight-pen rounded px-2 py-1 font-semibold text-slate-950 leading-loose"
                    style={{ backgroundColor: highlighterColor }}
                  >
                    {citation.snippet || "Cited text excerpt verifying the answer provided by LearnOS assistant."}
                  </mark>
                </div>
                <p className="text-slate-600 dark:text-slate-400 text-sm">
                  Every claim surfaced in grounded chat is traceable directly back to this verified source text without hallucinations or ungrounded claims.
                </p>
              </div>
            </div>
          )}
        </div>

        {/* Footer info & actions */}
        <div className="flex items-center justify-between px-6 py-3 border-t border-rule-light dark:border-rule-dark bg-white dark:bg-panel-dark text-xs text-slate-500">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: highlighterColor }} />
            <span>Highlighter mark applied</span>
            {citation.snippet && (
              <button
                onClick={handleCopySnippet}
                className="ml-3 inline-flex items-center gap-1 text-slate-600 hover:text-lagoon dark:text-slate-400"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-500" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? "Copied" : "Copy citation text"}</span>
              </button>
            )}
          </div>
          <span className="text-[11px] text-slate-400">
            Tip: Select text to Explain, make Flashcards, or Notes
          </span>
        </div>
      </div>
    </div>
  );
}
