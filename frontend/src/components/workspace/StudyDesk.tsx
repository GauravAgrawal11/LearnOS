'use client';

import React, { useState, useEffect } from 'react';
import {
  FileText,
  HelpCircle,
  Sparkles,
  BookOpen,
  Code,
  Search,
  Plus,
  Maximize2,
  ChevronRight,
  ChevronLeft,
  Trash2,
  Clock,
  Layers,
  Award,
} from 'lucide-react';
import { StudyItemDetail } from './StudyPopUp';
import { apiFetch } from '../../features/apiClient';

export type DeskTab = 'notes' | 'quizzes' | 'flashcards' | 'guides' | 'code';
export type DeskScope = 'chat' | 'library';

interface StudyDeskProps {
  chatId: string | null;
  projectId: string;
  isOpen: boolean;
  onToggle: () => void;
  onOpenItemPopUp: (item: StudyItemDetail) => void;
  onOpenCreateModal?: (targetType?: 'quiz' | 'note' | 'flashcard' | 'guide' | 'code') => void;
  refreshTrigger?: number;
}

export function StudyDesk({
  chatId,
  projectId,
  isOpen,
  onToggle,
  onOpenItemPopUp,
  onOpenCreateModal,
  refreshTrigger = 0,
}: StudyDeskProps) {
  const [activeTab, setActiveTab] = useState<DeskTab>('notes');
  const [scope, setScope] = useState<DeskScope>('chat');
  const [searchQuery, setSearchQuery] = useState('');
  const [widthPreset, setWidthPreset] = useState<'default' | 'half' | 'custom'>('default');
  const [customWidth, setCustomWidth] = useState<number>(380);
  const [isDragging, setIsDragging] = useState<boolean>(false);

  const [notes, setNotes] = useState<StudyItemDetail[]>([]);
  const [quizzes, setQuizzes] = useState<StudyItemDetail[]>([]);
  const [flashcards, setFlashcards] = useState<StudyItemDetail[]>([]);
  const [guides, setGuides] = useState<StudyItemDetail[]>([]);
  const [codeProblems, setCodeProblems] = useState<StudyItemDetail[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  // Drag resizer effect for sliding edge
  useEffect(() => {
    if (!isDragging) return;

    const handleMouseMove = (e: MouseEvent) => {
      const newWidth = window.innerWidth - e.clientX;
      const minW = 280;
      const maxW = Math.max(minW, window.innerWidth - 340);
      const clamped = Math.min(Math.max(newWidth, minW), maxW);
      setCustomWidth(clamped);
      setWidthPreset('custom');
    };

    const handleMouseUp = () => {
      setIsDragging(false);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };

    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';

    window.addEventListener('mousemove', handleMouseMove);
    window.addEventListener('mouseup', handleMouseUp);
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };
  }, [isDragging]);

  // Fetch real study items from backend
  const fetchStudyItems = async () => {
    if (!projectId) return;
    setIsLoading(true);

    try {
      // 1. Fetch Notes
      const notesData = await apiFetch<any[]>(`/projects/${projectId}/notes`).catch(() => []);
      const mappedNotes: StudyItemDetail[] = notesData.map((n) => ({
        id: n.id,
        type: 'note',
        title: n.title,
        content: n.content,
        origin: n.origin || (n.chat_id ? 'From Chat' : 'Manual'),
        chatId: n.chat_id || null,
        metadata: {
          created_at: n.created_at,
          updated_at: n.updated_at,
        },
      }));
      setNotes(mappedNotes);

      // 2. Fetch Quizzes
      const quizzesData = await apiFetch<any[]>(`/projects/${projectId}/quizzes`).catch(() => []);
      const mappedQuizzes: StudyItemDetail[] = quizzesData.map((q) => ({
        id: q.id,
        type: 'quiz',
        title: q.title,
        content: `${q.questions?.length || 0} questions ready to test`,
        origin: q.origin || (q.chat_id ? 'From Chat' : 'Sources'),
        chatId: q.chat_id || null,
        metadata: {
          questions: q.questions || [],
          created_at: q.created_at,
        },
      }));
      setQuizzes(mappedQuizzes);

      // 3. Fetch Flashcards & Artifacts
      const cardsData = await apiFetch<any[]>(`/projects/${projectId}/flashcards`).catch(() => []);
      const artifactsData = await apiFetch<any[]>(`/projects/${projectId}/artifacts`).catch(() => []);

      const deckArtifacts = artifactsData.filter((a) => a.kind === 'flashcard_deck');
      const mappedDecks: StudyItemDetail[] = [];

      if (deckArtifacts.length > 0) {
        deckArtifacts.forEach((da) => {
          const deckCards = Array.isArray(da.content?.cards) && da.content.cards.length > 0
            ? da.content.cards
            : cardsData;
          mappedDecks.push({
            id: da.id,
            type: 'flashcard',
            title: da.content?.title || `${deckCards.length} Study Flashcards`,
            content: `${deckCards.length} cards in this deck`,
            origin: da.content?.origin || (da.content?.chat_id ? 'From Chat' : 'Sources'),
            chatId: da.content?.chat_id || null,
            metadata: {
              cards: deckCards,
              created_at: da.created_at,
            },
          });
        });
      } else if (cardsData.length > 0) {
        mappedDecks.push({
          id: `deck-${projectId}`,
          type: 'flashcard',
          title: `${cardsData.length} Study Flashcards`,
          content: `${cardsData.length} cards in this deck`,
          origin: 'Sources',
          chatId: null,
          metadata: {
            cards: cardsData,
            created_at: cardsData[0]?.created_at || new Date().toISOString(),
          },
        });
      }
      setFlashcards(mappedDecks);

      // 4. Fetch Artifacts / Study Guides
      const mappedGuides: StudyItemDetail[] = artifactsData
        .filter((a) => a.kind === 'study_guide' || a.kind === 'summary')
        .map((a) => {
          let contentStr = '';
          if (typeof a.content === 'string') {
            contentStr = a.content;
          } else if (a.content) {
            contentStr = a.content.markdown || a.content.overview || '';
            if (Array.isArray(a.content.key_takeaways) && a.content.key_takeaways.length > 0) {
              const takeaways = a.content.key_takeaways.map((t: string) => `- ${t}`).join('\n');
              contentStr += `\n\n## Key Takeaways\n\n${takeaways}`;
            }
          }
          if (!contentStr.trim()) contentStr = 'Executive study guide synthesized from referenced material.';

          return {
            id: a.id,
            type: 'guide',
            title: a.content?.title || `${a.kind.replace('_', ' ').toUpperCase()}`,
            content: contentStr,
            origin: a.content?.origin || (a.content?.chat_id ? 'From Chat' : 'Sources'),
            chatId: a.content?.chat_id || null,
            metadata: {
              created_at: a.created_at,
            },
          };
        });
      setGuides(mappedGuides);

      // 5. Extract Code Blocks from Chat Messages (Both This Chat and Library)
      const extractedCode: StudyItemDetail[] = [];
      const projectChats = await apiFetch<any[]>(`/projects/${projectId}/chats`).catch(() => []);
      const targetChats = projectChats.length > 0 ? projectChats : chatId ? [{ id: chatId }] : [];

      for (const c of targetChats) {
        const msgs = await apiFetch<any[]>(`/chats/${c.id}/messages`).catch(() => []);
        msgs.forEach((m) => {
          if (m.content && m.content.includes('```')) {
            const codeBlockRegex = /```([a-zA-Z0-9_+#.-]*)\n([\s\S]*?)```/g;
            let match;
            let idx = 1;
            while ((match = codeBlockRegex.exec(m.content)) !== null) {
              const lang = (match[1] || 'code').trim();
              const code = match[2].trim();
              if (code) {
                const lines = code.split('\n');
                const firstLine = lines[0].replace(/^[#\/\*--\s]+/, '').trim();
                const title =
                  firstLine.length >= 4 && firstLine.length <= 50
                    ? `${lang ? lang.toUpperCase() + ': ' : ''}${firstLine}`
                    : `${(lang || 'Code').toUpperCase()} Snippet #${idx}`;

                extractedCode.push({
                  id: `code-${m.id}-${idx}`,
                  type: 'code',
                  title,
                  content: code,
                  origin: c.id === chatId ? 'Extracted from this chat' : 'From other chat',
                  chatId: c.id,
                  metadata: {
                    language: lang || 'code',
                    created_at: m.created_at || new Date().toISOString(),
                    line_count: lines.length,
                  },
                });
                idx++;
              }
            }
          }
        });
      }
      setCodeProblems(extractedCode);
    } catch {
      // ignore
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchStudyItems();
  }, [projectId, refreshTrigger]);

  const handleDeleteItem = async (e: React.MouseEvent, item: StudyItemDetail) => {
    e.stopPropagation();
    if (!confirm(`Are you sure you want to delete "${item.title}"?`)) return;

    try {
      if (item.type === 'note') {
        await apiFetch(`/notes/${item.id}`, { method: 'DELETE' });
        setNotes((prev) => prev.filter((n) => n.id !== item.id));
      } else if (item.type === 'quiz') {
        await apiFetch(`/quizzes/${item.id}`, { method: 'DELETE' });
        setQuizzes((prev) => prev.filter((q) => q.id !== item.id));
      }
    } catch (err: any) {
      alert(`Failed to delete: ${err.message}`);
    }
  };

  // Filter based on active tab, scope, and search query
  const getActiveList = (): StudyItemDetail[] => {
    let list: StudyItemDetail[] = [];
    if (activeTab === 'notes') list = notes;
    if (activeTab === 'quizzes') list = quizzes;
    if (activeTab === 'flashcards') list = flashcards;
    if (activeTab === 'guides') list = guides;
    if (activeTab === 'code') list = codeProblems;

    // Scope filter: This chat vs Library
    if (scope === 'chat' && chatId) {
      list = list.filter((item) => item.chatId === chatId || !item.chatId);
    }

    // Search filter
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      list = list.filter(
        (item) => item.title.toLowerCase().includes(q) || item.content.toLowerCase().includes(q)
      );
    }

    return list;
  };

  const getTabCount = (tab: DeskTab): number => {
    let items: StudyItemDetail[] = [];
    if (tab === 'notes') items = notes;
    if (tab === 'quizzes') items = quizzes;
    if (tab === 'flashcards') items = flashcards;
    if (tab === 'guides') items = guides;
    if (tab === 'code') items = codeProblems;

    if (scope === 'chat' && chatId) {
      return items.filter((item) => item.chatId === chatId || !item.chatId).length;
    }
    return items.length;
  };

  const activeItems = getActiveList();
  const totalItemCount =
    notes.length + quizzes.length + flashcards.length + guides.length + codeProblems.length;

  const deskWidthStyle = !isOpen
    ? '48px'
    : widthPreset === 'half'
    ? '50%'
    : widthPreset === 'custom'
    ? `${customWidth}px`
    : '380px';

  return (
    <aside
      style={{ width: deskWidthStyle }}
      className={`relative h-full border-l border-border bg-surface flex flex-col shrink-0 select-none overflow-hidden ${
        isDragging ? 'transition-none' : 'transition-[width] duration-300 ease-in-out'
      }`}
    >
      {/* Draggable Resizer Edge on the left border (when open) */}
      {isOpen && (
        <div
          onMouseDown={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDoubleClick={() => {
            setWidthPreset((prev) => (prev === 'half' ? 'default' : 'half'));
          }}
          className={`absolute left-0 top-0 bottom-0 w-2.5 -ml-1 cursor-col-resize z-30 group flex items-center justify-center hover:bg-accent/40 ${
            isDragging ? 'bg-accent/50' : 'bg-transparent'
          }`}
          title="Drag to slide & resize panel (Double-click to toggle Default / Half)"
        >
          <div
            className={`w-0.5 h-8 rounded-full bg-border group-hover:bg-accent transition ${
              isDragging ? 'bg-accent h-12' : ''
            }`}
          />
        </div>
      )}

      {!isOpen ? (
        /* Collapsed Activity Rail (Smooth sliding collapsed state) */
        <div className="w-12 h-full flex flex-col items-center py-3 select-none justify-between shrink-0">
          <div className="flex flex-col items-center gap-3 w-full">
            <button
              type="button"
              onClick={onToggle}
              className="p-2 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
              title="Slide open Study Desk (Mod+.)"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>

            {/* Quick Access Tab Icons with Badge Counts */}
            <div className="flex flex-col items-center gap-2 pt-2 border-t border-border/50 w-full px-1">
              {(
                [
                  { key: 'notes', label: 'Notes', count: getTabCount('notes'), icon: FileText },
                  { key: 'quizzes', label: 'Quizzes', count: getTabCount('quizzes'), icon: HelpCircle },
                  { key: 'flashcards', label: 'Cards', count: getTabCount('flashcards'), icon: Sparkles },
                  { key: 'guides', label: 'Guides', count: getTabCount('guides'), icon: BookOpen },
                  { key: 'code', label: 'Code', count: getTabCount('code'), icon: Code },
                ] as const
              ).map((t) => {
                const Icon = t.icon;
                return (
                  <button
                    key={t.key}
                    type="button"
                    onClick={() => {
                      setActiveTab(t.key);
                      onToggle();
                    }}
                    className="relative p-2 rounded-lg text-text-muted hover:text-accent hover:bg-surface-2 transition group flex items-center justify-center w-full"
                    title={`Open ${t.label} (${t.count})`}
                  >
                    <Icon className="w-4 h-4" />
                    {t.count > 0 && (
                      <span className="absolute top-0.5 right-0.5 w-3.5 h-3.5 rounded-full bg-accent text-accent-contrast text-[9px] font-bold flex items-center justify-center font-mono shadow-xs">
                        {t.count > 9 ? '9+' : t.count}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Rotated Vertical Title & Total Count Pill */}
          <div className="flex flex-col items-center gap-2.5 mb-2">
            <div className="[writing-mode:vertical-rl] rotate-180 text-[10px] font-bold uppercase tracking-widest text-text-muted">
              Study Desk
            </div>
            {totalItemCount > 0 && (
              <span className="text-[9px] font-mono font-bold text-accent px-1.5 py-0.5 rounded bg-accent/15 border border-accent/25">
                {totalItemCount}
              </span>
            )}
          </div>
        </div>
      ) : (
        /* Full Open Study Desk */
        <div className="w-full h-full flex flex-col overflow-hidden min-w-[280px]">
          {/* Top Header */}
          <div className="h-12 border-b border-border px-3 flex items-center justify-between shrink-0">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold uppercase tracking-wider text-text">
                Study Desk
              </span>

              {/* Scope Segmented Pill: This chat | Library */}
              <div className="flex items-center rounded-md border border-border bg-surface-2 p-0.5 text-[10px]">
                <button
                  type="button"
                  onClick={() => setScope('chat')}
                  className={`px-2 py-0.5 rounded font-medium transition ${
                    scope === 'chat'
                      ? 'bg-accent/20 text-accent font-semibold'
                      : 'text-text-muted hover:text-text'
                  }`}
                  title="Items created in current conversation"
                >
                  This chat
                </button>
                <button
                  type="button"
                  onClick={() => setScope('library')}
                  className={`px-2 py-0.5 rounded font-medium transition ${
                    scope === 'library'
                      ? 'bg-accent/20 text-accent font-semibold'
                      : 'text-text-muted hover:text-text'
                  }`}
                  title="All items in workspace library"
                >
                  Library
                </button>
              </div>
            </div>

            {/* Desk Actions: Collapse */}
            <div className="flex items-center gap-1.5 text-text-muted">
              <button
                type="button"
                onClick={onToggle}
                className="p-1 rounded hover:bg-surface-2 text-text-muted hover:text-text transition"
                title="Slide close desk (Mod+.)"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Desk Tab Navigation with Counters */}
          <div className="flex border-b border-border bg-surface-2 text-xs font-medium overflow-x-auto shrink-0 scrollbar-none">
            {(
              [
                { key: 'notes', label: 'Notes', count: getTabCount('notes'), icon: FileText },
                { key: 'quizzes', label: 'Quizzes', count: getTabCount('quizzes'), icon: HelpCircle },
                { key: 'flashcards', label: 'Cards', count: getTabCount('flashcards'), icon: Sparkles },
                { key: 'guides', label: 'Guides', count: getTabCount('guides'), icon: BookOpen },
                { key: 'code', label: 'Code', count: getTabCount('code'), icon: Code },
              ] as const
            ).map((t) => {
              const Icon = t.icon;
              const isActive = activeTab === t.key;
              return (
                <button
                  key={t.key}
                  type="button"
                  onClick={() => setActiveTab(t.key)}
                  className={`flex-1 min-w-[62px] py-2 px-1 text-center flex items-center justify-center gap-1 border-b-2 transition ${
                    isActive
                      ? 'border-accent text-accent font-semibold bg-surface'
                      : 'border-transparent text-text-muted hover:text-text hover:bg-surface/50'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 shrink-0" />
                  <span>{t.label}</span>
                  {t.count > 0 && (
                    <span className="text-[10px] opacity-70 font-mono">({t.count})</span>
                  )}
                </button>
              );
            })}
          </div>

          {/* Search Input */}
          <div className="p-2.5 border-b border-border">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-text-muted absolute left-2.5 top-2.5 pointer-events-none" />
              <input
                type="text"
                placeholder={`Filter ${activeTab} (${scope === 'chat' ? 'this chat' : 'all library'})...`}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-8 pr-2.5 py-1.5 rounded-lg bg-surface-2 border border-border text-xs text-text placeholder-text-muted focus:border-accent focus:outline-hidden"
              />
            </div>
          </div>

          {/* Item List with Rich Details */}
          <div className="flex-1 overflow-y-auto p-3 space-y-2.5">
            {activeItems.map((item) => {
              const createdAtDate = item.metadata?.created_at
                ? new Date(item.metadata.created_at).toLocaleTimeString([], {
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                : null;

              return (
                <div
                  key={item.id}
                  onClick={() => onOpenItemPopUp(item)}
                  className="group p-3.5 rounded-xl border border-border bg-surface-2 hover:bg-surface-3 hover:border-accent/40 cursor-pointer transition space-y-2 shadow-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-bold text-text group-hover:text-accent transition leading-snug flex-1">
                      {item.title}
                    </span>

                    <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition shrink-0">
                      <button
                        type="button"
                        onClick={(e) => handleDeleteItem(e, item)}
                        className="p-1 text-text-muted hover:text-rose-400 rounded transition"
                        title="Delete item"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => onOpenItemPopUp(item)}
                        className="p-1 text-text-muted hover:text-text rounded transition"
                        title="Open full interactive view"
                      >
                        <Maximize2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  {/* Snippet / Description */}
                  <p className="text-[11px] text-text-muted line-clamp-2 leading-relaxed">
                    {item.content.replace(/[#*`_]/g, '')}
                  </p>

                  {/* Bottom Metadata Badges */}
                  <div className="flex items-center justify-between pt-1 text-[10px] text-text-muted border-t border-border/40">
                    <div className="flex items-center gap-1.5">
                      {item.chatId === chatId ? (
                        <span className="px-1.5 py-0.5 rounded bg-accent/15 border border-accent/30 text-[10px] font-semibold text-accent">
                          This chat
                        </span>
                      ) : item.chatId ? (
                        <span className="px-1.5 py-0.5 rounded bg-sky-950/40 border border-sky-500/30 text-[10px] font-medium text-sky-400">
                          Other chat
                        </span>
                      ) : (
                        <span className="px-1.5 py-0.5 rounded bg-surface border border-border text-[10px] font-medium text-text-muted">
                          {item.origin || 'Library'}
                        </span>
                      )}
                      {item.type === 'code' && (
                        <span className="px-1.5 py-0.5 rounded bg-emerald-950/40 border border-emerald-500/30 text-[10px] font-mono text-emerald-400 font-semibold uppercase">
                          {item.metadata?.language || 'code'} · {item.metadata?.line_count || 1} lines
                        </span>
                      )}
                      {item.type === 'quiz' && item.metadata?.questions && (
                        <span className="text-accent font-medium">
                          {item.metadata.questions.length} Questions
                        </span>
                      )}
                    </div>

                    {createdAtDate && (
                      <span className="flex items-center gap-1 font-mono text-[10px]">
                        <Clock className="w-3 h-3" />
                        <span>{createdAtDate}</span>
                      </span>
                    )}
                  </div>
                </div>
              );
            })}

            {activeItems.length === 0 && (
              <div className="text-center py-12 px-4 space-y-2 border border-dashed border-border rounded-xl">
                <p className="text-xs font-semibold text-text">
                  No {activeTab} in {scope === 'chat' ? 'this chat' : 'library'}
                </p>
                <p className="text-[11px] text-text-muted leading-relaxed max-w-[280px] mx-auto">
                  {scope === 'chat'
                    ? 'Notes and study items generated from this chat conversation will appear here.'
                    : 'Notes and study materials generated in this workspace library will appear here.'}
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </aside>
  );
}
