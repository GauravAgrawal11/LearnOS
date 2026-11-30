'use client';

import React, { useState, useMemo, useEffect } from 'react';
import {
  Plus,
  MessageSquare,
  Search,
  MoreVertical,
  Trash2,
  Pin,
  Edit2,
  FileText,
  HelpCircle,
  Sparkles,
  BookOpen,
  Code,
  Layers,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
  CheckSquare,
  Square,
  Radio,
  Youtube,
  Globe,
  Upload,
  Table,
  AlignLeft,
} from 'lucide-react';
import { DeleteChatModal } from './DeleteChatModal';

export interface ChatItem {
  id: string;
  title: string;
  updated_at: string;
  message_count?: number;
  is_pinned?: boolean;
  is_generating?: boolean;
  queued_count?: number;
}

export interface ResourceItem {
  id: string;
  title: string;
  type: string;
  status: 'indexing' | 'ready' | 'failed';
  is_selected?: boolean;
}

interface SidebarProps {
  chats: ChatItem[];
  activeChatId: string | null;
  onSelectChat: (chatId: string) => void;
  onNewChat: () => void;
  onDeleteChat: (chatId: string) => void;
  resources: ResourceItem[];
  selectedResourceIds: string[];
  onToggleResource: (resId: string) => void;
  onAddSource: (tab?: 'youtube' | 'file' | 'web' | 'sheet' | 'text') => void;
  onCreateLauncherItem: (type: 'notes' | 'quiz' | 'flashcards' | 'guide' | 'code') => void;
  onOpenCustomCreate?: () => void;
}

