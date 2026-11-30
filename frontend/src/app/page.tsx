'use client';

import React, { useEffect, useState } from 'react';
import { apiFetch } from '../features/apiClient';
import { Project } from '../features/projects/ProjectsView';
import { WorkspaceShell } from '../components/workspace/WorkspaceShell';

export default function WorkspacePage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchProjects = async () => {
    try {
      let items = await apiFetch<Project[]>('/projects');
      if (items.length === 0) {
        const initial = await apiFetch<Project>('/projects', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name: 'General Study' }),
        });
        items = [initial];
      }
      setProjects(items);
      if (items.length > 0) {
        // Restore last active project or choose first
        const savedId = typeof window !== 'undefined' ? localStorage.getItem('learnos_active_project') : null;
        const target = items.find((p) => p.id === savedId) || items[0];
        setActiveProjectId(target.id);
      }
    } catch (err: any) {
      console.error('Failed to load workspaces:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProjects();
  }, []);

  const handleSelectProject = (p: Project) => {
    setActiveProjectId(p.id);
    try {
      localStorage.setItem('learnos_active_project', p.id);
    } catch {
      // ignore
    }
  };

  const handleCreateProject = async (name?: string) => {
    const title = name || prompt('Enter new workspace name:');
    if (!title || !title.trim()) return;

    try {
      const created = await apiFetch<Project>('/projects', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: title.trim() }),
      });
      setProjects((prev) => [created, ...prev]);
      setActiveProjectId(created.id);
    } catch (err: any) {
      alert('Failed to create workspace: ' + (err?.message || 'Unknown error'));
    }
  };

  const activeProject: Project | null =
    projects.find((p) => p.id === activeProjectId) || projects[0] || null;

  if (loading || !activeProject) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-bg text-text">
        <div className="flex items-center gap-2 text-xs text-text-muted">
          <div className="w-2 h-2 rounded-full bg-accent animate-ping" />
          <span>Loading LearnOS Workspace...</span>
        </div>
      </div>
    );
  }

  return (
    <WorkspaceShell
      projects={projects}
      activeProject={activeProject}
      onSelectProject={handleSelectProject}
      onCreateProject={handleCreateProject}
      onRefreshProjects={fetchProjects}
    />
  );
}
