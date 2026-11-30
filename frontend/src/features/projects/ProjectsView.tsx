"use client";

import React, { useState } from "react";
import {
  Folder,
  Plus,
  Trash2,
  Calendar,
  FileText,
  CheckCircle2,
  AlertCircle,
  Download,
  Upload,
  LayoutGrid,
  List,
} from "lucide-react";
import { API_BASE, apiFetch, downloadProjectZip } from "../apiClient";

export interface Project {
  id: string;
  name: string;
  description: string | null;
  status: string;
  resource_count: number;
  created_at: string;
  last_activity_at: string | null;
  highlighter_color?: string;
}

interface ProjectsViewProps {
  projects: Project[];
  activeProjectId: string | null;
  onSelectProject: (id: string) => void;
  onRefreshProjects: () => void;
}

const HIGHLIGHTER_COLORS = [
  { name: "Sunny Gold", hex: "#FFE066" },
  { name: "Mint Sage", hex: "#A8E6CF" },
  { name: "Blush Coral", hex: "#FFB3C1" },
  { name: "Lagoon Sky", hex: "#A5D8FF" },
  { name: "Lavender", hex: "#D0BFFF" },
];

export default function ProjectsView({
  projects,
  activeProjectId,
  onSelectProject,
  onRefreshProjects,
}: ProjectsViewProps) {
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showImportModal, setShowImportModal] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [isImporting, setIsImporting] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [selectedColor, setSelectedColor] = useState(HIGHLIGHTER_COLORS[0].hex);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Typed Delete Modal State
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null);
  const [typedConfirmName, setTypedConfirmName] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);

  // Deletion receipt state
  const [deleteReceipt, setDeleteReceipt] = useState<any | null>(null);

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;

    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      const created = await apiFetch<Project>("/projects", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: newName.trim(),
          description: newDesc.trim() || null,
          highlighter_color: selectedColor,
        }),
      });
      setNewName("");
      setNewDesc("");
      setShowCreateModal(false);
      onRefreshProjects();
      onSelectProject(created.id);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to create project");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    if (typedConfirmName.trim() !== deleteTarget.name) return;

    setIsDeleting(true);
    try {
      const receipt = await apiFetch<any>(`/projects/${deleteTarget.id}`, { method: "DELETE" });
      setDeleteReceipt(receipt);
      setDeleteTarget(null);
      setTypedConfirmName("");
      onRefreshProjects();
    } catch (err: any) {
      alert(`Deletion failed: ${err.message}`);
    } finally {
      setIsDeleting(false);
    }
  };

  const handleExportZip = async (e: React.MouseEvent, p: Project) => {
    e.stopPropagation();
    try {
      await downloadProjectZip(p.id, p.name);
    } catch (err: any) {
      alert(`Export failed: ${err.message}`);
    }
  };

  const handleImportZip = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importFile) return;

    setIsImporting(true);
    setErrorMsg(null);
    try {
      const formData = new FormData();
      formData.append("file", importFile);
      const res = await fetch(`${API_BASE}/projects/import`, {
        method: "POST",
        body: formData,
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Import failed");
      }
      const imported = await res.json();
      setShowImportModal(false);
      setImportFile(null);
      onRefreshProjects();
      if (imported.id) onSelectProject(imported.id);
    } catch (err: any) {
      setErrorMsg(err.message || "Failed to import project ZIP");
    } finally {
      setIsImporting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header & Shelf Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-rule-light dark:border-rule-dark">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-ink-light dark:text-ink-dark flex items-center gap-2">
            <span>Workspaces Shelf</span>
            <span className="text-xs font-mono px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              {projects.length}
            </span>
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Isolated local workspaces with deduplicated source assets, grounded chat, and study studio.
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <div className="flex items-center bg-white dark:bg-slate-800 border border-rule-light dark:border-rule-dark rounded-lg p-0.5 shadow-xs">
            <button
              onClick={() => setViewMode("grid")}
              className={`p-1.5 rounded ${viewMode === "grid" ? "bg-slate-100 dark:bg-slate-700 text-lagoon" : "text-slate-400"}`}
              title="Grid shelf view"
            >
              <LayoutGrid className="w-4 h-4" />
            </button>
            <button
              onClick={() => setViewMode("list")}
              className={`p-1.5 rounded ${viewMode === "list" ? "bg-slate-100 dark:bg-slate-700 text-lagoon" : "text-slate-400"}`}
              title="List shelf view"
            >
              <List className="w-4 h-4" />
            </button>
          </div>

          <button
            onClick={() => setShowImportModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 bg-white dark:bg-slate-800 hover:bg-slate-50 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 text-xs font-medium rounded-lg border border-rule-light dark:border-rule-dark shadow-xs transition-colors"
          >
            <Upload className="w-3.5 h-3.5" /> Import ZIP
          </button>

          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-lagoon hover:bg-lagoon-hover text-white text-xs font-medium rounded-lg shadow-sm transition-colors cursor-pointer"
          >
            <Plus className="w-4 h-4" /> New Workspace
          </button>
        </div>
      </div>

      {/* Deletion Receipt Alert */}
      {deleteReceipt && (
        <div className="p-4 bg-emerald-50 border border-emerald-200 rounded-xl dark:bg-emerald-950/30 dark:border-emerald-900 flex items-start justify-between">
          <div className="flex gap-3">
            <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
            <div className="text-sm text-emerald-900 dark:text-emerald-200">
              <span className="font-semibold">Project Permanently Deleted:</span> Receipt ID{" "}
              <code className="text-xs bg-emerald-100 dark:bg-emerald-900 px-1 py-0.5 rounded">{deleteReceipt.id}</code>
              <p className="mt-1 text-xs text-emerald-700 dark:text-emerald-400">
                Purged: {deleteReceipt.counts?.resources || 0} resources, {deleteReceipt.counts?.chats || 0} chats,{" "}
                {deleteReceipt.counts?.notes || 0} notes, {deleteReceipt.counts?.orphaned_assets_purged || 0} orphaned assets. Zero leftovers.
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

      {/* Projects Shelf */}
      {projects.length === 0 ? (
        <div className="text-center py-16 px-4 bg-white dark:bg-slate-900/60 rounded-2xl border border-dashed border-slate-300 dark:border-slate-800">
          <div className="w-12 h-12 rounded-full bg-lagoon-50 dark:bg-lagoon-950/50 text-lagoon dark:text-lagoon-light flex items-center justify-center mx-auto mb-4">
            <Folder className="w-6 h-6" />
          </div>
          <h3 className="text-base font-semibold text-ink-light dark:text-ink-dark">No workspaces yet</h3>
          <p className="text-sm text-slate-500 dark:text-slate-400 max-w-sm mx-auto mt-1 mb-6">
            Get started by creating your first personal learning workspace (e.g. Machine Learning, Biology, Economics).
          </p>
          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center gap-2 px-4 py-2 bg-lagoon hover:bg-lagoon-hover text-white text-sm font-medium rounded-lg shadow-sm transition-colors"
          >
            <Plus className="w-4 h-4" /> Create Workspace
          </button>
        </div>
      ) : viewMode === "grid" ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {projects.map((p, idx) => {
            const isActive = p.id === activeProjectId;
            const dotColor = p.highlighter_color || HIGHLIGHTER_COLORS[idx % HIGHLIGHTER_COLORS.length].hex;
            return (
              <div
                key={p.id}
                onClick={() => onSelectProject(p.id)}
                className={`group relative p-5 bg-white dark:bg-slate-900 rounded-2xl border transition-all cursor-pointer flex flex-col justify-between ${
                  isActive
                    ? "border-lagoon ring-2 ring-lagoon/20 shadow-md"
                    : "border-rule-light dark:border-rule-dark hover:border-slate-300 dark:hover:border-slate-700 hover:shadow-sm"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div className="flex items-center gap-2">
                      <span
                        className="w-3 h-3 rounded-full shrink-0 shadow-xs"
                        style={{ backgroundColor: dotColor }}
                        title="Project Highlighter Pen Color"
                      />
                      <span className="p-1.5 rounded-lg bg-lagoon-50 text-lagoon dark:bg-lagoon-900/40 dark:text-lagoon-light">
                        <Folder className="w-4 h-4" />
                      </span>
                    </div>

                    <div className="flex items-center gap-1.5">
                      <button
                        onClick={(e) => handleExportZip(e, p)}
                        className="p-1.5 text-slate-400 hover:text-lagoon hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors border border-transparent hover:border-rule-light dark:hover:border-rule-dark"
                        title="Export project as self-contained ZIP"
                      >
                        <Download className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          setDeleteTarget(p);
                          setTypedConfirmName("");
                        }}
                        className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg transition-colors border border-transparent hover:border-rose-200 dark:hover:border-rose-900/50"
                        title="Permanently delete workspace"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  <h3 className="text-base font-semibold text-ink-light dark:text-ink-dark group-hover:text-lagoon transition-colors">
                    {p.name}
                  </h3>
                  {p.description && (
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 line-clamp-2">
                      {p.description}
                    </p>
                  )}
                </div>

                <div className="mt-6 pt-4 border-t border-rule-light dark:border-rule-dark flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span className="flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5" /> {p.resource_count} {p.resource_count === 1 ? "source" : "sources"}
                  </span>
                  <span className="flex items-center gap-1.5 font-mono text-[11px]">
                    <Calendar className="w-3.5 h-3.5" />
                    {new Date(p.created_at).toLocaleDateString()}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        /* List Shelf View */
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-rule-light dark:border-rule-dark shadow-sm divide-y divide-rule-light dark:divide-rule-dark overflow-hidden">
          {projects.map((p, idx) => {
            const isActive = p.id === activeProjectId;
            const dotColor = p.highlighter_color || HIGHLIGHTER_COLORS[idx % HIGHLIGHTER_COLORS.length].hex;
            return (
              <div
                key={p.id}
                onClick={() => onSelectProject(p.id)}
                className={`p-4 flex items-center justify-between gap-4 cursor-pointer transition-colors ${
                  isActive ? "bg-lagoon-50/40 dark:bg-lagoon-950/20" : "hover:bg-slate-50 dark:hover:bg-slate-800/40"
                }`}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span className="w-3 h-3 rounded-full shrink-0" style={{ backgroundColor: dotColor }} />
                  <div className="min-w-0">
                    <h4 className="text-sm font-semibold text-ink-light dark:text-ink-dark truncate">{p.name}</h4>
                    {p.description && <p className="text-xs text-slate-400 truncate max-w-md">{p.description}</p>}
                  </div>
                </div>

                <div className="flex items-center gap-4 text-xs text-slate-500 shrink-0">
                  <span>{p.resource_count} sources</span>
                  <span className="font-mono text-[11px] hidden sm:inline">{new Date(p.created_at).toLocaleDateString()}</span>
                  <button
                    onClick={(e) => handleExportZip(e, p)}
                    className="p-1 text-slate-400 hover:text-lagoon rounded"
                    title="Export ZIP"
                  >
                    <Download className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteTarget(p);
                      setTypedConfirmName("");
                    }}
                    className="p-1 text-slate-400 hover:text-rose-600 rounded"
                    title="Delete project"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create Project Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-panel-dark rounded-2xl max-w-md w-full p-6 shadow-2xl border border-rule-light dark:border-rule-dark">
            <h3 className="text-lg font-bold text-ink-light dark:text-ink-dark">Create New Workspace</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 mb-4">
              All learning resources added to this workspace will be deduplicated and indexed locally.
            </p>

            {errorMsg && (
              <div className="mb-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-rose-700 text-xs dark:bg-rose-950/40 dark:border-rose-900 dark:text-rose-400 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                {errorMsg}
              </div>
            )}

            <form onSubmit={handleCreateProject} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Workspace Name *
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Distributed Systems & Databases"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-rule-light dark:border-rule-dark bg-white dark:bg-slate-800 text-ink-light dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-lagoon"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Description (Optional)
                </label>
                <textarea
                  rows={2}
                  placeholder="e.g. MIT 6.824 lectures, Raft paper, and homework."
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-lg border border-rule-light dark:border-rule-dark bg-white dark:bg-slate-800 text-ink-light dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-lagoon"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  Highlighter Accent Color
                </label>
                <div className="flex items-center gap-2">
                  {HIGHLIGHTER_COLORS.map((c) => (
                    <button
                      key={c.hex}
                      type="button"
                      onClick={() => setSelectedColor(c.hex)}
                      className={`w-7 h-7 rounded-full border-2 transition-transform ${
                        selectedColor === c.hex ? "border-slate-800 dark:border-white scale-110 shadow-sm" : "border-transparent opacity-80"
                      }`}
                      style={{ backgroundColor: c.hex }}
                      title={c.name}
                    />
                  ))}
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-lg transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting || !newName.trim()}
                  className="px-4 py-2 bg-lagoon hover:bg-lagoon-hover disabled:opacity-50 text-white text-xs font-medium rounded-lg shadow-sm transition-colors cursor-pointer"
                >
                  {isSubmitting ? "Creating..." : "Create Workspace"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Import Project ZIP Modal */}
      {showImportModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-panel-dark rounded-2xl max-w-md w-full p-6 shadow-2xl border border-rule-light dark:border-rule-dark">
            <h3 className="text-lg font-bold text-ink-light dark:text-ink-dark">Import Workspace ZIP</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 mb-4">
              Upload a previously exported LearnOS `.zip` backup package to restore its projects, notes, and study sets.
            </p>

            <form onSubmit={handleImportZip} className="space-y-4">
              <div className="p-4 rounded-xl border border-dashed border-rule-light dark:border-rule-dark bg-slate-50 dark:bg-slate-800/40 text-center">
                <input
                  type="file"
                  accept=".zip"
                  required
                  onChange={(e) => setImportFile(e.target.files?.[0] || null)}
                  className="text-xs text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-lagoon file:text-white hover:file:bg-lagoon-hover cursor-pointer"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowImportModal(false)}
                  className="px-4 py-2 text-xs font-medium text-slate-600 dark:text-slate-400 hover:bg-slate-100 rounded-lg"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isImporting || !importFile}
                  className="px-4 py-2 bg-lagoon hover:bg-lagoon-hover disabled:opacity-50 text-white text-xs font-medium rounded-lg shadow-sm"
                >
                  {isImporting ? "Importing..." : "Restore Project"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Typed Deletion Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/65 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-panel-dark rounded-2xl max-w-md w-full p-6 shadow-2xl border border-rose-200 dark:border-rose-900/60">
            <div className="flex items-center gap-2.5 text-rose-600 dark:text-rose-400 mb-2">
              <Trash2 className="w-5 h-5 shrink-0" />
              <h3 className="text-base font-bold text-ink-light dark:text-ink-dark">Permanently Delete Workspace</h3>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              This action cannot be undone. All chats, notes, flashcards, quizzes, and study guides in{" "}
              <strong className="text-slate-900 dark:text-white font-semibold">{deleteTarget.name}</strong> will be erased.
              Shared assets used only by this workspace will be cleanly purged.
            </p>

            <div className="my-4 p-3 bg-rose-50 dark:bg-rose-950/30 rounded-xl border border-rose-200 dark:border-rose-900/50">
              <label className="block text-[11px] font-semibold text-rose-800 dark:text-rose-300 mb-1">
                Type <span className="font-mono underline">{deleteTarget.name}</span> to confirm:
              </label>
              <input
                type="text"
                value={typedConfirmName}
                onChange={(e) => setTypedConfirmName(e.target.value)}
                placeholder="Type workspace name exactly"
                className="w-full px-3 py-1.5 text-xs rounded-lg border border-rose-300 dark:border-rose-800 bg-white dark:bg-slate-900 text-slate-900 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-rose-500 font-mono"
              />
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="px-4 py-2 text-xs font-medium text-slate-600 dark:text-slate-400 hover:bg-slate-100 rounded-lg"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={isDeleting || typedConfirmName.trim() !== deleteTarget.name}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-700 disabled:opacity-40 text-white text-xs font-medium rounded-lg shadow-sm"
              >
                {isDeleting ? "Purging..." : "Permanently Delete"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Deletion Receipt Audit Modal */}
      {deleteReceipt && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/65 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="bg-white dark:bg-panel-dark rounded-2xl max-w-md w-full p-6 shadow-2xl border border-emerald-300 dark:border-emerald-800/60">
            <div className="flex items-center gap-2.5 text-emerald-600 dark:text-emerald-400 mb-2">
              <CheckCircle2 className="w-5 h-5 shrink-0" />
              <h3 className="text-base font-bold text-ink-light dark:text-ink-dark">Workspace Permanently Erased</h3>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 mb-4">
              Deletion receipt generated. All data rows, file storage, and vector embeddings were transactional purged with zero leftover orphans.
            </p>

            <div className="p-3.5 bg-slate-50 dark:bg-slate-900 rounded-xl border border-rule-light dark:border-rule-dark space-y-2 text-xs">
              <div className="flex justify-between text-slate-500 font-mono text-[11px]">
                <span>Receipt ID:</span>
                <span className="text-slate-700 dark:text-slate-300 font-semibold">{deleteReceipt.id?.slice(0, 8)}...</span>
              </div>
              <div className="flex justify-between text-slate-500 font-mono text-[11px]">
                <span>Timestamp:</span>
                <span className="text-slate-700 dark:text-slate-300">{new Date(deleteReceipt.created_at || Date.now()).toLocaleTimeString()}</span>
              </div>
              {deleteReceipt.counts && (
                <div className="pt-2 border-t border-rule-light dark:border-rule-dark grid grid-cols-2 gap-2 text-[11px]">
                  {Object.entries(deleteReceipt.counts).map(([k, v]) => (
                    <div key={k} className="flex justify-between bg-white dark:bg-slate-800 px-2 py-1 rounded">
                      <span className="capitalize text-slate-500">{k.replace("_", " ")}:</span>
                      <span className="font-semibold text-rose-600 dark:text-rose-400">-{String(v)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="flex justify-end pt-4">
              <button
                type="button"
                onClick={() => setDeleteReceipt(null)}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg shadow-sm cursor-pointer"
              >
                Close & Continue
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
