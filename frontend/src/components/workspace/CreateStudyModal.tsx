'use client';

import React, { useState, useEffect } from 'react';
import {
  X,
  Sparkles,
  HelpCircle,
  FileText,
  BookOpen,
  MessageSquare,
  PenTool,
  Upload,
  Layers,
  Check,
  ChevronRight,
  Library,
  Flame,
  FileCheck,
  Code,
} from 'lucide-react';
import { apiFetch } from '../../features/apiClient';
import { StudyItemDetail } from './StudyPopUp';

export type CreateTargetType = 'quiz' | 'note' | 'flashcard' | 'guide' | 'code';
export type CreateSourceType = 'chat' | 'manual' | 'sources' | 'selection';

interface CreateStudyModalProps {
  isOpen: boolean;
  onClose: () => void;
  projectId: string;
  projectName: string;
  activeChatId: string | null;
  activeChatTitle?: string;
  initialType?: CreateTargetType;
  initialContent?: string;
  onItemCreated: (item: StudyItemDetail) => void;
}

export function CreateStudyModal({
  isOpen,
  onClose,
  projectId,
  projectName,
  activeChatId,
  activeChatTitle = 'Current Chat',
  initialType = 'quiz',
  initialContent = '',
  onItemCreated,
}: CreateStudyModalProps) {
  const [targetType, setTargetType] = useState<CreateTargetType>(initialType);
  const [sourceType, setSourceType] = useState<CreateSourceType>('chat');
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState('');
  const [manualText, setManualText] = useState(initialContent);
  const [numItems, setNumItems] = useState(5);
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationPhase, setGenerationPhase] = useState('');
  const [chatMessages, setChatMessages] = useState<{ role: string; content: string }[]>([]);
  const [isLoadingChat, setIsLoadingChat] = useState(false);
  const [scope, setScope] = useState<'this_chat' | 'library'>('this_chat');

  useEffect(() => {
    if (initialType) setTargetType(initialType);
  }, [initialType]);

  useEffect(() => {
    if (initialContent) {
      setManualText(initialContent);
      setSourceType('manual');
    }
  }, [initialContent]);

  // Fetch full chat transcript when activeChatId changes or modal opens
  useEffect(() => {
    if (!isOpen || !activeChatId) return;

    const fetchChatMessages = async () => {
      setIsLoadingChat(true);
      try {
        const msgs = await apiFetch<any[]>(`/chats/${activeChatId}/messages`);
        setChatMessages(msgs.map((m) => ({ role: m.role, content: m.content })));
      } catch {
        setChatMessages([]);
      } finally {
        setIsLoadingChat(false);
      }
    };

    fetchChatMessages();
  }, [isOpen, activeChatId]);

  if (!isOpen) return null;

  const fullChatText = chatMessages
    .map((m) => `${m.role === 'user' ? 'Student' : 'Tutor'}: ${m.content}`)
    .join('\n\n');

  const wordCount = manualText.trim().split(/\s+/).filter(Boolean).length;

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsGenerating(true);
    setGenerationPhase('Synthesizing content with Ollama...');

    try {
      // Determine context text based on user-selected source option
      let contextText: string | undefined = undefined;
      let originLabel = 'Manual';

      if (sourceType === 'chat') {
        contextText = fullChatText;
        originLabel = 'From Full Chat';
      } else if (sourceType === 'manual' || sourceType === 'selection') {
        contextText = manualText.trim();
        originLabel = 'From Pasted Text';
      } else {
        originLabel = 'From Sources';
      }

      const effectiveTitle =
        title.trim() ||
        (topic.trim() ? `${topic.trim()} ${targetType.toUpperCase()}` : `${projectName} Study ${targetType}`);

      let createdItem: StudyItemDetail | null = null;

      if (targetType === 'quiz') {
        setGenerationPhase('Generating grounded questions with instant feedback...');
        const res = await apiFetch<any>(`/projects/${projectId}/quizzes/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: effectiveTitle,
            topic: topic.trim() || undefined,
            num_questions: numItems,
            context_text: contextText,
            origin: originLabel,
            chat_id: scope === 'this_chat' ? activeChatId : undefined,
          }),
        });

        createdItem = {
          id: res.id,
          type: 'quiz',
          title: res.title,
          content: `${res.questions?.length || numItems} questions ready to test`,
          origin: originLabel,
          chatId: scope === 'this_chat' ? activeChatId : null,
          metadata: {
            questions: res.questions || [],
            created_at: res.created_at || new Date().toISOString(),
          },
        };
      } else if (targetType === 'note') {
        setGenerationPhase('Structuring comprehensive markdown study note...');
        const res = await apiFetch<any>(`/projects/${projectId}/notes/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: effectiveTitle,
            topic: topic.trim() || undefined,
            context_text: contextText,
            style: 'comprehensive',
            origin: originLabel,
            chat_id: scope === 'this_chat' ? activeChatId : undefined,
          }),
        });

        createdItem = {
          id: res.id,
          type: 'note',
          title: res.title,
          content: res.content,
          origin: originLabel,
          chatId: scope === 'this_chat' ? activeChatId : null,
          metadata: {
            created_at: res.created_at || new Date().toISOString(),
          },
        };
      } else if (targetType === 'flashcard') {
        setGenerationPhase('Extracting high-yield concepts & definitions...');
        const res = await apiFetch<any[]>(`/projects/${projectId}/flashcards/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: effectiveTitle,
            num_cards: numItems,
            topic: topic.trim() || undefined,
            context_text: contextText,
            origin: originLabel,
            chat_id: scope === 'this_chat' ? activeChatId : undefined,
          }),
        });

        createdItem = {
          id: `fc-deck-${Date.now()}`,
          type: 'flashcard',
          title: effectiveTitle,
          content: `${res.length} flashcards created`,
          origin: originLabel,
          chatId: scope === 'this_chat' ? activeChatId : null,
          metadata: {
            cards: res,
            created_at: new Date().toISOString(),
          },
        };
      } else if (targetType === 'code') {
        setGenerationPhase('Extracting code blocks & scripts...');
        const textToScan = sourceType === 'chat' ? fullChatText : manualText;
        const codeRegex = /```([a-zA-Z0-9_+#.-]*)\n([\s\S]*?)```/g;
        let match;
        let count = 0;
        let firstSnippet = '';
        let firstLang = 'code';
        while ((match = codeRegex.exec(textToScan)) !== null) {
          count++;
          if (!firstSnippet) {
            firstLang = (match[1] || 'code').trim();
            firstSnippet = match[2].trim();
          }
        }

        const snippetContent = firstSnippet || textToScan.trim() || '// Extracted code snippet';
        const lines = snippetContent.split('\n');

        createdItem = {
          id: `code-${Date.now()}`,
          type: 'code',
          title: effectiveTitle || `${(firstLang || 'Code').toUpperCase()} Snippet (${count} found)`,
          content: snippetContent,
          origin: originLabel,
          chatId: scope === 'this_chat' ? activeChatId : null,
          metadata: {
            language: firstLang || 'code',
            created_at: new Date().toISOString(),
            line_count: lines.length,
          },
        };
      } else {
        // Study Guide
        setGenerationPhase('Synthesizing executive study guide...');
        const res = await apiFetch<any>(`/projects/${projectId}/artifacts/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            kind: 'study_guide',
            topic: topic.trim() || effectiveTitle,
            context_text: contextText,
            origin: originLabel,
            chat_id: scope === 'this_chat' ? activeChatId : undefined,
          }),
        });

        const guideContent =
          typeof res.content === 'string'
            ? res.content
            : res.content?.markdown || res.content?.overview || `# ${effectiveTitle}\n\nExecutive study guide synthesized from referenced material.`;

        createdItem = {
          id: res.id,
          type: 'guide',
          title: effectiveTitle,
          content: guideContent,
          origin: originLabel,
          chatId: scope === 'this_chat' ? activeChatId : null,
          metadata: {
            created_at: res.created_at || new Date().toISOString(),
          },
        };
      }

      if (createdItem) {
        onItemCreated(createdItem);
      }
      onClose();
    } catch (err: any) {
      alert(`Generation failed: ${err.message}`);
    } finally {
      setIsGenerating(false);
      setGenerationPhase('');
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/85 backdrop-blur-xs p-3 sm:p-6 select-text animate-in fade-in duration-150"
    >
      <div className="w-full max-w-2xl max-h-[92vh] rounded-2xl border border-border bg-surface flex flex-col shadow-2xl overflow-hidden">
        {/* Header Bar */}
        <div className="h-14 border-b border-border bg-surface-2 px-5 flex items-center justify-between shrink-0 select-none">
          <div className="flex items-center gap-2.5">
            <span className="p-1.5 rounded-lg bg-accent/15 text-accent">
              <Sparkles className="w-4 h-4" />
            </span>
            <div>
              <h2 className="text-sm font-bold text-text">Create Study Material</h2>
              <p className="text-[11px] text-text-muted">
                Synthesize quizzes, notes, or cards from full chat or typed content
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

        {/* Scrollable Form Body */}
        <form onSubmit={handleGenerate} className="flex-1 overflow-y-auto p-5 space-y-6">
          {/* Step 1: Choose Output Type */}
          <div className="space-y-2">
            <label className="text-xs font-semibold text-text uppercase tracking-wider">
              1. What do you want to create?
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
              {[
                {
                  type: 'quiz' as const,
                  label: 'Interactive Quiz',
                  desc: 'Instant right/wrong test',
                  icon: HelpCircle,
                },
                {
                  type: 'note' as const,
                  label: 'Study Note',
                  desc: 'Structured Markdown',
                  icon: FileText,
                },
                {
                  type: 'flashcard' as const,
                  label: 'Flashcards',
                  desc: 'Spaced repetition deck',
                  icon: Sparkles,
                },
                {
                  type: 'guide' as const,
                  label: 'Study Guide',
                  desc: 'Executive summary',
                  icon: BookOpen,
                },
                {
                  type: 'code' as const,
                  label: 'Code Snippets',
                  desc: 'Extract chat code blocks',
                  icon: Code,
                },
              ].map((item) => {
                const Icon = item.icon;
                const isSelected = targetType === item.type;
                return (
                  <button
                    key={item.type}
                    type="button"
                    onClick={() => setTargetType(item.type)}
                    className={`p-3 rounded-xl border text-left flex flex-col justify-between transition ${
                      isSelected
                        ? 'border-accent bg-accent/10 ring-1 ring-accent/40 text-text'
                        : 'border-border bg-surface-2 hover:bg-surface-3 text-text-muted hover:text-text'
                    }`}
                  >
                    <Icon className={`w-4 h-4 mb-2 ${isSelected ? 'text-accent' : ''}`} />
                    <div className="text-xs font-bold">{item.label}</div>
                    <div className="text-[10px] text-text-muted mt-0.5 line-clamp-1">
                      {item.desc}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Step 2: Choose Source Option (Full Chat vs Manual Typing vs Sources) */}
          <div className="space-y-2">
            <label className="text-xs font-semibold text-text uppercase tracking-wider">
              2. Source Content
            </label>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              {/* Option A: Full Chat */}
              <button
                type="button"
                onClick={() => setSourceType('chat')}
                className={`p-3 rounded-xl border text-left flex flex-col justify-between transition ${
                  sourceType === 'chat'
                    ? 'border-accent bg-accent/10 ring-1 ring-accent/40 text-text'
                    : 'border-border bg-surface-2 hover:bg-surface-3 text-text-muted hover:text-text'
                }`}
              >
                <div className="flex items-center justify-between w-full">
                  <div className="flex items-center gap-1.5 font-bold text-xs">
                    <MessageSquare className="w-3.5 h-3.5 text-accent" />
                    <span>Full Chat</span>
                  </div>
                  {activeChatId && (
                    <span className="text-[10px] px-1.5 py-0.2 rounded bg-surface border border-border font-mono text-accent">
                      {chatMessages.length} msgs
                    </span>
                  )}
                </div>
                <p className="text-[11px] text-text-muted mt-1 leading-relaxed">
                  Generate from the entire current conversation history
                </p>
              </button>

              {/* Option B: Manually Type Content */}
              <button
                type="button"
                onClick={() => setSourceType('manual')}
                className={`p-3 rounded-xl border text-left flex flex-col justify-between transition ${
                  sourceType === 'manual'
                    ? 'border-accent bg-accent/10 ring-1 ring-accent/40 text-text'
                    : 'border-border bg-surface-2 hover:bg-surface-3 text-text-muted hover:text-text'
                }`}
              >
                <div className="flex items-center gap-1.5 font-bold text-xs">
                  <PenTool className="w-3.5 h-3.5 text-accent" />
                  <span>Manual Typing / Paste</span>
                </div>
                <p className="text-[11px] text-text-muted mt-1 leading-relaxed">
                  Type your notes or paste raw text, slides or articles
                </p>
              </button>

              {/* Option C: Project Sources */}
              <button
                type="button"
                onClick={() => setSourceType('sources')}
                className={`p-3 rounded-xl border text-left flex flex-col justify-between transition ${
                  sourceType === 'sources'
                    ? 'border-accent bg-accent/10 ring-1 ring-accent/40 text-text'
                    : 'border-border bg-surface-2 hover:bg-surface-3 text-text-muted hover:text-text'
                }`}
              >
                <div className="flex items-center gap-1.5 font-bold text-xs">
                  <Library className="w-3.5 h-3.5 text-accent" />
                  <span>Workspace Sources</span>
                </div>
                <p className="text-[11px] text-text-muted mt-1 leading-relaxed">
                  Search indexed PDFs, videos & articles in library
                </p>
              </button>
            </div>

            {/* Conditional input for chosen source */}
            {sourceType === 'manual' && (
              <div className="pt-2 space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-text-muted">
                  <span>Type or paste any content below:</span>
                  <span>{wordCount} words</span>
                </div>
                <textarea
                  value={manualText}
                  onChange={(e) => setManualText(e.target.value)}
                  rows={6}
                  required
                  placeholder="Paste lecture transcripts, syllabus outline, textbook excerpt, or type raw notes here..."
                  className="w-full p-3 rounded-xl bg-surface-2 border border-border text-xs text-text placeholder-text-muted leading-relaxed focus:border-accent focus:outline-hidden font-mono"
                />
              </div>
            )}

            {sourceType === 'chat' && (
              <div className="p-3 rounded-xl border border-border bg-surface-2 text-xs space-y-2">
                <div className="flex items-center justify-between text-text-muted">
                  <span className="font-semibold text-text">Target Conversation:</span>
                  <span className="text-[11px] font-mono text-accent">{activeChatTitle}</span>
                </div>
                {chatMessages.length === 0 ? (
                  <p className="text-[11px] text-rose-400">
                    No messages found in this chat yet. Type a question in the chat first or switch to
                    &quot;Manual Typing&quot; above.
                  </p>
                ) : (
                  <p className="text-[11px] text-text-muted leading-relaxed">
                    Will synthesize from all {chatMessages.length} exchanged messages in this chat,
                    preserving context and grounded citations.
                  </p>
                )}
              </div>
            )}
          </div>

          {/* Step 3: Details & Settings */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-text">Title / Topic (Optional)</label>
              <input
                type="text"
                placeholder="e.g. Backpropagation & Gradient Derivation"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-surface-2 border border-border text-xs text-text focus:border-accent focus:outline-hidden"
              />
            </div>

            {(targetType === 'quiz' || targetType === 'flashcard') && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs font-semibold text-text">
                  <span>Number of {targetType === 'quiz' ? 'Questions' : 'Cards'}</span>
                  <span className="text-accent font-mono">{numItems}</span>
                </div>
                <div className="flex items-center gap-2">
                  {[3, 5, 8, 10].map((num) => (
                    <button
                      key={num}
                      type="button"
                      onClick={() => setNumItems(num)}
                      className={`flex-1 py-1.5 rounded-lg border text-xs font-mono font-medium transition ${
                        numItems === num
                          ? 'border-accent bg-accent/20 text-accent font-bold'
                          : 'border-border bg-surface-2 text-text-muted hover:text-text'
                      }`}
                    >
                      {num}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Destination Scope (This chat vs Library) */}
          <div className="p-3 rounded-xl border border-border bg-surface-2 flex items-center justify-between">
            <div>
              <div className="text-xs font-semibold text-text">Show in Right Desk:</div>
              <div className="text-[11px] text-text-muted">
                {scope === 'this_chat'
                  ? 'Attached to current chat ("This chat" view)'
                  : 'Workspace Library only'}
              </div>
            </div>

            <div className="flex items-center rounded-lg border border-border bg-surface p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setScope('this_chat')}
                className={`px-3 py-1 rounded-md font-medium transition ${
                  scope === 'this_chat'
                    ? 'bg-accent text-accent-contrast font-bold'
                    : 'text-text-muted hover:text-text'
                }`}
              >
                This chat
              </button>
              <button
                type="button"
                onClick={() => setScope('library')}
                className={`px-3 py-1 rounded-md font-medium transition ${
                  scope === 'library'
                    ? 'bg-accent text-accent-contrast font-bold'
                    : 'text-text-muted hover:text-text'
                }`}
              >
                Library
              </button>
            </div>
          </div>

          {/* Action Button & Loading Status */}
          <div className="pt-2">
            {isGenerating && (
              <div className="p-3 mb-3 rounded-xl bg-accent/10 border border-accent/30 text-accent text-xs flex items-center gap-2 animate-pulse">
                <Sparkles className="w-4 h-4 animate-spin shrink-0" />
                <span>{generationPhase || 'Generating study material with local Ollama...'}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={isGenerating || (sourceType === 'chat' && chatMessages.length === 0)}
              className="w-full py-2.5 rounded-xl bg-accent text-accent-contrast text-xs font-bold hover:brightness-110 flex items-center justify-center gap-2 transition shadow-md disabled:opacity-50"
            >
              <Sparkles className="w-4 h-4" />
              <span>
                {isGenerating
                  ? 'Synthesizing...'
                  : `Generate ${targetType.charAt(0).toUpperCase() + targetType.slice(1)} Now`}
              </span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
