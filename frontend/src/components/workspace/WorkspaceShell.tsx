'use client';

import React, { useState, useEffect } from 'react';
import { TopBar } from './TopBar';
import { Sidebar, ChatItem, ResourceItem } from './Sidebar';
import { StudyDesk } from './StudyDesk';
import { StudyPopUp, StudyItemDetail } from './StudyPopUp';
import { CreateStudyModal, CreateTargetType } from './CreateStudyModal';
import { AddSourceModal, IntakeTabType } from './AddSourceModal';
import ChatView from '../../features/chat/ChatView';
import DiagnosticsView from '../../features/diagnostics/DiagnosticsView';
import { Project } from '../../features/projects/ProjectsView';
import { apiFetch } from '../../features/apiClient';
import { CommandPalette } from '../primitives/CommandPalette';
import { X, Activity } from 'lucide-react';

interface WorkspaceShellProps {
  projects: Project[];
  activeProject: Project | null;
  onSelectProject: (p: Project) => void;
  onCreateProject: (name?: string) => void;
  onRefreshProjects: () => void;
}

export function WorkspaceShell({
  projects,
  activeProject,
  onSelectProject,
  onCreateProject,
  onRefreshProjects,
}: WorkspaceShellProps) {
  const [chats, setChats] = useState<ChatItem[]>([]);
  const [activeChatId, setActiveChatId] = useState<string | null>(null);
  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [selectedResourceIds, setSelectedResourceIds] = useState<string[]>([]);
  const [isDeskOpen, setIsDeskOpen] = useState(true);
  const [activePopUpItem, setActivePopUpItem] = useState<StudyItemDetail | null>(null);
  const [showDiagnosticsModal, setShowDiagnosticsModal] = useState(false);
  const [showCmdPalette, setShowCmdPalette] = useState(false);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [createModalType, setCreateModalType] = useState<CreateTargetType>('quiz');
  const [createModalContent, setCreateModalContent] = useState<string>('');
  const [refreshDeskCounter, setRefreshDeskCounter] = useState(0);
  const [showAddSourceModal, setShowAddSourceModal] = useState(false);
  const [addSourceTab, setAddSourceTab] = useState<IntakeTabType>('youtube');
  const [autoActionTrigger, setAutoActionTrigger] = useState<{
    type: 'notes' | 'quiz' | 'flashcards' | 'guide' | 'code';
    timestamp: number;
  } | null>(null);

  // Fetch chats for current project
  const fetchChats = async (projId = activeProject?.id) => {
    if (!projId) return;
    try {
      const items = await apiFetch<any[]>(`/projects/${projId}/chats`);
      const mappedChats: ChatItem[] = items.map((c) => ({
        id: c.id,
        title: c.title || 'Untitled Chat',
        updated_at: c.updated_at || new Date().toISOString(),
        message_count: c.message_count || 0,
      }));
      setChats(mappedChats);
      if (mappedChats.length > 0) {
        setActiveChatId((prev) => (prev && mappedChats.some((c) => c.id === prev) ? prev : mappedChats[0].id));
      } else {
        // Auto-create initial chat for a clean workspace experience
        const newChat = await apiFetch<any>(`/projects/${projId}/chats`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title: 'Study Chat' }),
        });
        const chatItem: ChatItem = {
          id: newChat.id,
          title: newChat.title,
          updated_at: newChat.updated_at || new Date().toISOString(),
          message_count: 0,
        };
        setChats([chatItem]);
        setActiveChatId(newChat.id);
      }
    } catch {
      // ignore
    }
  };

  // Fetch resources for current project
  const fetchResources = async (projId = activeProject?.id) => {
    if (!projId) return;
    try {
      const items = await apiFetch<any[]>(`/projects/${projId}/resources`);
      const mappedResources: ResourceItem[] = items.map((r) => ({
        id: r.id,
        title: r.title || r.filename || 'Source',
        type: r.type || 'file',
        status: r.status === 'indexed' || r.status === 'ready' ? 'ready' : r.status === 'failed' ? 'failed' : 'indexing',
      }));
      setResources(mappedResources);
      // Select all ready resources by default for this chat
      setSelectedResourceIds(mappedResources.filter((r) => r.status === 'ready').map((r) => r.id));
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    if (activeProject?.id) {
      setActiveChatId(null);
      fetchChats(activeProject.id);
      fetchResources(activeProject.id);
    }
  }, [activeProject?.id]);

  // Keyboard shortcut: Mod+. toggles the Study Desk
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === '.') {
        e.preventDefault();
        setIsDeskOpen((prev) => !prev);
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setShowCmdPalette((prev) => !prev);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const handleNewChat = async () => {
    if (!activeProject) return;
    try {
      const newChat = await apiFetch<any>(`/projects/${activeProject.id}/chats`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: 'New Study Chat' }),
      });
      const chatItem: ChatItem = {
        id: newChat.id,
        title: newChat.title,
        updated_at: newChat.updated_at || new Date().toISOString(),
        message_count: 0,
      };
      setChats((prev) => [chatItem, ...prev]);
      setActiveChatId(newChat.id);
    } catch {
      // fallback
    }
  };

  const handleDeleteChat = (deletedId: string) => {
    setChats((prev) => prev.filter((c) => c.id !== deletedId));
    if (activeChatId === deletedId) {
      const remaining = chats.filter((c) => c.id !== deletedId);
      setActiveChatId(remaining.length > 0 ? remaining[0].id : null);
    }
  };

  const handleToggleResource = (resId: string) => {
    setSelectedResourceIds((prev) =>
      prev.includes(resId) ? prev.filter((id) => id !== resId) : [...prev, resId]
    );
  };

  const handleLauncherItem = (type: 'notes' | 'quiz' | 'flashcards' | 'guide' | 'code') => {
    // Google NotebookLM style: trigger action directly in chat & desk
    setAutoActionTrigger({ type, timestamp: Date.now() });
  };

  const handleOpenCustomCreate = () => {
    setCreateModalType('quiz');
    setCreateModalContent('');
    setShowCreateModal(true);
  };

  if (!activeProject) {
    return (
      <div className="w-full h-full flex flex-col items-center justify-center bg-bg text-text p-4">
        <p className="text-sm text-text-muted mb-4">No workspace selected</p>
        <button
          type="button"
          onClick={() => onCreateProject()}
          className="px-4 py-2 rounded-lg bg-[var(--accent)] text-[var(--accent-contrast)] font-medium text-xs shadow-xs hover:brightness-110"
        >
          Create First Workspace
        </button>
      </div>
    );
  }

  return (
    <div className="w-full h-full flex flex-col bg-bg text-text overflow-hidden select-none">
      {/* Top Bar with Status Popover & Menu (Diagnostics moved here) */}
      <TopBar
        projects={projects}
        activeProject={activeProject}
        onSelectProject={onSelectProject}
        onCreateProject={onCreateProject}
        onOpenCommandPalette={() => setShowCmdPalette(true)}
        onOpenDiagnostics={() => setShowDiagnosticsModal(true)}
      />

      {/* Edge-to-Edge 3-Panel Workspace */}
      <div className="flex-1 w-full flex overflow-hidden">
        {/* Left: Sources, Chats & Create Launcher */}
        <Sidebar
          chats={chats}
          activeChatId={activeChatId}
          onSelectChat={setActiveChatId}
          onNewChat={handleNewChat}
          onDeleteChat={handleDeleteChat}
          resources={resources}
          selectedResourceIds={selectedResourceIds}
          onToggleResource={handleToggleResource}
          onAddSource={(tab) => {
            setAddSourceTab(tab || 'youtube');
            setShowAddSourceModal(true);
          }}
          onCreateLauncherItem={handleLauncherItem}
          onOpenCustomCreate={handleOpenCustomCreate}
        />

        {/* Center: Main Chat taking all remaining width */}
        <main className="flex-1 h-full min-w-0 bg-surface flex flex-col overflow-hidden">
          <ChatView
            projectId={activeProject.id}
            projectName={activeProject.name}
            chatId={activeChatId}
            autoActionTrigger={autoActionTrigger}
            onNotebookArtifactCreated={() => {
              setIsDeskOpen(true);
              setRefreshDeskCounter((prev) => prev + 1);
            }}
            onMakeItem={(type, content) => {
              setCreateModalType(
                type === 'quiz'
                  ? 'quiz'
                  : type === 'note'
                  ? 'note'
                  : type === 'flashcard'
                  ? 'flashcard'
                  : type === 'code'
                  ? 'code'
                  : 'guide'
              );
              setCreateModalContent(content);
              setShowCreateModal(true);
            }}
            onOpenAddSource={(tab) => {
              if (tab) setAddSourceTab(tab);
              setShowAddSourceModal(true);
            }}
          />
        </main>

        {/* Right: Study Desk (Notes, Quiz, Cards, Guides, Code) */}
        <StudyDesk
          chatId={activeChatId}
          projectId={activeProject.id}
          isOpen={isDeskOpen}
          onToggle={() => setIsDeskOpen(!isDeskOpen)}
          onOpenItemPopUp={(item) => setActivePopUpItem(item)}
          onOpenCreateModal={(type) => {
            if (type) setCreateModalType(type);
            setCreateModalContent('');
            setShowCreateModal(true);
          }}
          refreshTrigger={refreshDeskCounter}
        />
      </div>

      {/* Pop-up Window for study items (Section 4.1) */}
      {activePopUpItem && (
        <StudyPopUp
          item={activePopUpItem}
          isOpen={Boolean(activePopUpItem)}
          onClose={() => setActivePopUpItem(null)}
          onDockToSide={() => {
            setActivePopUpItem(null);
            setIsDeskOpen(true);
          }}
        />
      )}

      {/* Create Study Material Modal (Full Chat / Manual Text) */}
      {showCreateModal && (
        <CreateStudyModal
          isOpen={showCreateModal}
          onClose={() => setShowCreateModal(false)}
          projectId={activeProject.id}
          projectName={activeProject.name}
          activeChatId={activeChatId}
          activeChatTitle={chats.find((c) => c.id === activeChatId)?.title || 'Current Chat'}
          initialType={createModalType}
          initialContent={createModalContent}
          onItemCreated={(item) => {
            setRefreshDeskCounter((prev) => prev + 1);
            setActivePopUpItem(item);
          }}
        />
      )}

      {/* Add Knowledge Source Modal (YouTube, PDF, Web) */}
      {showAddSourceModal && (
        <AddSourceModal
          isOpen={showAddSourceModal}
          onClose={() => setShowAddSourceModal(false)}
          projectId={activeProject.id}
          projectName={activeProject.name}
          initialTab={addSourceTab}
          onSourceAdded={() => {
            fetchResources();
          }}
        />
      )}


      {/* Diagnostics Modal (moved from top nav per Section 2 spec) */}
      {showDiagnosticsModal && (
        <div
          role="dialog"
          aria-modal="true"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-xs p-4"
        >
          <div className="w-[90vw] max-w-4xl h-[80vh] rounded-xl border border-border bg-surface flex flex-col shadow-2xl overflow-hidden">
            <div className="h-12 border-b border-border bg-surface-2 px-4 flex items-center justify-between shrink-0">
              <div className="flex items-center gap-2 text-sm font-semibold text-text">
                <Activity className="w-4 h-4 text-accent" />
                <span>Diagnostics & Ingestion Pipelines</span>
              </div>
              <button
                type="button"
                onClick={() => setShowDiagnosticsModal(false)}
                className="p-1.5 rounded-lg text-text-muted hover:text-text hover:bg-surface-3 transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4">
              <DiagnosticsView />
            </div>
          </div>
        </div>
      )}

      {/* Global Command Palette */}
      <CommandPalette
        isOpen={showCmdPalette}
        onClose={() => setShowCmdPalette(false)}
        projects={projects.map((p) => ({ id: p.id, name: p.name }))}
        onSelectProject={(id) => {
          const target = projects.find((p) => p.id === id);
          if (target) onSelectProject(target);
        }}
        onOpenIntro={() => window.dispatchEvent(new CustomEvent('learnos:replay-intro'))}
      />
    </div>
  );
}
