"use client";

import React, { useEffect, useState } from "react";
import {
  FileCode,
  Plus,
  RefreshCw,
  Sparkles,
  BookOpen,
  Calendar,
  CheckCircle2,
  FileText,
  Copy,
} from "lucide-react";
import { apiFetch } from "../apiClient";

export interface ArtifactItem {
  id: string;
  project_id: string;
  kind: "summary" | "cheatsheet" | "glossary" | "timeline" | string;
  content: Record<string, any>;
  created_at: string;
}

interface ArtifactsViewProps {
  projectId: string;
  projectName: string;
}

export default function ArtifactsView({ projectId, projectName }: ArtifactsViewProps) {
  const [artifacts, setArtifacts] = useState<ArtifactItem[]>([]);
  const [activeArtifactId, setActiveArtifactId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);

  // Generate Modal
  const [showGenModal, setShowGenModal] = useState(false);
  const [kind, setKind] = useState<"summary" | "cheatsheet" | "glossary" | "timeline">("summary");
  const [topic, setTopic] = useState("");
  const [isGenerating, setIsGenerating] = useState(false);

  const fetchArtifacts = async () => {
    try {
      const items = await apiFetch<ArtifactItem[]>(`/projects/${projectId}/artifacts`);
      // Filter out raw quiz artifacts if any
      const studyGuides = items.filter((a) => a.kind !== "quiz_questions");
      setArtifacts(studyGuides);
      if (studyGuides.length > 0 && !activeArtifactId) {
        setActiveArtifactId(studyGuides[0].id);
      }
    } catch (err: any) {
      console.error("Failed to load artifacts:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchArtifacts();
  }, [projectId]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsGenerating(true);
    try {
      const res = await apiFetch<ArtifactItem>(`/projects/${projectId}/artifacts/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kind,
          topic: topic.trim() || undefined,
        }),
      });
      setArtifacts([res, ...artifacts]);
      setActiveArtifactId(res.id);
      setShowGenModal(false);
      setTopic("");
    } catch (err: any) {
      alert(`Artifact generation failed: ${err.message}`);
    } finally {
      setIsGenerating(false);
    }
  };

  const activeArtifact = artifacts.find((a) => a.id === activeArtifactId);

  const handleCopyContent = () => {
    if (!activeArtifact) return;
    navigator.clipboard.writeText(JSON.stringify(activeArtifact.content, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const getKindLabel = (k: string) => {
    switch (k) {
      case "summary":
        return "Executive Summary";
      case "cheatsheet":
        return "Formulas & Cheat Sheet";
      case "glossary":
        return "Vocabulary Glossary";
      case "timeline":
        return "Chronological Timeline";
      default:
        return k.toUpperCase();
    }
  };

  return (
    <div className="h-[calc(100vh-14rem)] flex gap-4">
      {/* Sidebar List */}
      <div className="w-72 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3 shadow-sm shrink-0">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <FileCode className="w-4 h-4 text-purple-500" />
            <span>Study Guides ({artifacts.length})</span>
          </div>
          <button
            onClick={() => setShowGenModal(true)}
            className="inline-flex items-center gap-1 px-2.5 py-1 bg-purple-50 hover:bg-purple-100 text-purple-700 dark:bg-purple-950/60 dark:text-purple-300 rounded-lg text-xs font-medium transition-colors"
          >
            <Plus className="w-3.5 h-3.5" /> Synthesize
          </button>
        </div>

        <div className="flex-1 overflow-y-auto mt-2 space-y-1.5 pr-1">
          {loading ? (
            <div className="text-center py-8 text-xs text-slate-400">Loading study guides...</div>
          ) : artifacts.length === 0 ? (
            <div className="text-center py-10 px-2 text-xs text-slate-400">
              No study guides generated yet. Click &ldquo;Synthesize&rdquo; to distill your sources.
            </div>
          ) : (
            artifacts.map((a) => {
              const active = a.id === activeArtifactId;
              return (
                <div
                  key={a.id}
                  onClick={() => setActiveArtifactId(a.id)}
                  className={`p-3 rounded-xl cursor-pointer transition-all border ${
                    active
                      ? "bg-purple-50/80 border-purple-200 dark:bg-purple-950/40 dark:border-purple-900 shadow-sm"
                      : "bg-white dark:bg-slate-800/40 border-transparent hover:border-slate-200 dark:hover:border-slate-700"
                  }`}
                >
                  <span className="text-[10px] font-bold uppercase tracking-wider text-purple-600 dark:text-purple-400">
                    {getKindLabel(a.kind)}
                  </span>
                  <h4 className="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate mt-0.5">
                    {a.content?.overview?.slice(0, 45) || `${getKindLabel(a.kind)} for ${projectName}`}
                  </h4>
                  <div className="flex items-center gap-1 mt-2 text-[10px] text-slate-400">
                    <Calendar className="w-3 h-3" />
                    <span>{new Date(a.created_at).toLocaleDateString()}</span>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Main Content Viewer */}
      <div className="flex-1 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        {activeArtifact ? (
          <div className="flex-1 flex flex-col overflow-hidden">
            {/* Toolbar */}
            <div className="px-6 py-4 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between bg-slate-50/50 dark:bg-slate-900/50">
              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-purple-600 dark:text-purple-400">
                  {getKindLabel(activeArtifact.kind)}
                </span>
                <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">
                  Synthesized Study Guide
                </h3>
              </div>

              <button
                onClick={handleCopyContent}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-50 transition-colors shadow-sm"
              >
                {copied ? <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? "Copied" : "Copy JSON"}
              </button>
            </div>

            {/* Structured Content Viewer */}
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              {activeArtifact.content?.overview && (
                <div className="p-5 rounded-2xl bg-purple-50/50 dark:bg-purple-950/30 border border-purple-200/80 dark:border-purple-900">
                  <h4 className="text-xs font-bold text-purple-900 dark:text-purple-300 uppercase tracking-wider mb-2">
                    Executive Overview
                  </h4>
                  <p className="text-sm text-purple-950 dark:text-purple-100 leading-relaxed font-serif">
                    {activeArtifact.content.overview}
                  </p>
                </div>
              )}

              {activeArtifact.content?.key_takeaways && (
                <div className="space-y-3">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    Key Principles & Takeaways
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {Array.isArray(activeArtifact.content.key_takeaways) ? (
                      activeArtifact.content.key_takeaways.map((item: any, i: number) => (
                        <div
                          key={i}
                          className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-850 text-xs text-slate-800 dark:text-slate-200 leading-relaxed"
                        >
                          <span className="font-semibold text-purple-600 dark:text-purple-400 mr-2">
                            #{i + 1}
                          </span>
                          {typeof item === "string" ? item : item.point || JSON.stringify(item)}
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-slate-700 dark:text-slate-300">
                        {String(activeArtifact.content.key_takeaways)}
                      </p>
                    )}
                  </div>
                </div>
              )}

              {/* Raw structured render fallback if specialized keys not present */}
              {!activeArtifact.content?.overview && !activeArtifact.content?.key_takeaways && (
                <pre className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs font-mono text-slate-800 dark:text-slate-200 overflow-x-auto whitespace-pre-wrap">
                  {JSON.stringify(activeArtifact.content, null, 2)}
                </pre>
              )}
            </div>
          </div>
        ) : (
          <div className="h-full flex flex-col items-center justify-center text-center p-6 text-slate-400">
            <FileCode className="w-10 h-10 text-purple-400 mb-3" />
            <h4 className="text-sm font-semibold text-slate-700 dark:text-slate-300">
              No Guide Selected
            </h4>
            <p className="text-xs text-slate-500 max-w-sm mt-1">
              Select an artifact from the list or click &ldquo;+ Synthesize&rdquo; to distill your sources into summaries and cheatsheets.
            </p>
          </div>
        )}
      </div>

      {/* Generate Artifact Modal */}
      {showGenModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-6 shadow-xl border border-slate-200 dark:border-slate-800">
            <div className="flex items-center gap-2 mb-2 text-purple-600 dark:text-purple-400">
              <Sparkles className="w-5 h-5" />
              <h3 className="text-base font-bold text-slate-900 dark:text-slate-100">Synthesize Study Guide</h3>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mb-4">
              Distill project sources into high-yield structured artifacts.
            </p>

            <form onSubmit={handleGenerate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Artifact Format
                </label>
                <select
                  value={kind}
                  onChange={(e) => setKind(e.target.value as any)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-purple-500"
                >
                  <option value="summary">Executive Summary</option>
                  <option value="cheatsheet">Formulas & Cheat Sheet</option>
                  <option value="glossary">Definitions & Glossary</option>
                  <option value="timeline">Chronological Timeline</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Focus Subject (Optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. Chapter 4, Vector Calculus, Neural Nets"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-purple-500"
                />
              </div>

              <div className="flex justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowGenModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isGenerating}
                  className="px-4 py-2 bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white text-xs font-semibold rounded-lg shadow-sm transition-colors flex items-center gap-1.5"
                >
                  {isGenerating ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                  {isGenerating ? "Synthesizing..." : "Generate Guide"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
