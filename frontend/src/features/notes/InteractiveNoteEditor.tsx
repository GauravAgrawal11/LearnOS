'use client';

import React, { useState } from 'react';
import {
  FileText,
  Edit3,
  Eye,
  Save,
  Copy,
  Check,
  Calendar,
  Layers,
  Sparkles,
} from 'lucide-react';
import { apiFetch } from '../../features/apiClient';
import MarkdownRenderer from '../chat/MarkdownRenderer';

interface InteractiveNoteEditorProps {
  noteId: string;
  title: string;
  initialContent: string;
  origin?: string;
  createdAt?: string;
  onContentSaved?: (newContent: string) => void;
}

export function InteractiveNoteEditor({
  noteId,
  title,
  initialContent,
  origin,
  createdAt,
  onContentSaved,
}: InteractiveNoteEditorProps) {
  const [content, setContent] = useState(initialContent);
  const [isEditing, setIsEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [copied, setCopied] = useState(false);
  const [savedSuccess, setSavedSuccess] = useState(false);

  const wordCount = content.trim().split(/\s+/).filter(Boolean).length;
  const readTimeMin = Math.max(1, Math.ceil(wordCount / 200));

  const handleSave = async () => {
    setIsSaving(true);
    try {
      if (noteId && !noteId.startsWith('item-') && !noteId.startsWith('gen-')) {
        await apiFetch(`/notes/${noteId}`, {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ content }),
        });
      }
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 2000);
      setIsEditing(false);
      if (onContentSaved) {
        onContentSaved(content);
      }
    } catch (err: any) {
      alert(`Failed to save note: ${err.message}`);
    } finally {
      setIsSaving(false);
    }
  };

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // fallback
    }
  };

  return (
    <div className="w-full max-w-3xl mx-auto flex flex-col space-y-6">
      {/* Header and Note Metadata */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-border">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-1 rounded-md bg-accent/10 text-accent">
              <FileText className="w-4 h-4" />
            </span>
            <h1 className="text-lg font-bold text-text tracking-tight">{title}</h1>
          </div>
          <div className="flex items-center gap-2 mt-1.5 text-xs text-text-muted">
            {origin && (
              <span className="px-2 py-0.5 rounded-full bg-surface-2 border border-border text-[11px] font-medium text-text">
                {origin}
              </span>
            )}
            <span>•</span>
            <span>{wordCount} Words</span>
            <span>•</span>
            <span>~{readTimeMin} min read</span>
            {createdAt && (
              <>
                <span>•</span>
                <span>Created {new Date(createdAt).toLocaleDateString()}</span>
              </>
            )}
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleCopy}
            className="px-2.5 py-1.5 rounded-lg border border-border bg-surface hover:bg-surface-2 text-text-muted hover:text-text text-xs flex items-center gap-1.5 transition"
            title="Copy Note Markdown"
          >
            {copied ? (
              <>
                <Check className="w-3.5 h-3.5 text-emerald-400" />
                <span className="text-emerald-400 font-medium">Copied</span>
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5" />
                <span>Copy</span>
              </>
            )}
          </button>

          {isEditing ? (
            <button
              type="button"
              onClick={handleSave}
              disabled={isSaving}
              className="px-3.5 py-1.5 rounded-lg bg-accent text-accent-contrast text-xs font-semibold hover:brightness-110 flex items-center gap-1.5 transition shadow-sm disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{isSaving ? 'Saving...' : 'Save Changes'}</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setIsEditing(true)}
              className="px-3 py-1.5 rounded-lg border border-border bg-surface hover:bg-surface-2 text-xs font-medium text-text flex items-center gap-1.5 transition"
            >
              <Edit3 className="w-3.5 h-3.5 text-accent" />
              <span>Edit Note</span>
            </button>
          )}
        </div>
      </div>

      {savedSuccess && (
        <div className="p-3 rounded-xl bg-emerald-950/30 border border-emerald-500/40 text-emerald-300 text-xs flex items-center gap-2 animate-in fade-in">
          <Check className="w-4 h-4 text-emerald-400" />
          <span>Note changes successfully saved!</span>
        </div>
      )}

      {/* Main Content Area */}
      {isEditing ? (
        <div className="space-y-3">
          <div className="text-[11px] text-text-muted flex items-center justify-between">
            <span>Markdown supported (headings, bullet points, quotes, code)</span>
            <button
              type="button"
              onClick={() => setIsEditing(false)}
              className="text-accent hover:underline"
            >
              Cancel
            </button>
          </div>
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            rows={18}
            className="w-full p-4 rounded-xl bg-surface-2 border border-border text-sm text-text font-mono leading-relaxed focus:border-accent focus:outline-hidden"
            placeholder="Type your notes here..."
          />
        </div>
      ) : (
        <div className="p-6 rounded-2xl border border-border bg-surface-2 overflow-x-auto">
          <MarkdownRenderer content={content} />
        </div>
      )}
    </div>
  );
}
