'use client';

import React, { useState, useEffect } from 'react';
import Image from 'next/image';
import {
  ChevronDown,
  Maximize2,
  Minimize2,
  Settings,
  Activity,
  PlayCircle,
  HelpCircle,
  Server,
  Database,
  Cpu,
  Layers,
  Plus,
} from 'lucide-react';
import { ThemeToggle } from '../ThemeToggle';
import { Project } from '../../features/projects/ProjectsView';

interface TopBarProps {
  projects: Project[];
  activeProject: Project | null;
  onSelectProject: (p: Project) => void;
  onCreateProject: (name?: string) => void;
  onOpenCommandPalette: () => void;
  onOpenDiagnostics: () => void;
  onOpenSettings?: () => void;
}

export function TopBar({
  projects,
  activeProject,
  onSelectProject,
  onCreateProject,
  onOpenCommandPalette,
  onOpenDiagnostics,
  onOpenSettings,
}: TopBarProps) {
  const [isWsDropdownOpen, setIsWsDropdownOpen] = useState(false);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isCreatingWs, setIsCreatingWs] = useState(false);
  const [newWsName, setNewWsName] = useState('');

  const wsRef = React.useRef<HTMLDivElement>(null);
  const menuRef = React.useRef<HTMLDivElement>(null);

  // Global click-outside listener for menus (auto down on clicking other screen or Esc)
  useEffect(() => {
    if (!isWsDropdownOpen && !isMenuOpen) return;

    const handleGlobalClick = (e: MouseEvent | TouchEvent) => {
      const target = e.target as Node;
      if (wsRef.current && !wsRef.current.contains(target)) {
        setIsWsDropdownOpen(false);
        setIsCreatingWs(false);
      }
      if (menuRef.current && !menuRef.current.contains(target)) {
        setIsMenuOpen(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setIsWsDropdownOpen(false);
        setIsCreatingWs(false);
        setIsMenuOpen(false);
      }
    };

    document.addEventListener('pointerdown', handleGlobalClick, { capture: true });
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handleGlobalClick, { capture: true });
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isWsDropdownOpen, isMenuOpen]);

  // Track Fullscreen status
  useEffect(() => {
    const handleFsChange = () => {
      setIsFullscreen(Boolean(document.fullscreenElement));
    };
    document.addEventListener('fullscreenchange', handleFsChange);
    return () => document.removeEventListener('fullscreenchange', handleFsChange);
  }, []);

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen().catch(() => {});
    } else {
      document.exitFullscreen().catch(() => {});
    }
  };

  const triggerReplayIntro = () => {
    setIsMenuOpen(false);
    window.dispatchEvent(new CustomEvent('learnos:replay-intro'));
  };

  const handleCreateSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    onCreateProject(newWsName.trim());
    setNewWsName('');
    setIsCreatingWs(false);
    setIsWsDropdownOpen(false);
  };

  return (
    <header className="w-full h-12 border-b border-border bg-surface px-3 sm:px-4 flex items-center justify-between shrink-0 select-none z-30">
      {/* Left: Brand + Workspace Switcher */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2.5">
          <div className="relative w-7 h-7 rounded-lg overflow-hidden border border-accent/40 bg-black shrink-0">
            <Image
              src="/learnos_icon.png"
              alt="LearnOS Mascot"
              fill
              sizes="28px"
              className="object-cover"
              priority
            />
          </div>
          <span className="font-bold text-sm tracking-tight text-text hidden sm:inline">
            LearnOS
          </span>
        </div>

        {/* 1px Divider */}
        <div className="w-px h-5 bg-border mx-0.5" />

        {/* Workspace Switcher Dropdown */}
        <div ref={wsRef} className="relative">
          <button
            type="button"
            onClick={() => {
              setIsWsDropdownOpen(!isWsDropdownOpen);
              if (isWsDropdownOpen) setIsCreatingWs(false);
            }}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium text-text bg-surface-2 hover:bg-surface-3 border border-border transition max-w-[180px] sm:max-w-[220px]"
          >
            <Layers className="w-3.5 h-3.5 text-accent shrink-0" />
            <span className="truncate">{activeProject?.name || 'Select Workspace'}</span>
            <ChevronDown className="w-3.5 h-3.5 text-text-muted shrink-0" />
          </button>

          {isWsDropdownOpen && (
            <div className="absolute top-full left-0 mt-1.5 w-64 rounded-xl border border-border bg-surface-2 p-1.5 shadow-2xl z-50 animate-in fade-in">
              <div className="px-2.5 py-1 text-[10px] uppercase tracking-wider font-semibold text-text-muted">
                Workspaces
              </div>
              <div className="max-h-56 overflow-y-auto space-y-0.5 py-1">
                {projects.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => {
                      onSelectProject(p);
                      setIsWsDropdownOpen(false);
                      setIsCreatingWs(false);
                    }}
                    className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs flex items-center justify-between transition ${
                      activeProject?.id === p.id
                        ? 'bg-accent/15 text-accent font-medium'
                        : 'text-text hover:bg-surface-3'
                    }`}
                  >
                    <span className="truncate">{p.name}</span>
                    {activeProject?.id === p.id && (
                      <span className="w-1.5 h-1.5 rounded-full bg-accent shrink-0" />
                    )}
                  </button>
                ))}
              </div>
              <div className="border-t border-border mt-1 pt-1">
                {isCreatingWs ? (
                  <form onSubmit={handleCreateSubmit} className="p-1 space-y-1.5">
                    <input
                      type="text"
                      placeholder="Workspace name..."
                      value={newWsName}
                      onChange={(e) => setNewWsName(e.target.value)}
                      autoFocus
                      className="w-full px-2 py-1 text-xs rounded bg-surface border border-border text-text placeholder-text-muted focus:outline-hidden focus:border-accent"
                    />
                    <div className="flex items-center justify-end gap-1">
                      <button
                        type="button"
                        onClick={() => {
                          setIsCreatingWs(false);
                          setNewWsName('');
                        }}
                        className="px-2 py-0.5 rounded text-[11px] text-text-muted hover:text-text"
                      >
                        Cancel
                      </button>
                      <button
                        type="submit"
                        disabled={!newWsName.trim()}
                        className="px-2.5 py-0.5 rounded bg-accent text-accent-contrast text-[11px] font-semibold disabled:opacity-50"
                      >
                        Create
                      </button>
                    </div>
                  </form>
                ) : (
                  <button
                    type="button"
                    onClick={() => setIsCreatingWs(true)}
                    className="w-full text-left px-2.5 py-1.5 rounded-lg text-xs font-medium text-accent hover:bg-surface-3 flex items-center gap-1.5 transition"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    <span>Create Workspace</span>
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Right Controls (Cleaned: Quick actions & 127.0.0.1 status removed per user request) */}
      <div className="flex items-center gap-2">
        {/* Fullscreen API Toggle */}
        <button
          type="button"
          onClick={toggleFullscreen}
          className="p-1.5 rounded-md text-text-muted hover:text-text hover:bg-surface-2 border border-border transition"
          title={isFullscreen ? 'Exit full screen (Esc)' : 'Full screen (F11)'}
          aria-label="Toggle Fullscreen"
        >
          {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
        </button>

        {/* Theme Toggle (Black Default) */}
        <ThemeToggle variant="dropdown" />

        {/* Menu (Diagnostics, Settings, Replay intro) */}
        <div ref={menuRef} className="relative">
          <button
            type="button"
            onClick={() => setIsMenuOpen(!isMenuOpen)}
            className="p-1.5 rounded-md text-text-muted hover:text-text hover:bg-surface-2 border border-border transition flex items-center gap-1"
            title="Menu & Diagnostics"
            aria-label="Application Menu"
          >
            <Settings className="w-4 h-4" />
          </button>

          {isMenuOpen && (
            <div className="absolute top-full right-0 mt-1.5 w-52 rounded-xl border border-border bg-surface-2 p-1.5 shadow-2xl z-50 text-xs animate-in fade-in">
              <button
                type="button"
                onClick={() => {
                  setIsMenuOpen(false);
                  onOpenDiagnostics();
                }}
                className="w-full text-left px-2.5 py-1.5 rounded-lg flex items-center gap-2 hover:bg-surface-3 text-text transition"
              >
                <Activity className="w-3.5 h-3.5 text-accent" />
                <span>Diagnostics & Pipelines</span>
              </button>
              <button
                type="button"
                onClick={triggerReplayIntro}
                className="w-full text-left px-2.5 py-1.5 rounded-lg flex items-center gap-2 hover:bg-surface-3 text-text transition"
              >
                <PlayCircle className="w-3.5 h-3.5 text-accent" />
                <span>Replay Intro Animation</span>
              </button>
              <div className="border-t border-border my-1" />
              <button
                type="button"
                onClick={() => {
                  setIsMenuOpen(false);
                  onOpenSettings?.();
                }}
                className="w-full text-left px-2.5 py-1.5 rounded-lg flex items-center gap-2 hover:bg-surface-3 text-text transition"
              >
                <Settings className="w-3.5 h-3.5 text-text-muted" />
                <span>Workspace Settings</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
