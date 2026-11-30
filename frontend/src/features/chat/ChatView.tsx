'use client';

import React, { useEffect, useRef, useState, useCallback } from 'react';
import Image from 'next/image';
import {
  Send,
  Square,
  Sparkles,
  Shield,
  Compass,
  Globe,
  FileText,
  ExternalLink,
  Copy,
  Check,
  RotateCw,
  HelpCircle,
  BookOpen,
  User,
  Bot,
  Youtube,
  Upload,
  Plus,
  Paperclip,
  Table,
  AlignLeft,
  Search,
  Image as LucideImage,
  Code,
  X,
  Trash2,
  Clock,
  ListPlus,
} from 'lucide-react';
import { API_BASE, apiFetch } from '../apiClient';
import ReaderModal, { CitationTarget } from '../reader/ReaderModal';
import MarkdownRenderer from './MarkdownRenderer';

export interface CitationItem {
  id: string;
  chunk_id?: string | null;
  label: string;
  source_type: string;
  resource_title?: string;
  page_number?: number | null;
  start_time?: number | null;
  end_time?: number | null;
  url?: string | null;
  snippet?: string | null;
}

export interface NotebookArtifactItem {
  type: 'note' | 'quiz' | 'flashcard' | 'guide' | 'code';
  id: string;
  title: string;
}

export interface QueuedMessage {
  id: string;
  content: string;
  mode: 'sources_only' | 'auto' | 'sources_and_web' | 'web_only';
  image_url?: string | null;
  timestamp: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations: CitationItem[];
  suggestions?: string[];
  created_at: string;
  interrupted?: boolean;
  image_url?: string | null;
  notebook_artifact?: NotebookArtifactItem | null;
}

interface ChatViewProps {
  projectId: string;
  projectName: string;
  chatId?: string | null;
  onMakeItem?: (type: 'note' | 'quiz' | 'flashcard' | 'guide' | 'code', content: string) => void;
  onOpenAddSource?: (tab?: 'youtube' | 'file' | 'web' | 'sheet' | 'text') => void;
  onNotebookArtifactCreated?: (artifact: NotebookArtifactItem) => void;
  autoActionTrigger?: { type: 'notes' | 'quiz' | 'flashcards' | 'guide' | 'code'; timestamp: number } | null;
}

