'use client';

import React, { useState } from 'react';
import { Trash2, AlertTriangle, X } from 'lucide-react';
import { apiFetch } from '../../features/apiClient';

interface DeleteChatModalProps {
  chatId: string;
  chatTitle: string;
  messageCount?: number;
  isOpen: boolean;
  onClose: () => void;
  onDeleted: (chatId: string) => void;
}

export function DeleteChatModal({
  chatId,
  chatTitle,
  messageCount = 0,
  isOpen,
  onClose,
  onDeleted,
}: DeleteChatModalProps) {
  const [keepArtifacts, setKeepArtifacts] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleDelete = async () => {
    setIsDeleting(true);
    setError(null);
    try {
      await apiFetch(`/chats/${chatId}?keep_artifacts=${keepArtifacts}`, {
        method: 'DELETE',
      });
      onDeleted(chatId);
      onClose();
    } catch (err: any) {
      setError(err?.message || 'Failed to delete chat');
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-chat-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-xs p-4"
    >
      <div className="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-2xl space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5 text-danger font-semibold text-base" id="delete-chat-title">
            <Trash2 className="w-5 h-5 shrink-0" />
            <span>Delete chat?</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-md text-text-muted hover:text-text hover:bg-surface-2 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Description */}
        <div className="text-sm text-text-muted space-y-2">
          <p>
            This will permanently delete <strong className="text-text font-medium">&ldquo;{chatTitle}&rdquo;</strong> and its conversation history.
          </p>
          <div className="text-xs bg-surface-2 border border-border rounded-lg p-3 space-y-1">
            <div className="flex justify-between">
              <span>Messages:</span>
              <span className="font-mono text-text">{messageCount}</span>
            </div>
            <div className="flex justify-between">
              <span>Queued queries:</span>
              <span className="font-mono text-text">Will be cancelled</span>
            </div>
          </div>
        </div>

        {/* Checkbox: Keep notes and quizzes in the Library */}
        <label className="flex items-start gap-2.5 cursor-pointer text-xs text-text select-none pt-1">
          <input
            type="checkbox"
            checked={keepArtifacts}
            onChange={(e) => setKeepArtifacts(e.target.checked)}
            className="mt-0.5 rounded border-border bg-surface-3 text-accent focus:ring-accent"
          />
          <span className="leading-tight">
            Keep generated notes, quizzes, and flashcards in the workspace <strong>Library</strong>
          </span>
        </label>

        {error && (
          <div className="text-xs text-danger flex items-center gap-1.5 bg-danger/10 p-2.5 rounded-lg border border-danger/20">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={isDeleting}
            className="px-4 py-2 rounded-lg border border-border text-xs font-medium text-text-muted hover:text-text hover:bg-surface-2 transition"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleDelete}
            disabled={isDeleting}
            className="px-4 py-2 rounded-lg bg-danger text-white text-xs font-semibold hover:brightness-110 disabled:opacity-50 transition flex items-center gap-1.5"
          >
            {isDeleting ? 'Deleting...' : 'Delete chat'}
          </button>
        </div>
      </div>
    </div>
  );
}
