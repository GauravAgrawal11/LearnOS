"use client";

import React, { useEffect, useState } from "react";
import {
  Youtube,
  Globe,
  Upload,
  RefreshCw,
  Trash2,
  AlertCircle,
  CheckCircle2,
  Clock,
  Layers,
  ArrowRight,
  FileCheck,
  RotateCcw,
  BookOpen,
} from "lucide-react";
import { API_BASE, apiFetch } from "../apiClient";
import ReaderModal, { CitationTarget } from "../reader/ReaderModal";

export interface ResourceItem {
  id: string;
  project_id: string;
  asset_id: string;
  title: string;
  kind: "youtube" | "web" | "file";
  status: "pending" | "processing" | "ready" | "failed";
  layer_statuses: {
    metadata_status: string;
    text_status: string;
    index_status: string;
    visual_status?: string | null;
  };
  current_stage: string | null;
  error?: any | null;
  file_path?: string | null;
  created_at: string;
}

interface ResourcesViewProps {
  projectId: string;
  projectName: string;
}

export default function ResourcesView({ projectId, projectName }: ResourcesViewProps) {
  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Intake Drawer Form State
  const [intakeTab, setIntakeTab] = useState<"youtube" | "web" | "file">("youtube");
  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [webUrl, setWebUrl] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Deletion Receipt State
  const [deleteReceipt, setDeleteReceipt] = useState<any | null>(null);
  const [readerCitation, setReaderCitation] = useState<CitationTarget | null>(null);

  const fetchResources = async () => {
    try {
      const items = await apiFetch<ResourceItem[]>(`/projects/${projectId}/resources`);
      setResources(items);
      setErrorMsg(null);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to load project resources");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchResources();
    const interval = setInterval(fetchResources, 4000);
    return () => clearInterval(interval);
  }, [projectId]);

  const handleAddResource = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setErrorMsg(null);

    try {
      if (intakeTab === "youtube") {
        if (!youtubeUrl.trim()) return;
        await apiFetch(`/projects/${projectId}/resources`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ type: "youtube", url: youtubeUrl.trim() }),
        });
        setYoutubeUrl("");
      } else if (intakeTab === "web") {
        if (!webUrl.trim()) return;
        await apiFetch(`/projects/${projectId}/resources`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ type: "web", url: webUrl.trim() }),
        });
        setWebUrl("");
      } else if (intakeTab === "file") {
        if (!selectedFile) return;
        const formData = new FormData();
        formData.append("file", selectedFile);
        const res = await fetch(`${API_BASE}/projects/${projectId}/resources`, {
          method: "POST",
          body: formData,
        });
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData?.error?.message || "File upload failed");
        }
        setSelectedFile(null);
      }
      await fetchResources();
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to add resource");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRetry = async (resourceId: string) => {
    try {
      await apiFetch(`/resources/${resourceId}/retry`, { method: "POST" });
      await fetchResources();
    } catch (err: any) {
      alert(`Retry failed: ${err.message}`);
    }
  };

  const handleDelete = async (resourceId: string, title: string) => {
    if (!window.confirm(`Permanently remove "${title}"? If unreferenced by other projects, its assets and vector index will be purged.`)) {
      return;
    }
    try {
      const receipt = await apiFetch<any>(`/resources/${resourceId}`, { method: "DELETE" });
      setDeleteReceipt(receipt);
      await fetchResources();
    } catch (err: any) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  const getKindBadge = (kind: string) => {
    switch (kind) {
      case "youtube":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/40 dark:text-red-400 dark:border-red-900">
            <Youtube className="w-3.5 h-3.5 text-red-600 dark:text-red-400" /> YouTube
          </span>
        );
      case "web":
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950/40 dark:text-sky-400 dark:border-sky-900">
            <Globe className="w-3.5 h-3.5 text-sky-600 dark:text-sky-400" /> Web Article
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-violet-50 text-violet-700 border border-violet-200 dark:bg-violet-950/40 dark:text-violet-400 dark:border-violet-900">
            <FileCheck className="w-3.5 h-3.5 text-violet-600 dark:text-violet-400" /> File / PDF
          </span>
        );
    }
  };

  const getStatusBadge = (status: string, stage: string | null) => {
    if (status === "ready") {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-400 dark:border-emerald-900">
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> Ready
        </span>
      );
    }
    if (status === "failed") {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-400 dark:border-rose-900">
          <AlertCircle className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" /> Failed
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200 dark:bg-amber-950/40 dark:text-amber-400 dark:border-amber-900 animate-pulse">
        <Clock className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400 animate-spin" />
        {stage ? `Processing: ${stage}` : "Queued"}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      {/* Title & Stats */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-200 dark:border-slate-800">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Sources & Learning Materials
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Ingest study resources into <span className="font-semibold text-slate-800 dark:text-slate-200">{projectName}</span>. Ingested assets are deduplicated and indexed locally.
          </p>
        </div>
        <div className="text-xs text-slate-500 dark:text-slate-400 bg-white dark:bg-slate-900 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-800 shadow-sm flex items-center gap-2">
          <Layers className="w-4 h-4 text-indigo-500" />
          <span>{resources.length} {resources.length === 1 ? "source indexed" : "sources indexed"}</span>
        </div>
      </div>

      {/* Deletion Receipt Alert */}
      {deleteReceipt && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl dark:bg-emerald-950/30 dark:border-emerald-900 flex items-start justify-between">
          <div className="flex gap-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
            <div className="text-sm text-emerald-900 dark:text-emerald-200">
              <span className="font-semibold">Resource Removed:</span> Receipt ID{" "}
              <code className="text-xs bg-emerald-100 dark:bg-emerald-900 px-1 py-0.5 rounded">{deleteReceipt.id}</code>
              <p className="mt-1 text-xs text-emerald-700 dark:text-emerald-400">
                Purged: {deleteReceipt.counts?.orphaned_assets_purged || 0} orphaned assets, {deleteReceipt.counts?.orphaned_vectors_purged || 0} vectors.
              </p>
            </div>
          </div>
          <button
            onClick={() => setDeleteReceipt(null)}
            className="text-xs text-emerald-700 hover:underline dark:text-emerald-400 ml-4"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Error Message */}
      {errorMsg && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs dark:bg-rose-950/40 dark:border-rose-900 dark:text-rose-400 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {errorMsg}
        </div>
      )}

      {/* Intake Drawer */}
      <div className="p-5 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <div className="flex items-center gap-2 mb-4">
          <button
            type="button"
            onClick={() => setIntakeTab("youtube")}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
              intakeTab === "youtube"
                ? "bg-red-50 text-red-700 border border-red-200 dark:bg-red-950/50 dark:text-red-300 dark:border-red-900"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <Youtube className="w-4 h-4 text-red-600 dark:text-red-400" />
            YouTube Video
          </button>

          <button
            type="button"
            onClick={() => setIntakeTab("web")}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
              intakeTab === "web"
                ? "bg-sky-50 text-sky-700 border border-sky-200 dark:bg-sky-950/50 dark:text-sky-300 dark:border-sky-900"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <Globe className="w-4 h-4 text-sky-600 dark:text-sky-400" />
            Web Article
          </button>

          <button
            type="button"
            onClick={() => setIntakeTab("file")}
            className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
              intakeTab === "file"
                ? "bg-violet-50 text-violet-700 border border-violet-200 dark:bg-violet-950/50 dark:text-violet-300 dark:border-violet-900"
                : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            }`}
          >
            <Upload className="w-4 h-4 text-violet-600 dark:text-violet-400" />
            Upload PDF / Media
          </button>
        </div>

        <form onSubmit={handleAddResource} className="space-y-3">
          {intakeTab === "youtube" && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                YouTube URL
              </label>
              <div className="flex gap-2">
                <input
                  type="url"
                  required
                  placeholder="https://www.youtube.com/watch?v=... or https://youtu.be/..."
                  value={youtubeUrl}
                  onChange={(e) => setYoutubeUrl(e.target.value)}
                  className="flex-1 px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
                <button
                  type="submit"
                  disabled={isSubmitting || !youtubeUrl.trim()}
                  className="px-4 py-2 bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white text-xs font-medium rounded-lg shadow-sm transition-colors flex items-center gap-1.5"
                >
                  {isSubmitting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <ArrowRight className="w-3.5 h-3.5" />}
                  Ingest Video
                </button>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Fetches video metadata and transcripts with precise timestamp anchors for grounded Q&A.
              </p>
            </div>
          )}

          {intakeTab === "web" && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Article / Webpage URL
              </label>
              <div className="flex gap-2">
                <input
                  type="url"
                  required
                  placeholder="https://example.com/article..."
                  value={webUrl}
                  onChange={(e) => setWebUrl(e.target.value)}
                  className="flex-1 px-3 py-2 text-sm rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
                <button
                  type="submit"
                  disabled={isSubmitting || !webUrl.trim()}
                  className="px-4 py-2 bg-sky-600 hover:bg-sky-700 disabled:opacity-50 text-white text-xs font-medium rounded-lg shadow-sm transition-colors flex items-center gap-1.5"
                >
                  {isSubmitting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <ArrowRight className="w-3.5 h-3.5" />}
                  Ingest Webpage
                </button>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Protected against SSRF (private ranges, loopbacks, and metadata IPs strictly blocked).
              </p>
            </div>
          )}

          {intakeTab === "file" && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Upload File (PDF, Audio, Video)
              </label>
              <div className="flex items-center gap-3">
                <input
                  type="file"
                  required
                  accept=".pdf,.mp4,.mp3,.wav,.m4a"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  className="block w-full text-xs text-slate-500 dark:text-slate-400 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-violet-50 file:text-violet-700 dark:file:bg-violet-950 dark:file:text-violet-300 hover:file:bg-violet-100 cursor-pointer"
                />
                <button
                  type="submit"
                  disabled={isSubmitting || !selectedFile}
                  className="px-4 py-2 bg-violet-600 hover:bg-violet-700 disabled:opacity-50 text-white text-xs font-medium rounded-lg shadow-sm transition-colors shrink-0 flex items-center gap-1.5"
                >
                  {isSubmitting ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
                  Upload
                </button>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                Content is SHA-256 hashed and verified via magic bytes. PDF pages and Whisper audio transcripts are preserved.
              </p>
            </div>
          )}
        </form>
      </div>

      {/* Resources List */}
      {loading ? (
        <div className="text-center py-12 text-slate-400">
          <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2 text-indigo-500" />
          <p className="text-xs">Loading resources...</p>
        </div>
      ) : resources.length === 0 ? (
        <div className="text-center py-12 px-4 bg-white dark:bg-slate-900 rounded-2xl border border-dashed border-slate-300 dark:border-slate-800">
          <Layers className="w-8 h-8 text-slate-400 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200">No resources added yet</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Add a YouTube video, web article, or lecture PDF above to start learning.
          </p>
        </div>
      ) : (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm divide-y divide-slate-100 dark:divide-slate-800/80 overflow-hidden">
          {resources.map((item) => (
            <div key={item.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-slate-50/50 dark:hover:bg-slate-800/40 transition-colors">
              <div className="flex items-start gap-3 min-w-0">
                <div className="shrink-0 mt-0.5">{getKindBadge(item.kind)}</div>
                <div className="min-w-0">
                  <h4 className="text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">
                    {item.title}
                  </h4>
                  <div className="flex flex-wrap items-center gap-2 mt-1 text-[11px] text-slate-500 dark:text-slate-400">
                    <span>Added {new Date(item.created_at).toLocaleDateString()}</span>
                    <span>•</span>
                    <span className="font-mono text-[10px]">Asset ID: {item.asset_id.slice(0, 8)}</span>
                    {item.error && (
                      <span className="text-rose-600 dark:text-rose-400 font-medium truncate max-w-xs" title={JSON.stringify(item.error)}>
                        Error: {item.error.error || "Processing failed"}
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-2 shrink-0 self-end sm:self-center">
                {getStatusBadge(item.status, item.current_stage)}

                {item.status === "failed" && (
                  <button
                    onClick={() => handleRetry(item.id)}
                    className="p-1.5 text-xs text-amber-600 hover:text-amber-700 hover:bg-amber-50 dark:hover:bg-amber-950/40 rounded-lg transition-colors flex items-center gap-1"
                    title="Retry processing"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    <span>Retry</span>
                  </button>
                )}

                {item.status === "ready" && (
                  <button
                    onClick={() =>
                      setReaderCitation({
                        source_type: item.kind === "file" ? "pdf" : item.kind,
                        source_title: item.title,
                        label: item.kind === "youtube" ? "▶ Video Lecture" : "Source Document",
                        page_number: item.kind === "file" ? 1 : undefined,
                        snippet: `Verified full text extracted and indexed from ${item.title}`,
                      })
                    }
                    className="p-1.5 text-xs text-lagoon hover:text-lagoon-hover hover:bg-lagoon-50 dark:hover:bg-lagoon-950/40 rounded-lg transition-colors flex items-center gap-1 font-medium"
                    title="Open in evidence reader"
                  >
                    <BookOpen className="w-3.5 h-3.5" />
                    <span className="hidden md:inline">Read</span>
                  </button>
                )}

                <button
                  onClick={() => handleDelete(item.id, item.title)}
                  className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg transition-colors"
                  title="Remove resource"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Signature Evidence Reader Modal */}
      <ReaderModal citation={readerCitation} onClose={() => setReaderCitation(null)} />
    </div>
  );
}
