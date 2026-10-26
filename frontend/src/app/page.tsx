"use client";

import React, { useEffect, useState } from "react";
import {
  Folder,
  Layers,
  MessageSquare,
  BookOpen,
  HelpCircle,
  Sparkles,
  FileCode,
  Activity,
  ChevronDown,
  Plus,
  PlayCircle,
  Search,
} from "lucide-react";
import { apiFetch } from "../features/apiClient";
import ProjectsView, { Project } from "../features/projects/ProjectsView";
import ResourcesView from "../features/resources/ResourcesView";
import ChatView from "../features/chat/ChatView";
import NotesView from "../features/notes/NotesView";
import QuizzesView from "../features/quizzes/QuizzesView";
import FlashcardsView from "../features/flashcards/FlashcardsView";
import ArtifactsView from "../features/artifacts/ArtifactsView";
import DiagnosticsView from "../features/diagnostics/DiagnosticsView";
import { IntroAnimationModal } from "../components/IntroAnimationModal";
import { CommandPalette } from "../components/primitives/CommandPalette";

type ActiveTab =
  | "projects"
  | "resources"
  | "chat"
  | "notes"
  | "quizzes"
  | "flashcards"
  | "artifacts"
  | "diagnostics";

export default function WorkspacePage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<ActiveTab>("projects");
  const [loading, setLoading] = useState(true);
  const [showIntroModal, setShowIntroModal] = useState(false);
  const [showCmdPalette, setShowCmdPalette] = useState(false);

  const fetchProjects = async () => {
    try {
      const items = await apiFetch<Project[]>("/projects");
      setProjects(items);
      if (items.length > 0 && !activeProjectId) {
        setActiveProjectId(items[0].id);
      }
    } catch (err: any) {
      console.error("Failed to load projects:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProjects();
  }, []);

  // Global keyboard shortcuts (Ctrl+K for Command Palette)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setShowCmdPalette((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const handleSelectProject = (id: string) => {
    setActiveProjectId(id);
    if (activeTab === "projects") {
      setActiveTab("resources");
    }
  };

  const activeProject = projects.find((p) => p.id === activeProjectId);

  const navTabs: { id: ActiveTab; label: string; icon: React.ComponentType<{ className?: string }>; requiresProject: boolean }[] = [
    { id: "projects", label: "Workspaces", icon: Folder, requiresProject: false },
    { id: "resources", label: "Sources", icon: Layers, requiresProject: true },
    { id: "chat", label: "Grounded Chat", icon: MessageSquare, requiresProject: true },
    { id: "notes", label: "Notes", icon: BookOpen, requiresProject: true },
    { id: "quizzes", label: "Quizzes", icon: HelpCircle, requiresProject: true },
    { id: "flashcards", label: "Flashcards", icon: Sparkles, requiresProject: true },
    { id: "artifacts", label: "Study Guides", icon: FileCode, requiresProject: true },
    { id: "diagnostics", label: "Diagnostics", icon: Activity, requiresProject: false },
  ];

  return (
    <div className="space-y-6">
      {/* Top Navigation Bar & Project Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-2 bg-white dark:bg-panel-dark rounded-2xl border border-rule-light dark:border-rule-dark shadow-sm">
        {/* Navigation Tabs */}
        <div className="flex items-center gap-1 overflow-x-auto pb-1 sm:pb-0 scrollbar-none">
          {navTabs.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            const isDisabled = tab.requiresProject && !activeProjectId;

            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                disabled={isDisabled}
                className={`flex items-center gap-2 px-3.5 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-all ${
                  isActive
                    ? "bg-lagoon text-white shadow-sm"
                    : isDisabled
                    ? "text-slate-300 dark:text-slate-700 cursor-not-allowed"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="w-4 h-4" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* Right Action Tools: Watch Intro, Search & Project Dropdown */}
        <div className="flex items-center gap-2 shrink-0">
          <button
            onClick={() => setShowIntroModal(true)}
            className="flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-lagoon hover:bg-lagoon-50 dark:hover:bg-lagoon-950/40 rounded-xl transition-colors border border-lagoon/20"
            title="Watch Mascot Intro Animation Video"
          >
            <PlayCircle className="w-4 h-4 text-lagoon" />
            <span className="hidden md:inline">Intro Video</span>
          </button>

          <button
            onClick={() => setShowCmdPalette(true)}
            className="p-2 text-slate-500 hover:text-lagoon hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl transition-colors"
            title="Search Workspace (Ctrl+K)"
          >
            <Search className="w-4 h-4" />
          </button>

          <div className="relative">
            <select
              value={activeProjectId || ""}
              onChange={(e) => handleSelectProject(e.target.value)}
              className="appearance-none pl-3 pr-8 py-1.5 text-xs font-semibold rounded-xl border border-rule-light dark:border-rule-dark bg-slate-50 dark:bg-slate-800 text-ink-light dark:text-ink-dark focus:outline-none focus:ring-2 focus:ring-lagoon cursor-pointer shadow-xs"
            >
              {projects.length === 0 ? (
                <option value="">No projects</option>
              ) : (
                projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    📁 {p.name}
                  </option>
                ))
              )}
            </select>
            <ChevronDown className="w-3.5 h-3.5 text-slate-400 absolute right-2.5 top-2.5 pointer-events-none" />
          </div>

          <button
            onClick={() => setActiveTab("projects")}
            className="p-2 text-slate-500 hover:text-lagoon hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl transition-colors"
            title="Manage Projects"
          >
            <Plus className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Main Tab Content Stage */}
      {activeTab === "projects" && (
        <ProjectsView
          projects={projects}
          activeProjectId={activeProjectId}
          onSelectProject={handleSelectProject}
          onRefreshProjects={fetchProjects}
        />
      )}

      {activeTab === "resources" && activeProjectId && activeProject && (
        <ResourcesView projectId={activeProjectId} projectName={activeProject.name} />
      )}

      {activeTab === "chat" && activeProjectId && activeProject && (
        <ChatView projectId={activeProjectId} projectName={activeProject.name} />
      )}

      {activeTab === "notes" && activeProjectId && activeProject && (
        <NotesView projectId={activeProjectId} projectName={activeProject.name} />
      )}

      {activeTab === "quizzes" && activeProjectId && activeProject && (
        <QuizzesView projectId={activeProjectId} projectName={activeProject.name} />
      )}

      {activeTab === "flashcards" && activeProjectId && activeProject && (
        <FlashcardsView projectId={activeProjectId} projectName={activeProject.name} />
      )}

      {activeTab === "artifacts" && activeProjectId && activeProject && (
        <ArtifactsView projectId={activeProjectId} projectName={activeProject.name} />
      )}

      {activeTab === "diagnostics" && <DiagnosticsView />}

      {/* Intro Mascot Animation Video Modal */}
      <IntroAnimationModal
        forceShow={showIntroModal}
        onClose={() => setShowIntroModal(false)}
      />

      {/* Command Palette (Ctrl+K) */}
      <CommandPalette
        isOpen={showCmdPalette}
        onClose={() => setShowCmdPalette(false)}
        projects={projects}
        onSelectProject={(id) => {
          handleSelectProject(id);
          setShowCmdPalette(false);
        }}
        onOpenIntro={() => {
          setShowCmdPalette(false);
          setShowIntroModal(true);
        }}
      />
    </div>
  );
}
