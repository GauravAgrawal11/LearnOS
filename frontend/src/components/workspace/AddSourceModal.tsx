'use client';

import React, { useState } from 'react';
import {
  X,
  Youtube,
  Globe,
  Upload,
  FileText,
  Sparkles,
  CheckCircle2,
  AlertCircle,
  Table,
  AlignLeft,
} from 'lucide-react';
import { apiFetch, API_BASE } from '../../features/apiClient';

export type IntakeTabType = 'youtube' | 'file' | 'web' | 'sheet' | 'text';

interface AddSourceModalProps {
  isOpen: boolean;
  onClose: () => void;
  projectId: string;
  projectName: string;
  initialTab?: IntakeTabType;
  onSourceAdded: () => void;
}

export function AddSourceModal({
  isOpen,
  onClose,
  projectId,
  projectName,
  initialTab = 'youtube',
  onSourceAdded,
}: AddSourceModalProps) {
  const [activeTab, setActiveTab] = useState<IntakeTabType>(initialTab);
  const [youtubeUrl, setYoutubeUrl] = useState('');
  const [webUrl, setWebUrl] = useState('');
  const [sheetUrl, setSheetUrl] = useState('');
  const [textTitle, setTextTitle] = useState('');
  const [textContent, setTextContent] = useState('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setErrorMsg(null);
    setSuccessMsg(null);

    try {
      if (activeTab === 'youtube') {
        if (!youtubeUrl.trim()) return;
        await apiFetch(`/projects/${projectId}/resources`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ type: 'youtube', url: youtubeUrl.trim() }),
        });
        setYoutubeUrl('');
        setSuccessMsg('YouTube video queued for transcript & visual indexing!');
      } else if (activeTab === 'web') {
        if (!webUrl.trim()) return;
        await apiFetch(`/projects/${projectId}/resources`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ type: 'web', url: webUrl.trim() }),
        });
        setWebUrl('');
        setSuccessMsg('Web article fetched and indexed successfully!');
      } else if (activeTab === 'sheet') {
        if (!sheetUrl.trim()) return;
        await apiFetch(`/projects/${projectId}/resources`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ type: 'google_sheet', url: sheetUrl.trim() }),
        });
        setSheetUrl('');
        setSuccessMsg('Google Sheet imported and indexed by row & column!');
      } else if (activeTab === 'text') {
        if (!textContent.trim()) return;
        const filename = `${(textTitle.trim() || 'Pasted_Notes').replace(/[^a-zA-Z0-9_-]/g, '_')}.txt`;
        const blob = new Blob([textContent.trim()], { type: 'text/plain;charset=utf-8' });
        const file = new File([blob], filename, { type: 'text/plain' });
        const formData = new FormData();
        formData.append('file', file);
        const res = await fetch(`${API_BASE}/projects/${projectId}/resources`, {
          method: 'POST',
          body: formData,
        });
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData?.error?.message || 'Text upload failed');
        }
        setTextTitle('');
        setTextContent('');
        setSuccessMsg('Pasted content created and indexed as a study source!');
      } else if (activeTab === 'file') {
        if (!selectedFile) return;
        const formData = new FormData();
        formData.append('file', selectedFile);
        const res = await fetch(`${API_BASE}/projects/${projectId}/resources`, {
          method: 'POST',
          body: formData,
        });
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData?.error?.message || 'File upload failed');
        }
        setSelectedFile(null);
        setSuccessMsg('Document uploaded! Processing text and vector embeddings...');
      }

      onSourceAdded();
      setTimeout(() => {
        onClose();
        setSuccessMsg(null);
      }, 1200);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to add resource');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-xs p-3 sm:p-5 select-text animate-in fade-in duration-150"
    >
      <div className="w-full max-w-xl rounded-2xl border border-border bg-surface flex flex-col shadow-2xl overflow-hidden">
        {/* Header Bar */}
        <div className="h-14 border-b border-border bg-surface-2 px-5 flex items-center justify-between shrink-0 select-none">
          <div className="flex items-center gap-2.5">
            <span className="p-1.5 rounded-lg bg-accent/15 text-accent">
              <Sparkles className="w-4 h-4" />
            </span>
            <div>
              <h2 className="text-sm font-bold text-text">Add Knowledge Source</h2>
              <p className="text-[11px] text-text-muted">
                Ingest materials for grounded chat, citations, quizzes and notes
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg border border-border bg-surface hover:bg-surface-3 text-text-muted hover:text-text transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Tab Selection (All 5 Intake Formats) */}
        <div className="grid grid-cols-5 border-b border-border bg-surface-2 p-1 gap-1 text-[11px] font-semibold">
          <button
            type="button"
            onClick={() => {
              setActiveTab('youtube');
              setErrorMsg(null);
            }}
            className={`py-2 px-1 rounded-lg flex flex-col items-center justify-center gap-1 transition ${
              activeTab === 'youtube'
                ? 'bg-surface text-accent border border-border shadow-xs'
                : 'text-text-muted hover:text-text hover:bg-surface/50'
            }`}
          >
            <Youtube className="w-3.5 h-3.5 text-rose-500" />
            <span>YouTube</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setActiveTab('file');
              setErrorMsg(null);
            }}
            className={`py-2 px-1 rounded-lg flex flex-col items-center justify-center gap-1 transition ${
              activeTab === 'file'
                ? 'bg-surface text-accent border border-border shadow-xs'
                : 'text-text-muted hover:text-text hover:bg-surface/50'
            }`}
          >
            <Upload className="w-3.5 h-3.5 text-emerald-400" />
            <span>Upload PDF</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setActiveTab('web');
              setErrorMsg(null);
            }}
            className={`py-2 px-1 rounded-lg flex flex-col items-center justify-center gap-1 transition ${
              activeTab === 'web'
                ? 'bg-surface text-accent border border-border shadow-xs'
                : 'text-text-muted hover:text-text hover:bg-surface/50'
            }`}
          >
            <Globe className="w-3.5 h-3.5 text-sky-400" />
            <span>Web Link</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setActiveTab('sheet');
              setErrorMsg(null);
            }}
            className={`py-2 px-1 rounded-lg flex flex-col items-center justify-center gap-1 transition ${
              activeTab === 'sheet'
                ? 'bg-surface text-accent border border-border shadow-xs'
                : 'text-text-muted hover:text-text hover:bg-surface/50'
            }`}
          >
            <Table className="w-3.5 h-3.5 text-amber-400" />
            <span>Sheet</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setActiveTab('text');
              setErrorMsg(null);
            }}
            className={`py-2 px-1 rounded-lg flex flex-col items-center justify-center gap-1 transition ${
              activeTab === 'text'
                ? 'bg-surface text-accent border border-border shadow-xs'
                : 'text-text-muted hover:text-text hover:bg-surface/50'
            }`}
          >
            <AlignLeft className="w-3.5 h-3.5 text-purple-400" />
            <span>Paste Text</span>
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="p-6 space-y-5">
          {errorMsg && (
            <div className="p-3 rounded-xl bg-rose-950/30 border border-rose-500/40 text-rose-300 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {successMsg && (
            <div className="p-3 rounded-xl bg-emerald-950/30 border border-emerald-500/40 text-emerald-300 text-xs flex items-center gap-2 animate-in fade-in">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          {/* YouTube Tab */}
          {activeTab === 'youtube' && (
            <div className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-text">YouTube Video URL</label>
                <div className="relative">
                  <Youtube className="w-4 h-4 text-text-muted absolute left-3 top-3 pointer-events-none" />
                  <input
                    type="url"
                    required
                    placeholder="https://www.youtube.com/watch?v=..."
                    value={youtubeUrl}
                    onChange={(e) => setYoutubeUrl(e.target.value)}
                    className="w-full pl-9 pr-3 py-2 rounded-xl bg-surface-2 border border-border text-xs sm:text-sm text-text placeholder-text-muted focus:border-accent focus:outline-hidden font-mono"
                  />
                </div>
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed">
                LearnOS will fetch the English transcript, extract keyframes for slide citations, and index timestamps so every chat claim points to exact video moments.
              </p>
            </div>
          )}

          {/* File Upload Tab */}
          {activeTab === 'file' && (
            <div className="space-y-4">
              <label className="text-xs font-semibold text-text block">Document or Media File</label>
              <div
                className={`border-2 border-dashed rounded-2xl p-8 text-center transition cursor-pointer flex flex-col items-center justify-center space-y-3 ${
                  selectedFile
                    ? 'border-accent bg-accent/10'
                    : 'border-border hover:border-accent/40 bg-surface-2'
                }`}
                onClick={() => document.getElementById('file-upload-input')?.click()}
              >
                <input
                  id="file-upload-input"
                  type="file"
                  className="hidden"
                  accept=".pdf,.mp4,.mp3,.txt,.md,.docx,.csv"
                  onChange={(e) => {
                    if (e.target.files && e.target.files[0]) {
                      setSelectedFile(e.target.files[0]);
                    }
                  }}
                />
                <div className="w-12 h-12 rounded-2xl bg-surface border border-border flex items-center justify-center text-accent">
                  {selectedFile ? <FileText className="w-6 h-6" /> : <Upload className="w-6 h-6" />}
                </div>
                <div>
                  <p className="text-xs font-bold text-text">
                    {selectedFile ? selectedFile.name : 'Click to select or drop your file here'}
                  </p>
                  <p className="text-[11px] text-text-muted mt-1">
                    Supports PDF textbooks, MP4 video, MP3 audio, DOCX, TXT, and Markdown (Up to 200MB)
                  </p>
                </div>
                {selectedFile && (
                  <span className="text-[10px] font-mono text-accent bg-surface px-2 py-0.5 rounded border border-border">
                    {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
                  </span>
                )}
              </div>
            </div>
          )}

          {/* Web Article Tab */}
          {activeTab === 'web' && (
            <div className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-text">Web Article or Online Documentation URL</label>
                <div className="relative">
                  <Globe className="w-4 h-4 text-text-muted absolute left-3 top-3 pointer-events-none" />
                  <input
                    type="url"
                    required
                    placeholder="https://arxiv.org/html/... or https://en.wikipedia.org/wiki/..."
                    value={webUrl}
                    onChange={(e) => setWebUrl(e.target.value)}
                    className="w-full pl-9 pr-3 py-2 rounded-xl bg-surface-2 border border-border text-xs sm:text-sm text-text placeholder-text-muted focus:border-accent focus:outline-hidden font-mono"
                  />
                </div>
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed">
                Extracts clean article text with SSRF protection, splits into semantic chunks, and calculates vector embeddings for grounded question answering.
              </p>
            </div>
          )}

          {/* Google Sheet Tab */}
          {activeTab === 'sheet' && (
            <div className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-text">Public Google Sheet URL</label>
                <div className="relative">
                  <Table className="w-4 h-4 text-text-muted absolute left-3 top-3 pointer-events-none" />
                  <input
                    type="url"
                    required
                    placeholder="https://docs.google.com/spreadsheets/d/.../edit#gid=0"
                    value={sheetUrl}
                    onChange={(e) => setSheetUrl(e.target.value)}
                    className="w-full pl-9 pr-3 py-2 rounded-xl bg-surface-2 border border-border text-xs sm:text-sm text-text placeholder-text-muted focus:border-accent focus:outline-hidden font-mono"
                  />
                </div>
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed">
                LearnOS fetches the public sheet as CSV, indexes column headers and table rows so the LLM can reference exact cells like <span className="font-mono text-accent">[Sheet1 · row 12]</span>.
              </p>
            </div>
          )}

          {/* Paste Raw Text Tab */}
          {activeTab === 'text' && (
            <div className="space-y-3">
              <div className="space-y-1">
                <label className="text-xs font-semibold text-text">Source Title</label>
                <input
                  type="text"
                  placeholder="e.g. Chapter 4 Summary or Lecture Notes"
                  value={textTitle}
                  onChange={(e) => setTextTitle(e.target.value)}
                  className="w-full px-3 py-1.5 rounded-xl bg-surface-2 border border-border text-xs text-text placeholder-text-muted focus:border-accent focus:outline-hidden"
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-semibold text-text">Pasted Text Content</label>
                <textarea
                  rows={6}
                  required
                  placeholder="Paste lecture notes, copied article text, equations, or study snippets..."
                  value={textContent}
                  onChange={(e) => setTextContent(e.target.value)}
                  className="w-full p-3 rounded-xl bg-surface-2 border border-border text-xs text-text placeholder-text-muted focus:border-accent focus:outline-hidden resize-none font-mono"
                />
              </div>
              <p className="text-[11px] text-text-muted leading-relaxed">
                Saves directly into your workspace as a searchable text source with vector embeddings for grounded AI chat.
              </p>
            </div>
          )}

          {/* Submit Button */}
          <div className="pt-2">
            <button
              type="submit"
              disabled={
                isSubmitting ||
                (activeTab === 'youtube' && !youtubeUrl.trim()) ||
                (activeTab === 'web' && !webUrl.trim()) ||
                (activeTab === 'sheet' && !sheetUrl.trim()) ||
                (activeTab === 'text' && !textContent.trim()) ||
                (activeTab === 'file' && !selectedFile)
              }
              className="w-full py-2.5 rounded-xl bg-accent text-accent-contrast text-xs font-bold hover:brightness-110 flex items-center justify-center gap-2 transition shadow-md disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              <span>
                {isSubmitting
                  ? 'Processing & Ingesting...'
                  : activeTab === 'youtube'
                  ? 'Ingest YouTube Video'
                  : activeTab === 'file'
                  ? 'Upload & Index File'
                  : activeTab === 'sheet'
                  ? 'Import Google Sheet'
                  : activeTab === 'text'
                  ? 'Save & Index Text Source'
                  : 'Fetch & Index Web Article'}
              </span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