export default function ChatView({
  projectId,
  projectName,
  chatId,
  onMakeItem,
  onOpenAddSource,
  onNotebookArtifactCreated,
  autoActionTrigger,
}: ChatViewProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [messageQueue, setMessageQueue] = useState<QueuedMessage[]>([]);
  const [searchMode, setSearchMode] = useState<'sources_only' | 'auto' | 'sources_and_web' | 'web_only'>('sources_only');
  const [activeCitation, setActiveCitation] = useState<CitationTarget | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [pipelineStage, setPipelineStage] = useState<'understanding' | 'searching' | 'writing' | null>(null);
  const [showAttachMenu, setShowAttachMenu] = useState(false);
  const [attachedImage, setAttachedImage] = useState<string | null>(null);
  const [attachedImageName, setAttachedImageName] = useState('');
  const [thinkingSeconds, setThinkingSeconds] = useState(0);

  const abortControllerRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const attachMenuRef = useRef<HTMLDivElement>(null);

  // Global click-outside listener to auto-down attachment options (on other screen or Esc)
  useEffect(() => {
    if (!showAttachMenu) return;

    const handleGlobalClick = (e: MouseEvent | TouchEvent) => {
      const target = e.target as Node;
      if (attachMenuRef.current && !attachMenuRef.current.contains(target)) {
        setShowAttachMenu(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setShowAttachMenu(false);
      }
    };

    document.addEventListener('pointerdown', handleGlobalClick, { capture: true });
    window.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('pointerdown', handleGlobalClick, { capture: true });
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [showAttachMenu]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  // Live Thinking Timer
  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (isLoading) {
      setThinkingSeconds(0);
      interval = setInterval(() => {
        setThinkingSeconds((prev) => prev + 1);
      }, 1000);
    } else {
      setThinkingSeconds(0);
    }
    return () => clearInterval(interval);
  }, [isLoading]);

  const fetchMessages = useCallback(async () => {
    if (!chatId) {
      setMessages([]);
      return;
    }
    try {
      const res = await apiFetch<any>(`/chats/${chatId}`);
      if (res && res.messages) {
        setMessages(res.messages);
      }
    } catch {
      // ignore
    }
  }, [chatId]);

  useEffect(() => {
    fetchMessages();
  }, [chatId, fetchMessages]);

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading, pipelineStage]);

  // Stop Query Generation (Section 7.1 & 3.10)
  const handleStop = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsLoading(false);
    setPipelineStage(null);

    // Call server stop endpoint
    if (chatId) {
      apiFetch(`/chats/${chatId}/stop`, { method: 'POST' }).catch(() => {});
    }
  }, [chatId]);

  // Keyboard shortcut: Esc stops query if currently generating
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isLoading) {
        e.preventDefault();
        handleStop();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isLoading, handleStop]);

  // NotebookLM Flow: Automatically post prompt in chat and generate on Study Desk
  const handleNotebookAction = async (type: 'notes' | 'quiz' | 'flashcards' | 'guide' | 'code') => {
    if (!chatId || isLoading) return;

    const promptText =
      type === 'notes'
        ? '📝 Generate a comprehensive structured study note based on our study sources and discussion.'
        : type === 'quiz'
        ? '🎯 Generate an interactive quiz with instant right/wrong answer feedback based on our study session.'
        : type === 'flashcards'
        ? '⚡ Generate high-yield study flashcards for quick active recall.'
        : type === 'guide'
        ? '📖 Generate an executive study guide summarizing core principles and key takeaways.'
        : '💻 Extract all code snippets, scripts, and algorithms from this study conversation.';

    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: 'user',
      content: promptText,
      citations: [],
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);
    setPipelineStage('understanding');

    try {
      const fullChatContext = messages
        .concat(userMsg)
        .map((m) => `${m.role === 'user' ? 'Student' : 'Tutor'}: ${m.content}`)
        .join('\n\n');

      let createdArtifact: NotebookArtifactItem | null = null;
      let assistantText = '';

      if (type === 'notes') {
        setPipelineStage('searching');
        const res = await apiFetch<any>(`/projects/${projectId}/notes/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: `${projectName} Study Note`,
            context_text: fullChatContext,
            origin: 'From Chat',
            chat_id: chatId,
          }),
        });
        createdArtifact = { type: 'note', id: res.id, title: res.title || 'Comprehensive Study Note' };
        assistantText = `I have generated your comprehensive study note: **"${createdArtifact.title}"**. It includes core concepts, deep walkthroughs, formulas, and actionable takeaways, saved directly to your Study Desk on the right side.`;
      } else if (type === 'quiz') {
        setPipelineStage('searching');
        const res = await apiFetch<any>(`/projects/${projectId}/quizzes/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            title: `${projectName} Practice Quiz`,
            num_questions: 5,
            context_text: fullChatContext,
            origin: 'From Chat',
            chat_id: chatId,
          }),
        });
        createdArtifact = { type: 'quiz', id: res.id, title: res.title || 'Interactive Practice Quiz' };
        assistantText = `I have created an interactive 5-question practice quiz: **"${createdArtifact.title}"**. Each choice gives instant green/red verification with complete explanations. Open it on the Study Desk to begin!`;
      } else if (type === 'flashcards') {
        setPipelineStage('searching');
        const res = await apiFetch<any[]>(`/projects/${projectId}/flashcards/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            num_cards: 5,
            context_text: fullChatContext,
            origin: 'From Chat',
            chat_id: chatId,
          }),
        });
        createdArtifact = { type: 'flashcard', id: `deck-${chatId}`, title: `${res.length} High-Yield Flashcards` };
        assistantText = `I have generated ${res.length} high-yield study flashcards with active recall prompts. They are scheduled with spaced repetition on your Study Desk!`;
      } else if (type === 'guide') {
        setPipelineStage('searching');
        const res = await apiFetch<any>(`/projects/${projectId}/artifacts/generate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            kind: 'study_guide',
            context_text: fullChatContext,
            origin: 'From Chat',
            chat_id: chatId,
          }),
        });
        createdArtifact = { type: 'guide', id: res.id, title: `${projectName} Executive Study Guide` };
        assistantText = `I have synthesized an executive study guide summarizing key theorems, definitions, and high-impact takeaways from our discussion. Check it out on the Study Desk!`;
      } else if (type === 'code') {
        setPipelineStage('searching');
        const allText = messages.concat(userMsg).map((m) => m.content).join('\n\n');
        const codeRegex = /```([a-zA-Z0-9_+#.-]*)\n([\s\S]*?)```/g;
        let count = 0;
        while (codeRegex.exec(allText) !== null) {
          count++;
        }
        createdArtifact = { type: 'code', id: `code-session-${chatId}`, title: `${count > 0 ? count : 'All'} Code Snippets` };
        assistantText =
          count > 0
            ? `I have extracted ${count} code snippet(s) directly from our chat conversation to your Study Desk without generating synthetic code. You can view, copy, or review each algorithm in the Code tab on the right!`
            : `I scanned our chat for code snippets, but no markdown code blocks were found in this conversation yet. When code is shared in this chat, it will automatically be extracted to your Study Desk!`;
      }

      setPipelineStage('writing');
      const asstMsg: ChatMessage = {
        id: `asst-${Date.now()}`,
        role: 'assistant',
        content: assistantText,
        citations: [],
        created_at: new Date().toISOString(),
        notebook_artifact: createdArtifact,
      };

      setMessages((prev) => [...prev, asstMsg]);

      if (createdArtifact) {
        onNotebookArtifactCreated?.(createdArtifact);
      }
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `asst-err-${Date.now()}`,
          role: 'assistant',
          content: `Could not generate study item: ${err.message || 'Error occurred'}. Please verify sources or retry.`,
          citations: [],
          created_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setIsLoading(false);
      setPipelineStage(null);
    }
  };

  useEffect(() => {
    if (autoActionTrigger && autoActionTrigger.timestamp) {
      handleNotebookAction(autoActionTrigger.type);
    }
  }, [autoActionTrigger]);

  // Clear / Reset Active Conversation
  const handleClearChat = async () => {
    if (!chatId || messages.length === 0) return;
    if (!window.confirm('Clear all messages in this conversation?')) return;
    setMessages([]);
    try {
      await fetch(`${API_BASE}/chats/${chatId}/clear`, { method: 'POST' });
    } catch {
      // fallback
    }
  };

  // Core send execution (handles user message append + streaming response)
  const executeSend = async (
    query: string,
    currentImg: string | null = null,
    mode: 'sources_only' | 'auto' | 'sources_and_web' | 'web_only' = searchMode,
    skipUserMsgAppend = false
  ) => {
    let targetChatId = chatId;
    if (!targetChatId) {
      try {
        const newChat = await apiFetch<any>(`/projects/${projectId}/chats`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ title: 'Study Chat' }),
        });
        targetChatId = newChat.id;
      } catch {
        alert('Please select or create a chat conversation first.');
        return;
      }
    }

    if (!skipUserMsgAppend) {
      const tempUserMsg: ChatMessage = {
        id: `user-${Date.now()}`,
        role: 'user',
        content: query || (currentImg ? 'Analyze this uploaded image in the context of our study material.' : ''),
        citations: [],
        created_at: new Date().toISOString(),
        image_url: currentImg,
      };
      setMessages((prev) => [...prev, tempUserMsg]);
    }

    setIsLoading(true);
    setPipelineStage('understanding');
    abortControllerRef.current = new AbortController();

    try {
      setTimeout(() => setPipelineStage('searching'), 350);

      const response = await fetch(`${API_BASE}/chats/${targetChatId}/messages`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          content: query,
          mode: mode,
          stream: true,
        }),
        signal: abortControllerRef.current.signal,
      });

      if (!response.ok) {
        let errorMsg = `Server returned HTTP ${response.status}`;
        try {
          const errData = await response.json();
          if (errData?.error?.message) errorMsg = errData.error.message;
        } catch {
          // not json
        }
        throw new Error(errorMsg);
      }

      setPipelineStage('writing');

      const contentType = response.headers.get('content-type') || '';
      if (contentType.includes('application/x-ndjson') && response.body) {
        const tempAssistantId = `asst-${Date.now()}`;
        setMessages((prev) => [
          ...prev,
          {
            id: tempAssistantId,
            role: 'assistant',
            content: '',
            citations: [],
            created_at: new Date().toISOString(),
          },
        ]);

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let accumulatedContent = '';
        let accumulatedCitations: CitationItem[] = [];

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            if (!line.trim()) continue;
            try {
              const event = JSON.parse(line);
              if (event.event === 'meta') {
                if (event.data?.citations) {
                  accumulatedCitations = event.data.citations.map((c: any, idx: number) => ({
                    id: c.chunk_id || `cit-${idx}-${Date.now()}`,
                    label: c.label || c.resource_title || 'Source',
                    source_type: c.source_type || 'web',
                    resource_title: c.resource_title,
                    page_number: c.page_number,
                    start_time: c.start_time,
                    url: c.url,
                    snippet: c.snippet,
                  }));
                }
                const incomingSuggestions = event.data?.suggestions || [];
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === tempAssistantId
                      ? {
                          ...m,
                          citations: [...accumulatedCitations],
                          suggestions: incomingSuggestions,
                        }
                      : m
                  )
                );
              } else if (event.event === 'delta') {
                accumulatedContent += event.data?.text || '';
                const currentContent = accumulatedContent;
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === tempAssistantId ? { ...m, content: currentContent } : m
                  )
                );
              } else if (event.event === 'done') {
                const finalId = event.data?.message_id || tempAssistantId;
                const interrupted = event.data?.interrupted || false;
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === tempAssistantId ? { ...m, id: finalId, interrupted } : m
                  )
                );
              } else if (event.event === 'error') {
                const errMsg = event.data?.message || 'Error occurred during generation';
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === tempAssistantId ? { ...m, content: `⚠️ ${errMsg}`, interrupted: true } : m
                  )
                );
              }
            } catch {
              // Ignore line parse error
            }
          }
        }
      } else {
        const data = await response.json();
        const assistantMsg: ChatMessage = {
          id: data.id || `asst-${Date.now()}`,
          role: 'assistant',
          content: data.content || '',
          citations: data.citations || [],
          created_at: data.created_at || new Date().toISOString(),
          interrupted: data.interrupted || false,
        };
        setMessages((prev) => [...prev, assistantMsg]);
      }
    } catch (err: any) {
      if (err.name === 'AbortError') {
        // Query stopped by user
        setMessages((prev) => [
          ...prev,
          {
            id: `stop-${Date.now()}`,
            role: 'assistant',
            content: 'Generation stopped.',
            citations: [],
            created_at: new Date().toISOString(),
            interrupted: true,
          },
        ]);
      } else {
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            role: 'assistant',
            content: `Failed to generate response: ${err.message || 'Model unreachable'}`,
            citations: [],
            created_at: new Date().toISOString(),
          },
        ]);
      }
    } finally {
      setIsLoading(false);
      setPipelineStage(null);
      abortControllerRef.current = null;
    }
  };

  // Submit Handler: if model is already running, queue it (Antigravity IDE style); otherwise run immediately
  const handleSendMessage = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const query = inputText.trim();
    if (!query && !attachedImage) return;

    const currentImg = attachedImage;
    setInputText('');
    setAttachedImage(null);
    setAttachedImageName('');

    if (isLoading) {
      // Add to message queue (Antigravity IDE style)
      const newQueued: QueuedMessage = {
        id: `queue-${Date.now()}`,
        content: query || (currentImg ? 'Analyze this uploaded image.' : ''),
        mode: searchMode,
        image_url: currentImg,
        timestamp: Date.now(),
      };
      setMessageQueue((prev) => [...prev, newQueued]);
      return;
    }

    await executeSend(query, currentImg, searchMode, false);
  };

  // Auto-dequeue next message when model finishes generating
  useEffect(() => {
    if (!isLoading && messageQueue.length > 0) {
      const nextItem = messageQueue[0];
      setMessageQueue((prev) => prev.slice(1));
      executeSend(nextItem.content, nextItem.image_url || null, nextItem.mode, false);
    }
  }, [isLoading, messageQueue]);

  // ChatGPT-style Retry / Regenerate Response
  const handleRetry = async (assistantIdx: number) => {
    if (isLoading) return;

    // Find previous user message
    const prevUserMsg = messages
      .slice(0, assistantIdx)
      .reverse()
      .find((m) => m.role === 'user');

    if (!prevUserMsg) return;

    // Remove this assistant message
    setMessages((prev) => prev.filter((_, i) => i !== assistantIdx));

    // Re-generate response
    await executeSend(prevUserMsg.content, prevUserMsg.image_url, searchMode, true);
  };

  const handleCopyMessage = async (msgId: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedMsgId(msgId);
      setTimeout(() => setCopiedMsgId(null), 2000);
    } catch {
      // ignore
    }
  };

  const renderCitationButton = (citation: CitationItem, index: number) => {
    const isWeb = citation.source_type === 'web';
    const isSpreadsheet = citation.label.toLowerCase().includes('sheet') || citation.label.toLowerCase().includes('row');
    const isYouTube = citation.source_type === 'youtube' || citation.label.toLowerCase().includes('youtube');

    return (
      <button
        key={`cit-${citation.id || index}`}
        type="button"
        onClick={() => {
          setActiveCitation({
            source_type: isWeb ? 'web' : isSpreadsheet ? 'spreadsheet' : isYouTube ? 'youtube' : 'file',
            source_title: citation.resource_title || citation.label,
            label: citation.label,
            page_number: citation.page_number || undefined,
            start_time: citation.start_time || undefined,
            url: citation.url || undefined,
            snippet: citation.snippet || `Cited evidence verifying statement from ${citation.label}`,
          });
        }}
        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium border transition shadow-2xs max-w-[280px] truncate ${
          isWeb
            ? 'bg-accent/10 border-accent/40 text-accent hover:bg-accent/20'
            : 'bg-surface-2 hover:bg-surface-3 border-border hover:border-accent/40 text-text'
        }`}
        title={citation.resource_title || citation.label}
      >
        {isWeb ? (
          <Globe className="w-3.5 h-3.5 text-accent shrink-0" />
        ) : isYouTube ? (
          <Youtube className="w-3.5 h-3.5 text-danger shrink-0" />
        ) : isSpreadsheet ? (
          <Table className="w-3.5 h-3.5 text-success shrink-0" />
        ) : (
          <FileText className="w-3.5 h-3.5 text-accent shrink-0" />
        )}
        <span className="truncate">{citation.label}</span>
      </button>
    );
  };

  return (
    <div className="w-full h-full flex flex-col bg-surface bg-dotted-grid overflow-hidden select-text relative">
      {/* Chat Header & Retrieval Mode Switcher */}
      <div className="h-12 border-b border-border bg-surface-2/90 backdrop-blur-xs px-4 flex items-center justify-between shrink-0 select-none z-10">
        <div className="flex items-center gap-2 min-w-0">
          <Sparkles className="w-4 h-4 text-accent shrink-0" />
          <span className="text-xs font-semibold text-text truncate">
            {projectName} — Grounded Chat
          </span>
        </div>

        {/* Right Header Actions: Clear Chat & Mode Selector */}
        <div className="flex items-center gap-2">
          {messages.length > 0 && (
            <button
              type="button"
              onClick={handleClearChat}
              className="flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium text-text-muted hover:text-danger hover:bg-danger/10 border border-border transition"
              title="Clear all messages in conversation"
            >
              <Trash2 className="w-3.5 h-3.5 text-danger/80" />
              <span className="hidden sm:inline">Clear</span>
            </button>
          )}

          {/* Mode Selector */}
          <div className="flex items-center bg-surface border border-border rounded-lg p-0.5 text-xs font-medium">
            <button
              type="button"
              onClick={() => setSearchMode('sources_only')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition ${
                searchMode === 'sources_only'
                  ? 'bg-accent/20 text-accent font-semibold'
                  : 'text-text-muted hover:text-text'
              }`}
              title="Grounded exclusively in indexed workspace sources (Default)"
            >
              <Shield className="w-3 h-3" />
              <span className="hidden sm:inline">Sources only</span>
            </button>

            <button
              type="button"
              onClick={() => setSearchMode('auto')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition ${
                searchMode === 'auto'
                  ? 'bg-accent/20 text-accent font-semibold'
                  : 'text-text-muted hover:text-text'
              }`}
              title="Auto: Search sources first, use web only if needed"
            >
              <Sparkles className="w-3 h-3 text-accent" />
              <span className="hidden sm:inline">Auto</span>
            </button>

            <button
              type="button"
              onClick={() => setSearchMode('sources_and_web')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition ${
                searchMode === 'sources_and_web'
                  ? 'bg-accent/20 text-accent font-semibold'
                  : 'text-text-muted hover:text-text'
              }`}
              title="Hybrid: Indexed sources and live web search"
            >
              <Compass className="w-3 h-3" />
              <span className="hidden sm:inline">Sources + Web</span>
            </button>

            <button
              type="button"
              onClick={() => setSearchMode('web_only')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition ${
                searchMode === 'web_only'
                  ? 'bg-accent/20 text-accent font-semibold'
                  : 'text-text-muted hover:text-text'
              }`}
              title="Live web search only"
            >
              <Globe className="w-3 h-3" />
              <span className="hidden sm:inline">Web only</span>
            </button>
          </div>
        </div>
      </div>

      {/* Message Stream */}
      <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
        {messages.length === 0 ? (
          /* Empty State Featuring the Beautiful New Logo Banner & Mascot */
          <div className="h-full flex flex-col items-center justify-center text-center p-6 space-y-4 max-w-lg mx-auto">
            <div className="relative w-64 h-40 rounded-2xl overflow-hidden border border-border bg-black shadow-lg">
              <Image
                src="/learnos_logo.png"
                alt="LearnOS Logo"
                fill
                sizes="256px"
                className="object-contain"
                priority
              />
            </div>
            <div className="space-y-1">
              <h3 className="text-base font-bold text-text">
                Learn Smarter. Grow Faster.
              </h3>
              <p className="text-xs text-text-muted leading-relaxed">
                Ask anything about your uploaded sources, textbooks, PDFs, and YouTube lectures. Every answer is verified and cited directly to source pages and timestamps.
              </p>
            </div>
          </div>
        ) : (
          messages.map((m, idx) => {
            const isUser = m.role === 'user';
            return (
              <div
                key={m.id}
                className={`flex items-start gap-3 ${
                  isUser ? 'flex-row-reverse' : 'flex-row'
                }`}
              >
                {/* Avatar */}
                <div
                  className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 border border-border ${
                    isUser
                      ? 'bg-accent text-accent-contrast'
                      : 'bg-surface-2 text-accent'
                  }`}
                >
                  {isUser ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                </div>

                {/* Message Body */}
                <div
                  className={`max-w-3xl space-y-2 ${
                    isUser ? 'items-end' : 'items-start'
                  }`}
                >
                  {/* User Image Attachment */}
                  {isUser && m.image_url && (
                    <div className="mb-2 rounded-xl overflow-hidden border border-accent/40 max-w-sm shadow-md">
                      <img src={m.image_url} alt="Attached" className="max-h-60 w-auto object-cover rounded-lg" />
                    </div>
                  )}

                  <div
                    className={`p-3.5 rounded-xl text-xs sm:text-sm leading-relaxed border ${
                      isUser
                        ? 'bg-accent/15 border-accent/30 text-text rounded-tr-xs'
                        : 'bg-surface-2 border-border text-text rounded-tl-xs'
                    }`}
                  >
                    {/* Upper line with Copy & Retry Buttons for Assistant */}
                    {!isUser && (
                      <div className="flex items-center justify-between pb-2 mb-2.5 border-b border-border/50 text-[11px] text-text-muted">
                        <div className="flex items-center gap-1.5 font-semibold text-text">
                          <Bot className="w-3.5 h-3.5 text-accent" />
                          <span>Tutor</span>
                        </div>
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            disabled={isLoading}
                            onClick={() => handleRetry(idx)}
                            className="px-2 py-0.5 rounded-md hover:bg-surface-3 hover:text-text text-[11px] flex items-center gap-1 transition border border-transparent hover:border-border disabled:opacity-40"
                            title="Regenerate this response (Retry)"
                          >
                            <RotateCw className="w-3 h-3 text-text-muted" />
                            <span>Retry</span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleCopyMessage(m.id, m.content)}
                            className="px-2 py-0.5 rounded-md hover:bg-surface-3 hover:text-text text-[11px] flex items-center gap-1 transition border border-transparent hover:border-border"
                            title="Copy message"
                          >
                            {copiedMsgId === m.id ? (
                              <>
                                <Check className="w-3.5 h-3.5 text-success" />
                                <span className="text-success font-medium">Copied</span>
                              </>
                            ) : (
                              <>
                                <Copy className="w-3.5 h-3.5" />
                                <span>Copy</span>
                              </>
                            )}
                          </button>
                        </div>
                      </div>
                    )}

                    {isUser ? (
                      <p className="whitespace-pre-wrap selection:bg-accent/30 selection:text-text font-sans">
                        {m.content}
                      </p>
                    ) : (
                      <MarkdownRenderer
                        content={m.content}
                        isStreaming={isLoading && idx === messages.length - 1}
                        citations={m.citations}
                        onCitationClick={(c) => {
                          setActiveCitation({
                            source_type: (c.source_type as any) || 'file',
                            source_title: c.resource_title || c.label,
                            label: c.label,
                            page_number: c.page_number || undefined,
                            start_time: c.start_time || undefined,
                            url: c.url || undefined,
                            snippet: c.snippet || `Cited evidence verifying statement from ${c.label}`,
                          });
                        }}
                      />
                    )}
                    {m.interrupted && (
                      <span className="block mt-2 text-[10px] text-text-muted italic">
                        (Stopped by user)
                      </span>
                    )}

                    {/* Chit-chat suggestions chips (A4) */}
                    {!isUser && m.suggestions && m.suggestions.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-border/40 space-y-1.5">
                        <div className="text-[11px] font-semibold text-text-muted flex items-center gap-1">
                          <Sparkles className="w-3 h-3 text-accent" />
                          <span>Suggested questions from your sources:</span>
                        </div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          {m.suggestions.map((s, sIdx) => (
                            <button
                              key={`sug-${sIdx}`}
                              type="button"
                              onClick={() => {
                                setInputText(s);
                                executeSend(s, null, searchMode, false);
                              }}
                              className="px-2.5 py-1 rounded-lg bg-surface-3 hover:bg-accent/20 hover:text-accent border border-border text-xs font-medium transition text-text"
                            >
                              {s}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Interrupted or Failed Banner with 1-Click Retry (ChatGPT style) */}
                    {!isUser && (m.interrupted || m.content.toLowerCase().includes('failed to generate')) && (
                      <div className="mt-2.5 pt-2 border-t border-border/50 flex items-center gap-2">
                        <button
                          type="button"
                          disabled={isLoading}
                          onClick={() => handleRetry(idx)}
                          className="px-2.5 py-1 rounded-lg bg-surface-3 hover:bg-accent/20 hover:text-accent border border-border text-xs font-medium flex items-center gap-1.5 transition disabled:opacity-40"
                          title="Retry generation"
                        >
                          <RotateCw className="w-3.5 h-3.5 text-accent" />
                          <span>Retry Generation</span>
                        </button>
                      </div>
                    )}

                    {/* Google NotebookLM Artifact Card */}
                    {!isUser && m.notebook_artifact && (
                      <div
                        onClick={() => onNotebookArtifactCreated?.(m.notebook_artifact!)}
                        className="mt-3 p-3 rounded-xl border border-accent/40 bg-accent/10 hover:bg-accent/20 cursor-pointer transition flex items-center justify-between gap-3 group shadow-xs"
                      >
                        <div className="flex items-center gap-2.5">
                          <span className="p-2 rounded-lg bg-accent text-accent-contrast shadow-xs">
                            {m.notebook_artifact.type === 'note' && <FileText className="w-4 h-4" />}
                            {m.notebook_artifact.type === 'quiz' && <HelpCircle className="w-4 h-4" />}
                            {m.notebook_artifact.type === 'flashcard' && <Sparkles className="w-4 h-4" />}
                            {m.notebook_artifact.type === 'guide' && <BookOpen className="w-4 h-4" />}
                            {m.notebook_artifact.type === 'code' && <Code className="w-4 h-4" />}
                          </span>
                          <div>
                            <div className="text-xs font-bold text-text group-hover:text-accent transition">
                              {m.notebook_artifact.title}
                            </div>
                            <div className="text-[10px] text-text-muted">
                              Created & saved to Study Desk · Click to open on right side
                            </div>
                          </div>
                        </div>
                        <span className="text-[11px] font-semibold text-accent flex items-center gap-1 group-hover:translate-x-0.5 transition">
                          <span>View</span>
                          <ExternalLink className="w-3.5 h-3.5" />
                        </span>
                      </div>
                    )}
                  </div>

                  {/* Sources Row (Sentence case 'Sources', wrapped, only if evidence was used) */}
                  {!isUser && m.citations && m.citations.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 pt-1">
                      <span className="text-[11px] font-semibold text-text-muted">
                        Sources:
                      </span>
                      {m.citations.map((c, i) => renderCitationButton(c, i))}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}

        {/* Live Thinking & Reasoning Animation (Claude / DeepSeek style) */}
        {isLoading && (
          <div className="flex items-start gap-3 py-2 animate-in fade-in duration-200">
            <div className="w-8 h-8 rounded-xl bg-accent/20 border border-accent/40 text-accent flex items-center justify-center shrink-0 shadow-sm animate-pulse-subtle">
              <Sparkles className="w-4 h-4 text-accent animate-spin" style={{ animationDuration: '4s' }} />
            </div>

            <div className="max-w-xl w-full rounded-2xl border border-border bg-surface-2/90 backdrop-blur-md p-3.5 space-y-2.5 shadow-lg relative overflow-hidden">
              {/* Top Thinking Status */}
              <div className="flex items-center justify-between gap-4 text-xs">
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-accent animate-ping" />
                  <span className="font-bold text-text">
                    Thinking ({thinkingSeconds}s)
                  </span>
                </div>
                <span className="text-[10px] uppercase font-mono tracking-wider text-accent bg-accent/10 px-2 py-0.5 rounded-full border border-accent/20">
                  Reasoning Model
                </span>
              </div>

              {/* Shimmer reasoning wave */}
              <div className="h-1.5 w-full bg-surface-3 rounded-full overflow-hidden relative">
                <div className="h-full w-full animate-thinking-shimmer" />
              </div>

              {/* Dynamic Stage Pill */}
              <div className="flex items-center gap-2 text-[11px] text-text-muted">
                <span className="font-mono text-accent">▶</span>
                <span>
                  {pipelineStage === 'understanding'
                    ? 'Analyzing question intent & grounded study parameters...'
                    : pipelineStage === 'searching'
                    ? 'Scanning vector chunks, documents & chat context...'
                    : 'Synthesizing comprehensive, grounded response...'}
                </span>
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Composer Input Area */}
      <div className="p-3 sm:p-4 border-t border-border bg-surface shrink-0 relative">
        {/* Hidden Image Input */}
        <input
          ref={imageInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) {
              const reader = new FileReader();
              reader.onload = () => {
                setAttachedImage(reader.result as string);
                setAttachedImageName(file.name);
              };
              reader.readAsDataURL(file);
            }
          }}
        />

        {/* Attached Image Preview (ChatGPT Style) */}
        {attachedImage && (
          <div className="absolute -top-14 left-4 flex items-center gap-2 p-1.5 px-2.5 rounded-xl bg-surface border border-border shadow-md animate-in fade-in z-20">
            <img src={attachedImage} alt="Preview" className="w-9 h-9 object-cover rounded-lg border border-border" />
            <span className="text-xs text-text truncate max-w-[140px] font-medium">{attachedImageName || 'image.png'}</span>
            <button
              type="button"
              onClick={() => {
                setAttachedImage(null);
                setAttachedImageName('');
              }}
              className="p-1 rounded-md text-text-muted hover:text-text hover:bg-surface-2 transition"
              title="Remove image"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Queued Messages Ribbon (Antigravity IDE style) */}
        {messageQueue.length > 0 && (
          <div className="mb-2 p-2 rounded-xl bg-surface-2 border border-border/80 flex flex-col gap-1.5 animate-in fade-in">
            <div className="flex items-center justify-between text-[11px] font-semibold text-text-muted px-1">
              <span className="flex items-center gap-1.5 text-accent">
                <Clock className="w-3.5 h-3.5 animate-spin" />
                <span>Queued follow-up ({messageQueue.length})</span>
              </span>
              <button
                type="button"
                onClick={() => setMessageQueue([])}
                className="text-[10px] text-text-muted hover:text-danger hover:underline transition"
              >
                Clear all
              </button>
            </div>
            <div className="space-y-1">
              {messageQueue.map((qm, qIdx) => (
                <div
                  key={qm.id}
                  className="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-surface border border-border text-xs text-text shadow-2xs"
                >
                  <div className="flex items-center gap-2 min-w-0 flex-1">
                    <span className="w-4 h-4 rounded-full bg-accent/20 text-accent text-[10px] flex items-center justify-center font-bold shrink-0">
                      {qIdx + 1}
                    </span>
                    <span className="truncate">{qm.content}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setMessageQueue((prev) => prev.filter((item) => item.id !== qm.id))}
                    className="p-1 rounded text-text-muted hover:text-danger transition shrink-0"
                    title="Remove from queue"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        <form
          onSubmit={handleSendMessage}
          className="relative flex items-center rounded-xl bg-surface-2 border border-border focus-within:border-accent transition p-1.5"
        >
          {/* Attachment button */}
          <div ref={attachMenuRef} className="relative">
            <button
              type="button"
              onClick={() => setShowAttachMenu((prev) => !prev)}
              className="p-2 rounded-lg text-text-muted hover:text-text hover:bg-surface-3 transition shrink-0"
              title="Add knowledge source or upload image"
            >
              <Plus className="w-4 h-4" />
            </button>

            {showAttachMenu && (
              <div className="absolute bottom-12 left-0 w-60 rounded-xl border border-border bg-surface shadow-2xl p-1.5 space-y-0.5 z-30 animate-in fade-in">
                <div className="px-2 py-1 text-[10px] uppercase font-bold text-text-muted tracking-wider">
                  Upload & Search
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setShowAttachMenu(false);
                    imageInputRef.current?.click();
                  }}
                  className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2.5 text-xs text-text transition"
                >
                  <LucideImage className="w-4 h-4 text-violet-400 shrink-0" />
                  <span>Upload Image / Photo</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowAttachMenu(false);
                    onOpenAddSource?.('youtube');
                  }}
                  className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2.5 text-xs text-text transition"
                >
                  <Youtube className="w-4 h-4 text-rose-500 shrink-0" />
                  <span>Add YouTube Video</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowAttachMenu(false);
                    onOpenAddSource?.('file');
                  }}
                  className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2.5 text-xs text-text transition"
                >
                  <Upload className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span>Upload PDF / Media</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowAttachMenu(false);
                    onOpenAddSource?.('web');
                  }}
                  className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2.5 text-xs text-text transition"
                >
                  <Globe className="w-4 h-4 text-sky-400 shrink-0" />
                  <span>Add Web Article URL</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowAttachMenu(false);
                    setSearchMode((prev) => (prev === 'sources_and_web' ? 'sources_only' : 'sources_and_web'));
                  }}
                  className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center justify-between text-xs text-text transition"
                >
                  <div className="flex items-center gap-2.5">
                    <Search className="w-4 h-4 text-accent shrink-0" />
                    <span>Live Web Search</span>
                  </div>
                  <span className="text-[10px] text-text-muted font-mono">
                    {searchMode === 'sources_and_web' ? 'Active' : 'Off'}
                  </span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowAttachMenu(false);
                    onOpenAddSource?.('sheet');
                  }}
                  className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2.5 text-xs text-text transition"
                >
                  <Table className="w-4 h-4 text-amber-400 shrink-0" />
                  <span>Import Google Sheet</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowAttachMenu(false);
                    onOpenAddSource?.('text');
                  }}
                  className="w-full text-left p-1.5 rounded-lg hover:bg-surface-2 flex items-center gap-2.5 text-xs text-text transition"
                >
                  <AlignLeft className="w-4 h-4 text-purple-400 shrink-0" />
                  <span>Paste Notes as Source</span>
                </button>
              </div>
            )}
          </div>

          {/* Quick Web Search Toggle Pill */}
          <button
            type="button"
            onClick={() =>
              setSearchMode((prev) => (prev === 'sources_and_web' ? 'sources_only' : 'sources_and_web'))
            }
            className={`px-2 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition shrink-0 border ${
              searchMode === 'sources_and_web' || searchMode === 'web_only'
                ? 'bg-sky-500/15 border-sky-500/30 text-sky-400 shadow-2xs'
                : 'bg-transparent border-transparent text-text-muted hover:text-text hover:bg-surface-3'
            }`}
            title={
              searchMode === 'sources_and_web'
                ? 'Web Search is ON (retrieves sources + searches live web). Click to turn off.'
                : 'Web Search is OFF (sources only). Click to enable live web search.'
            }
          >
            <Globe className="w-3.5 h-3.5" />
            <span className="text-[11px] font-medium hidden sm:inline">
              {searchMode === 'sources_and_web' ? 'Web ON' : searchMode === 'web_only' ? 'Web Only' : 'Web'}
            </span>
          </button>

          <textarea
            rows={1}
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSendMessage();
              }
            }}
            placeholder={
              isLoading
                ? 'Type follow-up query... (Enter to queue)'
                : 'Ask a grounded question or paste code / text...'
            }
            className="flex-1 bg-transparent px-3 py-2 text-xs sm:text-sm text-text placeholder-text-muted resize-none focus:outline-hidden max-h-32"
          />

          {/* Action Buttons: Stop / Queue / Send */}
          {isLoading ? (
            <div className="flex items-center gap-1.5">
              {inputText.trim() && (
                <button
                  type="submit"
                  className="px-2.5 py-1.5 rounded-lg bg-accent text-accent-contrast hover:brightness-110 transition flex items-center gap-1 text-xs font-semibold shadow-xs"
                  title="Queue message to run after current generation"
                  aria-label="Queue message"
                >
                  <ListPlus className="w-3.5 h-3.5" />
                  <span>Queue</span>
                </button>
              )}
              <button
                type="button"
                onClick={handleStop}
                className="p-2 rounded-lg bg-danger text-white hover:brightness-110 transition flex items-center gap-1 text-xs font-semibold"
                title="Stop generating (Esc)"
                aria-label="Stop generating"
              >
                <Square className="w-4 h-4 fill-white" />
                <span className="hidden sm:inline">Stop</span>
              </button>
            </div>
          ) : (
            <button
              type="submit"
              disabled={!inputText.trim() && !attachedImage}
              className="p-2 rounded-lg bg-accent text-accent-contrast disabled:opacity-40 hover:brightness-110 transition flex items-center justify-center"
              title="Send message (Enter)"
              aria-label="Send message"
            >
              <Send className="w-4 h-4" />
            </button>
          )}
        </form>
      </div>

      {/* Reader Modal for Citation Evidence */}
      {activeCitation && (
        <ReaderModal
          citation={activeCitation}
          onClose={() => setActiveCitation(null)}
        />
      )}
    </div>
  );
}
