'use client';

import React, { useEffect, useState } from 'react';
import {
  Maximize2,
  Minimize2,
  X,
  Sidebar as DockIcon,
  Copy,
  Check,
  FileText,
  HelpCircle,
  Sparkles,
  BookOpen,
  Code,
  Download,
} from 'lucide-react';
import { InteractiveQuizPlayer, QuizQuestionItem } from '../../features/quizzes/InteractiveQuizPlayer';
import { InteractiveNoteEditor } from '../../features/notes/InteractiveNoteEditor';
import { InteractiveFlashcardPlayer, FlashcardItem } from '../../features/flashcards/InteractiveFlashcardPlayer';

export interface StudyItemDetail {
  id: string;
  type: 'note' | 'quiz' | 'flashcard' | 'guide' | 'code';
  title: string;
  content: string;
  metadata?: Record<string, any>;
  origin?: string;
  chatId?: string | null;
}

interface StudyPopUpProps {
  item: StudyItemDetail | null;
  isOpen: boolean;
  onClose: () => void;
  onDockToSide: () => void;
}

export function StudyPopUp({ item, isOpen, onClose, onDockToSide }: StudyPopUpProps) {
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [copied, setCopied] = useState(false);

  // Keyboard Esc handling: Esc exits full screen first, then closes pop-up
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        if (isFullscreen) {
          setIsFullscreen(false);
        } else {
          onClose();
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, isFullscreen, onClose]);

  // Sync with URL query parameter ?open=type:id
  useEffect(() => {
    if (typeof window === 'undefined') return;
    if (isOpen && item) {
      const url = new URL(window.location.href);
      url.searchParams.set('open', `${item.type}:${item.id}`);
      window.history.replaceState({}, '', url.toString());
    } else if (!isOpen) {
      const url = new URL(window.location.href);
      if (url.searchParams.has('open')) {
        url.searchParams.delete('open');
        window.history.replaceState({}, '', url.toString());
      }
    }
  }, [isOpen, item]);

  if (!isOpen || !item) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(item.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // fallback
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="study-popup-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-xs p-2 sm:p-5 select-text animate-in fade-in duration-150"
    >
      <div
        className={`bg-surface border border-border rounded-2xl shadow-2xl flex flex-col transition-all duration-200 overflow-hidden ${
          isFullscreen
            ? 'w-screen h-[100dvh] rounded-none border-0'
            : 'w-[92vw] md:w-[84vw] lg:w-[80vw] h-[88vh]'
        }`}
      >
        {/* Header Bar */}
        <div className="h-13 border-b border-border bg-surface-2 px-5 flex items-center justify-between shrink-0 select-none">
          <div className="flex items-center gap-2.5 min-w-0 pr-4">
            {item.type === 'note' && <FileText className="w-4 h-4 text-accent shrink-0" />}
            {item.type === 'quiz' && <HelpCircle className="w-4 h-4 text-accent shrink-0" />}
            {item.type === 'flashcard' && <Sparkles className="w-4 h-4 text-accent shrink-0" />}
            {item.type === 'guide' && <BookOpen className="w-4 h-4 text-accent shrink-0" />}
            {item.type === 'code' && <Code className="w-4 h-4 text-accent shrink-0" />}

            <h2 id="study-popup-title" className="text-sm font-bold text-text truncate">
              {item.title}
            </h2>
            <span className="text-[10px] px-2 py-0.5 rounded-full bg-surface-3 text-text-muted border border-border uppercase font-mono tracking-wider shrink-0">
              {item.type}
            </span>
            {item.origin && (
              <span className="hidden sm:inline-block text-[10px] px-2 py-0.5 rounded-full bg-accent/10 text-accent border border-accent/20 font-medium">
                {item.origin}
              </span>
            )}
          </div>

          {/* Header Action Buttons */}
          <div className="flex items-center gap-1.5 shrink-0">
            {/* Copy Button */}
            <button
              type="button"
              onClick={handleCopy}
              className="px-2.5 py-1.5 rounded-lg border border-border bg-surface hover:bg-surface-3 text-text-muted hover:text-text text-xs flex items-center gap-1.5 transition"
              title="Copy markdown content"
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

            {/* Dock to Side */}
            <button
              type="button"
              onClick={onDockToSide}
              className="p-1.5 rounded-lg border border-border bg-surface hover:bg-surface-3 text-text-muted hover:text-text transition"
              title="Dock to side desk"
            >
              <DockIcon className="w-4 h-4" />
            </button>

            {/* Full Screen */}
            <button
              type="button"
              onClick={() => setIsFullscreen(!isFullscreen)}
              className="p-1.5 rounded-lg border border-border bg-surface hover:bg-surface-3 text-text-muted hover:text-text transition"
              title={isFullscreen ? 'Exit full screen (Esc)' : 'Full screen'}
            >
              {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
            </button>

            {/* Close */}
            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg border border-border bg-surface hover:bg-surface-3 text-text-muted hover:text-text transition ml-1"
              title="Close window (Esc)"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Content Area with Rich Interactive Players */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-8 text-sm text-text bg-surface font-sans leading-relaxed">
          {item.type === 'quiz' && (
            <InteractiveQuizPlayer
              quizId={item.id}
              title={item.title}
              questions={(item.metadata?.questions as QuizQuestionItem[]) || []}
              origin={item.origin}
              createdAt={item.metadata?.created_at}
            />
          )}

          {item.type === 'note' && (
            <InteractiveNoteEditor
              noteId={item.id}
              title={item.title}
              initialContent={item.content}
              origin={item.origin}
              createdAt={item.metadata?.created_at}
            />
          )}

          {item.type === 'flashcard' && (
            <InteractiveFlashcardPlayer
              cards={(item.metadata?.cards as FlashcardItem[]) || []}
              title={item.title}
              origin={item.origin}
            />
          )}

          {item.type === 'guide' && (
            <InteractiveNoteEditor
              noteId={item.id}
              title={item.title}
              initialContent={item.content}
              origin={item.origin}
              createdAt={item.metadata?.created_at}
            />
          )}

          {item.type === 'code' && (
            <div className="max-w-4xl mx-auto space-y-4 animate-in fade-in">
              <div className="flex items-center justify-between pb-3 border-b border-border">
                <div className="space-y-1">
                  <h1 className="text-lg font-bold text-text">{item.title}</h1>
                  <div className="flex items-center gap-2 text-xs text-text-muted">
                    <span className="px-2 py-0.5 rounded-full bg-accent/15 border border-accent/30 text-accent font-mono uppercase text-[10px] font-bold">
                      {item.metadata?.language || 'Code'}
                    </span>
                    <span>·</span>
                    <span className="text-[11px] font-mono">{item.content.split('\n').length} lines</span>
                    <span>·</span>
                    <span className="text-[11px] text-text-muted">{item.origin || 'Extracted from Chat'}</span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={handleCopy}
                  className="px-3 py-1.5 rounded-lg bg-surface-2 hover:bg-surface-3 border border-border text-xs text-text font-medium flex items-center gap-1.5 transition shadow-xs"
                >
                  {copied ? (
                    <>
                      <Check className="w-3.5 h-3.5 text-success" />
                      <span className="text-success font-semibold">Copied Code</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-3.5 h-3.5 text-text-muted" />
                      <span>Copy Code</span>
                    </>
                  )}
                </button>
              </div>

              {/* Code viewer with line numbers */}
              <div className="rounded-xl border border-border bg-[#0B0F19] overflow-hidden shadow-xl font-mono text-xs">
                <div className="flex items-center justify-between px-4 py-2 border-b border-white/10 bg-white/5 text-[11px] text-gray-400">
                  <span className="font-semibold uppercase tracking-wider">{item.metadata?.language || 'Source Code'}</span>
                  <span className="text-[10px]">Ready to execute</span>
                </div>
                <div className="p-4 overflow-x-auto flex gap-4 leading-relaxed">
                  <div className="select-none text-gray-600 text-right font-mono text-xs pr-2 border-r border-white/10 shrink-0">
                    {item.content.split('\n').map((_, idx) => (
                      <div key={idx}>{idx + 1}</div>
                    ))}
                  </div>
                  <pre className="text-emerald-400 whitespace-pre font-mono flex-1">
                    {item.content}
                  </pre>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
