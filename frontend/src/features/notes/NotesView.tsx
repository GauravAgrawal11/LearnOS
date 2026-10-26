"use client";

import React, { useEffect, useState } from "react";
import {
  FileText,
  Plus,
  Trash2,
  Save,
  Highlighter,
  Clock,
  BookOpen,
  Calendar,
  Sparkles,
} from "lucide-react";
import { apiFetch } from "../apiClient";

export interface HighlightItem {
  id: string;
  resource_id: string;
  note_id?: string | null;
  text: string;
  anchor_data?: {
    page_number?: number;
    timestamp_seconds?: number;
  } | null;
  created_at: string;
}

export interface NoteItem {
  id: string;
  project_id: string;
  resource_id?: string | null;
  title: string;
  content: string;
  highlights: HighlightItem[];
  created_at: string;
  updated_at: string;
}

interface NotesViewProps {
  projectId: string;
  projectName: string;
}

export default function NotesView({ projectId, projectName }: NotesViewProps) {
  const [notes, setNotes] = useState<NoteItem[]>([]);
  const [activeNoteId, setActiveNoteId] = useState<string | null>(null);
  const [activeTitle, setActiveTitle] = useState("");
  const [activeContent, setActiveContent] = useState("");
  const [isPreview, setIsPreview] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [loading, setLoading] = useState(true);

  const fetchNotes = async () => {
    try {
      const items = await apiFetch<NoteItem[]>(`/projects/${projectId}/notes`);
      setNotes(items);
      if (items.length > 0 && !activeNoteId) {
        setActiveNoteId(items[0].id);
        setActiveTitle(items[0].title);
        setActiveContent(items[0].content);
      }
    } catch (err: any) {
      console.error("Failed to load notes:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotes();
  }, [projectId]);

  const handleSelectNote = (note: NoteItem) => {
    setActiveNoteId(note.id);
    setActiveTitle(note.title);
    setActiveContent(note.content);
  };

  const handleCreateNote = async () => {
    try {
      const newNote = await apiFetch<NoteItem>(`/projects/${projectId}/notes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: `Study Note ${notes.length + 1}`,
          content: "# Key Takeaways\n\n- Main theorem or observation...\n\n### References\n- [p.1] Verified citation\n",
        }),
      });
      setNotes([newNote, ...notes]);
      handleSelectNote(newNote);
    } catch (err: any) {
      alert(`Failed to create note: ${err.message}`);
    }
  };

  const handleSaveNote = async () => {
    if (!activeNoteId) return;
    setIsSaving(true);
    try {
      const updated = await apiFetch<NoteItem>(`/notes/${activeNoteId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: activeTitle.trim(),
          content: activeContent,
        }),
      });
      setNotes((prev) => prev.map((n) => (n.id === updated.id ? { ...n, title: updated.title, content: updated.content } : n)));
    } catch (err: any) {
      alert(`Save failed: ${err.message}`);
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteNote = async (e: React.MouseEvent, noteId: string) => {
    e.stopPropagation();
    if (!window.confirm("Permanently delete this note?")) return;
    try {
      await apiFetch(`/notes/${noteId}`, { method: "DELETE" });
      const remaining = notes.filter((n) => n.id !== noteId);
      setNotes(remaining);
      if (activeNoteId === noteId) {
        if (remaining.length > 0) {
          handleSelectNote(remaining[0]);
        } else {
          setActiveNoteId(null);
          setActiveTitle("");
          setActiveContent("");
        }
      }
    } catch (err: any) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  const activeNote = notes.find((n) => n.id === activeNoteId);

  return (
    <div className="h-[calc(100vh-14rem)] flex gap-4">
      {/* Notes List Sidebar */}
      <div className="w-72 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-3 shadow-sm shrink-0">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <BookOpen className="w-4 h-4 text-indigo-500" />
            <span>Notes ({notes.length})</span>
          </div>
          <button
            onClick={handleCreateNote}
            className="inline-flex items-center gap-1 px-2.5 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300 rounded-lg text-xs font-medium transition-colors"
          >
            <Plus className="w-3.5 h-3.5" /> New Note
          </button>
        </div>

        <div className="flex-1 overflow-y-auto mt-2 space-y-1.5 pr-1">
          {loading ? (
            <div className="text-center py-8 text-xs text-slate-400">Loading notes...</div>
          ) : notes.length === 0 ? (
            <div className="text-center py-10 px-2 text-xs text-slate-400">
              No notes in {projectName} yet. Click &ldquo;+ New Note&rdquo; to write one.
            </div>
          ) : (
            notes.map((n) => {
              const active = n.id === activeNoteId;
              return (
                <div
                  key={n.id}
                  onClick={() => handleSelectNote(n)}
                  className={`group p-3 rounded-xl cursor-pointer transition-all border ${
                    active
                      ? "bg-indigo-50/80 border-indigo-200 dark:bg-indigo-950/40 dark:border-indigo-900 shadow-sm"
                      : "bg-white dark:bg-slate-800/40 border-transparent hover:border-slate-200 dark:hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <h4 className="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate">
                      {n.title}
                    </h4>
                    <button
                      onClick={(e) => handleDeleteNote(e, n.id)}
                      className="opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-rose-600 rounded transition-opacity"
                      title="Delete note"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400 line-clamp-2 mt-1">
                    {n.content.replace(/[#*`]/g, "") || "Empty note"}
                  </p>
                  <div className="flex items-center gap-2 mt-2 text-[10px] text-slate-400">
                    <Calendar className="w-3 h-3" />
                    <span>{new Date(n.updated_at).toLocaleDateString()}</span>
                    {n.highlights && n.highlights.length > 0 && (
                      <span className="flex items-center gap-0.5 text-amber-600 dark:text-amber-400">
                        <Highlighter className="w-2.5 h-2.5" />
                        {n.highlights.length}
                      </span>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Note Editor Pane */}
      <div className="flex-1 flex flex-col bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        {activeNote ? (
          <>
            {/* Editor Toolbar */}
            <div className="px-5 py-3 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between gap-4 bg-slate-50/50 dark:bg-slate-900/50">
              <input
                type="text"
                value={activeTitle}
                onChange={(e) => setActiveTitle(e.target.value)}
                placeholder="Note Title..."
                className="text-base font-bold text-slate-900 dark:text-slate-100 bg-transparent focus:outline-none flex-1"
              />

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIsPreview(!isPreview)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                    isPreview
                      ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                      : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                  }`}
                >
                  {isPreview ? "Edit Markdown" : "Preview"}
                </button>

                <button
                  type="button"
                  onClick={handleSaveNote}
                  disabled={isSaving}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 text-white rounded-lg text-xs font-semibold transition-colors shadow-sm"
                >
                  <Save className="w-3.5 h-3.5" />
                  {isSaving ? "Saving..." : "Save"}
                </button>
              </div>
            </div>

            {/* Note Content Area */}
            <div className="flex-1 flex overflow-hidden">
              <div className="flex-1 p-5 overflow-y-auto">
                {isPreview ? (
                  <div className="prose prose-sm dark:prose-invert max-w-none whitespace-pre-wrap font-serif text-slate-800 dark:text-slate-200">
                    {activeContent}
                  </div>
                ) : (
                  <textarea
                    value={activeContent}
                    onChange={(e) => setActiveContent(e.target.value)}
                    placeholder="Write your study notes with markdown citations [p.18], [▶️ 12:34]..."
                    className="w-full h-full resize-none font-mono text-sm leading-relaxed text-slate-900 dark:text-slate-100 bg-transparent focus:outline-none placeholder-slate-400"
                  />
                )}
              </div>

              {/* Anchored Highlights Side Column */}
              {activeNote.highlights && activeNote.highlights.length > 0 && (
                <div className="w-64 border-l border-slate-100 dark:border-slate-800 p-4 bg-slate-50/50 dark:bg-slate-900/30 overflow-y-auto space-y-3">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-300">
                    <Highlighter className="w-3.5 h-3.5 text-amber-500" />
                    <span>Anchored Highlights</span>
                  </div>
                  {activeNote.highlights.map((h) => (
                    <div
                      key={h.id}
                      className="p-2.5 rounded-xl bg-amber-50/80 border border-amber-200/80 dark:bg-amber-950/30 dark:border-amber-900 text-xs text-amber-900 dark:text-amber-200 space-y-1"
                    >
                      <p className="italic">&ldquo;{h.text}&rdquo;</p>
                      {h.anchor_data?.page_number && (
                        <span className="inline-block text-[10px] font-semibold bg-amber-100 dark:bg-amber-900/60 px-1.5 py-0.5 rounded">
                          Page {h.anchor_data.page_number}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="h-full flex flex-col items-center justify-center text-center p-6 text-slate-400">
            <FileText className="w-10 h-10 text-indigo-400 mb-3" />
            <h4 className="text-sm font-semibold text-slate-700 dark:text-slate-300">
              No Note Selected
            </h4>
            <p className="text-xs text-slate-500 max-w-sm mt-1">
              Select an existing note from the sidebar or click &ldquo;+ New Note&rdquo; to create a new study document.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