export function Sidebar({
  chats,
  activeChatId,
  onSelectChat,
  onNewChat,
  onDeleteChat,
  resources,
  selectedResourceIds,
  onToggleResource,
  onAddSource,
  onCreateLauncherItem,
  onOpenCustomCreate,
}: SidebarProps) {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeMenuChatId, setActiveMenuChatId] = useState<string | null>(null);
  const [showSourceMenu, setShowSourceMenu] = useState(false);
  const [chatToDelete, setChatToDelete] = useState<ChatItem | null>(null);

  const sourceMenuRef = React.useRef<HTMLDivElement>(null);
  const chatMenuContainerRef = React.useRef<HTMLDivElement>(null);

  // Global click-outside listener to auto-down chat menu & source menu (on other screen or Esc)
  useEffect(() => {
    if (!activeMenuChatId && !showSourceMenu) return;

    const handleGlobalClick = (e: MouseEvent | TouchEvent) => {
      const target = e.target as Node;
      if (sourceMenuRef.current && !sourceMenuRef.current.contains(target)) {
        setShowSourceMenu(false);
      }
      if (chatMenuContainerRef.current && !chatMenuContainerRef.current.contains(target)) {
        setActiveMenuChatId(null);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setShowSourceMenu(false);
        setActiveMenuChatId(null);
      }
    };

    document.addEventListener('pointerdown', handleGlobalClick, { capture: true });
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handleGlobalClick, { capture: true });
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [activeMenuChatId, showSourceMenu]);

  // Group chats: Today, Yesterday, Previous 7 days, Older
  const groupedChats = useMemo(() => {
    const filtered = chats.filter((c) =>
      c.title.toLowerCase().includes(searchQuery.toLowerCase())
    );

    const now = new Date();
    const today: ChatItem[] = [];
    const yesterday: ChatItem[] = [];
    const last7Days: ChatItem[] = [];
    const older: ChatItem[] = [];

    const oneDayMs = 24 * 60 * 60 * 1000;
    const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const yesterdayStart = todayStart - oneDayMs;
    const sevenDaysAgo = todayStart - 7 * oneDayMs;

    filtered.forEach((chat) => {
      const chatTime = new Date(chat.updated_at).getTime();
      if (chatTime >= todayStart) {
        today.push(chat);
      } else if (chatTime >= yesterdayStart) {
        yesterday.push(chat);
      } else if (chatTime >= sevenDaysAgo) {
        last7Days.push(chat);
      } else {
        older.push(chat);
      }
    });

    return { today, yesterday, last7Days, older };
  }, [chats, searchQuery]);

  return (
    <>
      <aside
        className={`h-full border-r border-border bg-surface flex flex-col shrink-0 select-none transition-all duration-200 ${
          isCollapsed ? 'w-14' : 'w-[280px]'
        }`}
      >
        {/* Top Action Bar */}
        <div className="p-3 border-b border-border flex items-center justify-between gap-2 shrink-0">
          {!isCollapsed ? (
            <>
              <button
                type="button"
                onClick={onNewChat}
                className="flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-[var(--accent)] text-[var(--accent-contrast)] text-xs font-semibold hover:brightness-110 transition shadow-xs"
              >
                <Plus className="w-4 h-4" />
                <span>New chat</span>
              </button>
              <button
                type="button"
                onClick={() => setIsCollapsed(true)}
                className="p-2 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
                title="Collapse sidebar"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
            </>
          ) : (
            <div className="w-full flex flex-col items-center gap-2">
              <button
                type="button"
                onClick={onNewChat}
                className="p-2.5 rounded-lg bg-[var(--accent)] text-[var(--accent-contrast)] hover:brightness-110 transition"
                title="New chat"
              >
                <Plus className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => setIsCollapsed(false)}
                className="p-2 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
                title="Expand sidebar"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>

        {/* Collapsed Rail View */}
        {isCollapsed ? (
          <div className="flex-1 overflow-y-auto py-3 flex flex-col items-center gap-3">
            <button
              type="button"
              onClick={() => onCreateLauncherItem('notes')}
              className="p-2.5 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
              title="Notes Generator"
            >
              <FileText className="w-4 h-4 text-accent" />
            </button>
            <button
              type="button"
              onClick={() => onCreateLauncherItem('quiz')}
              className="p-2.5 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
              title="Quiz Generator"
            >
              <HelpCircle className="w-4 h-4 text-accent" />
            </button>
            <button
              type="button"
              onClick={() => onCreateLauncherItem('flashcards')}
              className="p-2.5 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
              title="Flashcards Generator"
            >
              <Sparkles className="w-4 h-4 text-accent" />
            </button>
            <button
              type="button"
              onClick={() => onCreateLauncherItem('guide')}
              className="p-2.5 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
              title="Study Guide"
            >
              <BookOpen className="w-4 h-4 text-accent" />
            </button>
            <button
              type="button"
              onClick={() => onCreateLauncherItem('code')}
              className="p-2.5 rounded-lg text-text-muted hover:text-text hover:bg-surface-2 transition"
              title="Code Tab"
            >
              <Code className="w-4 h-4 text-accent" />
            </button>
          </div>
        ) : (
          /* Full Expanded Sidebar Content */
          <div className="flex-1 overflow-y-auto flex flex-col min-h-0">
            {/* Create Launcher Ribbon */}
            <div className="p-3 border-b border-border space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[10px] uppercase tracking-wider font-semibold text-text-muted">
                  Create Material
                </span>
                <button
                  type="button"
                  onClick={onOpenCustomCreate || (() => onCreateLauncherItem('quiz'))}
                  className="text-[10px] text-accent hover:underline font-semibold flex items-center gap-0.5"
                >
                  <Plus className="w-3 h-3" />
                  <span>Custom</span>
                </button>
              </div>
              <div className="grid grid-cols-5 gap-1">
                <button
                  type="button"
                  onClick={() => onCreateLauncherItem('notes')}
                  className="p-1.5 rounded-md hover:bg-surface-2 flex flex-col items-center gap-1 text-[10px] text-text-muted hover:text-text transition"
                  title="Make Note"
                >
                  <FileText className="w-3.5 h-3.5 text-accent" />
                  <span>Note</span>
                </button>
                <button
                  type="button"
                  onClick={() => onCreateLauncherItem('quiz')}
                  className="p-1.5 rounded-md hover:bg-surface-2 flex flex-col items-center gap-1 text-[10px] text-text-muted hover:text-text transition"
                  title="Quiz Generator"
                >
                  <HelpCircle className="w-3.5 h-3.5 text-accent" />
                  <span>Quiz</span>
                </button>
                <button
                  type="button"
                  onClick={() => onCreateLauncherItem('flashcards')}
                  className="p-1.5 rounded-md hover:bg-surface-2 flex flex-col items-center gap-1 text-[10px] text-text-muted hover:text-text transition"
                  title="Flashcards"
                >
                  <Sparkles className="w-3.5 h-3.5 text-accent" />
                  <span>Cards</span>
                </button>
                <button
                  type="button"
                  onClick={() => onCreateLauncherItem('guide')}
                  className="p-1.5 rounded-md hover:bg-surface-2 flex flex-col items-center gap-1 text-[10px] text-text-muted hover:text-text transition"
                  title="Study Guide"
                >
                  <BookOpen className="w-3.5 h-3.5 text-accent" />
                  <span>Guide</span>
                </button>
                <button
                  type="button"
                  onClick={() => onCreateLauncherItem('code')}
                  className="p-1.5 rounded-md hover:bg-surface-2 flex flex-col items-center gap-1 text-[10px] text-text-muted hover:text-text transition"
                  title="Code Problems"
                >
                  <Code className="w-3.5 h-3.5 text-accent" />
                  <span>Code</span>
                </button>
              </div>
            </div>

            {/* Chat History Section */}
            <div ref={chatMenuContainerRef} className="flex-1 overflow-y-auto px-3 py-2 space-y-3">
              {/* Search chats */}
              <div className="relative">
                <Search className="w-3.5 h-3.5 text-text-muted absolute left-2.5 top-2.5 pointer-events-none" />
                <input
                  type="text"
                  placeholder="Filter chats..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full pl-8 pr-2.5 py-1.5 rounded-lg bg-surface-2 border border-border text-xs text-text placeholder-text-muted focus:border-accent focus:outline-hidden"
                />
              </div>

              {/* Chat groups */}
              {(['today', 'yesterday', 'last7Days', 'older'] as const).map((groupKey) => {
                const list = groupedChats[groupKey];
                if (list.length === 0) return null;

                const label =
                  groupKey === 'today'
                    ? 'Today'
                    : groupKey === 'yesterday'
                    ? 'Yesterday'
                    : groupKey === 'last7Days'
                    ? 'Previous 7 days'
                    : 'Older';

                return (
                  <div key={groupKey} className="space-y-1">
                    <div className="text-[10px] uppercase tracking-wider font-semibold text-text-muted px-2 py-0.5">
                      {label}
                    </div>
                    {list.map((chat) => (
                      <div
                        key={chat.id}
                        className={`group relative flex items-center justify-between px-2.5 py-2 rounded-lg text-xs cursor-pointer transition ${
                          activeChatId === chat.id
                            ? 'bg-surface-3 text-text font-medium border border-border'
                            : 'text-text-muted hover:text-text hover:bg-surface-2'
                        }`}
                        onClick={() => onSelectChat(chat.id)}
                      >
                        <div className="flex items-center gap-2 min-w-0 flex-1 pr-2">
                          <MessageSquare className="w-3.5 h-3.5 shrink-0 text-accent/80" />
                          <span className="truncate">{chat.title}</span>
                          {chat.is_generating && (
                            <span className="w-1.5 h-1.5 rounded-full bg-accent animate-pulse shrink-0" />
                          )}
                        </div>

                        {/* Chat Options Button (triggers ChatGPT-style delete) */}
                        <div className="relative shrink-0">
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              setActiveMenuChatId(activeMenuChatId === chat.id ? null : chat.id);
                            }}
                            className="p-1 rounded-md opacity-0 group-hover:opacity-100 hover:bg-surface hover:text-text text-text-muted transition"
                          >
                            <MoreVertical className="w-3.5 h-3.5" />
                          </button>

                          {activeMenuChatId === chat.id && (
                            <div className="absolute right-0 top-full mt-1 w-36 rounded-lg border border-border bg-surface-2 p-1 shadow-xl z-30 text-xs">
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setActiveMenuChatId(null);
                                  setChatToDelete(chat);
                                }}
                                className="w-full text-left px-2 py-1.5 rounded flex items-center gap-2 text-danger hover:bg-danger/10 transition"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                                <span>Delete chat</span>
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                );
              })}

              {chats.length === 0 && (
                <div className="text-center py-6 text-xs text-text-muted">
                  <p>No chats yet</p>
                  <button
                    type="button"
                    onClick={onNewChat}
                    className="mt-2 text-accent hover:underline font-medium"
                  >
                    Start a conversation
                  </button>
                </div>
              )}
            </div>

            {/* Sources Section */}
            <div className="border-t border-border p-3 space-y-2 shrink-0 max-h-56 flex flex-col relative">
              <div className="flex items-center justify-between relative">
                <span className="text-[10px] uppercase tracking-wider font-semibold text-text-muted">
                  Workspace Sources ({resources.length})
                </span>
                <div ref={sourceMenuRef} className="relative">
                  <button
                    type="button"
                    onClick={() => setShowSourceMenu((prev) => !prev)}
                    className="text-xs text-accent hover:underline font-semibold flex items-center gap-1 px-1.5 py-0.5 rounded-md hover:bg-surface-2 transition"
                    title="Add knowledge source to this workspace"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Add</span>
                  </button>

                  {/* Dropdown Menu for Source Types */}
                  {showSourceMenu && (
                    <div className="absolute right-0 bottom-full mb-1 w-52 rounded-xl border border-border bg-surface shadow-2xl p-1.5 space-y-0.5 z-40 animate-in fade-in duration-100">
                      <div className="px-2 py-1 text-[10px] uppercase font-bold text-text-muted tracking-wider">
                        Add New Source
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setShowSourceMenu(false);
                          onAddSource('youtube');
                        }}
                        className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2 text-xs text-text transition"
                      >
                        <Youtube className="w-4 h-4 text-rose-500 shrink-0" />
                        <span>YouTube Video</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setShowSourceMenu(false);
                          onAddSource('file');
                        }}
                        className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2 text-xs text-text transition"
                      >
                        <Upload className="w-4 h-4 text-emerald-400 shrink-0" />
                        <span>Upload PDF / Media</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setShowSourceMenu(false);
                          onAddSource('web');
                        }}
                        className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2 text-xs text-text transition"
                      >
                        <Globe className="w-4 h-4 text-sky-400 shrink-0" />
                        <span>Web Article / URL</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setShowSourceMenu(false);
                          onAddSource('sheet');
                        }}
                        className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2 text-xs text-text transition"
                      >
                        <Table className="w-4 h-4 text-amber-400 shrink-0" />
                        <span>Google Sheet</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setShowSourceMenu(false);
                          onAddSource('text');
                        }}
                        className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2 text-xs text-text transition"
                      >
                        <AlignLeft className="w-4 h-4 text-purple-400 shrink-0" />
                        <span>Paste Notes / Text</span>
                      </button>
                    </div>
                  )}
                </div>
              </div>

              <div className="overflow-y-auto space-y-1 flex-1 pr-1">
                {resources.map((res) => {
                  const isChecked = selectedResourceIds.includes(res.id);
                  return (
                    <div
                      key={res.id}
                      onClick={() => onToggleResource(res.id)}
                      className={`flex items-center justify-between px-2 py-1.5 rounded-lg text-xs cursor-pointer transition ${
                        isChecked
                          ? 'bg-surface-2 text-text font-medium'
                          : 'text-text-muted hover:text-text hover:bg-surface-2'
                      }`}
                    >
                      <div className="flex items-center gap-2 truncate">
                        {isChecked ? (
                          <CheckSquare className="w-3.5 h-3.5 text-accent shrink-0" />
                        ) : (
                          <Square className="w-3.5 h-3.5 text-text-muted shrink-0" />
                        )}
                        <span className="truncate">{res.title}</span>
                      </div>
                      <span
                        className={`text-[9px] px-1.5 py-0.5 rounded-full uppercase tracking-wider font-semibold shrink-0 ${
                          res.status === 'ready'
                            ? 'bg-success/15 text-success'
                            : res.status === 'failed'
                            ? 'bg-danger/15 text-danger'
                            : 'bg-warning/15 text-warning animate-pulse'
                        }`}
                      >
                        {res.status}
                      </span>
                    </div>
                  );
                })}

                {resources.length === 0 && (
                  <div className="py-3 text-center">
                    <p className="text-[11px] text-text-muted italic">
                      No sources added yet.
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </aside>

      {/* Delete Chat Confirmation Modal (ChatGPT Style) */}
      {chatToDelete && (
        <DeleteChatModal
          chatId={chatToDelete.id}
          chatTitle={chatToDelete.title}
          messageCount={chatToDelete.message_count || 0}
          isOpen={Boolean(chatToDelete)}
          onClose={() => setChatToDelete(null)}
          onDeleted={(id) => {
            onDeleteChat(id);
            setChatToDelete(null);
          }}
        />
      )}
    </>
  );
}
